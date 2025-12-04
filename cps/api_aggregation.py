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
#  MERCHANTABILITY or FITNESS FOR ANY CLAIM; without even the implied warranty of
#  MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
#  GNU General Public License for more details.
#
#  You should have received a copy of the GNU General Public License
#  along with this program. If not, see <http://www.gnu.org/licenses/>.

"""
Progressive Metadata Aggregation for BookWarehouse API

Since BookWarehouse API doesn't provide /authors, /series, or /publishers endpoints,
we aggregate this metadata by fetching books filtered by letter (e.g., "S*") and
extracting unique authors/series/publishers from the results.

This approach avoids fetching ALL books upfront and only aggregates what's needed
for the current letter selection.
"""

from . import logger

log = logger.create()


def aggregate_authors_by_letter(backend, letter, page=1, per_page=50, sort='name', order='asc'):
    """
    Aggregate unique authors from books starting with a specific letter

    Uses smart pagination: fetches books sorted by author, so consecutive books
    have the same author, allowing efficient author extraction with minimal API calls.

    Args:
        backend: EBooksAPIBackend instance
        letter: Letter to filter by (A-Z) or '#' for non-alphabetic
        page: Page number for author pagination
        per_page: Authors per page
        sort: Sort field ('name' or 'count')
        order: Sort order ('asc' or 'desc')

    Returns:
        Dict with: authors (list of dicts), total (int), fetched_books (int)
    """
    log.info(f"Fetching authors for letter: {letter}, page={page}, sort={sort}, order={order}")

    # Build search pattern for wildcard
    if letter == '#':
        # For non-alphabetic, we'd need to fetch all and filter client-side
        # Skip for now as this is complex
        return {'authors': [], 'total': 0, 'fetched_books': 0}

    # Use wildcard pattern for letter
    author_pattern = f'{letter}*'
    log.info(f"Using author pattern: {author_pattern}")

    # Fetch books sorted by author - this groups books by same author together!
    # Since sort=author, we can extract unique authors efficiently from one page
    # Note: API uses 'sort_by' and 'sort_order' parameters (mapped to 'sort' and 'order' in backend)
    result = backend.list_books(
        author=author_pattern,
        page=page,
        limit=per_page * 2,  # Fetch more books than authors to ensure complete groups
        sort_by='author',  # Backend will map this to 'sort=author'
        sort_order=order if sort == 'name' else 'asc'  # Backend will map to 'order='
    )

    if not result or 'books' not in result:
        log.warning(f"No result or no books in result for letter {letter}")
        return {'authors': [], 'total': 0, 'fetched_books': 0}

    books = result.get('books', [])
    log.info(f"Fetched {len(books)} books for letter {letter}")

    # Get total from pagination
    pagination = result.get('pagination', {})
    total_books = pagination.get('total_items', pagination.get('total', 0)) if pagination else result.get('total', 0)

    # Extract unique authors from this page of books
    # Books are sorted by author, so same author's books are consecutive
    authors_dict = {}  # {author_name: book_count}

    for book in books:
        author_field = book.get('author', '')
        if author_field:
            # Split comma-separated authors
            if isinstance(author_field, str):
                authors = [a.strip() for a in author_field.split(',')]
            else:
                authors = [author_field]

            for author in authors:
                if author:
                    # API already filtered by author=D*, so all authors should match
                    authors_dict[author] = authors_dict.get(author, 0) + 1

    # Convert to list
    authors_list = [
        {'name': name, 'book_count': count}
        for name, count in authors_dict.items()
    ]

    # Sort if needed (for count sorting)
    if sort == 'count':
        authors_list.sort(key=lambda x: x['book_count'], reverse=(order == 'desc'))
    # For name sorting, books were already sorted by author, so authors come out sorted

    # Estimate total authors (rough estimate based on books/authors ratio)
    # This is approximate but good enough for pagination
    avg_books_per_author = len(books) / max(len(authors_list), 1)
    estimated_total_authors = int(total_books / max(avg_books_per_author, 1))

    log.info(f"Found {len(authors_list)} authors from {len(books)} books, estimated total: {estimated_total_authors}")

    return {
        'authors': authors_list,
        'total': estimated_total_authors,
        'fetched_books': len(books)
    }


