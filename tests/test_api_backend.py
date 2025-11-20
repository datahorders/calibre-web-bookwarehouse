# -*- coding: utf-8 -*-
"""
Tests for the updated API backend
Tests the EBooksAPIBackend class methods and APIBook/APIDatabase classes
"""

import pytest
import json
import sys
import os

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from unittest.mock import Mock, patch, MagicMock
from datetime import datetime, timezone


class TestEBooksAPIBackend:
    """Test the EBooksAPIBackend class"""

    @pytest.fixture
    def backend(self):
        """Create a backend instance with mocked session"""
        from cps.storage.api_backend import EBooksAPIBackend
        backend = EBooksAPIBackend('https://test-api.example.com', 'test-api-key')
        backend.session = Mock()
        return backend

    def test_init(self, backend):
        """Test backend initialization"""
        assert backend.base_url == 'https://test-api.example.com'
        assert backend.api_key == 'test-api-key'
        assert backend.rate_limiter is not None

    def test_list_books_with_new_params(self, backend):
        """Test list_books with new API parameters"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'books': [{'id': '1', 'title': 'Test Book'}],
            'pagination': {'total_items': 100, 'page': 1, 'limit': 20, 'total_pages': 5}
        }
        mock_response.raise_for_status = Mock()
        backend.session.get.return_value = mock_response

        result = backend.list_books(
            page=1, limit=20, genre='fiction', tag='bestseller',
            has_cover=True, enriched=True, min_rating=3
        )

        assert result['success'] is True
        assert result['total'] == 100
        assert len(result['books']) == 1

        # Verify API was called with correct params
        call_args = backend.session.get.call_args
        params = call_args[1]['params']
        assert params['genre'] == 'fiction'
        assert params['tag'] == 'bestseller'
        assert params['has_cover'] is True
        assert params['enriched'] is True
        assert params['min_rating'] == 3

    def test_search_books_with_q_param(self, backend):
        """Test search_books uses q parameter for FTS5"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'books': [{'id': '1', 'title': 'Found Book'}],
            'total': 1,
            'query': 'test search'
        }
        mock_response.raise_for_status = Mock()
        backend.session.get.return_value = mock_response

        result = backend.search_books('test search', page=1, limit=20)

        assert result['success'] is True

        # Verify q parameter is used
        call_args = backend.session.get.call_args
        params = call_args[1]['params']
        assert params['q'] == 'test search'
        assert 'title' not in params
        assert 'author' not in params

    def test_list_genres(self, backend):
        """Test list_genres endpoint"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'genres': [
                {'id': 1, 'name': 'Fiction', 'slug': 'fiction', 'book_count': 50},
                {'id': 2, 'name': 'Science', 'slug': 'science', 'book_count': 30}
            ]
        }
        mock_response.raise_for_status = Mock()
        backend.session.get.return_value = mock_response

        result = backend.list_genres()

        assert result['success'] is True
        assert len(result['genres']) == 2
        assert result['genres'][0]['slug'] == 'fiction'

    def test_get_genre_books(self, backend):
        """Test get_genre_books endpoint"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'genre': {'id': 1, 'name': 'Fiction', 'slug': 'fiction'},
            'books': [{'id': '1', 'title': 'Genre Book'}],
            'pagination': {'total_items': 10, 'page': 1, 'limit': 20, 'total_pages': 1}
        }
        mock_response.raise_for_status = Mock()
        backend.session.get.return_value = mock_response

        result = backend.get_genre_books(1, page=1, limit=20)

        assert result['success'] is True
        assert result['genre']['name'] == 'Fiction'
        assert len(result['books']) == 1

    def test_external_search(self, backend):
        """Test external_search endpoint"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'total': 5,
            'limit': 20,
            'offset': 0,
            'results': [
                {'title': 'External Book', 'source': 'isbndb'}
            ]
        }
        mock_response.raise_for_status = Mock()
        backend.session.get.return_value = mock_response

        result = backend.external_search('978-0-123456-78-9', limit=20, offset=0)

        assert result['success'] is True
        assert len(result['results']) == 1

        # Verify params
        call_args = backend.session.get.call_args
        params = call_args[1]['params']
        assert params['q'] == '978-0-123456-78-9'
        assert params['limit'] == 20
        assert params['offset'] == 0

    def test_enrich_book(self, backend):
        """Test enrich_book endpoint"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'message': 'Enrichment started',
            'book_id': '123'
        }
        mock_response.raise_for_status = Mock()
        backend.session.post.return_value = mock_response

        result = backend.enrich_book('123')

        assert result['book_id'] == '123'

        # Verify POST was called
        call_args = backend.session.post.call_args
        assert '/api/v1/books/123/enrich' in call_args[0][0]

    def test_update_book(self, backend):
        """Test update_book endpoint"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'id': '123',
            'title': 'Updated Title'
        }
        mock_response.raise_for_status = Mock()
        backend.session.put.return_value = mock_response

        result = backend.update_book('123', {'title': 'Updated Title'})

        assert result['title'] == 'Updated Title'

    def test_delete_book(self, backend):
        """Test delete_book endpoint"""
        mock_response = Mock()
        mock_response.json.return_value = {'message': 'Book deleted'}
        mock_response.raise_for_status = Mock()
        backend.session.delete.return_value = mock_response

        result = backend.delete_book('123')

        assert result['message'] == 'Book deleted'

    def test_monitoring_endpoints(self, backend):
        """Test monitoring system endpoints"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'requests': [{'id': '1', 'title': 'Monitored Book', 'status': 'monitored'}],
            'pagination': {'total_items': 1}
        }
        mock_response.raise_for_status = Mock()
        backend.session.get.return_value = mock_response

        result = backend.list_monitoring(status='monitored', page=1, limit=20)

        assert result['success'] is True
        assert len(result['requests']) == 1

    def test_pagination_total_items(self, backend):
        """Test that pagination uses total_items from new API format"""
        mock_response = Mock()
        mock_response.json.return_value = {
            'books': [],
            'pagination': {'total_items': 500, 'total_pages': 25, 'page': 1, 'limit': 20}
        }
        mock_response.raise_for_status = Mock()
        backend.session.get.return_value = mock_response

        result = backend.list_books()

        # Should extract total from total_items
        assert result['total'] == 500


