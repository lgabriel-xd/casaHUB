"""App web (Flask) del asesor inmobiliario: mapa + chat con el LLM.
Uso:  python app.py   ->  http://localhost:5000
Arranca por si sola 4 servidores MCP de agencias (8101-8104) y el hub (8000), y actua como cliente del hub.
Requiere en esta carpeta: agencias.py, agencia_server.py, hub_server.py, inmobiliaria_server.py,
run_http.py, agente_llm.py, index.html y .env
"""
import asyncio, atexit, os, random, re, socket, subprocess, sys, time
from flask import Flask, jsonify, request, send_file

import agente_llm
import agencias
from agencias import AGENCIAS

BASE = os.path.dirname(os.path.abspath(__file__))
MCP_PORT = int(os.getenv("MCP_PORT", "8000"))      # puerto del hub
WEB_PORT = int(os.getenv("WEB_PORT", "5000"))
MCP_URL = f"http://127.0.0.1:{MCP_PORT}/mcp"
HISTORIAL = []   # historial del chat (demo de un solo usuario)
SERVIDORES = [(["agencia", str(i + 1)], ag["puerto"]) for i, ag in enumerate(AGENCIAS)] + [(["hub", str(MCP_PORT)], MCP_PORT)]

# Coordenadas APROXIMADAS del centro de cada zona (Cochabamba). Cada propiedad recibe un
# desplazamiento fijo pequeno para que no se apilen. Con datos reales: guardar lat/lon en la base.
ZONAS = {"cala cala": (-17.3690, -66.1560), "queru queru": (-17.3745, -66.1665),
         "recoleta": (-17.3800, -66.1485), "sarco": (-17.3560, -66.1520),
         "centro": (-17.3938, -66.1570), "tiquipaya": (-17.3380, -66.2150),
         "sacaba": (-17.3990, -66.0400), "quillacollo": (-17.3970, -66.2810)}
CENTRO = (-17.3938, -66.1570)

app = Flask(__name__)


def _coords(p):
    lat, lon = ZONAS.get(p["zona"].strip().lower(), CENTRO)
    r = random.Random(p["id"])
    return lat + r.uniform(-.004, .004), lon + r.uniform(-.004, .004)


def _puerto_abierto(puerto):
    try:
        socket.create_connection(("127.0.0.1", puerto), timeout=0.5).close()
        return True
    except OSError:
        return False


def iniciar_servidores():
    """Lanza cada servidor MCP como subproceso (si su puerto esta libre) y los cierra al salir."""
    for args, puerto in SERVIDORES:
        if _puerto_abierto(puerto):
            print(f"Puerto {puerto} ya en uso: se usara lo que haya corriendo ahi.", file=sys.stderr)
            continue
        proc = subprocess.Popen([sys.executable, os.path.join(BASE, "run_http.py"), *args], cwd=BASE)
        atexit.register(proc.terminate)
    for _ in range(80):
        if all(_puerto_abierto(p) for _, p in SERVIDORES):
            break
        time.sleep(0.25)


@app.get("/")
def index():
    return send_file(os.path.join(BASE, "index.html"))


@app.get("/api/propiedades")
def propiedades():
    a = request.args
    sql, params = "SELECT * FROM propiedades WHERE 1=1", []
    for campo in ("operacion", "tipo", "agencia"):      # nombres fijos: no vienen del usuario
        if a.get(campo):
            sql += f" AND {campo} = ?"
            params.append(a[campo])
    try:
        pmax = float(a.get("precio_max") or 0)
    except ValueError:
        pmax = 0
    if pmax > 0:
        sql += " AND precio_usd <= ?"
        params.append(pmax)
    if a.get("solo_disponibles") == "1":
        sql += " AND estado = 'disponible'"
    rows = []
    for ag in AGENCIAS:                                  # el mapa junta las bases de todas las agencias
        c = agencias.conectar(ag)
        try:
            rows += c.execute(sql + " ORDER BY id", params).fetchall()
        finally:
            c.close()
    out = []
    for r in rows:
        p = dict(r)
        p["lat"], p["lon"] = _coords(p)
        p["precio_m2"] = round(p["precio_usd"] / p["m2"]) if p["operacion"] == "venta" else None
        out.append(p)
    return jsonify(out)


@app.post("/api/chat")
def chat():
    q = (request.get_json(silent=True) or {}).get("q", "").strip()
    if not q:
        return jsonify(error="Escribe una pregunta.")
    try:
        resp, pasos = asyncio.run(agente_llm.una_pregunta(q, url=MCP_URL, historial=HISTORIAL))
    except (Exception, SystemExit) as e:
        return jsonify(error=str(e) or type(e).__name__)
    # ids de propiedades que las tools devolvieron ("[12] Depto ...") para resaltarlos en el mapa
    ids = sorted({int(i) for p in pasos for i in re.findall(r"\[(\d+)\]", p["resultado"])})
    return jsonify(respuesta=resp, ids=ids, pasos=[{"tool": p["tool"], "args": p["args"]} for p in pasos])


@app.post("/api/reset")
def reset():
    HISTORIAL.clear()
    return jsonify(ok=True)


if __name__ == "__main__":
    for ag in AGENCIAS:
        agencias.conectar(ag).close()   # crea las bases con los datos de ejemplo si no existen
    iniciar_servidores()
    print(f"App en http://localhost:{WEB_PORT}  (Ctrl+C para detener todo)", file=sys.stderr)
    app.run(host="127.0.0.1", port=WEB_PORT, debug=False, threaded=True)
