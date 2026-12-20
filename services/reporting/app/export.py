"""Export CSV des indicateurs (CDC §4.7 : export en CSV ou PDF, CSV traité ici).

Le fichier commence par un BOM UTF-8 pour qu'Excel affiche correctement les accents.
"""
import csv
import io


def to_csv(rows: list[dict]) -> str:
    if not rows:
        return "\ufeff"
    columns = list(dict.fromkeys(key for row in rows for key in row))
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(rows)
    return "\ufeff" + buffer.getvalue()


def overview_row(overview: dict) -> dict:
    """Aplatit la vue synthétique en une ligne (un indicateur par colonne)."""
    return {"generated_at": overview.get("generated_at"), **overview.get("kpis", {})}
