from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
import httpx
import json
import os
from dotenv import load_dotenv
from pathlib import Path

load_dotenv()

CADDY_URL = os.getenv("CADDY_API_URL", "http://localhost:2019")

app = FastAPI(title="CaddyWeb - Interface d'Administration Caddy")
templates = Jinja2Templates(directory="templates")

# ── Enregistrer le filtre tojson (absent de Starlette par défaut) ──────────────
from markupsafe import Markup as _Markup
templates.env.filters['tojson'] = lambda v, **kw: _Markup(json.dumps(v, ensure_ascii=False, **kw))

# ─── Client HTTP vers Caddy ───────────────────────────────────────────────────

async def caddy_request(method: str, path: str, body=None, content_type="application/json"):
    """Envoie une requête vers l'API Caddy."""
    url = f"{CADDY_URL}{path}"
    headers = {"Content-Type": content_type}
    async with httpx.AsyncClient(timeout=10.0) as client:
        try:
            if method == "GET":
                resp = await client.get(url, headers=headers)
            elif method == "POST":
                resp = await client.post(url, content=body, headers=headers)
            elif method == "PUT":
                resp = await client.put(url, content=body, headers=headers)
            elif method == "PATCH":
                resp = await client.patch(url, content=body, headers=headers)
            elif method == "DELETE":
                resp = await client.delete(url, headers=headers)
            return resp
        except httpx.ConnectError:
            return None

# ─── Pages HTML ───────────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
async def dashboard(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={"request": request})

@app.get("/hosts", response_class=HTMLResponse)
async def hosts_page(request: Request):
    return templates.TemplateResponse(request=request, name="hosts.html", context={"request": request})

@app.get("/hosts/new", response_class=HTMLResponse)
async def host_new(request: Request):
    return templates.TemplateResponse(request=request, name="host_form.html", context={"request": request, "host": None})

@app.get("/config", response_class=HTMLResponse)
async def config_page(request: Request):
    return templates.TemplateResponse(request=request, name="config.html", context={"request": request})

@app.get("/caddyfile", response_class=HTMLResponse)
async def caddyfile_page(request: Request):
    return templates.TemplateResponse(request=request, name="caddyfile.html", context={"request": request})

# ─── Helper : parse une route Caddy en données de formulaire ──────────────────

def parse_route_to_form(route: dict, server_name: str, index: int, listen: list = None) -> dict:
    """Convertit une route Caddy JSON en données pré-remplies pour le formulaire."""
    match = route.get("match", [])
    domains = []
    for m in match:
        domains.extend(m.get("host", []))

    handler_type = "reverse_proxy"
    upstream = ""
    root = "/var/www/html"
    redirect_to = ""
    redirect_code = "301"

    for h in route.get("handle", []):
        ht = h.get("handler", "")
        if ht == "reverse_proxy":
            handler_type = "reverse_proxy"
            ups = h.get("upstreams", [])
            upstream = ", ".join([u.get("dial", "") for u in ups])
        elif ht == "file_server":
            handler_type = "file_server"
            root = h.get("root", "/var/www/html")
        elif ht == "static_response":
            handler_type = "redirect"
            sc = h.get("status_code", 301)
            redirect_code = str(sc) if sc else "301"
            headers = h.get("headers", {})
            loc = headers.get("Location", [""])
            redirect_to = loc[0] if loc else ""

    return {
        "server_name": server_name,
        "index": index,
        "domains": domains,
        "listen": listen or [":80"],
        "type": handler_type,
        "upstream": upstream,
        "root": root,
        "redirect_to": redirect_to,
        "redirect_code": redirect_code,
        "tls": False,
    }

@app.get("/hosts/{server_name}/{index}", response_class=HTMLResponse)
async def host_edit_page(request: Request, server_name: str, index: int):
    """Page d'édition d'un virtual host existant."""
    resp_server = await caddy_request("GET", f"/config/apps/http/servers/{server_name}")
    resp_route  = await caddy_request("GET", f"/config/apps/http/servers/{server_name}/routes/{index}")

    if resp_route is None or resp_route.status_code != 200:
        return templates.TemplateResponse(request=request, name="hosts.html", context={"request": request})

    route  = resp_route.json()
    listen = [":80"]
    if resp_server and resp_server.status_code == 200:
        listen = resp_server.json().get("listen", [":80"])

    host_data = parse_route_to_form(route, server_name, index, listen)
    return templates.TemplateResponse(request=request, name="host_form.html", context={
        "request":   request,
        "host":      host_data,
        "host_json": json.dumps(host_data, ensure_ascii=False),
    })

