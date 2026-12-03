from pathlib import Path
from typing import Literal, Union

from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from .database import database_is_ready


app = FastAPI(title="Codekkang API", version="0.1.0")
FRONTEND = Path(__file__).resolve().parents[2] / "frontend"

app.mount("/static", StaticFiles(directory=FRONTEND / "static", check_dir=False), name="static")


class HealthStatus(BaseModel):
    status: Literal["ok"]


class ReadyStatus(BaseModel):
    status: Literal["ok"]
    database: Literal["ok"]


class UnavailableStatus(BaseModel):
    status: Literal["unavailable"]
    database: Literal["unavailable"]


@app.get("/", include_in_schema=False)
def home() -> FileResponse:
    return FileResponse(FRONTEND / "index.html", media_type="text/html")


@app.get("/api/health")
async def health() -> HealthStatus:
    return HealthStatus(status="ok")


@app.get(
    "/api/ready",
    response_model=ReadyStatus,
    responses={503: {"model": UnavailableStatus, "description": "Database unavailable"}},
)
def ready() -> Union[ReadyStatus, JSONResponse]:
    if database_is_ready():
        return ReadyStatus(status="ok", database="ok")

    unavailable = UnavailableStatus(status="unavailable", database="unavailable")
    return JSONResponse(status_code=503, content=unavailable.model_dump())
