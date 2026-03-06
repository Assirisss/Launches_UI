"""Main FastAPI application."""
import asyncio
import os
import logging
from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).resolve().parent.parent.parent / ".env")  # Absolute path — works from any CWD
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse

from backend.app.core.config import settings

logger = logging.getLogger(__name__)
from backend.app.routers import data_router, posts_router, books_router, health_router, lightrag_router, experts_router, content_plan_router
from backend.app.routers.transcription import router as transcription_router
from backend.app.routers.offers import router as offers_router
from backend.app.routers.objections import router as objections_router
from backend.app.routers.auth import router as auth_router
from backend.app.routers.settings import router as settings_router
from backend.app.routers.materials import router as materials_router
from backend.app.routers.admin import router as admin_router
from backend.app.routers.telegram_auth import router as telegram_auth_router
from backend.app.routers.folders import router as folders_router
from backend.app.routers.telegram_bot import router as telegram_bot_router
from backend.app.routers.extract import router as extract_router
from backend.app.routers.auto_search import router as auto_search_router
from backend.app.routers.groups import router as groups_router
from backend.app.routers.usage import router as usage_router
from backend.app.routers.todos import router as todos_router
from backend.app.routers.video_unpack import router as video_unpack_router
from backend.app.routers.audience import router as audience_router
from backend.app.routers.brand_voice import router as brand_voice_router
from backend.app.routers.funnel import router as funnel_router

# Try to import grammar router
try:
    from backend.app.routers.grammar import router as grammar_router
    GRAMMAR_AVAILABLE = True
except ImportError:
    grammar_router = None
    GRAMMAR_AVAILABLE = False

