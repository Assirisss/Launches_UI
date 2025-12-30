"""Проверка книг в Qdrant."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from app.services.qdrant_service import QdrantService

async def check_books():
    qdrant = QdrantService(collection_name='books_posts')

    # Получаем все книги без фильтра
    all_books = qdrant.get_books(collection_name='books_posts', user_id=None)
    print('Все книги в базе (без фильтра):')
    for book in all_books:
        print(f'  - {book["book_title"]}: user_id={book.get("user_id", "НЕТ")}')

    print()

    # Получаем книги для testuser3
    user_id = '31069ad8-b718-40b4-b8ae-60542e16cda7'
    user_books = qdrant.get_books(collection_name='books_posts', user_id=user_id)
    print(f'Книги для user_id={user_id}:')
    for book in user_books:
        print(f'  - {book["book_title"]}')

asyncio.run(check_books())
