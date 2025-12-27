"""Main FastAPI application."""
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.app.core.config import settings

logger = logging.getLogger(__name__)
from backend.app.routers import data_router, posts_router, health_router, lightrag_router, experts_router, content_plan_router
from backend.app.routers.transcription import router as transcription_router
from backend.app.routers.offers import router as offers_router
from backend.app.routers.objections import router as objections_router

# Try to import grammar router
try:
    from backend.app.routers.grammar import router as grammar_router
    GRAMMAR_AVAILABLE = True
except ImportError:
    grammar_router = None
    GRAMMAR_AVAILABLE = False

from backend.app.services.polza_service import polza_service
from backend.app.services.expert_service import init_database, close_pool
from backend.app.services.content_plan_service import init_content_plan_table


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    print("Starting Launches UI API...")
    # Initialize experts database
    await init_database()
    # Initialize content plan table
    await init_content_plan_table()
    yield
    # Shutdown
    print("Shutting down Launches UI API...")
    await polza_service.close()
    await close_pool()


app = FastAPI(
    title=settings.app_name,
    description="UI API для продюсеров запусков - загрузка данных и генерация постов с AI",
    version="0.1.0",
    lifespan=lifespan,
)

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include routers
app.include_router(health_router)
app.include_router(data_router, prefix=settings.api_v1_prefix)
app.include_router(posts_router, prefix=settings.api_v1_prefix)
app.include_router(experts_router, prefix=settings.api_v1_prefix)
app.include_router(content_plan_router, prefix=settings.api_v1_prefix)
app.include_router(offers_router, prefix=settings.api_v1_prefix)
print(f"DEBUG: Registering objections router with prefix: {settings.api_v1_prefix}")
app.include_router(objections_router, prefix=settings.api_v1_prefix)
print(f"DEBUG: Objections router registered. Total routes: {len([r for r in app.routes if 'objection' in str(r)])}")
# Debug: print registered routes
if settings.debug:
    print("Registered content plan routes:")
    for route in content_plan_router.routes:
        if hasattr(route, 'path'):
            print(f"  {route.methods if hasattr(route, 'methods') else 'N/A'} {route.path}")
if GRAMMAR_AVAILABLE and grammar_router:
    app.include_router(grammar_router, prefix=settings.api_v1_prefix)
# LightRAG router - already has /lightrag prefix, add /api/v1
app.include_router(lightrag_router, prefix=settings.api_v1_prefix)
# Transcription router with WebSocket support
app.include_router(transcription_router, prefix=settings.api_v1_prefix)


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
    )
