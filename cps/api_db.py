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
API Database Wrapper for Calibre-Web
Provides interface compatible with db.py but using external API backend
"""

import json
from datetime import datetime, timezone, timedelta
from . import ub, logger
from .storage.api_backend import EBooksAPIBackend
from .cw_login import current_user

log = logger.create()


class MockQuery:
    """Mock query object that returns empty results for non-existent tables"""
    def __init__(self, model):
        self.model = model

    def filter(self, *args, **kwargs):
        return self

    def filter_by(self, *args, **kwargs):
        return self

    def all(self):
        return []

    def first(self):
        return None

    def count(self):
        return 0

    def order_by(self, *args):
        return self

    def limit(self, *args):
        return self

    def join(self, *args, **kwargs):
        return self

    def outerjoin(self, *args, **kwargs):
        return self

    def group_by(self, *args):
        return self

    def distinct(self, *args):
        return self


class SeriesQuery:
    """Query object for Series that fetches from API"""
    def __init__(self, api_database):
        self.api_database = api_database
        self.series_id = None

    def filter(self, *args, **kwargs):
        # Extract series ID from filter arguments
        # This is called as: query(Series).filter(Series.id == book_id)
        log.debug(f"SeriesQuery.filter called with args: {args}")
        for arg in args:
            # Try to extract series ID from comparison
            if hasattr(arg, 'right') and hasattr(arg.right, 'value'):
                self.series_id = arg.right.value
                log.debug(f"Extracted series_id: {self.series_id}")
        return self

    def first(self):
        """Get first series matching the filter"""
        if self.series_id:
            # Fetch series info from API
            result = self.api_database.backend.get_series_books(self.series_id, page=1, limit=1)
            if result and result.get('success'):
                # Create a Series object
                series_obj = type('Series', (), {
                    'id': self.series_id,
                    'name': result.get('series_name', 'Unknown Series'),
                    'sort': result.get('series_name', 'Unknown Series')
                })()
                return series_obj
        return None

    def all(self):
        return []


class MockSession:
    """Mock session that returns empty queries for CustomColumns and other Calibre tables"""
    def __init__(self, api_database=None):
        self.api_database = api_database

    def query(self, model):
        log.debug(f"MockSession.query called for {model}")
        # Check if this is a Series query and we have an API database
        if self.api_database and hasattr(model, '__name__') and model.__name__ == 'Series':
            return SeriesQuery(self.api_database)
        return MockQuery(model)

    def add(self, obj):
        log.warning(f"MockSession.add called - API backend is read-only")
        pass

    def commit(self):
        log.warning(f"MockSession.commit called - API backend is read-only")
        pass

    def rollback(self):
        pass


class APIBook:
    """
    Book object that mimics the structure from db.py
    but sourced from API with caching

    Implements all attributes and methods expected by Calibre-Web templates
    """
    DEFAULT_PUBDATE = datetime(101, 1, 1, 0, 0, 0, 0)

    def __init__(self, api_data):
        from datetime import datetime, timezone

        # Core book attributes
        self.id = api_data.get('id')
        self.title = api_data.get('title', 'Unknown')
        self.sort = self.title  # For sorting
        self.author_sort = ', '.join(api_data.get('authors', ['Unknown']))

        # Timestamps - ensure they're datetime objects, not strings
        now = datetime.now(timezone.utc)
        self.timestamp = self._parse_datetime(api_data.get('created_at')) or now
        self.last_modified = self._parse_datetime(api_data.get('updated_at')) or now

        # Pubdate - can be a year or a date
        year = api_data.get('year')
        if year:
            try:
                self.pubdate = datetime(int(year), 1, 1, 0, 0, 0, 0)
            except (ValueError, TypeError):
                self.pubdate = self.DEFAULT_PUBDATE
        else:
            self.pubdate = self.DEFAULT_PUBDATE

        # Series - parse from API data
        series_data = api_data.get('series', [])
        if series_data and len(series_data) > 0:
            series_info = series_data[0]  # Take first series
            self.series_index = str(series_info.get('index', 1.0))
        else:
            self.series_index = "1.0"

        # File system (not used with API)
        self.path = ""

        # Cover
        self.has_cover = 1 if api_data.get('cover_url') else 0

        # Identifiers
        self.uuid = self.id
        self.isbn = ""
        self.lccn = ""
        self.flags = 1

        # Store full API data for reference
        self._api_data = api_data

        # Parse authors - create simple Author objects
        # Need to set Books attribute after self is fully initialized
        authors_list = api_data.get('authors', ['Unknown'])
        self.authors = []
        for idx, author in enumerate(authors_list):
            author_obj = type('Author', (), {
                'name': author,
                'sort': author,
                'id': idx + 1,
                'Books': None  # Will be set after __init__
            })()
            self.authors.append(author_obj)

        # Parse language - create simple Language objects
        lang = api_data.get('language', 'eng')
        self.languages = [
            type('Language', (), {
                'lang_code': lang,
                'id': 1
            })()
        ]

        # Empty lists for compatibility
        self.tags = []
        self.ratings = []
        self.publishers = []
        self.comments = []
        self.identifiers = []

        # Parse series - create Series objects
        series_data = api_data.get('series', [])
        self.series = []
        for series_info in series_data:
            series_obj = type('Series', (), {
                'id': series_info.get('id'),
                'name': series_info.get('name', 'Unknown Series'),
                'sort': series_info.get('name', 'Unknown Series')
            })()
            self.series.append(series_obj)

        # File formats - parse from API formats/files
        self.data = []
        formats = api_data.get('formats', [])

        # For testing: assume all books are EPUB if no formats provided
        if not formats:
            formats = ['EPUB']

        for fmt in formats:
            # Create a simple Data object for each format
            self.data.append(
                type('Data', (), {
                    'format': fmt.upper(),
                    'uncompressed_size': 0,  # API doesn't provide size
                    'name': self.title,
                    'book': self.id
                })()
            )

        # For compatibility with joined queries - Books attribute points to self
        self.Books = self

        # Set Books attribute on authors for search compatibility
        for author in self.authors:
            author.Books = self

    def _parse_datetime(self, dt_string):
        """Parse datetime string from API to datetime object"""
        if not dt_string:
            return None

        from datetime import datetime, timezone

        try:
            # Try ISO format first
            if isinstance(dt_string, str):
                # Handle ISO format with timezone
                if dt_string.endswith('Z'):
                    return datetime.fromisoformat(dt_string.replace('Z', '+00:00'))
                return datetime.fromisoformat(dt_string)
            elif isinstance(dt_string, datetime):
                return dt_string
        except (ValueError, AttributeError):
            pass

        return None

    @property
    def atom_timestamp(self):
        """Return timestamp in Atom feed format"""
        return self.timestamp.strftime('%Y-%m-%dT%H:%M:%S+00:00') if self.timestamp else ''

    def __repr__(self):
        return f"<APIBook {self.id}: {self.title}>"


class APIDatabase:
    """
    Database interface using external eBooks API
    Compatible with calibre_db interface for seamless integration
    """

    def __init__(self, backend):
        """
        Initialize API database

        Args:
            backend: EBooksAPIBackend instance
        """
        self.backend = backend
        self._ub_session = ub.session  # Use app database for caching
        self._mock_session = MockSession(self)  # Mock session for Calibre DB queries
        log.info("Initialized API database wrapper")

    @property
    def session(self):
        """Return the mock session for database queries"""
        return self._mock_session

    def get_book(self, book_id):
        """
        Get book by ID, using cache if available

        Args:
            book_id: Book UUID

        Returns:
            APIBook object or None
        """
        return self.get_filtered_book(book_id)

    def get_filtered_book(self, book_id, allow_show_archived=False):
        """
        Get book with filtering (compatible with db.py interface)

        Args:
            book_id: Book UUID
            allow_show_archived: Ignored for API backend

        Returns:
            APIBook object or None
        """
        # Check cache first
        cached = self._ub_session.query(ub.CachedBook).filter_by(id=book_id).first()

        if cached and not cached.is_expired():
            log.debug(f"Cache hit for book {book_id}")
            cached.touch()
            self._ub_session.commit()

            # Parse cached data
            api_data = json.loads(cached.full_data)
            return APIBook(api_data)

        # Fetch from API
        log.debug(f"Cache miss for book {book_id}, fetching from API")
        api_data = self.backend.get_book(book_id)

        if not api_data:
            return None

        # Cache the result
        self._cache_book(api_data)

        return APIBook(api_data)

    def search_query(self, term, offset=None, order=None, limit=None,
                     *join, **filters):
        """
        Search books (compatible with db.py interface)

        Args:
            term: Search query string
            offset: Page offset
            limit: Results per page

        Returns:
            Tuple of (results, count, pagination_info)
        """
        if not term:
            return self.get_book_list(offset=offset, limit=limit)

        page = (offset // limit) + 1 if offset and limit else 1
        page_size = limit or 20

        log.debug(f"Searching for '{term}', page {page}, limit {page_size}")
        result = self.backend.search_books(term, page=page, limit=page_size)

        if not result or not result.get('success'):
            return [], 0, {}

        books = [APIBook(book_data) for book_data in result.get('books', [])]
        total = result.get('total', 0)

        return books, total, result

    def get_book_list(self, offset=None, limit=None, order=None):
        """
        Get paginated book list

        Args:
            offset: Page offset
            limit: Results per page
            order: Sort order (ignored for now - API doesn't support)

        Returns:
            Tuple of (results, count, pagination_info)
        """
        page = (offset // limit) + 1 if offset and limit else 1
        page_size = limit or 20

        log.debug(f"Fetching book list, page {page}, limit {page_size}")
        result = self.backend.list_books(page=page, limit=page_size)

        if not result or not result.get('success'):
            return [], 0, {}

        books = [APIBook(book_data) for book_data in result.get('books', [])]
        total = result.get('total', 0)

        return books, total, result

    def get_book_cover(self, book_id):
        """
        Get cover URL for a book

        Args:
            book_id: Book UUID

        Returns:
            Cover URL or None
        """
        book = self.get_book(book_id)
        if not book or not book.has_cover:
            return None

        cover_path = book._api_data.get('cover_url')
        return self.backend.get_cover_url(cover_path)

    def get_download_url(self, book_id):
        """
        Get download URL for a book

        Args:
            book_id: Book UUID

        Returns:
            Download URL
        """
        return self.backend.get_download_url(book_id)

    def _cache_book(self, api_data):
        """
        Cache book data in app database

        Args:
            api_data: Book data from API
        """
        book_id = api_data.get('id')
        if not book_id:
            return

        try:
            cached = self._ub_session.query(ub.CachedBook).filter_by(id=book_id).first()

            if cached:
                # Update existing cache
                cached.title = api_data.get('title', 'Unknown')
                cached.authors_json = json.dumps(api_data.get('authors', []))
                cached.year = api_data.get('year')
                cached.language = api_data.get('language', 'eng')
                cached.cover_url = api_data.get('cover_url')
                cached.full_data = json.dumps(api_data)
                cached.cached_at = datetime.now(timezone.utc)
                cached.touch()
            else:
                # Create new cache entry
                cached = ub.CachedBook(
                    id=book_id,
                    title=api_data.get('title', 'Unknown'),
                    authors_json=json.dumps(api_data.get('authors', [])),
                    year=api_data.get('year'),
                    language=api_data.get('language', 'eng'),
                    cover_url=api_data.get('cover_url'),
                    full_data=json.dumps(api_data),
                    cached_at=datetime.now(timezone.utc),
                    last_accessed=datetime.now(timezone.utc),
                    access_count=1
                )
                self._ub_session.add(cached)

            self._ub_session.commit()
            log.debug(f"Cached book {book_id}")

        except Exception as e:
            log.error(f"Failed to cache book {book_id}: {str(e)}")
            self._ub_session.rollback()

    def clean_expired_cache(self, max_age_days=7):
        """
        Remove expired cache entries

        Args:
            max_age_days: Maximum age in days
        """
        try:
            cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
            deleted = self._ub_session.query(ub.CachedBook).filter(
                ub.CachedBook.cached_at < cutoff
            ).delete()
            self._ub_session.commit()
            log.info(f"Cleaned {deleted} expired cache entries")
        except Exception as e:
            log.error(f"Failed to clean cache: {str(e)}")
            self._ub_session.rollback()

    def get_cache_stats(self):
        """
        Get cache statistics

        Returns:
            Dict with cache stats
        """
        try:
            total = self._ub_session.query(ub.CachedBook).count()
            expired = self._ub_session.query(ub.CachedBook).filter(
                ub.CachedBook.is_expired()
            ).count()

            return {
                'total_cached': total,
                'expired': expired,
                'valid': total - expired
            }
        except Exception as e:
            log.error(f"Failed to get cache stats: {str(e)}")
            return {'error': str(e)}

    def common_filters(self, allow_show_archived=False):
        """Return a dummy filter (API backend handles filtering server-side)"""
        return True

    @property
    def session(self):
        """Return mock session for compatibility with Calibre DB queries"""
        return self._mock_session

    def get_book_read_archived(self, book_id, config_read_column, allow_show_archived=False):
        """
        Get book with read and archived status

        Returns:
            Tuple of (book, read_status, archived_status) or None
        """
        # Get the book
        log.debug(f"get_book_read_archived called for book_id: {book_id}")
        book = self.get_book(book_id)
        if not book:
            log.warning(f"Book {book_id} not found in get_book_read_archived")
            return None

        log.debug(f"Found book: {book.title}")

        # Check read status
        read_book = ub.session.query(ub.ReadBook).filter(
            ub.ReadBook.user_id == int(current_user.id),
            ub.ReadBook.book_id == book_id
        ).first()

        # Check archived status
        archived_book = ub.session.query(ub.ArchivedBook).filter(
            ub.ArchivedBook.user_id == int(current_user.id),
            ub.ArchivedBook.book_id == book_id
        ).first()

        result = (book, read_book.read_status if read_book else 0, archived_book)
        log.debug(f"Returning result: {result}")
        return result

    def get_book_format(self, book_id, file_format):
        """
        Get book format data (compatible with db.py interface)

        Args:
            book_id: Book UUID
            file_format: Format (e.g., 'EPUB', 'PDF')

        Returns:
            Data object or None
        """
        book = self.get_book(book_id)
        if not book:
            return None

        # Find the format in the book's data list
        for data in book.data:
            if data.format.upper() == file_format.upper():
                return data

        return None

    def get_cc_columns(self, config, filter_config_custom_read=False):
        """Get custom columns - not supported by API backend"""
        return []

    def generate_linked_query(self, config_read_column, database):
        """
        Generate a linked query (compatible with db.py interface)

        For API backend, this returns a MockQuery since we don't use SQL queries.
        The hot books feature will need to be adapted to work with the API.

        Args:
            config_read_column: Read column config (ignored for API)
            database: Database model (ignored for API)

        Returns:
            MockQuery object
        """
        log.debug("generate_linked_query called - returning MockQuery for API backend")
        return MockQuery(database)

    def common_filters(self, allow_show_archived=False, return_all_languages=False):
        """
        Get common filters (compatible with db.py interface)

        For API backend, filters are handled differently.
        This returns a simple true() expression for compatibility.

        Args:
            allow_show_archived: Whether to show archived books
            return_all_languages: Whether to return all languages

        Returns:
            SQLAlchemy true() expression
        """
        from sqlalchemy import true
        log.debug("common_filters called - returning true() for API backend")
        return true()

    def order_authors(self, entries, list_return=False, combined=False):
        """Order authors - already ordered in APIBook"""
        log.debug(f"order_authors called with {len(entries) if hasattr(entries, '__len__') else '?'} entries, list_return={list_return}, combined={combined}")

        for entry in entries:
            # Authors are already in order from API
            if combined:
                authors_ordered = entry.Books.authors if hasattr(entry, 'Books') else entry.authors
            else:
                authors_ordered = entry.authors

            log.debug(f"Entry: {entry}, authors_ordered: {authors_ordered}")

            if list_return:
                if combined:
                    # Match db.py behavior: replace entry.Books.authors with ordered list
                    entry.Books.authors = authors_ordered
                else:
                    entry.ordered_authors = authors_ordered
            else:
                # When list_return=False, return the authors list for the first entry
                # This matches db.py behavior where order_authors([entry]) returns the author list
                log.debug(f"Returning authors_ordered: {authors_ordered}")
                return authors_ordered

        log.debug(f"Returning entries: {entries}")
        return entries

    def get_search_results(self, term, config, offset=None, order=None, limit=None, *join):
        """
        Search books (compatible with db.py interface used by basic.py)

        Args:
            term: Search query string
            config: Config object (ignored)
            offset: Page offset
            order: Sort order (ignored - API handles sorting)
            limit: Results per page
            *join: Additional joins (ignored)

        Returns:
            Tuple of (results, count, pagination)
        """
        # Call search_query which returns (books, total, result)
        books, total, result = self.search_query(term, offset=offset, limit=limit)

        # Order authors on the books with combined format for search template
        books = self.order_authors(books, list_return=True, combined=True)

        # Create pagination
        if offset is not None and limit is not None:
            from .pagination import Pagination
            page = (offset // limit) + 1 if limit else 1
            pagination = Pagination(page, limit, total)
        else:
            pagination = None

        return books, total, pagination

    def fill_indexpage(self, page, pagesize, database, db_filter, order,
                       join_archive_read=False, config_read_column=0, *join, **kwargs):
        """
        Fill index page with books from API (compatible with db.py interface)

        Args:
            page: Page number (1-indexed)
            pagesize: Number of books per page (0 means use default)
            database: Database table (ignored for API backend)
            db_filter: Filter - check for series filter
            order: Order (ignored for API backend - API handles sorting)
            join_archive_read: Join archived books (ignored)
            config_read_column: Read column config (ignored)
            *join: Additional joins (ignored)

        Returns:
            Tuple of (entries, random, pagination)
        """
        # Use default page size if 0 or None
        if not pagesize:
            pagesize = 20  # Default page size

        # Check if series_id is passed in kwargs (for API backend)
        series_id = kwargs.get('series_id')

        # If not in kwargs, try to extract from filter
        if not series_id and db_filter is not None:
            log.debug(f"fill_indexpage: db_filter type: {type(db_filter)}")

            # Try to extract series ID from filter
            # Filter format: db.Books.series.any(db.Series.id == book_id)
            # The filter is an Any object with an element attribute
            try:
                if hasattr(db_filter, 'element'):
                    element = db_filter.element
                    log.debug(f"Element type: {type(element)}")
                    # element is a BinaryExpression (Series.id == book_id)
                    if hasattr(element, 'right'):
                        right_val = element.right
                        log.debug(f"Right type: {type(right_val)}, value: {right_val}")
                        # right is a BindParameter with value
                        if hasattr(right_val, 'value'):
                            series_id = right_val.value
                        elif hasattr(right_val, 'effective_value'):
                            series_id = right_val.effective_value
                        log.debug(f"Extracted series_id: {series_id}")
            except Exception as e:
                log.debug(f"Error extracting series_id from filter: {e}")

        if series_id:
            # Fetch books in this series from API
            result = self.backend.get_series_books(series_id, page=page, limit=pagesize)
            if result and result.get('success'):
                books = [APIBook(book_data) for book_data in result.get('books', [])]
                total = result.get('book_count', 0)
            else:
                books = []
                total = 0
        else:
            # Use the get_book_list method for general listing
            books, total, result = self.get_book_list(
                offset=(page - 1) * pagesize if page > 1 else 0,
                limit=pagesize
            )

        # Use Calibre-Web's Pagination class
        from .pagination import Pagination
        pagination = Pagination(page, pagesize, total)

        # No random books for now (can be implemented later)
        random_books = []

        return books, random_books, pagination
