"""Hub MCP del asesor inmobiliario.
Es SERVIDOR para el LLM (puerto 8000) y CLIENTE de los servidores MCP de cada agencia (8101...).
En cada consulta lee el catalogo de todas las agencias, lo consolida y responde. Si una agencia
no responde, las demas siguen funcionando y el resultado avisa cual falto.
Uso:  python run_http.py hub   (con las agencias ya corriendo; app.py lo arranca todo)
"""
import asyncio
import functools
import json
import sqlite3

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from mcp.server.fastmcp import FastMCP

import inmobiliaria_server as legacy          # reutiliza sus consultas ya probadas
from inmobiliaria_server import OPERACIONES, TIPOS
from agencias import AGENCIAS, COLS, ESQUEMA

mcp = FastMCP("inmobiliaria-hub")
_MEM = None                                   # catalogo consolidado (SQLite en memoria)
legacy._conn = lambda: _MEM                   # las consultas de legacy ahora leen el catalogo consolidado


# ---------- cliente hacia las agencias ----------
async def _llamar(ag, tool, args=None):
    async def _go():
        async with streamablehttp_client(f"http://127.0.0.1:{ag['puerto']}/mcp") as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                res = await s.call_tool(tool, args or {})
                return res.content[0].text
    return await asyncio.wait_for(_go(), 8)


async def _leer(ag):
    try:
        return ag, json.loads(await _llamar(ag, "catalogo")), None
    except Exception as e:
        return ag, [], e


async def _refrescar() -> str:
    """Reconstruye el catalogo consolidado. Devuelve un aviso si alguna agencia no respondio."""
    global _MEM
    db = sqlite3.connect(":memory:")
    db.row_factory = sqlite3.Row
    db.execute(ESQUEMA)
    caidas = []
    for ag, filas, err in await asyncio.gather(*(_leer(a) for a in AGENCIAS)):
        if err:
            caidas.append(ag["nombre"])
            continue
        db.executemany(f"INSERT INTO propiedades ({','.join(COLS)}) VALUES ({','.join(':' + c for c in COLS)})", filas)
    db.commit()
    _MEM = db
    return f"\n\n(Aviso: sin respuesta de {', '.join(caidas)}; el resultado no las incluye.)" if caidas else ""


async def _todas():
    aviso = await _refrescar()
    return [dict(r) for r in _MEM.execute("SELECT * FROM propiedades")], aviso


def _ppm(r):
    return r["precio_usd"] / r["m2"]


# ---------- tools existentes, ahora sobre TODAS las agencias ----------
def _federada(fn):
    @functools.wraps(fn)
    async def envoltura(*a, **k):
        aviso = await _refrescar()
        return fn(*a, **k) + aviso
    mcp.tool()(envoltura)


for _f in (legacy.listar_zonas, legacy.buscar_propiedades, legacy.comparar_propiedades,
           legacy.resumen_zona, legacy.propiedades_similares):
    _federada(_f)
mcp.tool()(legacy.calcular_cuota_credito)


# ---------- 1) analisis de precio ----------
@mcp.tool()
async def evaluar_precio(id: int) -> str:
    """Dice si el precio de una propiedad esta caro, en linea o barato frente a propiedades comparables
    (mismo tipo y operacion; de su zona o, si hay pocas, de toda la ciudad). Util para negociar."""
    todas, aviso = await _todas()
    p = next((r for r in todas if r["id"] == id), None)
    if not p:
        return f"No existe la propiedad {id}." + aviso
    comp = [r for r in todas if r["id"] != id and r["tipo"] == p["tipo"] and r["operacion"] == p["operacion"]
            and r["estado"] != "vendida"]
    zona = [r for r in comp if r["zona"] == p["zona"]]
    ref, alcance = (zona, f"su zona ({p['zona']})") if len(zona) >= 2 else (comp, "toda la ciudad")
    if not ref:
        return f"No hay propiedades comparables para evaluar la {id}." + aviso
    prom = sum(_ppm(r) for r in ref) / len(ref)
    dif = (_ppm(p) / prom - 1) * 100
    veredicto = ("por debajo del mercado (posible oportunidad)" if dif < -10 else
                 "por encima del mercado (hay margen para negociar)" if dif > 10 else "en linea con el mercado")
    unidad = "/m2/mes" if p["operacion"] == "alquiler" else "/m2"
    return (f"[{id}] {p['titulo']} ({p['agencia']}): USD {_ppm(p):,.0f}{unidad} frente a un promedio de "
            f"USD {prom:,.0f}{unidad} en {alcance} con {len(ref)} comparable(s): {dif:+.0f}% -> {veredicto}." + aviso)


