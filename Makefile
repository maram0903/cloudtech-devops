# CloudTech 360 — commandes usuelles (équivalents docker compose documentés dans le README)
SERVICES := auth admin employee project monitoring incident notification reporting
COMPOSE  := docker compose

.PHONY: help env up up-dev build ps logs logs-% logs-dapr stop down restart clean reset-data test e2e docs

help: ## Affiche cette aide
	@grep -E '^[a-zA-Z_%-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

env: ## Crée .env avec des secrets aléatoires (ou complète les secrets manquants)
	@python3 scripts/init_env.py

logs-dapr: ## Suit les logs des 8 sidecars Dapr
	$(COMPOSE) logs -f --tail=100 $(addsuffix -service-dapr,$(SERVICES))

up: ## Construit et démarre toute la plateforme
	$(COMPOSE) up --build -d

up-dev: ## Idem, en publiant PostgreSQL, Redis et chaque service sur 127.0.0.1
	$(COMPOSE) -f docker-compose.yml -f docker-compose.dev.yml up --build -d

build: ## Construit toutes les images
	$(COMPOSE) build

ps: ## État et santé des conteneurs
	$(COMPOSE) ps

logs: ## Suit les logs de tous les services
	$(COMPOSE) logs -f --tail=100

logs-%: ## Suit les logs d'un service (ex. make logs-incident)
	$(COMPOSE) logs -f --tail=200 $*-service

stop: ## Arrête les conteneurs sans les supprimer
	$(COMPOSE) stop

down: ## Arrête et supprime les conteneurs (les DONNÉES sont CONSERVÉES)
	$(COMPOSE) down

restart: ## Redémarre la stack
	$(COMPOSE) restart

clean: ## Supprime conteneurs, réseau et images locales (les volumes de données sont CONSERVÉS)
	$(COMPOSE) down --rmi local --remove-orphans

reset-data: ## ⚠ Supprime aussi les volumes PostgreSQL et Redis (perte définitive des données)
	@echo "⚠  Cette action supprime DÉFINITIVEMENT les volumes cloudtech360_pgdata et cloudtech360_redisdata."
	@read -p "Tapez SUPPRIMER pour confirmer : " ans && [ "$$ans" = "SUPPRIMER" ] && $(COMPOSE) down -v || echo "Annulé."

test: ## Lance les tests unitaires (bibliothèque partagée et 8 microservices)
	./scripts/run_unit_tests.sh

e2e: ## Lance les tests d'acceptation A1–A5 sur la stack démarrée
	python3 scripts/e2e_acceptance.py

docs: ## Régénère docs/API.md
	python3 scripts/gen_api_docs.py
