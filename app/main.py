import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates

from . import bafu
from .cache import Entry, cache
from .config import settings

logging.basicConfig(level=logging.INFO, format="%(levelname)-9s %(name)s: %(message)s")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Fetch BAFU data in a background task while the API is running"""
    updater = asyncio.create_task(bafu.run_forever(), name="bafu")
    yield
    updater.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await updater


app = FastAPI(title="SwissHydroAPI", version=settings.apiversion, lifespan=lifespan)

templates = Jinja2Templates(directory=Path(__file__).parent / "templates")


def load(filename: str) -> Entry:
    try:
        return cache.get(filename)
    except FileNotFoundError:
        raise HTTPException(status_code=503, detail="Data not available yet") from None


def json_response(entry: Entry) -> Response:
    """Serve the file content as-is, skipping FastAPI's validation and re-encoding."""
    return Response(content=entry.raw, media_type="application/json")


@app.get("/", include_in_schema=False, response_class=HTMLResponse)
async def root(request: Request):
    """Landing page"""
    return templates.TemplateResponse(request, "index.html")


# Endpoints are sync so (re)loading the files runs in the threadpool, not on the event loop


@app.get("/api/v1/stations", tags=["stations"])
def stations():
    """
    Get a list of all stations
    """
    return json_response(load("station_list.json"))


@app.get("/api/v1/stations/data", tags=["stations"])
def stations_data():
    """
    Get a list of all stations with data
    """
    return json_response(load("station_data.json"))


@app.get("/api/v1/station/{id_or_name}", tags=["stations"])
def station(id_or_name: str):
    """
    Get all data for a given station by its ID or name
    """
    entry = load("station_data.json")
    station = entry.data.get(id_or_name) or entry.by_name.get(id_or_name)
    if station is None:
        raise HTTPException(status_code=404, detail="Station not found")
    return station
