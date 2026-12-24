#!/usr/bin/env bash
# Lance les tests unitaires de chaque microservice (sans base ni Redis).
# Prérequis : pip install -e services/common bcrypt pytest
set -euo pipefail
cd "$(dirname "$0")/.."
status=0
for s in common auth admin employee project monitoring incident notification reporting; do
  printf "\n\033[36m▶ %s\033[0m\n" "$s"
  (cd "services/$s" && python -m pytest -q) || status=1
done
exit $status
