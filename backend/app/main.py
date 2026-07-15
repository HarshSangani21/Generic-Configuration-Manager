"""
Generic Config Manager — FastAPI Application Entry Point.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.cache import init_redis, close_redis

# Import routers
from app.routers import auth, organizations, projects, environments, config_items, api_keys, config_delivery


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle: startup and shutdown events."""
    # --- Startup ---
    print("🚀 Starting Generic Config Manager...")
    await init_redis()
    print("✅ Redis connected")
    print(f"✅ App ready — {settings.APP_NAME} ({settings.APP_ENV})")

    yield

    # --- Shutdown ---
    print("🛑 Shutting down...")
    await close_redis()
    print("✅ Redis disconnected")


app = FastAPI(
    title=settings.APP_NAME,
    description="A centralized, domain-agnostic configuration management system.",
    version="0.1.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# --- CORS Middleware ---
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Register Routers ---
app.include_router(auth.router)
app.include_router(organizations.router)
app.include_router(projects.router)
app.include_router(environments.router)
app.include_router(config_items.router)
app.include_router(api_keys.router)
app.include_router(config_delivery.router)




# --- Health Check ---
@app.get("/health", tags=["Health"])
async def health_check():
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "service": settings.APP_NAME,
        "environment": settings.APP_ENV,
    }
