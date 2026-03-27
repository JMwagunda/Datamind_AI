"""
DataMind AI — Health Check Route
"""
from fastapi import APIRouter
from core.config import settings

router = APIRouter()


@router.get("/health")
async def health_check():
    return {
        "status": "ok",
        "service": "datamind-api",
        "version": "1.0.0",
        "environment": settings.ENVIRONMENT,
    }
