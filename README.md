# CaddyWeb

Interface d'administration graphique pour [Caddy](https://caddyserver.com), construite avec **FastAPI** + **TailwindCSS** + **Alpine.js**.

## Fonctionnalités

- 📊 **Dashboard** — Statut Caddy, compteurs de routes et upstreams
- 🌐 **Virtual Hosts** — Créer, éditer et supprimer des hosts (Reverse Proxy, File Server, Redirect)
- 🔧 **Config JSON** — Éditeur JSON complet avec arbre interactif et validation
- 📄 **Caddyfile** — Importer un Caddyfile et le convertir en config Caddy JSON
- 🌓 **Thème** — Mode dark/light persistant

## Prérequis

- [Caddy](https://caddyserver.com/docs/install) en cours d'exécution sur `localhost:2019`
- [uv](https://docs.astral.sh/uv/getting-started/installation/) (installé automatiquement par `run.sh` si absent)

## Démarrage rapide

```bash
# Cloner le dépôt
git clone https://github.com/davidagoua/caddyweb.git
cd caddyweb

# Lancer (installe uv + dépendances automatiquement)
./run.sh
```

Ouvrez http://localhost:8000 dans votre navigateur.

## Options de lancement

```bash
# Script principal
./run.sh              # Mode développement (auto-reload)
./run.sh --prod       # Mode production
./run.sh --port 9000  # Port personnalisé
./run.sh --host 127.0.0.1  # Hôte restreint

# Via Make
make dev              # Développement
make prod             # Production
make install          # Installer uniquement les dépendances
make clean            # Nettoyer .venv et caches

# Via uv directement
uv sync
uv run uvicorn main:app --reload --port 8000
```

## Configuration

Copiez `.env.example` en `.env` et ajustez :

```env
# URL de l'API Caddy (défaut : localhost:2019)
CADDY_API_URL=http://localhost:2019
```

## Structure du projet

```
caddyweb/
├── main.py              # Backend FastAPI + proxy vers Caddy API
├── pyproject.toml       # Descripteur projet (uv/pip)
├── run.sh               # Script de lancement
├── Makefile             # Commandes utiles
├── .env.example         # Exemple de configuration
└── templates/
    ├── base.html        # Layout global + thème light/dark
    ├── index.html       # Dashboard
    ├── hosts.html       # Liste des virtual hosts
    ├── host_form.html   # Création / édition d'un host
    ├── config.html      # Éditeur JSON
    └── caddyfile.html   # Import Caddyfile
```

## Stack

| Couche | Technologie |
|--------|-------------|
| Backend | FastAPI (Python) |
| Frontend | TailwindCSS CDN + Alpine.js |
| HTTP client | httpx (proxy async vers Caddy API) |
| Gestionnaire de paquets | uv |