# ---------- 2) rentabilidad para inversionistas ----------
@mcp.tool()
async def analisis_rentabilidad(zona: str = "", tipo: str = "") -> str:
    """Rentabilidad bruta anual por zona y tipo (alquiler anual / precio de compra), usando las ventas y
    alquileres de todas las agencias. Sirve para decidir donde conviene invertir. Es una estimacion
    referencial: no descuenta vacancia, impuestos ni mantenimiento."""
    if tipo and tipo.strip().lower() not in TIPOS:
        return f"Error: tipo debe ser uno de {TIPOS}."
    todas, aviso = await _todas()
    vivas = [r for r in todas if r["estado"] != "vendida"]
    filas = []
    for z, t in sorted({(r["zona"], r["tipo"]) for r in vivas}):
        if (zona.strip() and zona.strip().lower() not in z.lower()) or (tipo and tipo.strip().lower() != t):
            continue
        v = [r for r in vivas if r["zona"] == z and r["tipo"] == t and r["operacion"] == "venta"]
        a = [r for r in vivas if r["zona"] == z and r["tipo"] == t and r["operacion"] == "alquiler"]
        if v and a:
            pv, ra = sum(map(_ppm, v)) / len(v), sum(map(_ppm, a)) / len(a)
            filas.append((ra * 12 / pv * 100, z, t, pv, ra, len(v), len(a)))
    if not filas:
        return "No hay zonas con ventas y alquileres a la vez para esos criterios." + aviso
    filas.sort(reverse=True)
    lineas = [f"{z} | {t} | rentabilidad bruta {y:.1f}% anual (recupera la inversion en ~{100 / y:.0f} anios) | "
              f"venta USD {pv:,.0f}/m2, alquiler USD {ra:,.1f}/m2/mes | base: {nv} venta(s), {na} alquiler(es)"
              for y, z, t, pv, ra, nv, na in filas]
    return "Ranking de rentabilidad (mayor a menor):\n" + "\n".join(lineas) + aviso


