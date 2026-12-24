#!/usr/bin/env python3
"""Tests d'acceptation de bout en bout (critères A1 à A5 du cahier des charges).

Usage (stack Docker démarrée) :
    python scripts/e2e_acceptance.py                       # via la passerelle http://localhost:3000/api
    E2E_BASE_URL=http://localhost:3000/api python scripts/e2e_acceptance.py

Mode développement (services lancés séparément sur 8001..8008) :
    E2E_DIRECT=1 python scripts/e2e_acceptance.py

Dépendance : httpx (pip install httpx).
"""
import os
import sys
import time
import uuid

import httpx

PASSWORD = os.getenv("DEMO_PASSWORD", "CloudTech@2026")
SERVICES = ["auth", "admin", "employee", "project", "monitoring", "incident", "notification", "reporting"]

if os.getenv("E2E_DIRECT"):
    URL = {s: f"http://localhost:{8001 + i}" for i, s in enumerate(SERVICES)}
else:
    base = os.getenv("E2E_BASE_URL", "http://localhost:3000/api").rstrip("/")
    URL = {s: f"{base}/{s}" for s in SERVICES}

results: list[tuple[str, bool, str]] = []


def check(test_id: str, label: str, cond: bool, detail: str = "") -> None:
    results.append((test_id, cond, label))
    mark = "\033[32m✔\033[0m" if cond else "\033[31m✘\033[0m"
    print(f"  {mark} [{test_id}] {label}" + (f" — {detail}" if detail and not cond else ""))


def login(client: httpx.Client, email: str, password: str = PASSWORD) -> httpx.Response:
    return client.post(f"{URL['auth']}/login", json={"email": email, "password": password})


