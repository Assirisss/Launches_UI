"""Health check router."""
import logging
import httpx
from fastapi import APIRouter
import os

logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])

# LightRAG server URL (internal Docker network)
LIGHTRAG_URL = os.getenv("LIGHTRAG_URL", "http://lightrag:9621")


@router.get("/health")
async def health():
    """
    Health check endpoint for Docker.
    Returns 200 if service is healthy, even if dependencies are unavailable.
    """
    # Check LightRAG availability
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{LIGHTRAG_URL}/health", timeout=5.0)
            lightrag_status = "healthy" if response.status_code == 200 else "unhealthy"
    except Exception as e:
        logger.error(f"LightRAG health check failed: {e}", exc_info=True)
        lightrag_status = "unavailable"

    # Check PostgreSQL connection if experts module is available
    postgres_status = "not_configured"
    try:
        from backend.app.services.expert_service import get_pool
        pool = await get_pool()
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        postgres_status = "connected"
    except ImportError:
        postgres_status = "not_configured"
    except Exception as e:
        logger.error(f"PostgreSQL health check failed: {e}", exc_info=True)
        postgres_status = "unavailable"

    return {
        "status": "healthy",
        "lightrag": lightrag_status,
        "postgres": postgres_status
    }


@router.get("/lightrag/status")
async def lightrag_status():
    """Проверка статуса LightRAG"""
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{LIGHTRAG_URL}/health", timeout=5.0)
            return {
                "status": "connected",
                "lightrag_response": response.json() if response.status_code == 200 else None
            }
    except Exception as e:
        logger.error(f"LightRAG status check failed: {e}", exc_info=True)
        return {
            "status": "error",
            "error": "unavailable"
        }

