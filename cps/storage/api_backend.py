# -*- coding: utf-8 -*-

#  This file is part of the Calibre-Web (https://github.com/janeczku/calibre-web)
#    Copyright (C) 2025 OzzieIsaacs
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

"""
eBooks API Backend for Calibre-Web
Provides access to external eBook API (ebooks-api.zenterprise.org)
"""

import requests
import json
import time
from datetime import datetime, timedelta
from .. import logger

log = logger.create()


class RateLimitManager:
    """Manages rate limiting for API requests (300 req/min)"""

    def __init__(self, limit=250):  # Leave buffer under 300
        self.limit = limit
        self.request_count = 0
        self.window_start = datetime.utcnow()

    def can_make_request(self):
        # Reset counter every minute
        now = datetime.utcnow()
        if now - self.window_start > timedelta(minutes=1):
            self.request_count = 0
            self.window_start = now

        return self.request_count < self.limit

    def record_request(self):
        self.request_count += 1

    def wait_if_needed(self):
        if not self.can_make_request():
            sleep_time = 60 - (datetime.utcnow() - self.window_start).seconds
            if sleep_time > 0:
                log.warning(f"Rate limit approaching, sleeping for {sleep_time}s")
                time.sleep(sleep_time)
                self.request_count = 0
                self.window_start = datetime.utcnow()