def h(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def main() -> int:
    c = httpx.Client(timeout=15)
    suffix = uuid.uuid4().hex[:5].upper()

    print("\nA1 — Authentification")
    r = login(c, "admin@cloudtech360.demo")
    check("A1", "Compte valide → JWT délivré", r.status_code == 200 and "access_token" in r.json(), r.text[:200])
    admin = r.json()["access_token"]
    r = login(c, "admin@cloudtech360.demo", "mauvais-mot-de-passe")
    check("A1", "Identifiants invalides → 401", r.status_code == 401 and r.json()["error"]["code"] == "UNAUTHORIZED")
    r = c.get(f"{URL['auth']}/me")
    check("A1", "Route protégée sans jeton → 401", r.status_code == 401)

    print("\nA2 — Contrôle d'accès côté backend")
    emp_tok = login(c, "employee@cloudtech360.demo").json()["access_token"]
    tech_tok = login(c, "tech@cloudtech360.demo").json()["access_token"]
    mgr_tok = login(c, "manager@cloudtech360.demo").json()["access_token"]
    r = c.get(f"{URL['auth']}/users", headers=h(admin))
    check("A2", "Admin → liste des comptes autorisée", r.status_code == 200)
    r = c.get(f"{URL['auth']}/users", headers=h(emp_tok))
    check("A2", "Employé → liste des comptes refusée (403)", r.status_code == 403)
    r = c.post(f"{URL['admin']}/departments", headers=h(mgr_tok), json={"code": "XX", "name": "Interdit"})
    check("A2", "Manager → création de département refusée (403)", r.status_code == 403)
    r = c.get(f"{URL['admin']}/audit", headers=h(tech_tok))
    check("A2", "Technicien → journal d'audit refusé (403)", r.status_code == 403)
    r = c.get(f"{URL['employee']}/employees/me", headers=h(emp_tok))
    check("A2", "Employé → consultation de sa propre fiche autorisée", r.status_code == 200)

    print("\nA3 — Employé, projet, tâche persistés")
    r = c.post(f"{URL['employee']}/employees", headers=h(admin), json={
        "first_name": "Test", "last_name": f"E2E{suffix}", "email": f"e2e.{suffix.lower()}@cloudtech360.demo",
        "job_title": "Ingénieur de test", "department_id": 2})
    check("A3", "Création d'un employé", r.status_code == 201, r.text[:200])
    emp = r.json()
    r = c.post(f"{URL['employee']}/employees", headers=h(admin), json={"first_name": "", "last_name": "X",
                                                                       "email": "pas-un-email", "job_title": "X"})
    check("A3", "Validation des entrées → 422 au format uniforme",
          r.status_code == 422 and r.json()["error"]["code"] == "VALIDATION_ERROR")
    r = c.post(f"{URL['project']}/projects", headers=h(mgr_tok), json={
        "code": f"E2E{suffix}", "name": "Projet de recette E2E", "status": "active", "priority": "high"})
    check("A3", "Création d'un projet (manager)", r.status_code == 201, r.text[:200])
    pid = r.json()["id"]
    r = c.post(f"{URL['project']}/projects/{pid}/members", headers=h(mgr_tok), json={"employee_id": emp["id"]})
    check("A3", "Affectation de l'employé au projet (appel Employee Service)", r.status_code == 201, r.text[:200])
    r = c.post(f"{URL['project']}/projects/{pid}/tasks", headers=h(mgr_tok), json={
        "title": "Tâche de recette", "priority": "medium", "assignee_employee_id": 5})
    check("A3", "Création d'une tâche assignée", r.status_code == 201 and r.json()["assignee_user_id"] == 5, r.text[:200])
    tid = r.json()["id"]
    r = c.patch(f"{URL['project']}/tasks/{tid}", headers=h(emp_tok), json={"status": "in_progress"})
    check("A3", "L'assigné fait évoluer l'état de sa tâche", r.status_code == 200 and r.json()["status"] == "in_progress")
    r = c.patch(f"{URL['project']}/tasks/{tid}", headers=h(emp_tok), json={"title": "Renommage interdit"})
    check("A3", "L'assigné ne peut pas modifier le titre (403)", r.status_code == 403)
    r = c.get(f"{URL['project']}/projects/{pid}", headers=h(admin))
    ok = r.status_code == 200 and len(r.json()["tasks"]) == 1 and len(r.json()["members"]) == 1
    check("A3", "Relecture : projet, membre et tâche persistés", ok)

    print("\nA4 — Alerte de supervision → incident")
    services = c.get(f"{URL['monitoring']}/services", headers=h(tech_tok)).json()
    target = next(s for s in services if s["name"] == "Bus RabbitMQ")
    r = c.post(f"{URL['monitoring']}/services/{target['id']}/simulate", headers=h(tech_tok), json={"scenario": "outage"})
    body = r.json()
    check("A4", "Panne simulée → service « down »", r.status_code == 200 and body["service"]["status"] == "down", r.text[:200])
    alert = next((a for a in body.get("new_alerts", []) if a["type"] == "SERVICE_DOWN"), None)
    if alert is None:  # panne déjà en cours lors d'une exécution précédente
        alerts = c.get(f"{URL['monitoring']}/alerts", headers=h(tech_tok),
                       params={"service_id": target["id"], "active_only": True}).json()["items"]
        alert = next((a for a in alerts if a["type"] == "SERVICE_DOWN"), None)
    check("A4", "Alerte critique enregistrée", alert is not None and alert["severity"] == "critical")
    check("A4", "Incident créé par l'Incident Service", bool(alert and alert.get("incident_id")))
    inc = c.get(f"{URL['incident']}/incidents/{alert['incident_id']}", headers=h(tech_tok)).json()
    check("A4", "Incident avec sévérité, statut et infos de l'alerte",
          inc.get("severity") in ("critical", "high") and inc.get("status") in ("open", "in_progress")
          and inc.get("source") == "monitoring" and inc.get("service_name") == "Bus RabbitMQ")
    r = c.post(f"{URL['incident']}/incidents/{inc['id']}/assign", headers=h(tech_tok), json={})
    check("A4", "Prise en charge par le technicien", r.status_code == 200 and r.json()["assignee_user_id"] == 3)
    r = c.post(f"{URL['incident']}/incidents/{inc['id']}/comments", headers=h(tech_tok), json={"body": "Redémarrage du broker."})
    check("A4", "Ajout d'un commentaire", r.status_code == 201)
    r = c.post(f"{URL['incident']}/incidents/{inc['id']}/status", headers=h(tech_tok), json={"status": "closed"})
    check("A4", "Transition interdite refusée (en cours → clôturé)", r.status_code == 400)
    r = c.post(f"{URL['incident']}/incidents/{inc['id']}/status", headers=h(tech_tok),
               json={"status": "resolved", "note": "Broker redémarré, files purgées."})
    check("A4", "Résolution de l'incident", r.status_code == 200 and r.json()["status"] == "resolved")
    c.post(f"{URL['monitoring']}/services/{target['id']}/simulate", headers=h(tech_tok), json={"scenario": "recover"})

    print("\nA5 — Notifications et indicateurs")
    time.sleep(1.5)  # distribution asynchrone via Redis Pub/Sub
    r = c.get(f"{URL['notification']}/notifications", headers=h(tech_tok))
    titles = [n["title"] for n in r.json()["items"]]
    check("A5", "Le technicien reçoit la notification de l'incident",
          any(inc["reference"] in t for t in titles), str(titles[:5]))
    r = c.get(f"{URL['notification']}/notifications", headers=h(emp_tok))
    check("A5", "L'employé reçoit la notification de tâche assignée",
          any("tâche" in n["title"].lower() for n in r.json()["items"]))
    r = c.get(f"{URL['reporting']}/overview", headers=h(admin), params={"refresh": True})
    ov = r.json()
    check("A5", "Tableau de bord : toutes les sources disponibles", all(v == "ok" for v in ov["sources"].values()),
          str(ov.get("sources")))
    k = ov["kpis"]
    check("A5", "Indicateurs cohérents avec les données", (k["projects_total"] or 0) >= 6 and (k["incidents_total"] or 0) >= 8
          and k["availability_24h"] is not None, str(k))
    r = c.get(f"{URL['admin']}/audit", headers=h(admin), params={"size": 50})
    check("A5", "Journal d'audit alimenté par les autres services",
          len({e["service"] for e in r.json()["items"]}) >= 3)

    print("\nSession")
    r = c.post(f"{URL['auth']}/logout", headers=h(emp_tok))
    r2 = c.get(f"{URL['auth']}/me", headers=h(emp_tok))
    check("A1", "Déconnexion → jeton révoqué", r.status_code == 204 and r2.status_code == 401)

    failed = [r for r in results if not r[1]]
    print(f"\n{len(results) - len(failed)}/{len(results)} vérifications réussies")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