from backend.app.services.expert_service import init_database, close_pool
from backend.app.services.content_plan_service import init_content_plan_table
from backend.app.services.user_service import init_users_table
from backend.app.services.offer_service import init_offers_table
from backend.app.services.user_settings_service import init_db as init_settings_db
from backend.app.services.material_service import init_materials_table
from backend.app.services.system_prompts_service import init_db as init_system_prompts_db
from backend.app.services.telegram_bot_service import init_telegram_bot_tables
from backend.app.services.rate_limit_service import init_login_attempts_table
from backend.app.services.email_verification_service import init_email_verification_table
from backend.app.services.password_reset_service import init_password_reset_table
from backend.app.services.auto_search_service import init_auto_search_table, init_auto_search_folders_table
from backend.app.services.group_service import init_groups_table
from backend.app.services.usage_service import init_usage_tables
from backend.app.services.todo_service import init_todos_table
from backend.app.services.audience_service import init_audience_tables
from backend.app.services.brand_voice_service import init_brand_voice_table
from backend.app.services.funnel_service import init_funnel_table
from backend.app.services.qdrant_service import QdrantService


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan manager."""
    # Startup
    print("Starting Launches UI API...")
    # Log critical env vars for diagnostics
    _or_key = os.getenv("OPENROUTER_API_KEY")
    logger.info("OPENROUTER_API_KEY: %s", f"set (***{_or_key[-4:]})" if _or_key else "NOT SET")
    logger.info("OPENROUTER_API_URL: %s", os.getenv("OPENROUTER_API_URL", "NOT SET"))
    # Initialize experts database
    await init_database()
    # Initialize content plan table
    await init_content_plan_table()
    # Initialize users table
    await init_users_table()
    # Initialize login attempts table for rate limiting
    await init_login_attempts_table()
    # Initialize email verification table
    await init_email_verification_table()
    # Initialize password reset table
    await init_password_reset_table()
    # Initialize offers table
    await init_offers_table()
    # Initialize user settings table
    await init_settings_db()
    # Initialize materials table
    await init_materials_table()
    # Initialize system prompts table (admin defaults)
    await init_system_prompts_db()
    # Initialize telegram bot tables
    await init_telegram_bot_tables()
    # Initialize auto-search channels table
    await init_auto_search_table()
    # Initialize auto-search folders table (must be after channels table)
    await init_auto_search_folders_table()
    # Initialize groups table and migrations
    await init_groups_table()
    # Initialize usage tracking tables
    await init_usage_tables()
    # Initialize workspace todos table
    await init_todos_table()
    # Initialize audience analysis tables
    await init_audience_tables()
    # Initialize brand voice table
    await init_brand_voice_table()
    # Initialize funnel (CRM) table
    await init_funnel_table()
    # Initialize Qdrant collections (books_posts, books_objections, books_offers, transcriptions)
    try:
        qdrant_service = QdrantService()
        qdrant_service.init_default_collections()
        logger.info("Qdrant collections initialized successfully")
    except Exception as e:
        logger.error(f"Failed to initialize Qdrant collections: {e}", exc_info=True)
        # Don't fail startup if Qdrant is unavailable, but log the error
    # Start background cleanup tasks
    from backend.app.services.post_generation_manager import cleanup_post_tasks_background
    asyncio.create_task(cleanup_post_tasks_background())
    yield
    # Shutdown
    print("Shutting down Launches UI API...")
    await close_pool()


app = FastAPI(
    title=settings.app_name,
    description="UI API для продюсеров запусков - загрузка данных и генерация постов с AI",
    version="0.1.0",
    lifespan=lifespan,
)

# Mount static files for frontend
static_dir = Path(__file__).parent.parent.parent / "static"
if static_dir.exists():
    logger.info(f"Static directory found: {static_dir}")
    assets_dir = static_dir / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")
        logger.info(f"Mounted /assets from {assets_dir}")
    videos_dir = static_dir / "videos"
    if videos_dir.exists():
        app.mount("/videos", StaticFiles(directory=str(videos_dir)), name="videos")
        logger.info(f"Mounted /videos from {videos_dir}")
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    logger.info(f"Mounted /static from {static_dir}")
else:
    logger.warning(f"Static directory not found: {static_dir}")

# Configure CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root endpoint - serve frontend or API info
@app.get("/")
async def root():
    """Serve React app or API info"""
    index_path = static_dir / "index.html"
    if index_path.exists():
        return FileResponse(index_path)
    return {
        "message": "Launches UI API",
        "version": "0.1.0",
        "docs": "/docs",
        "health": "/health"
    }


# Include routers
app.include_router(health_router)
# Auth router - must be before protected routes
app.include_router(auth_router, prefix=settings.api_v1_prefix)
# Settings router - for user-specific settings
app.include_router(settings_router, prefix=settings.api_v1_prefix)
# Admin router - for admin-only system configuration
app.include_router(admin_router, prefix=settings.api_v1_prefix)
# Books router - mount twice for compatibility (old frontend uses /books, new uses /api/v1/books)
app.include_router(books_router)  # Without prefix for backward compatibility
app.include_router(books_router, prefix=settings.api_v1_prefix)  # With prefix for new API
app.include_router(data_router, prefix=settings.api_v1_prefix)
app.include_router(posts_router, prefix=settings.api_v1_prefix)
app.include_router(experts_router, prefix=settings.api_v1_prefix)
app.include_router(content_plan_router, prefix=settings.api_v1_prefix)
app.include_router(offers_router, prefix=settings.api_v1_prefix)
print(f"DEBUG: Registering objections router with prefix: {settings.api_v1_prefix}")
app.include_router(objections_router, prefix=settings.api_v1_prefix)
print(f"DEBUG: Objections router registered. Total routes: {len([r for r in app.routes if 'objection' in str(r)])}")
app.include_router(materials_router, prefix=settings.api_v1_prefix)
# Debug: print registered routes
if settings.debug:
    print("Registered content plan routes:")
    for route in content_plan_router.routes:
        if hasattr(route, 'path'):
            print(f"  {route.methods if hasattr(route, 'methods') else 'N/A'} {route.path}")
if GRAMMAR_AVAILABLE and grammar_router:
    app.include_router(grammar_router, prefix=settings.api_v1_prefix)
# LightRAG router - mount with /api/v1 prefix for frontend compatibility
app.include_router(lightrag_router, prefix=settings.api_v1_prefix)
# Transcription router with WebSocket support
app.include_router(transcription_router, prefix=settings.api_v1_prefix)
# Extract router - for structuring text files
app.include_router(extract_router, prefix=settings.api_v1_prefix)
# Telegram auth router - for per-user Telegram sessions
app.include_router(telegram_auth_router, prefix=settings.api_v1_prefix)
# Folders router - for organizing experts into folders
app.include_router(folders_router, prefix=settings.api_v1_prefix)
# Telegram bot router - for managing telegram survey bots (admin only)
app.include_router(telegram_bot_router, prefix=settings.api_v1_prefix)
# Auto-search router - for scanning Telegram channels (admin only)
app.include_router(auto_search_router, prefix=settings.api_v1_prefix)
# Groups router - group management
app.include_router(groups_router, prefix=settings.api_v1_prefix)
# Usage tracking router - rate limiting and stats
app.include_router(usage_router, prefix=settings.api_v1_prefix)
# Workspace todos router
app.include_router(todos_router, prefix=settings.api_v1_prefix)
# Video unpack router - transcription + LLM extraction
app.include_router(video_unpack_router, prefix=settings.api_v1_prefix)
# Audience analysis router
app.include_router(audience_router, prefix=settings.api_v1_prefix)
# Brand Voice router - style of voice analysis
app.include_router(brand_voice_router, prefix=settings.api_v1_prefix)
# Funnel (CRM) router
app.include_router(funnel_router, prefix=settings.api_v1_prefix)


# Favicon handler - return 204 (No Content) to prevent 404 errors
@app.get("/favicon.ico")
async def favicon():
    """Handle favicon requests - return 204 to prevent 404 errors"""
    favicon_path = static_dir / "favicon.ico"
    if favicon_path.exists():
        return FileResponse(favicon_path)
    # Return 204 No Content if favicon doesn't exist (standard practice)
    from fastapi.responses import Response
    return Response(status_code=204)

@app.get("/favicon.svg")
async def favicon_svg():
    """Handle SVG favicon requests"""
    favicon_path = static_dir / "favicon.svg"
    if favicon_path.exists():
        return FileResponse(favicon_path)
    from fastapi.responses import Response
    return Response(status_code=204)

# SPA fallback - must be last to catch all unmatched routes
@app.get("/{full_path:path}")
async def serve_spa(full_path: str):
    """
    Catch-all route for SPA - serves index.html for frontend routes
    Excludes API routes which should return 404 if not found
    """
    # Don't serve SPA for API routes (including /api/v1/lightrag and /books)
    if full_path.startswith(("api", "health", "books", "static", "assets", "videos", "docs")):
        raise HTTPException(status_code=404, detail="Not found")

    # Serve index.html for all other routes (SPA routing)
    index_path = static_dir / "index.html"
    if index_path.exists():
        return FileResponse(index_path)

    # If no frontend built, return API info
    return {
        "message": "Launches UI API",
        "version": "0.1.0",
        "docs": "/docs"
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
    )
