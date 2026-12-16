from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import Settings, settings
from app.routers import router


def create_app(settings: Settings) -> FastAPI:
    # The interactive docs are for development; a public API does not need to publish them.
    docs = not settings.is_production
    app = FastAPI(
        docs_url="/docs" if docs else None,
        redoc_url="/redoc" if docs else None,
        openapi_url="/openapi.json" if docs else None,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )

    app.include_router(router)

    @app.get("/")
    async def root():
        return {"message": "Hello World"}

    return app


app = create_app(settings)
