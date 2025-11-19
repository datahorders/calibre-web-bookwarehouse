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

    def list_books(self, page=1, limit=20, search=None, sort_by=None, sort_order=None, language=None, format=None, category=None, author=None, series=None, publisher=None, title=None, tag=None, genre=None, min_rating=None, has_cover=None):
        """
        List books with pagination and optional search

        Args:
            page: Page number (1-indexed)
            limit: Number of books per page
            search: Optional search query
            sort_by: Sort field (title, author, year, etc.)
            sort_order: Sort order (asc or desc)
            language: Optional language code filter
            format: Optional file format filter (epub, pdf, etc.)
            category: Optional category ID filter
            author: Optional author name filter
            series: Optional series name filter
            publisher: Optional publisher name filter
            title: Optional title filter (full-text search)
            tag: Optional tag name filter
            genre: Optional genre slug filter
            min_rating: Optional minimum rating (0-5)
            has_cover: Optional cover availability filter (true/false)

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
        if category:
            params['category'] = category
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
        if genre:
            params['genre'] = genre
        if min_rating:
            params['min_rating'] = min_rating
        if has_cover:
            params['has_cover'] = has_cover

        log.debug(f"Fetching books: page={page}, limit={limit}, search={search}, sort={sort_by}, order={sort_order}, language={language}, format={format}, category={category}, author={author}, title={title}, tag={tag}, genre={genre}, min_rating={min_rating}, has_cover={has_cover}")
        result = self._get('/api/v1/books', params)

        if result and 'books' in result:
            # Add success field for backward compatibility
            result['success'] = True
            # Extract total from pagination if present
            if 'pagination' in result and 'total' in result['pagination']:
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

    def search_books(self, query=None, page=1, limit=20, title=None, author=None):
        """
        Search books by query with optional field-specific search

        Args:
            query: General search string (supports wildcards: * and ?)
            page: Page number
            limit: Results per page
            title: Optional title-specific search
            author: Optional author-specific search

        Returns:
            Dict with search results
        """
        params = {'page': page, 'limit': limit}

        # Add search parameters based on what's provided
        if query:
            params['q'] = query
        if title:
            params['title'] = title
        if author:
            params['author'] = author

        # If no search criteria provided, return empty results
        if not (query or title or author):
            return {'books': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

        log.debug(f"Searching books: q={query}, title={title}, author={author}, page={page}, limit={limit}")
        result = self._get('/api/v1/books/search', params)

        if result and ('books' in result or 'results' in result):
            # Add success field for backward compatibility
            result['success'] = True
            # API may return 'results' instead of 'books' for search endpoint
            if 'results' in result and 'books' not in result:
                result['books'] = result.pop('results')
            # Extract total from pagination if present
            if 'pagination' in result and 'total' in result['pagination']:
                result['total'] = result['pagination']['total']
            return result

        return {'books': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def list_series(self, page=1, limit=20, search=None):
        """
        List all series with pagination and optional search

        Args:
            page: Page number (1-indexed)
            limit: Number of series per page
            search: Optional search query to filter series by name

        Returns:
            Dict with keys: series (list), total (int), page (int), limit (int)
        """
        params = {'page': page, 'limit': limit}
        if search:
            params['search'] = search

        log.debug(f"Fetching series: page={page}, limit={limit}, search={search}")
        result = self._get('/api/v1/series', params)

        if result and 'series' in result:
            # Add success field for backward compatibility
            result['success'] = True
            return result

        return {'series': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def get_series_books(self, series_identifier, page=1, limit=20):
        """
        Get books in a specific series by series ID or name

        Args:
            series_identifier: Series ID (int) or series name (str)
            page: Page number (1-indexed)
            limit: Number of books per page

        Returns:
            Dict with series info and books
        """
        # Check if series_identifier is a numeric ID or a series name
        if isinstance(series_identifier, str):
            # Try to convert to int - if it fails, it's a series name
            try:
                series_id = int(series_identifier)
                # Numeric ID - use the /api/series/{id}/books endpoint
                log.debug(f"Fetching books for series ID: {series_id}, page={page}, limit={limit}")
                params = {'page': page, 'limit': limit}
                result = self._get(f'/api/v1/series/{series_id}/books', params)

                if result and 'books' in result:
                    series_name = result.get('series_name', 'Unknown Series')
                    if not series_name or series_name == 'Unknown Series':
                        books = result.get('books', [])
                        if books and books[0].get('series'):
                            series_info = books[0]['series'][0]
                            series_name = series_info.get('name', f'Series {series_id}')

                    return {
                        'success': True,
                        'books': result.get('books', []),
                        'series_name': series_name,
                        'book_count': result.get('book_count', result.get('total', 0))
                    }

                return {'books': [], 'series_name': f'Series {series_id}', 'book_count': 0, 'success': False}

            except ValueError:
                # Non-numeric string - it's a series name, use list_books with series filter
                series_name = series_identifier
                log.debug(f"Fetching books for series name: {series_name}, page={page}, limit={limit}")

                result = self.list_books(
                    series=series_name,
                    page=page,
                    limit=limit
                )

                if result and 'books' in result:
                    return {
                        'success': True,
                        'books': result.get('books', []),
                        'series_name': series_name,
                        'book_count': result.get('total', 0)
                    }

                return {'books': [], 'series_name': series_name, 'book_count': 0, 'success': False}
        else:
            # Integer ID
            series_id = series_identifier
            log.debug(f"Fetching books for series ID: {series_id}, page={page}, limit={limit}")
            params = {'page': page, 'limit': limit}
            result = self._get(f'/api/v1/series/{series_id}/books', params)

            if result and 'books' in result:
                series_name = result.get('series_name', 'Unknown Series')
                if not series_name or series_name == 'Unknown Series':
                    books = result.get('books', [])
                    if books and books[0].get('series'):
                        series_info = books[0]['series'][0]
                        series_name = series_info.get('name', f'Series {series_id}')

                return {
                    'success': True,
                    'books': result.get('books', []),
                    'series_name': series_name,
                    'book_count': result.get('book_count', result.get('total', 0))
                }

            return {'books': [], 'series_name': f'Series {series_id}', 'book_count': 0, 'success': False}

    def get_author(self, author_id):
        """
        Get a single author by ID

        Args:
            author_id: Author ID

        Returns:
            Dict with author details or None
        """
        log.debug(f"Fetching author: {author_id}")
        return self._get(f'/api/v1/authors/{author_id}')

    def list_authors(self, page=1, limit=20, search=None):
        """
        List all authors with pagination and optional search

        Args:
            page: Page number (1-indexed)
            limit: Number of authors per page
            search: Optional search query to filter authors by name

        Returns:
            Dict with keys: authors (list), total (int), page (int), limit (int)
        """
        params = {'page': page, 'limit': limit}
        if search:
            params['search'] = search

        log.debug(f"Fetching authors: page={page}, limit={limit}, search={search}")
        result = self._get('/api/v1/authors', params)

        if result and 'authors' in result:
            # Add success field for backward compatibility
            result['success'] = True
            return result

        return {'authors': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def list_publishers(self, page=1, limit=20, search=None):
        """
        List all publishers with pagination and optional search

        Args:
            page: Page number (1-indexed)
            limit: Number of publishers per page
            search: Optional search query to filter publishers by name

        Returns:
            Dict with keys: publishers (list), total (int), page (int), limit (int)
        """
        params = {'page': page, 'limit': limit}
        if search:
            params['search'] = search

        log.debug(f"Fetching publishers: page={page}, limit={limit}, search={search}")
        result = self._get('/api/v1/publishers', params)

        if result and 'publishers' in result:
            # Add success field for backward compatibility
            result['success'] = True
            return result

        return {'publishers': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def list_languages(self, page=1, limit=20):
        """
        List all languages with pagination

        Args:
            page: Page number (1-indexed)
            limit: Number of languages per page

        Returns:
            Dict with keys: languages (list), total (int), page (int), limit (int)
        """
        params = {'page': page, 'limit': limit}

        log.debug(f"Fetching languages: page={page}, limit={limit}")
        result = self._get('/api/v1/languages', params)

        if result and 'languages' in result:
            # Add success field for backward compatibility
            result['success'] = True
            return result

        return {'languages': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def list_categories(self, page=1, limit=20, letter=None):
        """
        List all categories with pagination

        Args:
            page: Page number (1-indexed)
            limit: Number of categories per page
            letter: Optional filter by first letter

        Returns:
            Dict with keys: categories (list), total (int), page (int), limit (int)
        """
        params = {'page': page, 'limit': limit}
        if letter:
            params['letter'] = letter

        log.debug(f"Fetching categories: page={page}, limit={limit}, letter={letter}")
        result = self._get('/api/v1/categories', params)

        if result and 'categories' in result:
            # Add success field for backward compatibility
            result['success'] = True
            return result

        return {'categories': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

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
                stats = {
                    'books': result['pagination']['total'],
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

        if result:
            return {
                'success': True,
                'genres': result.get('genres', []),
                'total': len(result.get('genres', []))
            }

        return {'genres': [], 'total': 0, 'success': False}

    def get_genre_books(self, genre_slug, page=1, limit=20):
        """
        Get books in a specific genre

        Args:
            genre_slug: Genre slug or ID
            page: Page number
            limit: Books per page

        Returns:
            Dict with genre info and books
        """
        log.debug(f"Fetching books for genre: {genre_slug}, page={page}, limit={limit}")

        params = {'page': page, 'limit': limit}
        result = self._get(f'/api/v1/genres/{genre_slug}/books', params)

        if result:
            return {
                'success': True,
                'books': result.get('books', []),
                'genre': result.get('genre', {}),
                'pagination': result.get('pagination', {})
            }

        return {'books': [], 'genre': {}, 'pagination': {}, 'success': False}

    def external_search(self, query):
        """
        Search for books externally (Open Library, Google Books)

        Args:
            query: Search query

        Returns:
            Dict with external search results
        """
        log.debug(f"External search: {query}")
        params = {'q': query}
        result = self._get('/api/v1/search/external', params)

        if result:
            return {
                'success': True,
                'results': result.get('results', [])
            }

        return {'results': [], 'success': False}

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
