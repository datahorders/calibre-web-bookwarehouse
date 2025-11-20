#  This file is part of the Calibre-Web (https://github.com/janeczku/calibre-web)
#    Copyright (C) 2024 OzzieIsaacs
#
#  This program is free software: you can redistribute it and/or modify
#  it under the terms of the GNU General Public License as published by
#  the Free Software Foundation, either version 3 of the License, or
#  (at your option) any later version.
#
#  This program is distributed in the hope that it will be useful,
#  but WITHOUT ANY WARRANTY; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program. If not, see <http://www.gnu.org/licenses/>.

import json
from datetime import datetime, timezone

from flask import Blueprint, request, redirect, url_for, flash, jsonify
from .cw_login import current_user
from flask_babel import gettext as _
import requests as http_requests

from . import logger, calibre_db, config, ub, db
from .usermanagement import user_login_required
from .render_template import render_title_template

requests_bp = Blueprint('requests', __name__)

log = logger.create()

# Maximum pending requests per user
MAX_PENDING_REQUESTS = 5


@requests_bp.route("/request-book", methods=['GET'])
@user_login_required
def request_form():
    """Display the book request form with search and manual entry"""
    # Check if API backend is enabled
    if not config.config_use_api_backend:
        flash(_("Book request feature requires API backend to be enabled"), category="error")
        return redirect(url_for('web.index'))

    # Check pending requests count
    pending_count = ub.session.query(ub.BookRequest)\
        .filter(ub.BookRequest.user_id == current_user.id)\
        .filter(ub.BookRequest.status.in_(['pending', 'downloading']))\
        .count()

    return render_title_template('request_book.html',
                                title=_("Request Book"),
                                page="request_book",
                                pending_count=pending_count,
                                max_requests=MAX_PENDING_REQUESTS)