# ─── API Proxy vers Caddy ─────────────────────────────────────────────────────

@app.get("/api/status")
async def api_status():
    """Vérifie si Caddy est disponible."""
    resp = await caddy_request("GET", "/config/")
    if resp is None:
        return {"online": False, "caddy_url": CADDY_URL}
    return {
        "online": resp.status_code < 500,
        "caddy_url": CADDY_URL,
        "status_code": resp.status_code
    }

@app.get("/api/config")
async def api_get_config():
    """Récupère la configuration complète Caddy."""
    resp = await caddy_request("GET", "/config/")
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code == 200:
        return resp.json()
    return JSONResponse(status_code=resp.status_code, content={"error": resp.text})

@app.post("/api/config/load")
async def api_load_config(request: Request):
    """Charge une configuration JSON dans Caddy."""
    body = await request.body()
    resp = await caddy_request("POST", "/load", body=body, content_type="application/json")
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code == 200:
        return {"success": True, "message": "Configuration appliquée avec succès"}
    return JSONResponse(status_code=resp.status_code, content={"error": resp.text})

@app.post("/api/stop")
async def api_stop():
    """Arrête Caddy."""
    resp = await caddy_request("POST", "/stop")
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    return {"success": True}

@app.get("/api/upstreams")
async def api_upstreams():
    """Récupère les upstreams reverse proxy."""
    resp = await caddy_request("GET", "/reverse_proxy/upstreams")
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code == 200:
        return resp.json()
    return []

@app.get("/api/servers")
async def api_servers():
    """Récupère la liste des serveurs HTTP Caddy."""
    resp = await caddy_request("GET", "/config/apps/http/servers")
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code == 200:
        try:
            return resp.json()
        except Exception:
            return {}
    return {}

@app.get("/api/hosts")
async def api_get_hosts():
    """Retourne tous les virtual hosts (routes) de tous les serveurs."""
    resp = await caddy_request("GET", "/config/")
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code != 200:
        return []

    config = resp.json() or {}
    hosts = []
    servers = config.get("apps", {}).get("http", {}).get("servers", {}) or {}

    for server_name, server in servers.items():
        listen = server.get("listen", [])
        routes = server.get("routes", []) or []
        for i, route in enumerate(routes):
            match = route.get("match", [{}])
            host_names = []
            for m in match:
                host_names.extend(m.get("host", []))

            handle = route.get("handle", [])
            handler_type = "unknown"
            upstream = ""
            root = ""

            for h in handle:
                ht = h.get("handler", "")
                if ht == "reverse_proxy":
                    handler_type = "reverse_proxy"
                    upstreams = h.get("upstreams", [])
                    upstream = ", ".join([u.get("dial", "") for u in upstreams])
                elif ht == "file_server":
                    handler_type = "file_server"
                    root = h.get("root", "")
                elif ht == "static_response":
                    handler_type = "redirect" if h.get("status_code") in ["301", "302", 301, 302] else "static"
                elif ht == "subroute":
                    handler_type = "subroute"

            hosts.append({
                "id": f"{server_name}_{i}",
                "server": server_name,
                "index": i,
                "domains": host_names,
                "listen": listen,
                "type": handler_type,
                "upstream": upstream,
                "root": root,
                "route": route,
            })
    return hosts

