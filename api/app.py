"""FastAPI app factory: CORS, error envelope, cleanup task (TDD §5, §7, §9)."""

import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from api.cleanup import run_cleanup
from api.errors import ApiError, api_error_handler, envelope
from api.routes import router
from api.services import Services

log = logging.getLogger("api.app")


async def _cleanup_loop(svc: Services) -> None:
    while True:
        try:
            await asyncio.to_thread(run_cleanup, svc)
        except Exception:  # the job must never take the API down
            log.exception("cleanup_failed")
        await asyncio.sleep(svc.cfg.session.cleanup_interval_s)


def create_app(svc: Services, *, run_cleanup_task: bool = True) -> FastAPI:
    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        # Runs at startup too, i.e. on the first request after a Render wake-up.
        task = asyncio.create_task(_cleanup_loop(svc)) if run_cleanup_task else None
        yield
        if task is not None:
            task.cancel()

    app = FastAPI(title="Intvia API", version="1.0.0", lifespan=lifespan)
    app.state.services = svc
    app.add_middleware(
        CORSMiddleware,
        allow_origins=svc.origins,
        allow_methods=["GET", "POST", "DELETE"],
        allow_headers=["*"],
    )
    app.add_exception_handler(ApiError, api_error_handler)

    async def invalid(_: Request, __: Exception) -> JSONResponse:
        return envelope("invalid_event")

    async def internal(_: Request, exc: Exception) -> JSONResponse:
        log.exception("internal_error")
        return envelope("internal_error")

    app.add_exception_handler(RequestValidationError, invalid)
    app.add_exception_handler(Exception, internal)
    app.include_router(router)
    return app
