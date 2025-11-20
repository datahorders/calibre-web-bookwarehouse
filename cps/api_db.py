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


class MockSession:
    """Mock session that returns empty queries for CustomColumns and other Calibre tables"""
    def __init__(self, api_database=None):
        self.api_database = api_database

    def query(self, model):
        log.debug(f"MockSession.query called for {model}")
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

        # Handle authors - support new object format and legacy formats
        self.authors = []
        authors_data = api_data.get('authors')

        if isinstance(authors_data, list) and len(authors_data) > 0:
            if isinstance(authors_data[0], dict):
                # New object format: [{id, name, sort, created_at}, ...]
                author_names = []
                for author_data in authors_data:
                    author_obj = type('Author', (), {
                        'name': author_data.get('name'),
                        'sort': author_data.get('sort', author_data.get('name')),
                        'id': author_data.get('id'),
                        'Books': None  # Will be set after __init__
                    })()
                    self.authors.append(author_obj)
                    author_names.append(author_data.get('name', ''))
                self.author_sort = ', '.join(author_names)
            else:
                # Legacy string array format
                for idx, author in enumerate(authors_data):
                    author_obj = type('Author', (), {
                        'name': author,
                        'sort': author,
                        'id': author,  # Use author name as ID for URL routing
                        'Books': None
                    })()
                    self.authors.append(author_obj)
                self.author_sort = ', '.join(authors_data)
        elif api_data.get('author'):
            # Old format: single 'author' string field
            author_field = api_data.get('author')
            if isinstance(author_field, str):
                # Split comma-separated authors
                authors_list = [a.strip() for a in author_field.split(',')]
                for author in authors_list:
                    author_obj = type('Author', (), {
                        'name': author,
                        'sort': author,
                        'id': author,
                        'Books': None
                    })()
                    self.authors.append(author_obj)
                self.author_sort = author_field
        else:
            # Fallback: Unknown author
            author_obj = type('Author', (), {
                'name': 'Unknown',
                'sort': 'Unknown',
                'id': 'Unknown',
                'Books': None
            })()
            self.authors.append(author_obj)
            self.author_sort = 'Unknown'

        # Timestamps - ensure they're datetime objects, not strings
        now = datetime.now(timezone.utc)
        self.timestamp = self._parse_datetime(api_data.get('created_at')) or now
        self.last_modified = self._parse_datetime(api_data.get('updated_at')) or now

        # Pubdate - try published_date first, fallback to year
        published_date = api_data.get('published_date')
        if published_date:
            parsed_date = self._parse_datetime(published_date)
            if parsed_date:
                self.pubdate = parsed_date
            else:
                # Try parsing just the year from string like "2023-02-02" or "2023"
                try:
                    year_str = published_date.split('-')[0] if '-' in published_date else published_date
                    self.pubdate = datetime(int(year_str), 1, 1, 0, 0, 0, 0)
                except (ValueError, TypeError, AttributeError):
                    self.pubdate = self.DEFAULT_PUBDATE
        else:
            year = api_data.get('year')
            if year:
                try:
                    self.pubdate = datetime(int(year), 1, 1, 0, 0, 0, 0)
                except (ValueError, TypeError):
                    self.pubdate = self.DEFAULT_PUBDATE
            else:
                self.pubdate = self.DEFAULT_PUBDATE

        # Series - BookWarehouse uses flat fields series_name and series_index
        series_name = api_data.get('series_name')
        if series_name:
            self.series_index = str(api_data.get('series_index', 1.0))
        else:
            # Fallback to legacy series array format
            series_data = api_data.get('series', [])
            if series_data and len(series_data) > 0:
                series_info = series_data[0]
                self.series_index = str(series_info.get('index', 1.0))
            else:
                self.series_index = "1.0"

        # File system (not used with API)
        self.path = ""

        # Cover - BookWarehouse uses has_cover boolean and cover_id
        self.has_cover = 1 if api_data.get('has_cover') or api_data.get('cover_url') or api_data.get('cover_id') else 0
        self.cover_id = api_data.get('cover_id')

        # New cover fields
        self.cover_thumbhash = api_data.get('cover_thumbhash')
        self.cover_original_path = api_data.get('cover_original_path')
        self.cover_medium_path = api_data.get('cover_medium_path')
        self.cover_thumbnail_path = api_data.get('cover_thumbnail_path')

        # Identifiers
        self.uuid = self.id
        self.isbn = api_data.get('isbn', '')
        self.lccn = ""
        self.flags = 1

        # New enrichment fields
        self.enriched = api_data.get('enriched', False)
        self.enriched_at = self._parse_datetime(api_data.get('enriched_at'))
        self.enrichment_source = api_data.get('enrichment_source')

        # New page count and calibre fields
        self.page_count = api_data.get('page_count', 0)
        self.calibre_id = api_data.get('calibre_id')
        self.calibre_path = api_data.get('calibre_path')
        self.calibre_enriched = api_data.get('calibre_enriched', False)

        # Other identifiers (JSON field for additional identifiers)
        self.other_identifiers = api_data.get('other_identifiers', {})

        # Store full API data for reference
        self._api_data = api_data

        # Parse language - create simple Language objects
        # Convert 2-letter ISO 639-1 codes to 3-letter ISO 639-2 codes
        lang_2letter = api_data.get('language', 'en')
        lang_code_map = {
            'en': 'eng',
            'es': 'spa',
            'fr': 'fra',
            'de': 'deu',
            'it': 'ita',
            'pt': 'por',
            'ru': 'rus',
            'ja': 'jpn',
            'zh': 'zho',
            'ar': 'ara',
            'hi': 'hin',
            'nl': 'nld',
            'sv': 'swe',
            'pl': 'pol',
            'tr': 'tur',
            'ko': 'kor',
            # Add more as needed
        }
        lang_3letter = lang_code_map.get(lang_2letter, lang_2letter)  # Fallback to original if not in map

        self.languages = [
            type('Language', (), {
                'lang_code': lang_3letter,
                'id': 1
            })()
        ]

        # Parse publisher - create Publisher object
        publisher_name = api_data.get('publisher')
        if publisher_name:
            self.publishers = [
                type('Publishers', (), {
                    'name': publisher_name,
                    'sort': publisher_name,
                    'id': 1,
                    'get': lambda: publisher_name
                })()
            ]
        else:
            self.publishers = []

        # Parse description/comments - create Comments object
        description = api_data.get('description', '').strip()
        if description:
            self.comments = [
                type('Comments', (), {
                    'text': description,
                    'book': self.id,
                    'id': 1,
                    'get': lambda: description
                })()
            ]
        else:
            self.comments = []

        # Parse tags and genres from API
        # BookWarehouse API returns both 'tags' and 'genres' arrays
        self.tags = []

        # Add genres from 'genres' array (with slug)
        genres = api_data.get('genres', [])
        for genre in genres:
            if isinstance(genre, dict):
                genre_name = genre.get('name', '')
                genre_id = genre.get('id', len(self.tags) + 1)
                genre_slug = genre.get('slug', '')
            else:
                genre_name = str(genre)
                genre_id = len(self.tags) + 1
                genre_slug = ''

            if genre_name:
                tag_obj = type('Tags', (), {
                    'id': genre_id,
                    'name': genre_name,
                    'slug': genre_slug,
                    'get': lambda s=genre_name: s
                })()
                self.tags.append(tag_obj)

        # Add tags from 'tags' array (without slug)
        tags = api_data.get('tags', [])
        for tag in tags:
            if isinstance(tag, dict):
                tag_name = tag.get('name', '')
                tag_id = tag.get('id', len(self.tags) + 1)
            else:
                tag_name = str(tag)
                tag_id = len(self.tags) + 1

            # Only add if not duplicate
            if tag_name and not any(t.name == tag_name for t in self.tags):
                tag_obj = type('Tags', (), {
                    'id': tag_id,
                    'name': tag_name,
                    'slug': None,  # Tags don't have slugs, only genres do
                    'get': lambda s=tag_name: s
                })()
                self.tags.append(tag_obj)

        # Fallback: Parse subjects as tags if genres/tags arrays are empty
        if not self.tags:
            subjects = api_data.get('subjects', [])
            for idx, subject in enumerate(subjects):
                if subject:
                    tag_obj = type('Tags', (), {
                        'id': idx + 1,
                        'name': subject,
                        'slug': None,  # Subjects don't have slugs
                        'get': lambda s=subject: s
                    })()
                    self.tags.append(tag_obj)

        # Parse identifiers from API data
        class APIIdentifier:
            def __init__(self, id, type, val, book_id, url):
                self.id = id
                self.type = type
                self.val = val
                self.book = book_id
                self._url = url

            def format_type(self):
                return self.type.upper() if self.type == 'isbn' else self.type.capitalize()

            def __repr__(self):
                return self._url

            def __str__(self):
                return self._url

        def make_identifier_url(id_type, val):
            """Create URL for identifier"""
            format_type = id_type.lower()
            if format_type == "isbn":
                return f"https://www.worldcat.org/isbn/{val}"
            elif format_type == "amazon" or format_type == "asin":
                return f"https://amazon.com/dp/{val}"
            elif format_type == "google":
                return f"https://books.google.com/books?id={val}"
            elif format_type == "goodreads":
                return f"https://www.goodreads.com/book/show/{val}"
            elif format_type == "kobo":
                return f"https://www.kobo.com/ebook/{val}"
            else:
                return f"#{val}"

        self.identifiers = []
        identifier_id = 1

        # Add ISBN13 (BookWarehouse uses isbn13 field)
        isbn13_val = api_data.get('isbn13') or api_data.get('isbn')
        if isbn13_val:
            isbn_url = make_identifier_url('isbn', isbn13_val)
            self.identifiers.append(APIIdentifier(identifier_id, 'isbn', isbn13_val, self.id, isbn_url))
            identifier_id += 1
            # Update self.isbn with isbn13
            self.isbn = isbn13_val

        # Add ISBN10 if different from ISBN13
        isbn10_val = api_data.get('isbn10')
        if isbn10_val and isbn10_val != isbn13_val:
            isbn_url = make_identifier_url('isbn', isbn10_val)
            self.identifiers.append(APIIdentifier(identifier_id, 'isbn', isbn10_val, self.id, isbn_url))
            identifier_id += 1

        # Add ASIN (Amazon)
        asin_val = api_data.get('asin')
        if asin_val:
            asin_url = make_identifier_url('asin', asin_val)
            self.identifiers.append(APIIdentifier(identifier_id, 'asin', asin_val, self.id, asin_url))
            identifier_id += 1

        # Handle other_identifiers JSON field for additional identifiers
        other_ids = api_data.get('other_identifiers', {})
        if isinstance(other_ids, dict):
            for id_type, id_val in other_ids.items():
                if id_val and id_type.lower() not in ['isbn', 'isbn13', 'isbn10', 'asin']:
                    id_url = make_identifier_url(id_type, id_val)
                    self.identifiers.append(APIIdentifier(identifier_id, id_type, id_val, self.id, id_url))
                    identifier_id += 1

        # Check for legacy identifiers object (backward compatibility)
        identifiers_data = api_data.get('identifiers', {})
        for id_type in ['google', 'goodreads', 'kobo']:
            if identifiers_data.get(id_type):
                id_val = identifiers_data[id_type]
                # Check if not already added from other_identifiers
                if not any(ident.type == id_type and ident.val == id_val for ident in self.identifiers):
                    id_url = make_identifier_url(id_type, id_val)
                    self.identifiers.append(APIIdentifier(identifier_id, id_type, id_val, self.id, id_url))
                    identifier_id += 1

        # Ratings - API uses 0-10 scale, convert to 0-5 for Calibre-Web compatibility
        self.ratings = []
        rating_value = api_data.get('rating', 0)
        if rating_value:
            # Convert 0-10 to 0-5 scale
            calibre_rating = int(rating_value / 2)
            self.ratings = [type('Rating', (), {'rating': calibre_rating})()]

        # Parse series - BookWarehouse uses series_name, fallback to array format
        self.series = []
        series_name = api_data.get('series_name')
        if series_name:
            # BookWarehouse format - create Series object from flat fields
            series_obj = type('Series', (), {
                'id': series_name,  # Use name as ID for filtering
                'name': series_name,
                'sort': series_name
            })()
            self.series.append(series_obj)
        else:
            # Legacy array format
            series_data = api_data.get('series', [])
            for series_info in series_data:
                series_obj = type('Series', (), {
                    'id': series_info.get('id'),
                    'name': series_info.get('name', 'Unknown Series'),
                    'sort': series_info.get('name', 'Unknown Series')
                })()
                self.series.append(series_obj)

        # File formats - BookWarehouse uses file_format (string), fallback to formats array
        self.data = []
        file_format = api_data.get('file_format')
        if file_format:
            # BookWarehouse format - single format string
            formats = [file_format]
        else:
            # Legacy formats array
            formats = api_data.get('formats', [])
            # For testing: assume all books are EPUB if no formats provided
            if not formats:
                formats = ['EPUB']

        for fmt in formats:
            # Trust the API's format - don't fetch file content for performance
            # (Previously this was downloading 100 bytes per book to verify format,
            # causing 40-900ms delay per book!)
            actual_format = fmt.upper()

            # Create a simple Data object for each format
            self.data.append(
                type('Data', (), {
                    'format': actual_format,
                    'uncompressed_size': api_data.get('file_size', 0),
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

        # BookWarehouse uses nested pagination object with total_items
        if 'pagination' in result:
            total = result['pagination'].get('total_items', result['pagination'].get('total', 0))
        else:
            total = result.get('total', 0)

        return books, total, result

    def get_book_list(self, offset=None, limit=None, order=None, sort_param=None, series=None):
        """
        Get paginated book list

        Args:
            offset: Page offset
            limit: Results per page
            order: Sort order (SQLAlchemy order objects)
            sort_param: Direct sort parameter string (new, abc, etc.)
            series: Series name to filter by

        Returns:
            Tuple of (results, count, pagination_info)
        """
        page = (offset // limit) + 1 if offset and limit else 1
        page_size = limit or 20

        # Map Calibre-Web sort orders to API sort parameters
        sort_by = None
        sort_order = None

        # If sort_param is provided, use it directly
        if sort_param:
            print(f"[DEBUG] get_book_list received sort_param: {sort_param}", flush=True)
            # Map Calibre-Web sort_param to API sort parameters
            # API supports: title, author, published_date, created_at, updated_at
            sort_map = {
                'pubnew': ('published_date', 'desc'),
                'pubold': ('published_date', 'asc'),
                'abc': ('title', 'asc'),
                'zyx': ('title', 'desc'),
                'new': ('created_at', 'desc'),
                'old': ('created_at', 'asc'),
                'authaz': ('author', 'asc'),
                'authza': ('author', 'desc'),
                'seriesasc': ('title', 'asc'),  # Fallback: API doesn't support series sort
                'seriesdesc': ('title', 'desc'),
                'stored': ('created_at', 'desc'),  # Default sort
            }
            if sort_param in sort_map:
                sort_by, sort_order = sort_map[sort_param]
                print(f"[DEBUG] Mapped to sort_by={sort_by}, sort_order={sort_order}", flush=True)
                log.info(f"Using sort_param: {sort_param} -> sort_by={sort_by}, sort_order={sort_order}")
            else:
                # Default fallback for unknown sort params
                sort_by, sort_order = ('created_at', 'desc')
                log.info(f"Unknown sort_param: {sort_param}, using default: created_at desc")
        elif order:
            # order can be either a list or a single order object
            order_list = order if isinstance(order, list) else [order]

            if len(order_list) > 0:
                order_obj = order_list[0]
                log.info(f"Processing order object: {order_obj}, type: {type(order_obj)}, dir: {dir(order_obj)}")

                # Extract sort field and direction from SQLAlchemy order
                try:
                    # Check for UnaryExpression (desc/asc wrapper)
                    if hasattr(order_obj, 'element'):
                        element = order_obj.element
                        log.info(f"Has element: {element}, element type: {type(element)}")

                        if hasattr(element, 'key'):
                            field_name = element.key
                            log.info(f"Field name from element.key: {field_name}")
                        elif hasattr(element, 'name'):
                            field_name = element.name
                            log.info(f"Field name from element.name: {field_name}")
                        else:
                            field_name = str(element)
                            log.info(f"Field name from str(element): {field_name}")

                        # Map Calibre-Web field names to API field names
                        field_map = {
                            'timestamp': 'created_at',
                            'pubdate': 'published_date',
                            'sort': 'title',
                            'author_sort': 'author'
                        }
                        sort_by = field_map.get(field_name, field_name)

                        # Check if it's descending
                        order_type = str(type(order_obj))
                        if 'desc' in order_type.lower() or (hasattr(order_obj, 'modifier') and 'desc' in str(order_obj.modifier)):
                            sort_order = 'desc'
                        else:
                            sort_order = 'asc'

                        log.info(f"Extracted: sort_by={sort_by}, sort_order={sort_order}")
                    elif hasattr(order_obj, 'key'):
                        # Direct column reference (ascending)
                        field_name = order_obj.key
                        field_map = {
                            'timestamp': 'created_at',
                            'pubdate': 'published_date',
                            'sort': 'title',
                            'author_sort': 'author'
                        }
                        sort_by = field_map.get(field_name, field_name)
                        sort_order = 'asc'
                        log.info(f"Direct column: sort_by={sort_by}, sort_order={sort_order}")
                except Exception as e:
                    log.error(f"Error parsing order: {e}", exc_info=True)

        log.debug(f"Fetching book list, page {page}, limit {page_size}, sort_by={sort_by}, sort_order={sort_order}, series={series}")
        result = self.backend.list_books(page=page, limit=page_size, sort_by=sort_by, sort_order=sort_order, series=series)

        if not result or not result.get('success'):
            return [], 0, {}

        books = [APIBook(book_data) for book_data in result.get('books', [])]

        # BookWarehouse uses nested pagination object with total_items
        if 'pagination' in result:
            total = result['pagination'].get('total_items', result['pagination'].get('total', 0))
        else:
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

    def speaking_language(self, languages=None, return_all_languages=False, with_count=False, reverse_order=False):
        """
        Get speaking languages (compatible with db.py interface)

        For API backend, language metadata is not available in the same format.
        Returns empty list for now.

        Args:
            languages: Optional list of languages (ignored)
            return_all_languages: Whether to return all languages (ignored)
            with_count: Whether to include book counts (ignored)
            reverse_order: Whether to reverse sort order (ignored)

        Returns:
            Empty list (language filtering not supported in API mode)
        """
        log.debug("speaking_language called - returning empty list for API backend")
        return []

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

        # Check if series_name or sort_param is passed in kwargs (for API backend)
        series_name = kwargs.get('series_name')
        sort_param = kwargs.get('sort_param')

        # Use the get_book_list method with series parameter if provided
        books, total, result = self.get_book_list(
            offset=(page - 1) * pagesize if page > 1 else 0,
            limit=pagesize,
            order=order,
            sort_param=sort_param,
            series=series_name
        )

        # Cache books from list for faster detail view loading
        if result and result.get('success'):
            for book in books:
                # Books from get_book_list are already APIBook objects
                # Re-cache from their internal _api_data
                if hasattr(book, '_api_data'):
                    self._cache_book(book._api_data)

        # Use Calibre-Web's Pagination class
        from .pagination import Pagination
        pagination = Pagination(page, pagesize, total)

        # No random books for now (can be implemented later)
        random_books = []

        return books, random_books, pagination

    def enrich_book(self, book_id):
        """
        Enrich a book's metadata

        Args:
            book_id: Book UUID

        Returns:
            Result from backend
        """
        return self.backend.enrich_book(book_id)

    def get_metadata_sources(self, book_id, sources=None):
        """
        Get metadata from external sources

        Args:
            book_id: Book UUID
            sources: Optional list of sources to query

        Returns:
            Result from backend
        """
        return self.backend.get_metadata_sources(book_id, sources)
