#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────
# CaddyWeb — Script de lancement avec uv
# Usage : ./run.sh [--prod] [--port PORT] [--host HOST]
# ─────────────────────────────────────────────────────────────────

set -euo pipefail

# ── Couleurs ──────────────────────────────────────────────────────
CYAN='\033[0;36m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
RED='\033[0;31m'; RESET='\033[0m'; BOLD='\033[1m'

# ── Défauts ───────────────────────────────────────────────────────
HOST="0.0.0.0"
PORT="8000"
RELOAD="--reload"

# ── Arguments CLI ─────────────────────────────────────────────────
while [[ $# -gt 0 ]]; do
    case "$1" in
        --prod)    RELOAD=""; shift ;;
        --port)    PORT="$2"; shift 2 ;;
        --host)    HOST="$2"; shift 2 ;;
        --help|-h)
            echo "Usage: $0 [OPTIONS]"
            echo "  --prod          Lancer en mode production (sans --reload)"
            echo "  --port PORT     Port d'écoute (défaut: 8000)"
            echo "  --host HOST     Hôte d'écoute (défaut: 0.0.0.0)"
            exit 0 ;;
        *) echo -e "${RED}Option inconnue: $1${RESET}"; exit 1 ;;
    esac
done

echo -e "${BOLD}${CYAN}"
echo "  ╔═══════════════════════════════╗"
echo "  ║       CaddyWeb Launcher       ║"
echo "  ╚═══════════════════════════════╝"
echo -e "${RESET}"

# ── Vérifier / installer uv ───────────────────────────────────────
if ! command -v uv &>/dev/null; then
    echo -e "${YELLOW}→ uv non trouvé, installation...${RESET}"
    curl -LsSf https://astral.sh/uv/install.sh | sh
    # Ajouter uv au PATH pour ce shell
    export PATH="${HOME}/.local/bin:${HOME}/.cargo/bin:${PATH}"
    echo -e "${GREEN}✓ uv installé : $(uv --version)${RESET}"
else
    echo -e "${GREEN}✓ uv $(uv --version)${RESET}"
fi

# ── Créer / synchroniser le venv ──────────────────────────────────
echo -e "${CYAN}→ Synchronisation de l'environnement...${RESET}"
uv sync --quiet
echo -e "${GREEN}✓ Dépendances installées${RESET}"

# ── Vérifier le fichier .env ──────────────────────────────────────
if [[ ! -f ".env" ]]; then
    echo -e "${YELLOW}→ .env non trouvé, création depuis .env.example...${RESET}"
    if [[ -f ".env.example" ]]; then
        cp .env.example .env
    else
        echo "CADDY_API_URL=http://localhost:2019" > .env
    fi
    echo -e "${GREEN}✓ .env créé (modifiez CADDY_API_URL si nécessaire)${RESET}"
fi

# ── Lancement ─────────────────────────────────────────────────────
echo ""
echo -e "${BOLD}→ Démarrage de CaddyWeb${RESET}"
echo -e "  ${CYAN}URL:${RESET}     http://${HOST}:${PORT}"
echo -e "  ${CYAN}Caddy:${RESET}   $(grep CADDY_API_URL .env | cut -d= -f2)"
echo -e "  ${CYAN}Mode:${RESET}    $([ -z "$RELOAD" ] && echo 'Production' || echo 'Développement (auto-reload)')"
echo ""

# shellcheck disable=SC2086
uv run uvicorn main:app \
    --host "${HOST}" \
    --port "${PORT}" \
    ${RELOAD} \
    --log-level info