# ---------- 3) recomendador por perfil de cliente ----------
@mcp.tool()
async def recomendar_para_cliente(presupuesto_usd: float, operacion: str = "venta", dormitorios_min: int = 0,
                                  zona_preferida: str = "", tipo: str = "", prioridades: str = "") -> str:
    """Rankea las 5 mejores propiedades DISPONIBLES de todas las agencias para el perfil de un cliente.
    presupuesto_usd: maximo (venta: precio total; alquiler: por mes). tipo: depto o casa (vacio = ambos).
    zona_preferida: zona deseada. prioridades: texto libre (ej. 'barato, amplio, parqueo').
    Devuelve un puntaje de 0 a 100 y las razones de cada propiedad."""
    if operacion.strip().lower() not in OPERACIONES:
        return f"Error: operacion debe ser una de {OPERACIONES}."
    operacion, tipo = operacion.strip().lower(), tipo.strip().lower()
    if tipo and tipo not in TIPOS:
        return f"Error: tipo debe ser uno de {TIPOS}."
    todas, aviso = await _todas()
    cand = [r for r in todas if r["estado"] == "disponible" and r["operacion"] == operacion
            and r["precio_usd"] <= presupuesto_usd and r["dormitorios"] >= dormitorios_min
            and (r["tipo"] == tipo if tipo else r["tipo"] in ("depto", "casa"))]
    if not cand:
        return "No hay propiedades disponibles con ese presupuesto y requisitos; prueba subir el presupuesto o bajar los dormitorios." + aviso
    zp = zona_preferida.strip().lower()
    pesos = {"precio": 40, "zona": 25 if zp else 0, "espacio": 20, "extras": 15}
    txt = prioridades.lower()
    for k, claves in {"precio": ("barat", "econom"), "espacio": ("espaci", "amplio", "grande"),
                      "extras": ("parqueo", "garage", "bano", "baño")}.items():
        if any(c in txt for c in claves):
            pesos[k] += 20
    total, mx = sum(pesos.values()), max(r["m2"] for r in cand)

    def promedio_zona(r):
        g = [_ppm(x) for x in todas if x["zona"] == r["zona"] and x["tipo"] == r["tipo"]
             and x["operacion"] == operacion and x["estado"] != "vendida"]
        return sum(g) / len(g)

    ranking = []
    for r in cand:
        dif = (_ppm(r) / promedio_zona(r) - 1) * 100
        s = {"precio": max(0, min(100, 50 - dif)), "zona": 100 if zp and zp in r["zona"].lower() else 0,
             "espacio": r["m2"] / mx * 100, "extras": min(r["parqueos"], 2) * 25 + min(r["banos"], 2) * 25}
        razones = [f"{abs(dif):.0f}% {'bajo' if dif < 0 else 'sobre'} el precio/m2 de su zona", f"{r['m2']:g} m2"]
        if s["zona"]:
            razones.append("en la zona preferida")
        if r["parqueos"]:
            razones.append(f"{r['parqueos']} parqueo(s)")
        ranking.append((sum(pesos[k] * s[k] for k in pesos) / total, r, razones))
    ranking.sort(key=lambda x: -x[0])
    lineas = [f"{i}. [{r['id']}] {r['titulo']} | {r['agencia']} | {r['zona']} | USD {r['precio_usd']:,.0f}"
              f"{'/mes' if operacion == 'alquiler' else ''} | puntaje {sc:.0f}/100 | " + ", ".join(rz)
              for i, (sc, r, rz) in enumerate(ranking[:5], 1)]
    return "Recomendaciones para el cliente:\n" + "\n".join(lineas) + aviso


# ---------- escritura: se envia a la agencia duena de la propiedad ----------
@mcp.tool()
async def agregar_propiedad(titulo: str, agencia: str, tipo: str, operacion: str, zona: str,
                            precio_usd: float, m2: float, dormitorios: int = 0, banos: int = 0,
                            parqueos: int = 0) -> str:
    """Registra una propiedad nueva en la agencia indicada (nombre o parte del nombre)."""
    ag = next((a for a in AGENCIAS if agencia.strip() and agencia.strip().lower() in a["nombre"].lower()), None)
    if not ag:
        return "Error: agencia desconocida. Agencias: " + ", ".join(a["nombre"] for a in AGENCIAS)
    return await _llamar(ag, "agregar_propiedad", {"titulo": titulo, "tipo": tipo, "operacion": operacion,
                         "zona": zona, "precio_usd": precio_usd, "m2": m2, "dormitorios": dormitorios,
                         "banos": banos, "parqueos": parqueos})


@mcp.tool()
async def actualizar_estado(id: int, estado: str) -> str:
    """Cambia el estado de una propiedad (disponible, reservada o vendida) en su agencia."""
    n = id // 100
    if not 1 <= n <= len(AGENCIAS):
        return f"No existe la propiedad {id}."
    return await _llamar(AGENCIAS[n - 1], "actualizar_estado", {"id": id, "estado": estado})
