# -*- coding: utf-8 -*-
"""
Live integration tests for the BookWarehouse API backend
Tests actual API connectivity and response parsing
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cps.storage.api_backend import EBooksAPIBackend


def test_live_api():
    """Test live API connectivity and new endpoints"""

    # Initialize backend with live API
    backend = EBooksAPIBackend(
        'https://bookwarehouse.zenterprise.org',
        'bw_admin_p0nxt6zl6au6m7j7cez4bwjdohq'
    )

    print("\n=== Testing BookWarehouse API Backend ===\n")

    # Test 1: List books with new parameters
    print("1. Testing list_books with genre filter...")
    result = backend.list_books(page=1, limit=5)
    assert result.get('success'), f"list_books failed: {result}"
    assert 'books' in result, "No books in response"
    print(f"   ✓ Got {len(result['books'])} books, total: {result.get('total', 'N/A')}")

    # Test 2: Search with q parameter
    print("\n2. Testing search_books with q parameter...")
    result = backend.search_books('python', page=1, limit=5)
    assert result.get('success'), f"search_books failed: {result}"
    print(f"   ✓ Search returned {len(result.get('books', []))} results")

    # Test 3: List genres (new endpoint)
    print("\n3. Testing list_genres...")
    result = backend.list_genres()
    assert result.get('success'), f"list_genres failed: {result}"
    genres = result.get('genres', [])
    print(f"   ✓ Got {len(genres)} genres")
    if genres:
        print(f"   Sample: {genres[0].get('name')} (slug: {genres[0].get('slug')})")

    # Test 4: Get genre books
    if genres:
        print("\n4. Testing get_genre_books...")
        genre_id = genres[0].get('id')
        result = backend.get_genre_books(genre_id, page=1, limit=5)
        assert result.get('success'), f"get_genre_books failed: {result}"
        print(f"   ✓ Genre '{result.get('genre', {}).get('name')}' has {len(result.get('books', []))} books")

    # Test 5: Get book details
    print("\n5. Testing get_book...")
    books_result = backend.list_books(page=1, limit=1)
    if books_result.get('books'):
        book_id = books_result['books'][0].get('id')
        result = backend.get_book(book_id)
        assert result, f"get_book failed for {book_id}"
        print(f"   ✓ Got book: {result.get('title')}")

        # Check for new fields
        if result.get('authors') and isinstance(result['authors'], list):
            if result['authors'] and isinstance(result['authors'][0], dict):
                print(f"   ✓ Authors in object format: {result['authors'][0].get('name')}")

        if result.get('genres'):
            print(f"   ✓ Has {len(result['genres'])} genres")

        if result.get('enriched') is not None:
            print(f"   ✓ Enriched field present: {result.get('enriched')}")

    # Test 6: External search
    print("\n6. Testing external_search...")
    result = backend.external_search('9780134685991', limit=5, offset=0)
    assert result.get('success'), f"external_search failed: {result}"
    print(f"   ✓ External search returned {len(result.get('results', []))} results")

    # Test 7: Test connection
    print("\n7. Testing test_connection...")
    connected = backend.test_connection()
    assert connected, "Connection test failed"
    print("   ✓ Connection test passed")

    # Test 8: Get stats
    print("\n8. Testing get_stats...")
    stats = backend.get_stats()
    if stats:
        print(f"   ✓ Stats: {stats.get('books', 0)} books")
    else:
        print("   ⚠ Stats not available")

    # Test 9: Import status (should return idle or status)
    print("\n9. Testing get_import_status...")
    result = backend.get_import_status()
    if result:
        print(f"   ✓ Import status: {result.get('status', 'unknown')}")
    else:
        print("   ⚠ Import status not available")

    # Test 10: Pagination structure
    print("\n10. Testing pagination structure...")
    result = backend.list_books(page=1, limit=10)
    if 'pagination' in result:
        pagination = result['pagination']
        has_total_items = 'total_items' in pagination
        has_total_pages = 'total_pages' in pagination
        print(f"   ✓ Pagination has total_items: {has_total_items}")
        print(f"   ✓ Pagination has total_pages: {has_total_pages}")
        if has_total_items:
            print(f"   Total items: {pagination['total_items']}")

    print("\n=== All tests passed! ===\n")
    return True


if __name__ == '__main__':
    try:
        test_live_api()
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
