from __future__ import annotations

import asyncio
import logging
import os
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import calc, db

STATIC_DIR = Path(__file__).parent / "static"
MAX_DAYS = 100_000
VERSJON = "Seed calculator " + (os.environ.get("SEED_BYGG") or "egen bygging")
LOGG_INTERVALL = 3600  # sekunder mellom hver versjonslinje i loggen


class SkjulHelsesjekk(logging.Filter):
    """Helsesjekken kommer hvert minutt og ville skjøvet versjonslinjen ut av Dockge-loggen."""

    def filter(self, record: logging.LogRecord) -> bool:
        return "/api/health" not in record.getMessage()


async def logg_versjon_jevnlig():
    while True:
        await asyncio.sleep(LOGG_INTERVALL)
        print(f"Kjører ({VERSJON})", flush=True)


class CalcInput(BaseModel):
    n: float = Field(65, gt=0, le=1e9, description="New seeds per second")
    i: float = Field(20, gt=0, le=1e9, description="Duration of incident in seconds")
    d: int = Field(3, ge=0, le=MAX_DAYS, description="Days until harvest")
    f: float = Field(1, gt=0, le=1e6, description="Four powers factor")


class SavedInput(CalcInput):
    name: str = Field(..., min_length=1, max_length=100)
    note: str = Field("", max_length=1000)


@asynccontextmanager
async def lifespan(_: FastAPI):
    logging.getLogger("uvicorn.access").addFilter(SkjulHelsesjekk())
    db.init()
    print(f"Startet ({VERSJON}). Data: {db.DB_PATH}", flush=True)
    oppgave = asyncio.create_task(logg_versjon_jevnlig())
    yield
    oppgave.cancel()


app = FastAPI(title="Seed calculator", version="0.1.0-alpha", lifespan=lifespan)


@app.get("/api/health")
def health():
    return {"status": "ok", "versjon": VERSJON}


@app.get("/api/config")
def config():
    return {
        "seconds_per_day": calc.SECONDS_PER_DAY,
        "four_powers_factors": calc.FOUR_POWERS_FACTORS,
        "max_days": MAX_DAYS,
        "versjon": VERSJON,
    }


@app.post("/api/calculate")
def calculate(inp: CalcInput):
    try:
        result = calc.calculate(inp.n, inp.i, inp.d, inp.f)
        points = calc.series(inp.n, inp.i, inp.d, inp.f)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {"input": inp.model_dump(), "result": result.to_dict(), "series": points}


@app.get("/api/inputs")
def list_inputs():
    return db.list_inputs()


@app.post("/api/inputs", status_code=201)
def save_input(inp: SavedInput):
    return db.add_input(inp.name, inp.n, inp.i, inp.d, inp.f, inp.note)


@app.delete("/api/inputs/{input_id}", status_code=204)
def delete_input(input_id: int):
    if not db.delete_input(input_id):
        raise HTTPException(status_code=404, detail="Not found")


@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