def aggregate_series_by_letter(backend, letter, page=1, per_page=50):
    """
    Aggregate unique series from books starting with a specific letter

    Args:
        backend: EBooksAPIBackend instance
        letter: Letter to filter by (A-Z) or '#' for non-alphabetic
        page: Page number for series pagination
        per_page: Series per page

    Returns:
        Dict with: series (list of dicts), total (int), fetched_books (int)
    """
    log.debug(f"Aggregating series for letter: {letter}, page={page}, per_page={per_page}")

    if letter == '#':
        return {'series': [], 'total': 0, 'fetched_books': 0}

    # Use wildcard pattern for letter
    series_pattern = f'{letter}*'

    # Fetch multiple pages of books to get enough unique series
    series_dict = {}  # {series_name: book_count}
    api_page = 1
    books_fetched = 0
    max_books = 5000
    books_per_request = 100

    while books_fetched < max_books:
        # Fetch books with series wildcard
        result = backend.list_books(
            series=series_pattern,
            page=api_page,
            limit=books_per_request
        )

        if not result or 'books' not in result:
            break

        books = result.get('books', [])
        if not books:
            break

        # Extract series from books
        for book in books:
            # BookWarehouse uses series_name (string)
            series_name = book.get('series_name', '')
            if series_name:
                # Only include series that start with the requested letter
                if letter == '#':
                    if not series_name[0].isalpha():
                        series_dict[series_name] = series_dict.get(series_name, 0) + 1
                else:
                    if series_name[0].upper() == letter.upper():
                        series_dict[series_name] = series_dict.get(series_name, 0) + 1

        books_fetched += len(books)

        # Check if we've reached the end
        pagination = result.get('pagination', {})
        total_available = pagination.get('total_items', pagination.get('total', 0)) if pagination else result.get('total', 0)

        if books_fetched >= total_available:
            break

        # Stop if we've fetched enough unique series
        if len(series_dict) >= per_page * 5:
            break

        api_page += 1

        if api_page > 50:
            break

    # Sort series alphabetically
    series_sorted = sorted(series_dict.items(), key=lambda x: x[0].lower())

    # Paginate the series list
    total_series = len(series_sorted)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page

    series_page = [
        {'name': name, 'book_count': count}
        for name, count in series_sorted[start_idx:end_idx]
    ]

    log.debug(f"Found {total_series} unique series, returning {len(series_page)} for page {page}")

    return {
        'series': series_page,
        'total': total_series,
        'fetched_books': books_fetched
    }


def aggregate_publishers_by_letter(backend, letter, page=1, per_page=50):
    """
    Aggregate unique publishers from books with publishers starting with a specific letter

    Args:
        backend: EBooksAPIBackend instance
        letter: Letter to filter by (A-Z) or '#' for non-alphabetic
        page: Page number for publisher pagination
        per_page: Publishers per page

    Returns:
        Dict with: publishers (list of dicts), total (int), fetched_books (int)
    """
    log.debug(f"Aggregating publishers for letter: {letter}, page={page}, per_page={per_page}")

    if letter == '#':
        return {'publishers': [], 'total': 0, 'fetched_books': 0}

    # Use wildcard pattern for letter
    publisher_pattern = f'{letter}*'

    # Fetch multiple pages of books to get enough unique publishers
    publishers_dict = {}  # {publisher_name: book_count}
    api_page = 1
    books_fetched = 0
    max_books = 5000
    books_per_request = 100

    while books_fetched < max_books:
        # Fetch books with publisher wildcard
        result = backend.list_books(
            publisher=publisher_pattern,
            page=api_page,
            limit=books_per_request
        )

        if not result or 'books' not in result:
            break

        books = result.get('books', [])
        if not books:
            break

        # Extract publishers from books
        for book in books:
            publisher = book.get('publisher', '')
            if publisher:
                # Only include publishers that start with the requested letter
                if letter == '#':
                    if not publisher[0].isalpha():
                        publishers_dict[publisher] = publishers_dict.get(publisher, 0) + 1
                else:
                    if publisher[0].upper() == letter.upper():
                        publishers_dict[publisher] = publishers_dict.get(publisher, 0) + 1

        books_fetched += len(books)

        # Check if we've reached the end
        pagination = result.get('pagination', {})
        total_available = pagination.get('total_items', pagination.get('total', 0)) if pagination else result.get('total', 0)

        if books_fetched >= total_available:
            break

        # Stop if we've fetched enough unique publishers
        if len(publishers_dict) >= per_page * 5:
            break

        api_page += 1

        if api_page > 50:
            break

    # Sort publishers alphabetically
    publishers_sorted = sorted(publishers_dict.items(), key=lambda x: x[0].lower())

    # Paginate the publisher list
    total_publishers = len(publishers_sorted)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page

    publishers_page = [
        {'name': name, 'book_count': count}
        for name, count in publishers_sorted[start_idx:end_idx]
    ]

    log.debug(f"Found {total_publishers} unique publishers, returning {len(publishers_page)} for page {page}")

    return {
        'publishers': publishers_page,
        'total': total_publishers,
        'fetched_books': books_fetched
    }


