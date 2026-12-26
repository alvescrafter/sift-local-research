import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse

from app.config import config
from app.errors import AppError
from app.schemas import HealthResponse
from app.storage.db import RunRow, database
from app.utils import utc_now

logger = logging.getLogger("research-chat")
_cancel_events: dict[str, asyncio.Event] = {}


def register_run(run_id: str) -> asyncio.Event:
    event = asyncio.Event()
    _cancel_events[run_id] = event
    return event


def cancel_run(run_id: str) -> bool:
    event = _cancel_events.get(run_id)
    if event is None:
        return False
    event.set()
    return True


def release_run(run_id: str) -> None:
    _cancel_events.pop(run_id, None)


async def sse_response(stream: AsyncIterator[dict], run_id: str) -> StreamingResponse:
    async def generate() -> AsyncIterator[str]:
        try:
            async for event in stream:
                yield f"event: {event['type']}\ndata: {__import__('json').dumps(event)}\n\n"
        except asyncio.CancelledError:
            cancel_run(run_id)
            from app.storage.research import interrupt_run

            await interrupt_run(run_id)
            raise
        except AppError as exc:
            from app.storage.research import fail_run

            await fail_run(run_id, exc.message)
            payload = {"type": "error", "message": exc.message, "code": exc.code}
            yield f"event: error\ndata: {__import__('json').dumps(payload)}\n\n"
        except Exception:
            logger.exception("Unexpected streaming failure in run %s", run_id)
            from app.storage.research import fail_run

            await fail_run(run_id, "An unexpected server error occurred.")
            payload = {"type": "error", "message": "An unexpected server error occurred."}
            yield f"event: error\ndata: {__import__('json').dumps(payload)}\n\n"
        finally:
            release_run(run_id)

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@asynccontextmanager
async def lifespan(_: FastAPI):
    config.prepare()
    await database.connect()
    from sqlalchemy import update

    async with database.session() as session:
        await session.execute(
            update(RunRow)
            .where(RunRow.status == "running")
            .values(
                status="interrupted",
                completed_at=utc_now(),
            )
        )
        await session.commit()
    yield
    await database.disconnect()


app = FastAPI(
    title="Local Research Chat",
    description="Local inference with application-controlled, evidence-first web research.",
    version="0.1.0",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def local_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


@app.exception_handler(AppError)
async def app_error_handler(_: Request, exc: AppError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.message, "code": exc.code},
    )


@app.get("/api/health", response_model=HealthResponse)
async def health() -> HealthResponse:
    return HealthResponse(status="ok", version=app.version)


@app.post("/api/runs/{run_id}/cancel", status_code=202)
async def cancel(run_id: str) -> dict[str, bool | str]:
    if not cancel_run(run_id):
        raise HTTPException(status_code=404, detail="Active run not found")
    return {"run_id": run_id, "cancelled": True}


# Routers are imported after application helpers to keep route dependencies small.
from app.api import chat, providers, research, settings  # noqa: E402

app.include_router(providers.router, prefix="/api", tags=["providers"])
app.include_router(settings.router, prefix="/api", tags=["settings"])
app.include_router(chat.router, prefix="/api", tags=["chat"])
app.include_router(research.router, prefix="/api", tags=["research"])
