from fastapi import APIRouter

from app.config import API_PREFIX


def create_api_router() -> APIRouter:
    router = APIRouter(prefix=API_PREFIX)

    @router.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return router
