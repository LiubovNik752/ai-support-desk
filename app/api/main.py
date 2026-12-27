from fastapi import FastAPI

from app.api.lifespan import lifespan
from app.api.routes.health import router as health_router


def create_api() -> FastAPI:
    application = FastAPI(
        title="AI Support Desk API",
        version="1.0.0",
        lifespan=lifespan,
    )
    application.include_router(health_router)
    return application


app = create_api()

