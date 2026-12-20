from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response

from cloudtech_common.app import ctx
from cloudtech_common.security import CurrentUser, get_current_user, require

from . import aggregator
from .export import overview_row, to_csv

router = APIRouter()

# Indicateurs visibles par tous les profils sur le tableau de bord global
PUBLIC_KPIS = {"projects_active", "incidents_open", "availability_24h", "services_total", "services_down",
               "services_degraded", "alerts_open", "tasks_overdue"}


@router.get("/overview", tags=["reporting"], summary="Indicateurs synthétiques du tableau de bord")
def overview(refresh: bool = False, user: CurrentUser = Depends(get_current_user)):
    data = aggregator.overview(force=refresh)
    if not user.has("reports:read"):
        # Vue réduite : pas de détail RH/organisation pour les profils sans droit de reporting
        data = {**data, "kpis": {k: v for k, v in data["kpis"].items() if k in PUBLIC_KPIS},
                "breakdowns": {k: v for k, v in data["breakdowns"].items()
                               if k in ("projects_by_status", "incidents_by_status", "services_by_status")},
                "series": {"incidents_trend_14d": [],
                           "availability_by_service": data.get("series", {}).get("availability_by_service", [])},
                "restricted": True}
    return data


@router.get("/history", tags=["reporting"], summary="Historique journalier des indicateurs")
def history(days: int = Query(30, ge=1, le=90), _: CurrentUser = Depends(require("reports:read"))):
    rows = ctx.db.fetch_all("SELECT day, payload FROM daily_kpis WHERE day > current_date - %s ORDER BY day", (days,))
    return [{"day": r["day"].isoformat(), **(r["payload"].get("kpis", {}))} for r in rows]


@router.get("/export", tags=["reporting"], summary="Exporter les indicateurs au format CSV")
def export_csv(kind: str = Query("history", pattern="^(history|overview)$"),
               days: int = Query(30, ge=1, le=90), _: CurrentUser = Depends(require("reports:read"))):
    if kind == "overview":
        rows = [overview_row(aggregator.overview())]
    else:
        rows = [{"day": r["day"].isoformat(), **(r["payload"].get("kpis", {}))} for r in
                ctx.db.fetch_all("SELECT day, payload FROM daily_kpis WHERE day > current_date - %s ORDER BY day",
                                 (days,))]
    return Response(content=to_csv(rows), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="cloudtech-{kind}.csv"'})


@router.post("/snapshots", status_code=201, tags=["reporting"], summary="Forcer un instantané des indicateurs")
def take_snapshot(_: CurrentUser = Depends(require("reports:read"))):
    aggregator.snapshot()
    return {"ok": True}
