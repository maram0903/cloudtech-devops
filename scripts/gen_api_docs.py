#!/usr/bin/env python3
"""Génère docs/API.md à partir du code des routes (AST) : méthode, chemin, résumé, permission.

Usage : python scripts/gen_api_docs.py
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVICES = {
    "auth": "Auth Service", "admin": "Administration Service", "employee": "Employee Service",
    "project": "Project Service", "monitoring": "Monitoring Service", "incident": "Incident Service",
    "notification": "Notification Service", "reporting": "Reporting Service",
}


INTERNAL = {
    "internal_stats": "Statistiques agrégées (consommées par le Reporting Service)",
    "internal_audit": "Enregistrer un événement d'audit (repli si Redis indisponible)",
    "internal_department": "Vérifier un département (utilisé par l'Employee Service)",
    "internal_setting": "Lire un paramètre (utilisé par le Monitoring Service)",
    "internal_employee": "Résoudre un employé (utilisé par le Project Service)",
    "internal_notify": "Créer des notifications pour des utilisateurs ou des rôles",
}


def _str(node):
    return node.value if isinstance(node, ast.Constant) else None


def permission(fn: ast.FunctionDef, deco: ast.Call) -> str:
    calls = [d for d in ast.walk(fn.args) if isinstance(d, ast.Call)]
    calls += [d for k in deco.keywords if k.arg == "dependencies" for d in ast.walk(k.value) if isinstance(d, ast.Call)]
    for c in calls:
        name = getattr(c.func, "id", getattr(c.func, "attr", ""))
        if name == "require_internal":
            return "interne (X-Internal-Token)"
        if name in ("require", "require_any"):
            perms = [p for p in (_str(a) for a in c.args) if p]
            return (" ou " if name == "require_any" else " + ").join(f"`{p}`" for p in perms)
        if name == "Depends" and c.args and getattr(c.args[0], "id", "") == "require_internal":
            return "interne (X-Internal-Token)"
        if name == "Depends" and c.args and getattr(c.args[0], "id", "") == "get_current_user":
            return "authentifié"
    return "public"


def routes(service: str):
    tree = ast.parse((ROOT / "services" / service / "app" / "routes.py").read_text(encoding="utf-8"))
    for fn in tree.body:
        if not isinstance(fn, ast.FunctionDef):
            continue
        for d in fn.decorator_list:
            if isinstance(d, ast.Call) and getattr(d.func, "attr", "") in ("get", "post", "put", "patch", "delete"):
                summary = next((_str(k.value) for k in d.keywords if k.arg == "summary"),
                               INTERNAL.get(fn.name, fn.name.replace("_", " ")))
                yield d.func.attr.upper(), _str(d.args[0]), summary, permission(fn, d)


def main():
    out = [
        "# Documentation des API REST", "",
        "Chaque microservice expose sa documentation interactive **OpenAPI / Swagger** (FastAPI) :", "",
        "| Service | Swagger UI (via la passerelle) | Spécification OpenAPI |", "|---|---|---|",
        *[f"| {t} | http://localhost:3000/api/{s}/docs | `/api/{s}/openapi.json` |" for s, t in SERVICES.items()],
        "", "## Conventions communes", "",
        "- **Format** : JSON en entrée et en sortie, dates ISO 8601 (UTC).",
        "- **Authentification** : en-tête `Authorization: Bearer <JWT>` obtenu via `POST /api/auth/login`. "
        "Le jeton est validé localement par chaque service (signature HS256 + liste de révocation Redis).",
        "- **Autorisation (RBAC)** : chaque route sensible déclare sa permission ; tout le reste est refusé (403).",
        "- **Pagination** : `?page=1&size=20` (max 100) → `{items, total, page, size, pages}`.",
        "- **Codes HTTP** : 200/201/204 succès · 400 règle métier · 401 non authentifié · 403 permission manquante · "
        "404 introuvable · 409 conflit d'unicité · 422 validation · 503 dépendance indisponible.",
        "- **Format d'erreur uniforme** (tous services, passerelle comprise) :", "", "```json",
        '{ "error": { "code": "VALIDATION_ERROR", "message": "Données invalides",',
        '             "details": [{ "field": "email", "message": "value is not a valid email address" }] } }',
        "```", "",
        "- **Routes `/internal/*`** : appels interservices uniquement (en-tête `X-Internal-Token`), "
        "**bloquées par la passerelle** (404).",
        "- **Santé** : `GET /health` sur chaque service (utilisé par les healthchecks Docker).", "",
        "> Ce fichier est généré par `python scripts/gen_api_docs.py` à partir du code des routes.", "",
    ]
    for s, title in SERVICES.items():
        out += [f"## {title} — `/api/{s}`", "", "| Méthode | Route | Description | Permission |", "|---|---|---|---|"]
        out += [f"| `{m}` | `{p}` | {summ} | {perm} |" for m, p, summ, perm in routes(s)]
        out.append("")
    out += [
        "## Exemples (curl)", "", "```bash", "# Connexion",
        "TOKEN=$(curl -s -X POST http://localhost:3000/api/auth/login -H 'Content-Type: application/json' \\",
        "  -d '{\"email\":\"admin@cloudtech360.demo\",\"password\":\"CloudTech@2026\"}' \\",
        "  | python3 -c 'import sys,json; print(json.load(sys.stdin)[\"access_token\"])')", "",
        "# Incidents ouverts (paginé)",
        "curl -s -H \"Authorization: Bearer $TOKEN\" 'http://localhost:3000/api/incident/incidents?status=open,in_progress&size=5'", "",
        "# Simuler une panne : alerte critique → incident automatique → notification des techniciens",
        "curl -s -X POST -H \"Authorization: Bearer $TOKEN\" -H 'Content-Type: application/json' \\",
        "  -d '{\"scenario\":\"outage\"}' http://localhost:3000/api/monitoring/services/8/simulate", "",
        "# Indicateurs consolidés", "curl -s -H \"Authorization: Bearer $TOKEN\" http://localhost:3000/api/reporting/overview",
        "```", "",
    ]
    (ROOT / "docs" / "API.md").write_text("\n".join(out), encoding="utf-8")
    print("docs/API.md généré")


if __name__ == "__main__":
    main()
