"""
ChurnTelSynth AI - FastAPI Main Application Entrypoint
Serves REST API endpoints and static frontend assets.
"""

import os
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from .api.routes import router
from .auth import auth_router, init_users_table
from .storage.dataset_manager import init_dataset_manager


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_users_table()
    init_dataset_manager()
    yield


app = FastAPI(
    title="ChurnTelSynth AI API",
    description="Synthetic Telecom Usage & Customer Churn Data Generator API",
    version="1.0.0",
    lifespan=lifespan,
)

# Enable CORS for frontend development with explicit origins for HttpOnly cookie credentials
_default_cors_origins = ",".join([
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:8000",
    "http://127.0.0.1:8000",
    "http://localhost:8001",
    "http://127.0.0.1:8001",
])
_allowed_origins = [
    origin.strip()
    for origin in os.getenv("CORS_ORIGINS", _default_cors_origins).split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=_allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Include API routes under /api
app.include_router(router)
app.include_router(auth_router)

# Mount static frontend build if it exists (allows single-command run)
frontend_dist = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", "frontend", "dist"))
if os.path.exists(frontend_dist):
    app.mount("/", StaticFiles(directory=frontend_dist, html=True), name="frontend")
else:
    @app.get("/")
    def root():
        return {
            "app": "ChurnTelSynth AI",
            "description": "AI-Powered Synthetic Telecom Usage & Churn Generator",
            "docs_url": "/docs",
            "api_health": "/api/health"
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("app.main:app", host="127.0.0.1", port=8000, reload=True)