def aggregate_languages(backend, page=1, per_page=50, sort='name', order='asc'):
    """
    Aggregate unique languages from all books

    Since BookWarehouse API doesn't provide a /languages endpoint,
    we fetch books and extract unique language codes from the results.

    Args:
        backend: EBooksAPIBackend instance
        page: Page number for language pagination
        per_page: Languages per page
        sort: Sort field ('name' or 'count')
        order: Sort order ('asc' or 'desc')

    Returns:
        Dict with: languages (list of dicts), total (int), fetched_books (int)
    """
    log.info(f"Aggregating languages: page={page}, per_page={per_page}, sort={sort}, order={order}")

    # Fetch multiple pages of books to get comprehensive language coverage
    languages_dict = {}  # {lang_code: book_count}
    api_page = 1
    books_fetched = 0
    max_books = 50000  # Increased from 5000 to cover more of the 200k books
    books_per_request = 100

    while books_fetched < max_books:
        # Fetch books without filters to get all languages
        result = backend.list_books(
            page=api_page,
            limit=books_per_request
        )

        if not result or 'books' not in result:
            break

        books = result.get('books', [])
        if not books:
            break

        # Extract languages from books
        for book in books:
            lang_code = book.get('language', '')
            if lang_code:
                # API returns various formats: "de-DE", "en", "EN", "English", etc.
                # Normalize to lowercase and extract base language code
                lang_normalized = lang_code.lower().strip()

                # Handle locale codes like "de-DE", "en-GB" - extract base code
                if '-' in lang_normalized:
                    lang_normalized = lang_normalized.split('-')[0]

                # Skip if not a valid 2-letter code
                if len(lang_normalized) != 2:
                    # Skip full names like "English", "UND", etc.
                    continue

                # Convert 2-letter to 3-letter for Calibre compatibility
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
                    'cs': 'ces',
                    'da': 'dan',
                    'fi': 'fin',
                    'no': 'nor',
                    'af': 'afr',
                }
                lang_3letter = lang_code_map.get(lang_normalized, lang_normalized)
                languages_dict[lang_3letter] = languages_dict.get(lang_3letter, 0) + 1

        books_fetched += len(books)

        # Check if we've reached the end
        pagination = result.get('pagination', {})
        total_available = pagination.get('total_items', pagination.get('total', 0)) if pagination else result.get('total', 0)

        if books_fetched >= total_available:
            break

        # Stop if we've fetched enough unique languages
        if len(languages_dict) >= per_page * 5:
            break

        api_page += 1

        if api_page > 50:
            break

    # Convert to list with names
    from .isoLanguages import get_language_name
    languages_list = []
    for code, count in languages_dict.items():
        lang_name = get_language_name('en', code)  # Get English name
        languages_list.append({
            'code': code,
            'name': lang_name if lang_name != 'Unknown' else code.upper(),
            'book_count': count
        })

    # Sort languages
    if sort == 'name':
        languages_list.sort(key=lambda x: x['name'].lower(), reverse=(order == 'desc'))
    else:  # sort == 'count'
        languages_list.sort(key=lambda x: x['book_count'], reverse=(order == 'desc'))

    # Paginate the language list
    total_languages = len(languages_list)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page

    languages_page = languages_list[start_idx:end_idx]

    log.info(f"Found {total_languages} unique languages, returning {len(languages_page)} for page {page}")

    return {
        'languages': languages_page,
        'total': total_languages,
        'fetched_books': books_fetched
    }


def aggregate_formats(backend, page=1, per_page=50, sort='name', order='asc'):
    """
    Get file formats with book counts

    The API supports these formats: epub, pdf, mobi, azw3
    Query the API for each format to get book counts.

    Args:
        backend: EBooksAPIBackend instance
        page: Page number for format pagination
        per_page: Formats per page
        sort: Sort field ('name' or 'count')
        order: Sort order ('asc' or 'desc')

    Returns:
        Dict with: formats (list of dicts), total (int)
    """
    log.info(f"Getting formats: page={page}, per_page={per_page}, sort={sort}, order={order}")

    # Known formats supported by the API
    known_formats = ['EPUB', 'PDF', 'MOBI', 'AZW3']

    # Get book count for each format
    formats_list = []
    for fmt in known_formats:
        # Query API for books with this format
        result = backend.list_books(page=1, limit=1, format=fmt.lower())

        if result and 'total' in result:
            count = result.get('total', 0)
            if count > 0:  # Only include formats that have books
                formats_list.append({
                    'format': fmt,
                    'book_count': count
                })

    log.info(f"Found {len(formats_list)} formats with books")

    # Sort formats
    if sort == 'count':
        formats_list.sort(key=lambda x: x['book_count'], reverse=(order == 'desc'))
    else:  # sort by name
        formats_list.sort(key=lambda x: x['format'], reverse=(order == 'desc'))

    # Paginate results
    total_formats = len(formats_list)
    start_idx = (page - 1) * per_page
    end_idx = start_idx + per_page
    formats_page = formats_list[start_idx:end_idx]

    return {
        'formats': formats_page,
        'total': total_formats
    }