@app.post("/api/hosts")
async def api_create_host(request: Request):
    """Crée un nouveau virtual host."""
    data = await request.json()

    server_name = data.get("server_name", "srv0")
    domains = data.get("domains", [])
    host_type = data.get("type", "reverse_proxy")
    listen = data.get("listen", [":80"])
    upstream = data.get("upstream", "")
    file_root = data.get("root", "/var/www/html")
    redirect_to = data.get("redirect_to", "")
    tls = data.get("tls", False)

    # Construire la route Caddy
    route = {
        "@id": f"route_{domains[0].replace('.', '_') if domains else 'default'}",
        "match": [{"host": domains}] if domains else [],
        "handle": []
    }

    if host_type == "reverse_proxy":
        upstreams_list = [{"dial": u.strip()} for u in upstream.split(",") if u.strip()]
        route["handle"].append({
            "handler": "reverse_proxy",
            "upstreams": upstreams_list
        })
    elif host_type == "file_server":
        route["handle"].append({"handler": "file_server", "root": file_root})
    elif host_type == "redirect":
        route["handle"].append({
            "handler": "static_response",
            "status_code": 301,
            "headers": {"Location": [redirect_to]}
        })

    # Vérifier si le server existe
    resp_servers = await caddy_request("GET", f"/config/apps/http/servers/{server_name}")

    if resp_servers is None:
        raise HTTPException(502, "Caddy inaccessible")

    if resp_servers.status_code == 200:
        # Server existe, ajouter la route
        body = json.dumps(route).encode()
        resp = await caddy_request(
            "POST",
            f"/config/apps/http/servers/{server_name}/routes",
            body=body
        )
    else:
        # Créer le server complet
        listen_list = listen if isinstance(listen, list) else [listen]
        if tls:
            listen_list = [p.replace(":80", ":443") if ":80" in p else p for p in listen_list]
            if ":443" not in str(listen_list):
                listen_list = [":443"]

        server = {
            "listen": listen_list,
            "routes": [route]
        }
        if tls:
            server["tls_connection_policies"] = [{}]

        body = json.dumps(server).encode()
        resp = await caddy_request(
            "PUT",
            f"/config/apps/http/servers/{server_name}",
            body=body
        )

    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code in [200, 201]:
        return {"success": True, "message": "Host créé avec succès"}
    return JSONResponse(status_code=resp.status_code, content={"error": resp.text})

@app.delete("/api/hosts/{server_name}/{index}")
async def api_delete_host(server_name: str, index: int):
    """Supprime une route (host) d'un serveur Caddy."""
    resp = await caddy_request(
        "DELETE",
        f"/config/apps/http/servers/{server_name}/routes/{index}"
    )
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code == 200:
        return {"success": True, "message": "Host supprimé"}
    return JSONResponse(status_code=resp.status_code, content={"error": resp.text})

@app.put("/api/hosts/{server_name}/{index}")
async def api_update_host(server_name: str, index: int, request: Request):
    """Met à jour un virtual host existant (remplace la route à l'index donné)."""
    data = await request.json()

    domains      = data.get("domains", [])
    host_type    = data.get("type", "reverse_proxy")
    upstream     = data.get("upstream", "")
    file_root    = data.get("root", "/var/www/html")
    redirect_to  = data.get("redirect_to", "")
    redirect_code = int(data.get("redirect_code", 301))

    route: dict = {
        "match": [{"host": domains}] if domains else [],
        "handle": []
    }

    if host_type == "reverse_proxy":
        ups = [{"dial": u.strip()} for u in upstream.split(",") if u.strip()]
        route["handle"].append({"handler": "reverse_proxy", "upstreams": ups})
    elif host_type == "file_server":
        route["handle"].append({"handler": "file_server", "root": file_root})
    elif host_type == "redirect":
        route["handle"].append({
            "handler": "static_response",
            "status_code": redirect_code,
            "headers": {"Location": [redirect_to]}
        })

    body = json.dumps(route).encode()
    resp = await caddy_request(
        "PATCH",
        f"/config/apps/http/servers/{server_name}/routes/{index}",
        body=body
    )
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code == 200:
        return {"success": True, "message": "Host mis à jour avec succès"}
    return JSONResponse(status_code=resp.status_code, content={"error": resp.text})

@app.post("/api/adapt")
async def api_adapt(request: Request):
    """Convertit un Caddyfile en JSON."""
    body = await request.body()
    resp = await caddy_request("POST", "/adapt", body=body, content_type="text/caddyfile")
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code == 200:
        return resp.json()
    return JSONResponse(status_code=resp.status_code, content={"error": resp.text})

@app.get("/api/pki")
async def api_pki():
    """Récupère les infos PKI/CA."""
    resp = await caddy_request("GET", "/pki/ca/local")
    if resp is None:
        raise HTTPException(502, "Caddy inaccessible")
    if resp.status_code == 200:
        return resp.json()
    return {}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
