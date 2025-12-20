"""Health check router."""
import httpx
from fastapi import APIRouter
import os

router = APIRouter(tags=["Health"])

# LightRAG server URL (internal Docker network)
LIGHTRAG_URL = os.getenv("LIGHTRAG_URL", "http://lightrag:9621")


@router.get("/health")
async def health():
    """
    Health check endpoint for Docker.
    Returns 200 if service is healthy, even if dependencies are unavailable.
    """
    try:
        # Check LightRAG availability
        async with httpx.AsyncClient() as client:
            response = await client.get(f"{LIGHTRAG_URL}/health", timeout=5.0)
            lightrag_status = "healthy" if response.status_code == 200 else "unhealthy"
    except Exception as e:
        lightrag_status = f"error: {str(e)}"
    
    return {
        "status": "healthy",
        "lightrag": lightrag_status
    }




