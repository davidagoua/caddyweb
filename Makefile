# ─────────────────────────────────────
# CaddyWeb — Makefile
# ─────────────────────────────────────
.PHONY: install dev prod run clean help

PYTHON  ?= python3
PORT    ?= 8000
HOST    ?= 0.0.0.0

help: ## Afficher l'aide
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-12s\033[0m %s\n", $$1, $$2}'

install: ## Installer les dépendances avec uv
	@command -v uv >/dev/null 2>&1 || curl -LsSf https://astral.sh/uv/install.sh | sh
	uv sync

dev: install ## Lancer en mode développement (auto-reload)
	uv run uvicorn main:app --host $(HOST) --port $(PORT) --reload

prod: install ## Lancer en mode production
	uv run uvicorn main:app --host $(HOST) --port $(PORT) --workers 2

run: dev ## Alias de 'dev'

env: ## Créer le fichier .env depuis l'exemple
	@[ -f .env ] && echo ".env existe déjà" || cp .env.example .env && echo ".env créé"

clean: ## Supprimer l'environnement virtuel et les caches
	rm -rf .venv __pycache__ *.pyc dist build
	find . -name "*.pyc" -delete
	find . -name "__pycache__" -type d -exec rm -rf {} + 2>/dev/null || true

update: ## Mettre à jour les dépendances
	uv sync --upgrade

lock: ## Régénérer le fichier uv.lock
	uv lock
