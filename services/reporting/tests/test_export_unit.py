"""Export CSV des indicateurs."""
from app.export import overview_row, to_csv


def test_csv_has_bom_header_and_rows():
    out = to_csv([{"day": "2026-12-01", "incidents_open": 3}, {"day": "2026-12-02", "incidents_open": 1}])
    assert out.startswith("\ufeff")
    lines = out.lstrip("\ufeff").strip().splitlines()
    assert lines[0] == "day,incidents_open"
    assert lines[1] == "2026-12-01,3"


def test_csv_handles_heterogeneous_rows_and_empty_input():
    out = to_csv([{"a": 1}, {"b": 2}])
    assert out.lstrip("\ufeff").splitlines()[0] == "a,b"
    assert to_csv([]) == "\ufeff"


def test_overview_is_flattened_to_one_row():
    row = overview_row({"generated_at": "2026-12-19T00:00:00+00:00", "kpis": {"services_down": 0}})
    assert row == {"generated_at": "2026-12-19T00:00:00+00:00", "services_down": 0}
