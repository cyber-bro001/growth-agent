from fastapi import APIRouter

from app.api.v1.routes.miniapp import router as miniapp_router
from app.api.v1.routes.health import router as health_router
from app.api.v1.routes.telegram import router as telegram_router
from app.api.v1.routes.youtube import router as youtube_router

router = APIRouter()
router.include_router(health_router)
router.include_router(telegram_router)
router.include_router(youtube_router)
router.include_router(miniapp_router)
