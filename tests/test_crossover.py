import csv
import json
import os
import tempfile
import pytest
from src.crossover import run_crossover

MEDIA_PERF = [
    {
        "date": "2026-06-01", "platform": "GoogleAds",
        "campaign_name": "GoogleAds_Search_Conversao_Homem-28_SP",
        "clicks": 100, "impressions": 500, "cost": 200.0,
    },
    {
        "date": "2026-06-02", "platform": "Meta",
        "campaign_name": "Meta_Display_Leads_Mulher-35_RJ",
        "clicks": 50, "impressions": 300, "cost": 80.0,
    },
]

PLANEJADO = [
    {
        "origem": "GoogleAds", "formato": "Search", "objetivo": "Conversao",
        "periodo_inicio": "2026-06-01", "periodo_fim": "2026-06-02",
        "clicks_planejado": "200", "receita_planejado": "400.0",
    },
]


def _write_json(data, path):
    with open(path, "w") as f:
        json.dump(data, f)


def _write_csv(rows, path):
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def _run(mp_data, plan_data):
    with tempfile.TemporaryDirectory() as d:
        mp_path  = os.path.join(d, "mp.json")
        pl_path  = os.path.join(d, "plan.csv")
        out_path = os.path.join(d, "out.csv")
        _write_json(mp_data, mp_path)
        _write_csv(plan_data, pl_path)
        run_crossover(mp_path, pl_path, out_path)
        with open(out_path, newline="") as f:
            return list(csv.DictReader(f))


def test_output_file_is_created():
    with tempfile.TemporaryDirectory() as d:
        mp = os.path.join(d, "mp.json")
        pl = os.path.join(d, "pl.csv")
        out = os.path.join(d, "out.csv")
        _write_json(MEDIA_PERF, mp)
        _write_csv(PLANEJADO, pl)
        run_crossover(mp, pl, out)
        assert os.path.exists(out)


def test_output_has_required_columns():
    rows = _run(MEDIA_PERF, PLANEJADO)
    headers = set(rows[0].keys())
    assert {"data", "origem", "formato", "objetivo",
            "clicks_realizado", "receita_realizado",
            "clicks_planejado", "receita_planejado"}.issubset(headers)


def test_full_outer_join_preserves_unmatched_realizado():
    # Meta_Display_Leads has no plan entry — must still appear
    rows = _run(MEDIA_PERF, PLANEJADO)
    origens = {r["origem"] for r in rows}
    assert "Meta" in origens


def test_full_outer_join_preserves_unmatched_planejado():
    # GoogleAds plan covers 2026-06-02 but no realizado on that date — must appear
    rows = _run(MEDIA_PERF, PLANEJADO)
    google_dates = {r["data"] for r in rows if r["origem"] == "GoogleAds"}
    assert "2026-06-02" in google_dates


def test_planned_metrics_split_evenly_across_days():
    # 200 clicks over 2 days → 100 per day
    rows = _run([], PLANEJADO)
    planned_rows = [r for r in rows if r.get("clicks_planejado")]
    assert len(planned_rows) == 2
    assert float(planned_rows[0]["clicks_planejado"]) == pytest.approx(100.0)
    assert float(planned_rows[0]["receita_planejado"]) == pytest.approx(200.0)
