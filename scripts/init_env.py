#!/usr/bin/env python3
"""Crée .env en générant des secrets aléatoires robustes.

Si .env existe déjà, seuls les secrets manquants y sont ajoutés (ex. jetons Dapr après une mise à jour) :
les valeurs présentes ne sont jamais modifiées, sauf avec --force.
"""
import argparse
import re
import secrets
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--force", action="store_true", help="Remplacer .env s'il existe déjà")
args = parser.parse_args()

root = Path(__file__).resolve().parent.parent
target = root / ".env"
SECRETS = {"POSTGRES_PASSWORD": 24, "JWT_SECRET": 48, "INTERNAL_API_KEY": 32, "DAPR_API_TOKEN": 32, "APP_API_TOKEN": 32}

if target.exists() and not args.force:
    content = target.read_text(encoding="utf-8")
    missing = [k for k in SECRETS if not re.search(rf"^{k}=", content, re.MULTILINE)]
    if not missing:
        print(".env existe déjà : rien n'a été modifié.")
        raise SystemExit(0)
    if content and not content.endswith("\n"):
        content += "\n"
    content += "".join(f"{k}={secrets.token_urlsafe(SECRETS[k])}\n" for k in missing)
    target.write_text(content, encoding="utf-8")
    print(f".env complété (secrets ajoutés : {', '.join(missing)}).")
    raise SystemExit(0)

lines = (root / ".env.example").read_text(encoding="utf-8").splitlines()
for i, line in enumerate(lines):
    key = line.split("=", 1)[0]
    if key in SECRETS:
        lines[i] = f"{key}={secrets.token_urlsafe(SECRETS[key])}"
target.write_text("\n".join(lines) + "\n", encoding="utf-8")
target.chmod(0o600)
print(".env créé avec des secrets aléatoires (permissions 600).")
