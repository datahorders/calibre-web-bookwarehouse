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

    def list_books(self, page=1, limit=20, search=None):
        """
        List books with pagination and optional search

        Args:
            page: Page number (1-indexed)
            limit: Number of books per page
            search: Optional search query

        Returns:
            Dict with keys: books (list), total (int), page (int), limit (int)
        """
        params = {'page': page, 'limit': limit}
        if search:
            params['search'] = search

        log.debug(f"Fetching books: page={page}, limit={limit}, search={search}")
        result = self._get('/api/books', params)

        if result and result.get('success'):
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
        return self._get(f'/api/books/{book_id}')

    def get_cover_url(self, cover_path):
        """
        Get full URL for book cover image

        Args:
            cover_path: Cover path from API (e.g. /api/covers/fa/03/hash.jpg)

        Returns:
            Full cover URL or None
        """
        if not cover_path:
            return None

        # Cover paths come as /api/covers/xx/yy/hash.ext
        # They don't require authentication
        return f"{self.base_url}{cover_path}"

    def get_download_url(self, book_id):
        """
        Get direct download URL for a book

        Args:
            book_id: Book UUID

        Returns:
            Direct download URL (no authentication needed at URL level)
        """
        return f"{self.base_url}/api/books/{book_id}/download"

    def search_books(self, query, page=1, limit=20):
        """
        Search books by query

        Args:
            query: Search string
            page: Page number
            limit: Results per page

        Returns:
            Dict with search results
        """
        params = {'q': query, 'page': page, 'limit': limit}

        log.debug(f"Searching books: q={query}, page={page}, limit={limit}")
        result = self._get('/api/search', params)

        if result and result.get('success'):
            # API returns 'results' instead of 'books' for search endpoint
            if 'results' in result:
                result['books'] = result.pop('results')
            return result

        return {'books': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def list_series(self, page=1, limit=20):
        """
        List all series with pagination

        Args:
            page: Page number (1-indexed)
            limit: Number of series per page

        Returns:
            Dict with keys: series (list), total (int), page (int), limit (int)
        """
        params = {'page': page, 'limit': limit}

        log.debug(f"Fetching series: page={page}, limit={limit}")
        result = self._get('/api/series', params)

        if result and result.get('success'):
            return result

        return {'series': [], 'total': 0, 'page': page, 'limit': limit, 'success': False}

    def get_series_books(self, series_id, page=1, limit=20):
        """
        Get books in a specific series

        Args:
            series_id: Series ID
            page: Page number (1-indexed)
            limit: Number of books per page

        Returns:
            Dict with series info and books
        """
        params = {'page': page, 'limit': limit}

        log.debug(f"Fetching series books: series_id={series_id}, page={page}, limit={limit}")
        result = self._get(f'/api/series/{series_id}/books', params)

        if result and result.get('success'):
            return result

        return {'books': [], 'series_name': '', 'book_count': 0, 'success': False}

    def get_stats(self):
        """
        Get API statistics (if available)

        Returns:
            Dict with stats or None
        """
        # Future enhancement - API doesn't provide stats endpoint yet
        return None

    def test_connection(self):
        """
        Test API connection and authentication

        Returns:
            Boolean indicating if connection is successful
        """
        try:
            result = self.list_books(page=1, limit=1)
            return result and result.get('success', False)
        except Exception as e:
            log.error(f"Connection test failed: {str(e)}")
            return False
