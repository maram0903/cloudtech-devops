#!/usr/bin/env python3
"""Crée .env en générant des secrets aléatoires robustes."""
import argparse
import secrets
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--force", action="store_true", help="Remplacer .env s'il existe déjà")
args = parser.parse_args()

root = Path(__file__).resolve().parent.parent
target = root / ".env"
if target.exists() and not args.force:
    raise SystemExit(".env existe déjà : rien n'a été modifié.")

replacements = {
    "POSTGRES_PASSWORD=": secrets.token_urlsafe(24),
    "JWT_SECRET=": secrets.token_urlsafe(48),
    "INTERNAL_API_KEY=": secrets.token_urlsafe(32),
}

example = root / ".env.example"
if example.exists():
    lines = example.read_text(encoding="utf-8").splitlines()
else:
    lines = [
        "LOG_LEVEL=INFO",
        "FRONTEND_PORT=3000",
        "CORS_ORIGINS=http://localhost:3000",
        "POSTGRES_DB=cloudtech",
        "POSTGRES_USER=cloudtech",
        "POSTGRES_PASSWORD=",
        "JWT_SECRET=",
        "JWT_EXPIRES_MINUTES=120",
        "INTERNAL_API_KEY=",
        "HTTP_TIMEOUT_SECONDS=3",
        "HTTP_RETRIES=2",
        "SEED_DEMO_DATA=true",
        "DEMO_PASSWORD=CloudTech@2026",
    ]

generated_lines = []
for line in lines:
    for prefix, value in replacements.items():
        if line.startswith(prefix):
            line = prefix + value
    generated_lines.append(line)
target.write_text("\n".join(generated_lines) + "\n", encoding="utf-8")
target.chmod(0o600)
print(".env créé avec des secrets aléatoires (permissions 600).")