@requests_bp.route("/request-book/search", methods=['POST'])
@user_login_required
def search_external():
    """Search external sources for books (AJAX endpoint)"""
    if not config.config_use_api_backend:
        return jsonify({'success': False, 'error': 'API backend not enabled'}), 400

    data = request.get_json()
    query = data.get('query', '').strip()

    if not query:
        return jsonify({'success': False, 'error': 'Query is required'}), 400

    try:
        # Use the API backend to search external sources
        results = calibre_db.backend.external_search(query)

        if results.get('success'):
            # Filter out books that already exist in the library
            external_results = results.get('results', [])
            filtered_results = []

            for book in external_results:
                # Check if book exists in library by title and author
                title = book.get('title', '').strip()
                authors = book.get('authors', [])
                isbn = book.get('isbn13') or book.get('isbn10', '')

                exists = False

                # Skip if no title
                if not title:
                    continue

                # Filter out books where search term doesn't appear in title
                # Check if all words from query appear in title (allows flexible word order)
                query_words = set(query.lower().strip().split())
                title_lower = title.lower().strip()

                # Check if all query words appear in the title
                matching_words = sum(1 for word in query_words if word in title_lower)
                match_ratio = matching_words / len(query_words) if query_words else 0

                # Require at least 60% of words to match (allows some flexibility)
                if match_ratio < 0.6:
                    log.info(f"SKIPPING: '{title}' - only {matching_words}/{len(query_words)} words match '{query}'")
                    continue

                exists = False

                log.info(f"="*80)
                log.info(f"CHECKING: '{title}' (ISBN: {isbn})")

                # Wrap title in quotes for phrase search (required for proper matching)
                search_term = f'"{title}"'

                # Use the same search method as the main page search
                join = db.books_series_link, db.Books.id == db.books_series_link.c.book, db.Series
                search_results, result_count, pagination = calibre_db.get_search_results(search_term, config, 0, None, 20, *join)

                log.info(f"  Library search for '{title}': {len(search_results)} books found")

                if len(search_results) > 0:
                    log.info(f"  Books found:")
                    for lib_book in search_results:
                        log.info(f"    - '{lib_book.title}'")

                if len(search_results) > 0:
                    for lib_book in search_results:
                        lib_title = lib_book.title.strip()

                        # Simple title comparison - lowercase, check if one contains the other
                        title_lower = title.lower().strip()
                        lib_title_lower = lib_title.lower().strip()

                        log.info(f"  Comparing:")
                        log.info(f"    External: '{title_lower}'")
                        log.info(f"    Library:  '{lib_title_lower}'")

                        # Check if external title is contained in library title
                        if title_lower in lib_title_lower:
                            exists = True
                            log.info(f"  ✓ MATCH: External title is substring of library title")
                            break

                        # Check if library title is contained in external title
                        if lib_title_lower in title_lower:
                            exists = True
                            log.info(f"  ✓ MATCH: Library title is substring of external title")
                            break

                        log.info(f"  ✗ No match")

                if not exists:
                    filtered_results.append(book)

            log.info(f"External search: {len(external_results)} results, {len(filtered_results)} after filtering duplicates")

            return jsonify({
                'success': True,
                'results': filtered_results,
                'total_found': len(external_results),
                'filtered': len(filtered_results)
            })
        else:
            return jsonify({
                'success': False,
                'error': 'Search failed'
            }), 500

    except Exception as e:
        log.error(f"External search error: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@requests_bp.route("/request-book/search-md5", methods=['POST'])
@user_login_required
def search_md5():
    """Search Anna's Archive for MD5 hash"""
    if not config.config_use_api_backend:
        return jsonify({'success': False, 'error': 'API backend not enabled'}), 400

    data = request.get_json()
    title = data.get('title', '').strip()
    author = data.get('author', '').strip()

    if not title:
        return jsonify({'success': False, 'error': 'Title is required'}), 400

    try:
        # Search Anna's Archive - wrap in quotes for phrase search
        search_query = f'"{title} {author}"'.strip()
        search_url = f"https://annas-archive.org/search?q={search_query}"

        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        }

        response = http_requests.get(search_url, headers=headers, timeout=10)

        if response.status_code == 200:
            # Parse HTML to extract MD5 hashes
            import re
            # Look for MD5 patterns in the HTML
            # Anna's Archive uses links like /md5/[hash]
            md5_pattern = r'/md5/([a-f0-9]{32})'
            matches = re.findall(md5_pattern, response.text)

            if matches:
                # Return the first unique MD5 found
                unique_md5s = list(dict.fromkeys(matches))  # Remove duplicates
                return jsonify({
                    'success': True,
                    'md5': unique_md5s[0],
                    'all_md5s': unique_md5s[:5]  # Return up to 5 options
                })
            else:
                return jsonify({
                    'success': False,
                    'error': 'No MD5 hash found. Please search manually on Anna\'s Archive.'
                }), 404
        else:
            return jsonify({
                'success': False,
                'error': f'Anna\'s Archive returned status {response.status_code}'
            }), 500

    except http_requests.exceptions.RequestException as e:
        log.error(f"Error searching Anna's Archive: {str(e)}")
        return jsonify({
            'success': False,
            'error': 'Network error searching Anna\'s Archive'
        }), 500
    except Exception as e:
        log.error(f"Error in MD5 search: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500


@requests_bp.route("/request-book/submit", methods=['POST'])
@user_login_required
def submit_request():
    """Submit a book request and call the monitoring API"""
    if not config.config_use_api_backend:
        flash(_("Book request feature requires API backend to be enabled"), category="error")
        return redirect(url_for('requests.request_form'))

    # Check pending requests count
    pending_count = ub.session.query(ub.BookRequest)\
        .filter(ub.BookRequest.user_id == current_user.id)\
        .filter(ub.BookRequest.status.in_(['pending', 'downloading']))\
        .count()

    if pending_count >= MAX_PENDING_REQUESTS:
        flash(_("You have reached the maximum number of pending requests (%(max)s). Please wait for some to complete.", max=MAX_PENDING_REQUESTS), category="error")
        return redirect(url_for('requests.request_form'))

    # Get form data
    isbn = request.form.get('isbn', '').strip()
    md5 = request.form.get('md5', '').strip()
    title = request.form.get('title', isbn or 'Unknown').strip()  # Default to ISBN if not provided
    authors = request.form.get('authors', '').strip()
    source_url = request.form.get('source_url', '').strip()
    cover_url = request.form.get('cover_url', '').strip()
    preferred_format = request.form.get('preferred_format', 'epub').strip()

    # Validate required fields - ISBN is required
    if not isbn:
        flash(_("ISBN is required"), category="error")
        return redirect(url_for('requests.request_form'))

    try:
        # Create book request record
        book_request = ub.BookRequest()
        book_request.user_id = current_user.id
        book_request.title = title
        book_request.authors = authors
        book_request.isbn = isbn
        book_request.md5 = md5
        book_request.source_url = source_url
        book_request.cover_url = cover_url
        book_request.preferred_format = preferred_format
        book_request.status = 'pending'

        # Call the monitoring API
        api_url = f"{config.config_api_url}/api/v1/monitoring/add"
        api_key = config.config_api_key

        # Build payload - ISBN or search_result required per API
        if isbn:
            # When ISBN is provided, only send ISBN - API handles the rest
            payload = {'isbn': isbn}
        elif md5:
            # When MD5 is provided without ISBN, use search_result
            payload = {
                'preferred_format': preferred_format,
                'search_result': {
                    'title': title
                }
            }
            if authors:
                author_list = [authors] if isinstance(authors, str) else authors
                payload['search_result']['authors'] = author_list
        else:
            # Fallback - should not happen due to validation
            payload = {'preferred_format': preferred_format}

        headers = {
            'X-API-Key': api_key,
            'Content-Type': 'application/json'
        }

        log.info(f"=== Book Request Submission ===")
        log.info(f"URL: {api_url}")
        log.info(f"Payload: {payload}")
        log.info(f"ISBN: {isbn}, Title: {title}")
        response = http_requests.post(api_url, json=payload, headers=headers, timeout=30)

        # Store API response
        book_request.api_response = response.text

        if response.status_code == 202:
            # Request accepted
            response_data = response.json()
            log.info(f"API Response: {response_data}")
            book_request.status = 'downloading'
            book_request.monitoring_id = response_data.get('request_id')

            ub.session.add(book_request)
            ub.session.commit()

            flash(_("Book request submitted successfully! The book will be downloaded automatically."), category="success")
            log.info(f"Book request successful: {title} (Monitoring ID: {book_request.monitoring_id})")

        elif response.status_code == 409:
            # Book already exists
            book_request.status = 'failed'
            book_request.error_message = 'Book already exists in library'

            ub.session.add(book_request)
            ub.session.commit()

            flash(_("This book already exists in the library"), category="info")
            log.info(f"Book request skipped (already exists): {title}")

        else:
            # Request failed
            book_request.status = 'failed'
            try:
                error_data = response.json()
                book_request.error_message = error_data.get('error', f'API error: {response.status_code}')
            except:
                book_request.error_message = f'API error: {response.status_code}'

            ub.session.add(book_request)
            ub.session.commit()

            flash(_("Failed to submit book request: %(error)s", error=book_request.error_message), category="error")
            log.error(f"Book request failed: {title} - {book_request.error_message}")

        return redirect(url_for('requests.my_requests'))

    except http_requests.exceptions.RequestException as e:
        log.error(f"Network error submitting book request: {str(e)}")
        flash(_("Network error while submitting request. Please try again."), category="error")
        return redirect(url_for('requests.request_form'))

    except Exception as e:
        log.error(f"Error submitting book request: {str(e)}")
        flash(_("An error occurred while submitting your request"), category="error")
        return redirect(url_for('requests.request_form'))


@requests_bp.route("/my-requests", methods=['GET'])
@user_login_required
def my_requests():
    """Display user's book request history"""
    if not config.config_use_api_backend:
        flash(_("Book request feature requires API backend to be enabled"), category="error")
        return redirect(url_for('web.index'))

    # Get user's requests, ordered by most recent first
    user_requests = ub.session.query(ub.BookRequest)\
        .filter(ub.BookRequest.user_id == current_user.id)\
        .order_by(ub.BookRequest.created_at.desc())\
        .all()

    return render_title_template('request_history.html',
                                title=_("My Book Requests"),
                                page="my_requests",
                                requests=user_requests)


@requests_bp.route("/check-status/<int:request_id>", methods=['GET'])
@user_login_required
def check_status(request_id):
    """Check the current status of a book request from the monitoring API"""
    if not config.config_use_api_backend:
        return jsonify({'success': False, 'error': _("Book request feature requires API backend to be enabled")}), 400

    # Get the request
    book_request = ub.session.query(ub.BookRequest).filter_by(id=request_id).first()

    if not book_request:
        return jsonify({'success': False, 'error': _("Request not found")}), 404

    # Check permissions: user can only check their own requests
    if book_request.user_id != current_user.id and not current_user.role_admin():
        return jsonify({'success': False, 'error': _("You don't have permission to view this request")}), 403

    if not book_request.monitoring_id:
        return jsonify({'success': False, 'error': _("No monitoring ID available")}), 400

    try:
        # Check if API backend is available
        if not hasattr(calibre_db, 'backend') or calibre_db.backend is None:
            log.error("API backend is not initialized")
            return jsonify({
                'success': False,
                'error': _("API backend is not properly configured")
            }), 500

        # Query the monitoring API
        log.info(f"Checking status for request {request_id}, monitoring_id: {book_request.monitoring_id}")
        result = calibre_db.backend.get_monitoring(book_request.monitoring_id)
        log.info(f"API result: {result}")

        if result is None:
            # API call failed (network error, 404, etc.)
            log.error(f"API returned None - likely network error or monitoring ID not found")
            return jsonify({
                'success': False,
                'error': _("Could not connect to monitoring API. The request may not exist or the API is unavailable.")
            }), 500

        # Log the full response for debugging
        try:
            log.info(f"Full API response: {str(result)}")
        except:
            log.info(f"API response (could not stringify)")

        # Check if API returned an error
        if not result.get('success', False):
            error_msg = result.get('error', result.get('message', 'Unknown error'))
            log.error(f"API returned error. Success field: {result.get('success')}, Error: {error_msg}")

            try:
                log.error(f"Full response keys: {list(result.keys())}")
            except:
                pass

            # Return the full result for debugging
            return jsonify({
                'success': False,
                'error': f"{_('API Error')}: {error_msg}",
                'debug_info': {
                    'has_success_field': 'success' in result,
                    'success_value': result.get('success'),
                    'has_error_field': 'error' in result,
                    'has_message_field': 'message' in result,
                    'keys': list(result.keys()) if isinstance(result, dict) else str(type(result))
                }
            }), 500

        # Success - extract monitoring data
        monitoring_data = result.get('request', {})
        api_status = monitoring_data.get('status', 'unknown')

        log.info(f"API status: {api_status}, monitoring data: {monitoring_data}")

        # Update local status if it changed
        status_map = {
            'pending': 'pending',
            'searching': 'downloading',
            'downloading': 'downloading',
            'completed': 'completed',
            'failed': 'failed'
        }

        new_status = status_map.get(api_status, book_request.status)

        if new_status != book_request.status:
            log.info(f"Status changed from {book_request.status} to {new_status}")
            book_request.status = new_status
            book_request.updated_at = datetime.now(timezone.utc)

            # If completed, check if book was added to library
            if new_status == 'completed':
                book_request.book_id = monitoring_data.get('book_id')

            ub.session.commit()

        return jsonify({
            'success': True,
            'status': api_status,
            'local_status': book_request.status,
            'monitoring_data': monitoring_data
        })

    except Exception as e:
        log.error(f"Error checking status for request {request_id}: {e}")
        import traceback
        log.error(traceback.format_exc())
        return jsonify({'success': False, 'error': str(e)}), 500


@requests_bp.route("/delete-request/<int:request_id>", methods=['POST'])
@user_login_required
def delete_request(request_id):
    """Delete a book request (admin only or own requests)"""
    if not config.config_use_api_backend:
        return jsonify({'success': False, 'error': _("Book request feature requires API backend to be enabled")}), 400

    # Get the request
    book_request = ub.session.query(ub.BookRequest).filter_by(id=request_id).first()

    if not book_request:
        return jsonify({'success': False, 'error': _("Request not found")}), 404

    # Check permissions: user can delete their own requests, or admin can delete any
    if book_request.user_id != current_user.id and not current_user.role_admin():
        return jsonify({'success': False, 'error': _("You don't have permission to delete this request")}), 403

    try:
        # Delete the request
        ub.session.delete(book_request)
        ub.session.commit()

        log.info(f"Book request {request_id} deleted by user {current_user.name}")
        return jsonify({'success': True, 'message': _("Request deleted successfully")})

    except Exception as e:
        ub.session.rollback()
        log.error(f"Error deleting book request {request_id}: {e}")
        return jsonify({'success': False, 'error': _("Failed to delete request")}), 500