class TestAPIBook:
    """Test the APIBook class"""

    def test_author_object_format(self):
        """Test parsing authors in new object format"""
        from cps.api_db import APIBook

        api_data = {
            'id': '123',
            'title': 'Test Book',
            'authors': [
                {'id': 1, 'name': 'John Doe', 'sort': 'Doe, John'},
                {'id': 2, 'name': 'Jane Smith', 'sort': 'Smith, Jane'}
            ]
        }

        book = APIBook(api_data)

        assert len(book.authors) == 2
        assert book.authors[0].name == 'John Doe'
        assert book.authors[0].sort == 'Doe, John'
        assert book.authors[0].id == 1

    def test_genres_with_slug(self):
        """Test parsing genres with slug field"""
        from cps.api_db import APIBook

        api_data = {
            'id': '123',
            'title': 'Test Book',
            'genres': [
                {'id': 1, 'name': 'Fiction', 'slug': 'fiction'},
                {'id': 2, 'name': 'Mystery', 'slug': 'mystery'}
            ]
        }

        book = APIBook(api_data)

        assert len(book.tags) == 2
        assert book.tags[0].name == 'Fiction'
        assert book.tags[0].slug == 'fiction'

    def test_rating_conversion(self):
        """Test rating conversion from 0-10 to 0-5 scale"""
        from cps.api_db import APIBook

        api_data = {
            'id': '123',
            'title': 'Test Book',
            'rating': 8  # 8/10 should become 4/5
        }

        book = APIBook(api_data)

        assert len(book.ratings) == 1
        assert book.ratings[0].rating == 4

    def test_enrichment_fields(self):
        """Test new enrichment fields are parsed"""
        from cps.api_db import APIBook

        api_data = {
            'id': '123',
            'title': 'Test Book',
            'enriched': True,
            'enriched_at': '2024-01-15T10:30:00Z',
            'enrichment_source': 'isbndb',
            'page_count': 350,
            'calibre_id': 456,
            'calibre_enriched': True
        }

        book = APIBook(api_data)

        assert book.enriched is True
        assert book.enrichment_source == 'isbndb'
        assert book.page_count == 350
        assert book.calibre_id == 456
        assert book.calibre_enriched is True

    def test_cover_fields(self):
        """Test new cover path fields"""
        from cps.api_db import APIBook

        api_data = {
            'id': '123',
            'title': 'Test Book',
            'has_cover': True,
            'cover_thumbhash': 'abc123',
            'cover_original_path': '/covers/123/original.jpg',
            'cover_medium_path': '/covers/123/medium.jpg',
            'cover_thumbnail_path': '/covers/123/thumbnail.jpg'
        }

        book = APIBook(api_data)

        assert book.has_cover == 1
        assert book.cover_thumbhash == 'abc123'
        assert book.cover_original_path == '/covers/123/original.jpg'

    def test_backward_compatibility_author_string(self):
        """Test backward compatibility with author as string"""
        from cps.api_db import APIBook

        api_data = {
            'id': '123',
            'title': 'Test Book',
            'author': 'John Doe, Jane Smith'
        }

        book = APIBook(api_data)

        assert len(book.authors) == 2
        assert book.authors[0].name == 'John Doe'
        assert book.authors[1].name == 'Jane Smith'


class TestAPIDatabase:
    """Test the APIDatabase class"""

    @pytest.fixture
    def api_db(self):
        """Create an APIDatabase instance with mocked backend"""
        from cps.api_db import APIDatabase
        from unittest.mock import MagicMock

        mock_backend = MagicMock()

        # Mock ub.session
        with patch('cps.api_db.ub') as mock_ub:
            mock_ub.session = MagicMock()
            db = APIDatabase(mock_backend)

        return db

    def test_get_book_list_pagination(self, api_db):
        """Test get_book_list handles new pagination structure"""
        api_db.backend.list_books.return_value = {
            'success': True,
            'books': [{'id': '1', 'title': 'Test'}],
            'pagination': {'total_items': 100, 'page': 1, 'limit': 20}
        }

        books, total, result = api_db.get_book_list(offset=0, limit=20)

        assert total == 100
        assert len(books) == 1

    def test_search_query(self, api_db):
        """Test search_query method"""
        api_db.backend.search_books.return_value = {
            'success': True,
            'books': [{'id': '1', 'title': 'Found'}],
            'pagination': {'total_items': 1}
        }

        books, total, result = api_db.search_query('test', offset=0, limit=20)

        assert total == 1
        assert len(books) == 1

    def test_enrich_book_method(self, api_db):
        """Test enrich_book passthrough"""
        api_db.backend.enrich_book.return_value = {'message': 'Started'}

        result = api_db.enrich_book('123')

        api_db.backend.enrich_book.assert_called_once_with('123')


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