class EBooksAPIBackend:
    """
    Backend for accessing eBooks via external API

    API provides:
    - Book listing with pagination and search
    - Book details by UUID
    - Cover images (direct URLs)
    - Book downloads (direct streaming)

    Rate limit: 300 requests per minute (authenticated)
    """

    def __init__(self, base_url, api_key):
        """
        Initialize API backend

        Args:
            base_url: API base URL (e.g. https://ebooks-api.zenterprise.org)
            api_key: API authentication key
        """
        self.base_url = base_url.rstrip('/')
        self.api_key = api_key
        self.session = requests.Session()
        self.session.headers.update({
            'X-API-Key': api_key,
            'User-Agent': 'Calibre-Web/2.0'
        })
        self.rate_limiter = RateLimitManager()
        log.info(f"Initialized eBooks API backend: {base_url}")

    def _get(self, endpoint, params=None, authenticated=True):
        """
        Make GET request to API with rate limiting

        Args:
            endpoint: API endpoint (e.g. /api/books)
            params: Query parameters
            authenticated: Whether to use API key

        Returns:
            Parsed JSON response or None on error
        """
        self.rate_limiter.wait_if_needed()

        url = f"{self.base_url}{endpoint}"

        try:
            headers = {}
            if authenticated:
                headers['X-API-Key'] = self.api_key

            response = self.session.get(url, params=params, headers=headers, timeout=30)
            self.rate_limiter.record_request()

            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            log.error(f"API request failed: {url} - {str(e)}")
            return None
        except json.JSONDecodeError as e:
            log.error(f"Failed to parse API response: {str(e)}")
            return None

    def _post(self, endpoint, json_data=None, params=None):
        """
        Make POST request to API with rate limiting

        Args:
            endpoint: API endpoint
            json_data: JSON body data
            params: Query parameters

        Returns:
            Parsed JSON response or None on error
        """
        self.rate_limiter.wait_if_needed()

        url = f"{self.base_url}{endpoint}"

        try:
            headers = {'X-API-Key': self.api_key}

            response = self.session.post(url, json=json_data, params=params, headers=headers, timeout=30)
            self.rate_limiter.record_request()

            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            log.error(f"API POST request failed: {url} - {str(e)}")
            return None
        except json.JSONDecodeError as e:
            log.error(f"Failed to parse API response: {str(e)}")
            return None

    def _put(self, endpoint, json_data=None):
        """
        Make PUT request to API with rate limiting

        Args:
            endpoint: API endpoint
            json_data: JSON body data

        Returns:
            Parsed JSON response or None on error
        """
        self.rate_limiter.wait_if_needed()

        url = f"{self.base_url}{endpoint}"

        try:
            headers = {'X-API-Key': self.api_key}

            response = self.session.put(url, json=json_data, headers=headers, timeout=30)
            self.rate_limiter.record_request()

            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            log.error(f"API PUT request failed: {url} - {str(e)}")
            return None
        except json.JSONDecodeError as e:
            log.error(f"Failed to parse API response: {str(e)}")
            return None

    def _delete(self, endpoint, params=None):
        """
        Make DELETE request to API with rate limiting

        Args:
            endpoint: API endpoint
            params: Query parameters

        Returns:
            Parsed JSON response or None on error
        """
        self.rate_limiter.wait_if_needed()

        url = f"{self.base_url}{endpoint}"

        try:
            headers = {'X-API-Key': self.api_key}

            response = self.session.delete(url, headers=headers, params=params, timeout=30)
            self.rate_limiter.record_request()

            response.raise_for_status()
            # DELETE may return empty response
            if response.text:
                return response.json()
            return {'success': True}

        except requests.exceptions.RequestException as e:
            log.error(f"API DELETE request failed: {url} - {str(e)}")
            return None
        except json.JSONDecodeError as e:
            log.error(f"Failed to parse API response: {str(e)}")
            return None

    def _patch(self, endpoint, json_data=None):
        """
        Make PATCH request to API with rate limiting

        Args:
            endpoint: API endpoint
            json_data: JSON body data

        Returns:
            Parsed JSON response or None on error
        """
        self.rate_limiter.wait_if_needed()

        url = f"{self.base_url}{endpoint}"

        try:
            headers = {'X-API-Key': self.api_key}

            response = self.session.patch(url, json=json_data, headers=headers, timeout=30)
            self.rate_limiter.record_request()

            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            log.error(f"API PATCH request failed: {url} - {str(e)}")
            return None
        except json.JSONDecodeError as e:
            log.error(f"Failed to parse API response: {str(e)}")
            return None

    def list_books(self, page=1, limit=20, search=None, sort_by=None, sort_order=None,
                   language=None, format=None, genre=None, author=None, series=None,
                   publisher=None, title=None, tag=None, has_cover=None, enriched=None,
                   calibre_enriched=None, min_rating=None, max_rating=None, calibre_id=None):
        """
        List books with pagination and optional filters

        Args:
            page: Page number (1-indexed)
            limit: Number of books per page
            search: Optional search query
            sort_by: Sort field (title, author, created_at, published_date, rating)
            sort_order: Sort order (asc or desc)
            language: Optional language code filter
            format: Optional file format filter (epub, pdf, etc.)
            genre: Optional genre slug filter
            author: Optional author name filter
            series: Optional series name filter
            publisher: Optional publisher name filter
            title: Optional title filter (full-text search)
            tag: Optional tag name filter
            has_cover: Optional cover availability filter (true/false)
            enriched: Optional enrichment status filter
            calibre_enriched: Optional calibre enrichment status filter
            min_rating: Optional minimum rating (0-5)
            max_rating: Optional maximum rating (0-5)
            calibre_id: Optional calibre ID filter

        Returns:
            Dict with keys: books (list), total (int), page (int), limit (int)
        """
        params = {'page': page, 'limit': limit}
        if search:
            params['search'] = search
        if sort_by:
            params['sort'] = sort_by
        if sort_order:
            params['order'] = sort_order
        if language:
            params['language'] = language
        if format:
            params['format'] = format
        if genre:
            params['genre'] = genre
        if author:
            # Wrap in quotes for exact FTS5 matching, but not for wildcards
            if '*' in author or author.startswith('"'):
                params['author'] = author  # Wildcard or already quoted
                log.info(f"Author parameter (wildcard): {author}")
            else:
                params['author'] = f'"{author}"'  # Exact match
                log.info(f"Author parameter (exact): {params['author']}")
        if series:
            # Don't wrap series in quotes - BookWarehouse API doesn't handle quoted series names
            params['series'] = series
        if publisher:
            # Wrap in quotes for exact FTS5 matching, but not for wildcards
            if '*' in publisher or publisher.startswith('"'):
                params['publisher'] = publisher
            else:
                params['publisher'] = f'"{publisher}"'
        if title:
            # Wrap in quotes for exact FTS5 matching, but not for wildcards
            if '*' in title or title.startswith('"'):
                params['title'] = title
            else:
                params['title'] = f'"{title}"'
        if tag:
            params['tag'] = tag
        if has_cover is not None:
            params['has_cover'] = has_cover
        if enriched is not None:
            params['enriched'] = enriched
        if calibre_enriched is not None:
            params['calibre_enriched'] = calibre_enriched
        if min_rating is not None:
            params['min_rating'] = min_rating
        if max_rating is not None:
            params['max_rating'] = max_rating
        if calibre_id:
            params['calibre_id'] = calibre_id

        log.debug(f"Fetching books: page={page}, limit={limit}, search={search}, sort={sort_by}, "
                  f"order={sort_order}, language={language}, format={format}, genre={genre}, "
                  f"author={author}, title={title}, tag={tag}, min_rating={min_rating}, has_cover={has_cover}")
        result = self._get('/api/v1/books', params)

        if result and 'books' in result:
            # Add success field for backward compatibility
            result['success'] = True
            # Extract total from pagination if present (new format uses total_items)
            if 'pagination' in result:
                if 'total_items' in result['pagination']:
                    result['total'] = result['pagination']['total_items']
                elif 'total' in result['pagination']:
                    result['total'] = result['pagination']['total']
            return result

        return {'books': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def get_book(self, book_id):
        """
        Get detailed information about a single book

        Args:
            book_id: Book UUID

        Returns:
            Dict with book details or None
        """
        log.debug(f"Fetching book details: {book_id}")
        return self._get(f'/api/v1/books/{book_id}')

    def update_book(self, book_id, data):
        """
        Update book metadata

        Args:
            book_id: Book UUID
            data: Dict with fields to update

        Returns:
            Updated book data or None on error
        """
        log.debug(f"Updating book: {book_id}")
        return self._put(f'/api/v1/books/{book_id}', data)

    def delete_book(self, book_id):
        """
        Delete a book

        Args:
            book_id: Book UUID

        Returns:
            Success response or None on error
        """
        log.debug(f"Deleting book: {book_id}")
        return self._delete(f'/api/v1/books/{book_id}')

    def get_cover_url(self, book_id, size='medium'):
        """
        Get full URL for book cover image using BookWarehouse API

        Args:
            book_id: Book UUID
            size: Cover size (original, medium, or thumbnail)

        Returns:
            Full cover URL
        """
        if not book_id:
            return None

        # BookWarehouse API uses clean ID-based cover endpoint
        return f"{self.base_url}/api/v1/books/{book_id}/cover/{size}"

    def get_download_url(self, book_id):
        """
        Get direct download URL for a book

        Args:
            book_id: Book UUID

        Returns:
            Direct download URL (no authentication needed at URL level)
        """
        return f"{self.base_url}/api/v1/books/{book_id}/download"

    def search_books(self, query, page=1, limit=20):
        """
        Search books using FTS5 full-text search

        Args:
            query: Search query string (supports wildcards: * and ?)
            page: Page number
            limit: Results per page

        Returns:
            Dict with search results
        """
        if not query:
            return {'books': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

        params = {'q': query, 'page': page, 'limit': limit}

        log.debug(f"Searching books: q={query}, page={page}, limit={limit}")
        result = self._get('/api/v1/books/search', params)

        if result and 'books' in result:
            # Add success field for backward compatibility
            result['success'] = True
            # Extract total from response
            if 'total' not in result and 'pagination' in result:
                if 'total_items' in result['pagination']:
                    result['total'] = result['pagination']['total_items']
                elif 'total' in result['pagination']:
                    result['total'] = result['pagination']['total']
            return result

        return {'books': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def import_books(self, source_path=None):
        """
        Start book import job

        Args:
            source_path: Optional source path for import

        Returns:
            Import job status or None on error
        """
        log.debug(f"Starting book import: source_path={source_path}")
        data = {}
        if source_path:
            data['source_path'] = source_path
        return self._post('/api/v1/books/import', data if data else None)

    def get_import_status(self):
        """
        Get import job progress

        Returns:
            Import status or None on error
        """
        log.debug("Fetching import status")
        return self._get('/api/v1/books/import/status')

    def enrich_book(self, book_id):
        """
        Enrich a single book with metadata

        Args:
            book_id: Book UUID

        Returns:
            Enrichment result or None on error
        """
        log.debug(f"Enriching book: {book_id}")
        return self._post(f'/api/v1/books/{book_id}/enrich')

    def bulk_enrich(self, book_ids=None):
        """
        Bulk enrich multiple books

        Args:
            book_ids: Optional list of book UUIDs (enriches all if not provided)

        Returns:
            Bulk enrichment job info or None on error
        """
        log.debug(f"Starting bulk enrichment: {len(book_ids) if book_ids else 'all'} books")
        data = {}
        if book_ids:
            data['book_ids'] = book_ids
        return self._post('/api/v1/books/enrich/bulk', data if data else None)

    def get_bulk_enrich_status(self, job_id):
        """
        Get bulk enrichment job status

        Args:
            job_id: Job UUID

        Returns:
            Job status or None on error
        """
        log.debug(f"Fetching bulk enrich status: {job_id}")
        return self._get(f'/api/v1/books/enrich/bulk/{job_id}')

    def enrich_unenriched(self):
        """
        Enrich all unenriched books

        Returns:
            Enrichment job info or None on error
        """
        log.debug("Starting enrichment of unenriched books")
        return self._post('/api/v1/books/enrich/unenriched')

    def get_metadata_sources(self, book_id, sources=None):
        """
        Fetch metadata from external sources for a book

        Args:
            book_id: Book UUID
            sources: Optional list of sources to query

        Returns:
            Metadata from sources or None on error
        """
        log.debug(f"Fetching metadata sources for book: {book_id}")
        params = {}
        if sources:
            params['sources'] = ','.join(sources) if isinstance(sources, list) else sources
        return self._get(f'/api/v1/books/{book_id}/metadata/sources', params if params else None)

    def apply_metadata(self, book_id, metadata):
        """
        Apply metadata to a book

        Args:
            book_id: Book UUID
            metadata: Metadata to apply

        Returns:
            Updated book or None on error
        """
        log.debug(f"Applying metadata to book: {book_id}")
        return self._post(f'/api/v1/books/{book_id}/metadata/apply', metadata)

    def refresh_metadata(self, book_id):
        """
        Refresh metadata for a single book

        Args:
            book_id: Book UUID

        Returns:
            Refresh result or None on error
        """
        log.debug(f"Refreshing metadata for book: {book_id}")
        return self._post(f'/api/v1/books/{book_id}/refresh-metadata')

    def bulk_refresh_metadata(self, book_ids):
        """
        Bulk refresh metadata for multiple books

        Args:
            book_ids: List of book UUIDs

        Returns:
            Bulk refresh job info or None on error
        """
        log.debug(f"Starting bulk metadata refresh: {len(book_ids)} books")
        return self._post('/api/v1/books/refresh-metadata/bulk', {'book_ids': book_ids})

    def get_refresh_status(self, job_id):
        """
        Get bulk refresh job status

        Args:
            job_id: Job UUID

        Returns:
            Job status or None on error
        """
        log.debug(f"Fetching refresh status: {job_id}")
        return self._get(f'/api/v1/books/refresh-metadata/bulk/{job_id}')

    def update_book_genres(self, book_id, genre_ids):
        """
        Update genre associations for a book

        Args:
            book_id: Book UUID
            genre_ids: List of genre IDs

        Returns:
            Updated book or None on error
        """
        log.debug(f"Updating genres for book: {book_id}")
        return self._put(f'/api/v1/books/{book_id}/genres', {'genre_ids': genre_ids})

    def get_stats(self):
        """
        Get API statistics

        Returns:
            Dict with stats: {'books': int, 'authors': int, 'categories': int, 'series': int}
            Or None if unavailable
        """
        try:
            # Get total books count from /api/v1/books
            result = self._get('/api/v1/books', {'limit': 1})
            if result and 'pagination' in result:
                total = result['pagination'].get('total_items', result['pagination'].get('total', 0))
                stats = {
                    'books': total,
                    'authors': 0,  # Will be aggregated on-demand
                    'categories': 0,
                    'series': 0
                }
                return stats
        except Exception as e:
            log.error(f"Failed to get stats from API: {e}")
        return None

    def list_genres(self):
        """
        List all genres with book counts

        Returns:
            Dict with genres list
        """
        log.debug("Fetching genres from API")
        result = self._get('/api/v1/genres')

        if result and 'genres' in result:
            return {
                'success': True,
                'genres': result.get('genres', []),
                'total': len(result.get('genres', []))
            }

        return {'genres': [], 'total': 0, 'success': False}

    def get_genre_books(self, genre_id, page=1, limit=20):
        """
        Get books in a specific genre

        Args:
            genre_id: Genre ID
            page: Page number
            limit: Books per page

        Returns:
            Dict with genre info and books
        """
        log.debug(f"Fetching books for genre: {genre_id}, page={page}, limit={limit}")

        params = {'page': page, 'limit': limit}
        result = self._get(f'/api/v1/genres/{genre_id}/books', params)

        if result:
            pagination = result.get('pagination', {})
            # Handle both old and new pagination formats
            if 'total_items' not in pagination and 'total' in pagination:
                pagination['total_items'] = pagination['total']

            return {
                'success': True,
                'books': result.get('books', []),
                'genre': result.get('genre', {}),
                'pagination': pagination
            }

        return {'books': [], 'genre': {}, 'pagination': {}, 'success': False}

    def external_search(self, query, limit=None, offset=None):
        """
        Search for books externally (Open Library, Google Books)

        Args:
            query: Search query (required)
            limit: Maximum results to return
            offset: Results offset for pagination

        Returns:
            Dict with external search results
        """
        log.debug(f"External search: {query}")
        params = {'q': query}
        if limit is not None:
            params['limit'] = limit
        if offset is not None:
            params['offset'] = offset

        result = self._get('/api/v1/search/external', params)

        if result:
            return {
                'success': True,
                'results': result.get('results', []),
                'total': result.get('total', 0),
                'limit': result.get('limit', limit),
                'offset': result.get('offset', offset)
            }

        return {'results': [], 'total': 0, 'success': False}

    def test_connection(self):
        """
        Test API connection and authentication

        Returns:
            Boolean indicating if connection is successful
        """
        try:
            result = self.list_books(page=1, limit=1)
            # Check for books in result (BookWarehouse API returns {"books": [...], "pagination": {...}})
            return result and 'books' in result
        except Exception as e:
            log.error(f"Connection test failed: {str(e)}")
            return False

    # Monitoring endpoints
    def list_monitoring(self, status=None, page=1, limit=20):
        """
        GET /monitoring - List monitoring requests

        Args:
            status: Filter by status (searching|found|downloading|completed|failed|monitored)
            page: Page number
            limit: Results per page (max 100)

        Returns:
            {requests: [MonitoredBook], pagination: {...}}
        """
        params = {'page': page, 'limit': min(limit, 100)}
        if status:
            params['status'] = status

        result = self._get('/api/v1/monitoring', params)
        if result:
            result['success'] = True
            return result
        return {'requests': [], 'pagination': {}, 'success': False}

    def add_monitoring(self, isbn=None, search_result=None, preferred_format=None):
        """
        POST /monitoring/add - Request download with monitoring

        Args:
            isbn: ISBN to monitor (either isbn or search_result required)
            search_result: ExternalSearchResult dict
            preferred_format: Preferred ebook format

        Returns:
            MonitoringResponse
        """
        data = {}
        if isbn:
            data['isbn'] = isbn
        if search_result:
            data['search_result'] = search_result
        if preferred_format:
            data['preferred_format'] = preferred_format

        return self._post('/api/v1/monitoring/add', data)

    def get_monitoring(self, monitoring_id):
        """
        GET /monitoring/{id} - Get monitoring request status
        """
        return self._get(f'/api/v1/monitoring/{monitoring_id}')

    def cancel_monitoring(self, monitoring_id):
        """
        DELETE /monitoring/{id} - Cancel monitoring request
        """
        return self._delete(f'/api/v1/monitoring/{monitoring_id}')

    def get_monitoring_formats(self, isbn13=None, isbn10=None):
        """
        GET /monitoring/formats - Get supported formats for ISBN

        Returns:
            {isbn13?, isbn10?, formats: [{name, extension, size_mb?}]}
        """
        params = {}
        if isbn13:
            params['isbn13'] = isbn13
        if isbn10:
            params['isbn10'] = isbn10

        return self._get('/api/v1/monitoring/formats', params)

    # Admin monitoring endpoints
    def get_monitoring_stats(self):
        """
        GET /admin/monitoring/stats - Get aggregate monitoring statistics

        Returns:
            {total_monitored, statuses: {monitored, searching_now, found_pending, ...}}
        """
        return self._get('/api/v1/admin/monitoring/stats')

    def update_monitoring_settings(self, monitoring_id, auto_search_enabled=None,
                                   search_interval_hours=None, monitored=None):
        """
        PATCH /admin/monitoring/{id} - Update monitoring settings
        """
        data = {}
        if auto_search_enabled is not None:
            data['auto_search_enabled'] = auto_search_enabled
        if search_interval_hours is not None:
            data['search_interval_hours'] = search_interval_hours
        if monitored is not None:
            data['monitored'] = monitored

        return self._patch(f'/api/v1/admin/monitoring/{monitoring_id}', data)

    def cleanup_monitoring(self, completed_days=30, failed_days=90, temp_file_hours=48):
        """
        POST /admin/monitoring/cleanup - Trigger cleanup of old records
        """
        params = {
            'completed_days': completed_days,
            'failed_days': failed_days,
            'temp_file_hours': temp_file_hours
        }
        return self._post('/api/v1/admin/monitoring/cleanup', params=params)

    def bulk_delete_monitoring(self, ids=None, status=None, older_than_days=None):
        """
        DELETE /admin/monitoring/bulk-delete - Delete multiple monitoring records
        """
        params = {}
        if status:
            params['status'] = status
        if older_than_days:
            params['older_than_days'] = older_than_days

        data = {'ids': ids} if ids else None
        return self._delete('/api/v1/admin/monitoring/bulk-delete', params=params)

    def bulk_retry_monitoring(self, ids):
        """
        POST /admin/monitoring/bulk-retry - Retry search for multiple books
        """
        return self._post('/api/v1/admin/monitoring/bulk-retry', {'ids': ids})

    def bulk_unmonitor(self, ids):
        """
        POST /admin/monitoring/bulk-unmonitor - Stop monitoring multiple books
        """
        return self._post('/api/v1/admin/monitoring/bulk-unmonitor', {'ids': ids})

    def force_search_now(self):
        """
        POST /admin/monitoring/search-now - Force immediate search
        """
        return self._post('/api/v1/admin/monitoring/search-now')
