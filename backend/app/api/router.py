"""Top-level API router that aggregates all route modules.

As new sprints add endpoints (upload, compare, export, ...), include their
routers here. Keeping this central means `main.py` never changes.
"""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import compare, health, upload

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(upload.router)
api_router.include_router(compare.router)
