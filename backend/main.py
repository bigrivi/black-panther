from contextlib import asynccontextmanager
from pathlib import Path
from textwrap import dedent

import uvicorn
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app.common.response import BaseResponse
from app.common.security.sync import sync_permissions_on_startup
from app.config.settings import settings
from app.extensions import logger, redis_client, scheduler_service
from app.modules.event_bus.dispatcher import event_dispatcher
from app.modules.task_queue.worker import task_worker
from app.extensions.file_storage import get_storage
from app.registrar import register_app


@asynccontextmanager
async def lifespan(_: FastAPI):
    logger.info(
        dedent("""\n
            /$$$$$$$$                   /$$      /$$$$$$  /$$$$$$$  /$$$$$$
            | $$_____/                  | $$     /$$__  $$| $$__  $$|_  $$_/
            | $$    /$$$$$$   /$$$$$$$ /$$$$$$  | $$  | $$| $$  | $$  | $$
            | $$$$$|____  $$ /$$_____/|_  $$_/  | $$$$$$$$| $$$$$$$/  | $$
            | $$__/ /$$$$$$$|  $$$$$$   | $$    | $$__  $$| $$____/   | $$
            | $$   /$$__  $$ |____  $$  | $$ /$$| $$  | $$| $$        | $$
            | $$  |  $$$$$$$ /$$$$$$$/  |  $$$$/| $$  | $$| $$       /$$$$$$
            |__/   |_______/|_______/    |___/  |__/  |__/|__/      |______/
        """)
    )
    # Redis first: scheduled jobs use it for their distributed lock.
    await redis_client.open()
    await scheduler_service.start()
    # Fail fast on a misconfigured storage backend instead of at the first upload.
    get_storage()
    # The schema is owned by Alembic: run ``alembic upgrade head`` before
    # starting the server (see README).
    # Routes are registered at import time, so the declared permissions are known.
    await sync_permissions_on_startup()
    await event_dispatcher.start()
    if settings.TASK_WORKER_EMBEDDED:
        await task_worker.start()
    logger.info("Application Started")
    # Shutdown
    yield
    if settings.TASK_WORKER_EMBEDDED:
        await task_worker.stop()
    await event_dispatcher.stop()
    await redis_client.close()
    logger.info("Application shutdown")


app = FastAPI(
    title=settings.FASTAPI_TITLE,
    description=settings.FASTAPI_DESCRIPTION,
    version=settings.FASTAPI_VERSION,
    lifespan=lifespan,
    default_response_class=BaseResponse,
    openapi_url=settings.FASTAPI_OPENAPI_URL,
)
app.mount(
    "/static", StaticFiles(directory=Path(__file__).parent / "static"), name="static"
)


@app.get("/health", status_code=200, include_in_schema=False)
async def health_check():
    """This is the health check endpoint"""
    return {"status": "ok"}


register_app(app)


if __name__ == "__main__":
    uvicorn.run("main:app", host="127.0.0.1", reload=True, port=8000, log_level="info")
