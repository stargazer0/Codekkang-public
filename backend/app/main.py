import asyncio
from contextlib import asynccontextmanager, suppress
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .api.admin import router as admin_router
from .api.portal import router as portal_router
from .api.practice import router as practice_router
from .api.words import router as words_router
from .api.auth import router as auth_router
from .api.coursework import router as coursework_router
from .api.explanations import router as explanation_router
from .api.insights import router as insights_router
from .api.placement import router as placement_router
from .api.project_interest import router as project_interest_router
from .api.recommendations import router as recommendation_router
from .api.studio import router as studio_router
from .database import DatabaseUnavailable, database_is_ready
from .learning import router as learning_router
from .studio_candidate_pool import worker as studio_preparation_worker
from .level_check import router as level_check_router


@asynccontextmanager
async def lifespan(_app):
    task = asyncio.create_task(studio_preparation_worker())
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(title="Codekkang API", version="0.1.0", lifespan=lifespan)
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

app.include_router(auth_router)
app.include_router(coursework_router)
app.include_router(placement_router)
app.include_router(project_interest_router)
app.include_router(portal_router)
app.include_router(admin_router)
app.include_router(practice_router)
app.include_router(words_router)
app.include_router(learning_router)
app.include_router(explanation_router)
app.include_router(insights_router)
app.include_router(recommendation_router)
app.include_router(level_check_router)
app.include_router(studio_router)


@app.middleware("http")
async def prevent_caching_private_data(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # FastAPI's default errors include the input that failed validation.
    private_messages = {
        "/api/auth/login": "Invalid login request.",
        "/api/auth/register": "Invalid registration request.",
        "/api/placement/attempts": "Invalid placement submission.",
        "/api/projects/interest": "Invalid project interest.",
        "/api/quiz-attempts": "Invalid quiz submission.",
        "/api/explanation-attempts": "Invalid explanation submission.",
        "/api/recommendations/level-check": "Invalid function assessment submission.",
    }
    message = private_messages.get(request.url.path)
    if request.url.path.startswith("/api/coursework/"):
        message = "Invalid coursework request."
    if request.url.path.startswith("/api/studio/"):
        message = "Invalid project studio request."
    if request.url.path.startswith(("/api/admin/", "/api/user/", "/api/tasks/", "/api/speech/",
                                    "/api/vocab/", "/api/run", "/api/wrong-notes/")):
        message = "입력값을 다시 확인해 주세요."
    if message:
        return JSONResponse(status_code=422, content={"detail": [
            {"loc": ["body"], "type": "value_error", "msg": message}
        ]})
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(DatabaseUnavailable)
async def database_unavailable(request: Request, exc: DatabaseUnavailable) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": "Database unavailable."})


class HealthStatus(BaseModel):
    status: Literal["ok"]


class ReadyStatus(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


class UnavailableStatus(BaseModel):
    status: Literal["unavailable"]
    database: Literal["unavailable"]


@app.get("/api/health")
async def health() -> HealthStatus:
    return HealthStatus(status="ok")


@app.get(
    "/api/ready",
    response_model=ReadyStatus,
    responses={503: {"model": UnavailableStatus, "description": "Database unavailable"}},
)
def ready() -> ReadyStatus | JSONResponse:
    if database_is_ready():
        return ReadyStatus(status="ok", database="ok")

    unavailable = UnavailableStatus(status="unavailable", database="unavailable")
    return JSONResponse(status_code=503, content=unavailable.model_dump())


# Registered last so every API route above takes precedence. The frontend uses
# relative asset paths (css/, js/, img/), so the whole folder is served from the
# root; html=True serves index.html for "/". Content attribution notices stay at
# /static/licenses/ inside the same folder.
app.mount("/", StaticFiles(directory=FRONTEND, html=True, check_dir=False), name="frontend")
