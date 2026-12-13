from __future__ import annotations

import json
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from fastapi.staticfiles import StaticFiles

from .config import TRAINING_REPORT_PATH, WEB_DIR
from .fuel import refresh as refresh_fuel
from .orders_import import OrdersError, catalog_csv, parse_csv, template_csv
from .roads import RoadServiceError, road_route
from .repository import dataset_summary, load_depot
from .service import CompareRequest, PlanRequest, defaults_payload, run_compare, run_plan, scenario_preview
from .solvers import available_engines

@asynccontextmanager
async def lifespan(_: FastAPI):
    refresh_fuel()  # warm the diesel price in the background
    yield


app = FastAPI(title="IA Delivery - Route Planner", version="1.0.0", lifespan=lifespan)


@app.exception_handler(OrdersError)
def orders_error(_: Request, exc: OrdersError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/api/meta")
def meta() -> dict:
    return {
        "depot": load_depot(), "engines": available_engines(), "dataset": dataset_summary(),
        **defaults_payload(),
    }


@app.post("/api/scenario")
def scenario(req: PlanRequest) -> dict:
    return scenario_preview(req)


def check_engine(engine: str) -> None:
    known = {e["id"]: e for e in available_engines()}
    if engine not in known:
        raise HTTPException(status_code=422, detail=f"Unknown engine '{engine}'")
    if not known[engine]["available"]:
        raise HTTPException(status_code=409, detail="The neural model is not trained yet (run scripts/train_models.py)")


@app.post("/api/plan")
def plan(req: PlanRequest) -> dict:
    check_engine(req.engine)
    return run_plan(req)


@app.post("/api/compare")
def compare(req: CompareRequest) -> dict:
    req.engines = [e["id"] for e in available_engines() if e["id"] in req.engines and e["available"]]
    return run_compare(req)


class ImportRequest(BaseModel):
    csv: str = Field(max_length=8_000_000)


@app.post("/api/import")
def import_orders(req: ImportRequest) -> dict:
    orders, errors = parse_csv(req.csv)
    return {"orders": orders if not errors else [], "errors": errors, "lines": sum(len(o["lines"]) for o in orders)}


def csv_response(text: str, name: str) -> Response:
    return Response("\ufeff" + text, media_type="text/csv; charset=utf-8", headers={"Content-Disposition": f'attachment; filename="{name}"'})


@app.get("/api/orders/template.csv")
def orders_template() -> Response:
    return csv_response(template_csv(), "plantilla_pedidos.csv")


@app.get("/api/catalog/{kind}.csv")
def catalog_download(kind: str) -> Response:
    if kind not in ("destinos", "productos"):
        raise HTTPException(status_code=404, detail="Unknown catalog")
    return csv_response(catalog_csv(kind), f"catalogo_{kind}.csv")


class RoadRequest(BaseModel):
    points: list[list[float]] = Field(min_length=2, max_length=60)


@app.post("/api/roads")
def roads(req: RoadRequest) -> dict:
    try:
        return road_route(req.points)
    except RoadServiceError as exc:
        raise HTTPException(status_code=502, detail=f"Road service unavailable: {exc}")


@app.get("/api/model-report")
def model_report() -> dict:
    if not TRAINING_REPORT_PATH.exists():
        raise HTTPException(status_code=404, detail="No training report available")
    return json.loads(TRAINING_REPORT_PATH.read_text(encoding="utf-8"))


class RevalidatedFiles(StaticFiles):
    # Browsers must revalidate the frontend on every load so a stale script never meets new markup
    async def get_response(self, path, scope):
        response = await super().get_response(path, scope)
        response.headers["Cache-Control"] = "no-cache"
        return response


app.mount("/", RevalidatedFiles(directory=WEB_DIR, html=True), name="web")
