"""
Миграция старых данных в Qdrant - присвоение user_id первому пользователю.

Этот скрипт обновляет все записи в Qdrant, которые не имеют поля user_id,
присваивая им user_id первого зарегистрированного пользователя (обычно admin).
"""
import asyncio
import logging
import sys
from pathlib import Path

# Добавляем backend в путь
sys.path.insert(0, str(Path(__file__).parent))

from app.services.qdrant_service import QdrantService
from app.services.user_service import list_users

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def migrate_collection(qdrant: QdrantService, collection_name: str, admin_user_id: str):
    """
    Обновляет все записи в коллекции, добавляя user_id к записям без него.

    Args:
        qdrant: Инстанс QdrantService
        collection_name: Имя коллекции для миграции
        admin_user_id: ID первого пользователя (admin)
    """
    try:
        client = qdrant._get_client()

        # Проверяем существование коллекции
        collections = client.get_collections().collections
        if collection_name not in [col.name for col in collections]:
            logger.info(f"Collection '{collection_name}' does not exist, skipping")
            return

        logger.info(f"Migrating collection: {collection_name}")

        updated_count = 0
        offset = None

        while True:
            # Получаем батч записей
            result = client.scroll(
                collection_name=collection_name,
                limit=100,
                offset=offset,
                with_payload=True,
                with_vectors=True
            )

            points, next_offset = result

            if not points:
                break

            # Обновляем записи без user_id
            for point in points:
                payload = point.payload or {}

                # Если user_id отсутствует, добавляем его
                if "user_id" not in payload or not payload.get("user_id"):
                    # Обновляем payload
                    payload["user_id"] = admin_user_id

                    # Обновляем точку в Qdrant
                    from qdrant_client.models import PointStruct
                    updated_point = PointStruct(
                        id=point.id,
                        vector=point.vector,
                        payload=payload
                    )

                    client.upsert(
                        collection_name=collection_name,
                        points=[updated_point]
                    )

                    updated_count += 1

                    if updated_count % 10 == 0:
                        logger.info(f"Updated {updated_count} records in {collection_name}")

            if next_offset is None:
                break
            offset = next_offset

        logger.info(f"✓ Completed migration of {collection_name}: {updated_count} records updated")

    except Exception as e:
        logger.error(f"Error migrating collection {collection_name}: {e}")
        raise


async def main():
    """Главная функция миграции."""
    try:
        logger.info("=" * 60)
        logger.info("Starting migration of old data to add user_id")
        logger.info("=" * 60)

        # Получаем первого пользователя (admin)
        users = await list_users()

        if not users:
            logger.error("No users found! Please create at least one user first.")
            return

        # Сортируем по created_at и берем первого
        users.sort(key=lambda x: x.get("created_at", ""))
        admin_user = users[0]
        admin_user_id = admin_user["id"]

        logger.info(f"Using admin user: {admin_user['username']} (ID: {admin_user_id})")
        logger.info("")

        # Создаем инстансы сервисов для разных коллекций
        collections_to_migrate = [
            ("transcriptions", QdrantService(collection_name="transcriptions")),
            ("books_posts", QdrantService(collection_name="books_posts")),
            ("books_offers", QdrantService(collection_name="books_offers")),
            ("books_objections", QdrantService(collection_name="books_objections")),
        ]

        # Мигрируем каждую коллекцию
        for collection_name, qdrant_service in collections_to_migrate:
            await migrate_collection(qdrant_service, collection_name, admin_user_id)
            logger.info("")

        logger.info("=" * 60)
        logger.info("Migration completed successfully!")
        logger.info("=" * 60)

    except Exception as e:
        logger.error(f"Migration failed: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    asyncio.run(main())
