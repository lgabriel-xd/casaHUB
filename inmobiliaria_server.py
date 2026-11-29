"""Servidor MCP para asesores inmobiliarios (SQLite incluida en Python: no hay que instalar nada).
La base se crea sola en inmobiliaria.db la primera vez, con propiedades de EJEMPLO (ficticias)
de varias agencias, para demostrar como un asesor ve todo en un solo lugar.

El LLM no escribe SQL: solo llama a estas funciones (consultas parametrizadas).
Convencion: `m2` es la superficie construida (depto/casa/local) o del lote (terreno).
Precios en USD: total para venta, mensual para alquiler.
"""
import os
import sqlite3
from mcp.server.fastmcp import FastMCP

mcp = FastMCP("inmobiliaria")
DB_FILE = os.getenv("INMOBILIARIA_DB") or os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "inmobiliaria.db")

TIPOS = ("depto", "casa", "terreno", "local")
OPERACIONES = ("venta", "alquiler")
ESTADOS = ("disponible", "reservada", "vendida")

# (titulo, agencia, tipo, operacion, zona, precio_usd, m2, dormitorios, banos, parqueos, estado)
EJEMPLOS = [
    ("Depto moderno con balcon", "Valle Verde Inmuebles", "depto", "venta", "Cala Cala", 128000, 105, 2, 2, 1, "disponible"),
    ("Depto amplio con vista", "Andes Propiedades", "depto", "venta", "Queru Queru", 165000, 140, 3, 3, 2, "disponible"),
    ("Casa con jardin y churrasquera", "Casa Segura", "casa", "venta", "Cala Cala", 385000, 300, 4, 4, 2, "disponible"),
    ("Monoambiente para inversion", "Urbano Bienes Raices", "depto", "venta", "Recoleta", 52000, 38, 1, 1, 0, "disponible"),
    ("Depto 2 dormitorios cerca de la plaza", "Andes Propiedades", "depto", "venta", "Centro", 88000, 85, 2, 1, 0, "disponible"),
    ("Depto de estreno 1 dormitorio", "Valle Verde Inmuebles", "depto", "venta", "Recoleta", 71000, 60, 1, 1, 1, "disponible"),
    ("Casa familiar en esquina", "Urbano Bienes Raices", "casa", "venta", "Sarco", 215000, 220, 3, 3, 2, "disponible"),
    ("Casa en condominio cerrado", "Casa Segura", "casa", "venta", "Tiquipaya", 158000, 250, 3, 3, 2, "reservada"),
    ("Terreno plano con servicios", "Valle Verde Inmuebles", "terreno", "venta", "Tiquipaya", 62000, 600, 0, 0, 0, "disponible"),
    ("Casa de un piso con patio", "Andes Propiedades", "casa", "venta", "Sacaba", 97000, 180, 3, 2, 1, "disponible"),
    ("Lote en urbanizacion nueva", "Urbano Bienes Raices", "terreno", "venta", "Sacaba", 34000, 400, 0, 0, 0, "disponible"),
    ("Casa con local comercial", "Casa Segura", "casa", "venta", "Quillacollo", 124000, 200, 4, 3, 1, "disponible"),
    ("Terreno en esquina sobre avenida", "Andes Propiedades", "terreno", "venta", "Quillacollo", 78000, 500, 0, 0, 0, "disponible"),
    ("Depto 3 dormitorios con parqueo doble", "Urbano Bienes Raices", "depto", "venta", "Sarco", 142000, 125, 3, 2, 2, "disponible"),
    ("Depto luminoso en piso alto", "Casa Segura", "depto", "venta", "Cala Cala", 119000, 98, 2, 2, 1, "vendida"),
    ("Casa moderna de 3 pisos", "Valle Verde Inmuebles", "casa", "venta", "Queru Queru", 295000, 280, 5, 4, 3, "disponible"),
    ("Depto economico en primer piso", "Urbano Bienes Raices", "depto", "venta", "Quillacollo", 56000, 70, 2, 1, 0, "disponible"),
    ("Local comercial en zona central", "Andes Propiedades", "local", "venta", "Centro", 135000, 90, 0, 1, 0, "disponible"),
    ("Casa remodelada cerca del colegio", "Valle Verde Inmuebles", "casa", "venta", "Sacaba", 108000, 160, 3, 2, 1, "reservada"),
    ("Depto duplex", "Casa Segura", "depto", "venta", "Queru Queru", 178000, 150, 3, 3, 2, "disponible"),
    ("Terreno grande para proyecto", "Casa Segura", "terreno", "venta", "Tiquipaya", 145000, 1200, 0, 0, 0, "disponible"),
    ("Depto compacto cerca de la universidad", "Andes Propiedades", "depto", "venta", "Recoleta", 64000, 52, 1, 1, 0, "disponible"),
    ("Depto amueblado", "Valle Verde Inmuebles", "depto", "alquiler", "Cala Cala", 520, 90, 2, 2, 1, "disponible"),
    ("Casa con jardin", "Casa Segura", "casa", "alquiler", "Tiquipaya", 680, 230, 3, 3, 2, "disponible"),
    ("Depto 2 dormitorios en el centro", "Andes Propiedades", "depto", "alquiler", "Centro", 310, 80, 2, 1, 0, "disponible"),
    ("Monoambiente", "Urbano Bienes Raices", "depto", "alquiler", "Recoleta", 230, 35, 1, 1, 0, "disponible"),
    ("Casa para oficina", "Andes Propiedades", "casa", "alquiler", "Queru Queru", 1100, 260, 4, 3, 2, "disponible"),
    ("Depto 3 dormitorios", "Urbano Bienes Raices", "depto", "alquiler", "Sarco", 450, 115, 3, 2, 1, "reservada"),
    ("Local comercial", "Casa Segura", "local", "alquiler", "Centro", 800, 70, 0, 1, 0, "disponible"),
    ("Casa sencilla", "Valle Verde Inmuebles", "casa", "alquiler", "Sacaba", 350, 150, 3, 2, 1, "disponible"),
]


def _conn():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("""CREATE TABLE IF NOT EXISTS propiedades (
        id INTEGER PRIMARY KEY AUTOINCREMENT, titulo TEXT NOT NULL, agencia TEXT NOT NULL,
        tipo TEXT NOT NULL, operacion TEXT NOT NULL, zona TEXT NOT NULL,
        precio_usd REAL NOT NULL, m2 REAL NOT NULL, dormitorios INTEGER NOT NULL DEFAULT 0,
        banos INTEGER NOT NULL DEFAULT 0, parqueos INTEGER NOT NULL DEFAULT 0,
        estado TEXT NOT NULL DEFAULT 'disponible')""")
    if conn.execute("SELECT COUNT(*) FROM propiedades").fetchone()[0] == 0:
        conn.executemany(
            """INSERT INTO propiedades (titulo, agencia, tipo, operacion, zona, precio_usd, m2,
               dormitorios, banos, parqueos, estado) VALUES (?,?,?,?,?,?,?,?,?,?,?)""", EJEMPLOS)
        conn.commit()
    return conn


def _precio(r) -> str:
    if r["operacion"] == "alquiler":
        return f"USD {r['precio_usd']:,.0f}/mes"
    return f"USD {r['precio_usd']:,.0f} (USD {r['precio_usd'] / r['m2']:,.0f}/m2)"


def _fmt(rows) -> str:
    if not rows:
        return "No se encontraron propiedades con esos criterios."
    lineas = []
    for r in rows:
        detalle = f"{r['m2']:g} m2"
        if r["tipo"] != "terreno":
            detalle += f", {r['dormitorios']} dorm, {r['banos']} banos, {r['parqueos']} parqueo(s)"
        lineas.append(f"[{r['id']}] {r['titulo']} | {r['agencia']} | {r['tipo']} en {r['operacion']} | "
                      f"{r['zona']} | {_precio(r)} | {detalle} | {r['estado']}")
    return "\n".join(lineas)


@mcp.tool()
def listar_zonas() -> str:
    """Lista las zonas, tipos y agencias disponibles, con cuantas propiedades disponibles hay en cada zona.
    Util para saber que valores usar al buscar."""
    with _conn() as c:
        zonas = c.execute("""SELECT zona, COUNT(*) n FROM propiedades WHERE estado = 'disponible'
                             GROUP BY zona ORDER BY zona""").fetchall()
        agencias = c.execute("SELECT DISTINCT agencia FROM propiedades ORDER BY agencia").fetchall()
    return ("Zonas (propiedades disponibles): " + ", ".join(f"{z['zona']} ({z['n']})" for z in zonas)
            + "\nTipos: " + ", ".join(TIPOS) + "\nOperaciones: " + ", ".join(OPERACIONES)
            + "\nAgencias: " + ", ".join(a["agencia"] for a in agencias))


@mcp.tool()
def buscar_propiedades(zona: str = "", tipo: str = "", operacion: str = "venta",
                       precio_min: float = 0, precio_max: float = 0, dormitorios_min: int = 0,
                       m2_min: float = 0, agencia: str = "", solo_disponibles: bool = True,
                       limite: int = 10) -> str:
    """Busca propiedades de TODAS las agencias con filtros opcionales.
    zona: texto de la zona (ej. 'Cala Cala'). tipo: depto, casa, terreno o local.
    operacion: venta o alquiler. precio_min/precio_max en USD (0 = sin limite).
    dormitorios_min, m2_min: minimos. agencia: texto del nombre. solo_disponibles: oculta reservadas y vendidas.
    Devuelve las mas baratas primero."""
    if operacion and operacion.strip().lower() not in OPERACIONES:
        return f"Error: operacion debe ser una de {OPERACIONES}."
    if tipo and tipo.strip().lower() not in TIPOS:
        return f"Error: tipo debe ser uno de {TIPOS}."
    sql, params = "SELECT * FROM propiedades WHERE 1=1", []
    if zona.strip():
        sql += " AND zona LIKE ?"; params.append(f"%{zona.strip()}%")
    if tipo.strip():
        sql += " AND tipo = ?"; params.append(tipo.strip().lower())
    if operacion.strip():
        sql += " AND operacion = ?"; params.append(operacion.strip().lower())
    if precio_min > 0:
        sql += " AND precio_usd >= ?"; params.append(precio_min)
    if precio_max > 0:
        sql += " AND precio_usd <= ?"; params.append(precio_max)
    if dormitorios_min > 0:
        sql += " AND dormitorios >= ?"; params.append(dormitorios_min)
    if m2_min > 0:
        sql += " AND m2 >= ?"; params.append(m2_min)
    if agencia.strip():
        sql += " AND agencia LIKE ?"; params.append(f"%{agencia.strip()}%")
    if solo_disponibles:
        sql += " AND estado = 'disponible'"
    sql += " ORDER BY precio_usd LIMIT ?"
    params.append(max(1, min(limite, 50)))
    with _conn() as c:
        rows = c.execute(sql, params).fetchall()
    return _fmt(rows)


@mcp.tool()
def comparar_propiedades(ids: list[int]) -> str:
    """Compara 2 a 5 propiedades por su id: precio, precio por m2, superficie, ambientes y agencia.
    Indica cual es la mas barata por m2."""
    ids = list(dict.fromkeys(ids))
    if not 2 <= len(ids) <= 5:
        return "Error: indica entre 2 y 5 ids distintos."
    marcas = ",".join("?" * len(ids))
    with _conn() as c:
        rows = c.execute(f"SELECT * FROM propiedades WHERE id IN ({marcas})", ids).fetchall()
    faltan = sorted(set(ids) - {r["id"] for r in rows})
    if faltan:
        return f"No existen las propiedades con id: {faltan}."
    texto = _fmt(sorted(rows, key=lambda r: ids.index(r["id"])))
    if len({r["operacion"] for r in rows}) == 1 and rows[0]["operacion"] == "venta":
        mejor = min(rows, key=lambda r: r["precio_usd"] / r["m2"])
        texto += (f"\n\nMas barata por m2: [{mejor['id']}] {mejor['titulo']} "
                  f"(USD {mejor['precio_usd'] / mejor['m2']:,.0f}/m2).")
    elif len({r["operacion"] for r in rows}) > 1:
        texto += "\n\nNota: mezclas ventas y alquileres; los precios no son comparables directamente."
    return texto


@mcp.tool()
def resumen_zona(zona: str, operacion: str = "venta") -> str:
    """Estadisticas de una zona: cantidad de ofertas, rango de precios y precio promedio por m2.
    Sirve para decirle al cliente si un precio esta alto o bajo para la zona."""
    if operacion.strip().lower() not in OPERACIONES:
        return f"Error: operacion debe ser una de {OPERACIONES}."
    with _conn() as c:
        rows = c.execute("""SELECT * FROM propiedades WHERE zona LIKE ? AND operacion = ?
                            AND estado = 'disponible'""",
                         (f"%{zona.strip()}%", operacion.strip().lower())).fetchall()
    if not rows:
        return f"No hay ofertas disponibles de {operacion} en '{zona}'. Prueba con listar_zonas."
    precios = [r["precio_usd"] for r in rows]
    txt = (f"Zona {zona.strip()} - {operacion}: {len(rows)} oferta(s) disponible(s).\n"
           f"Precio minimo: USD {min(precios):,.0f} | maximo: USD {max(precios):,.0f} | "
           f"promedio: USD {sum(precios) / len(precios):,.0f}")
    por_tipo = {}
    for r in rows:
        por_tipo.setdefault(r["tipo"], []).append(r)
    partes = []
    for t, lst in sorted(por_tipo.items()):
        if operacion.strip().lower() == "venta":
            m2 = sum(x["precio_usd"] / x["m2"] for x in lst) / len(lst)
            partes.append(f"{t} ({len(lst)}, promedio USD {m2:,.0f}/m2)")
        else:
            partes.append(f"{t} ({len(lst)})")
    txt += "\nPor tipo: " + ", ".join(partes)
    return txt


@mcp.tool()
def propiedades_similares(id: int, limite: int = 5) -> str:
    """Encuentra alternativas parecidas a una propiedad (mismo tipo y operacion, precio dentro de +-25%),
    de cualquier agencia. Util cuando al cliente le gusto una propiedad pero ya no esta disponible."""
    with _conn() as c:
        base = c.execute("SELECT * FROM propiedades WHERE id = ?", (id,)).fetchone()
        if not base:
            return f"No existe la propiedad {id}."
        rows = c.execute("""SELECT * FROM propiedades WHERE id != ? AND tipo = ? AND operacion = ?
                            AND estado = 'disponible' AND precio_usd BETWEEN ? AND ?
                            ORDER BY ABS(precio_usd - ?) LIMIT ?""",
                         (id, base["tipo"], base["operacion"], base["precio_usd"] * 0.75,
                          base["precio_usd"] * 1.25, base["precio_usd"], max(1, min(limite, 20)))).fetchall()
    return f"Referencia: [{base['id']}] {base['titulo']} - {_precio(base)}\n\n" + _fmt(rows)


@mcp.tool()
def calcular_cuota_credito(precio: float, anticipo_porcentaje: float = 20,
                           plazo_anios: int = 20, tasa_anual: float = 8.0) -> str:
    """Estima la cuota mensual de un credito hipotecario (sistema frances, cuota fija).
    precio en USD, anticipo_porcentaje (0-90), plazo_anios (1-30), tasa_anual en % (ej. 8).
    Es una estimacion referencial, no una oferta de un banco."""
    if precio <= 0 or not 0 <= anticipo_porcentaje <= 90 or not 1 <= plazo_anios <= 30 or tasa_anual < 0:
        return "Error: revisa los valores (precio > 0, anticipo 0-90%, plazo 1-30 anios, tasa >= 0)."
    anticipo = precio * anticipo_porcentaje / 100
    monto = precio - anticipo
    n = plazo_anios * 12
    i = tasa_anual / 100 / 12
    cuota = monto / n if i == 0 else monto * i / (1 - (1 + i) ** -n)
    total = cuota * n
    return (f"Precio: USD {precio:,.0f} | Anticipo ({anticipo_porcentaje:g}%): USD {anticipo:,.0f} | "
            f"Credito: USD {monto:,.0f}\nPlazo: {plazo_anios} anios a {tasa_anual:g}% anual\n"
            f"Cuota mensual estimada: USD {cuota:,.0f}\nTotal pagado en intereses: USD {total - monto:,.0f}\n"
            f"(Estimacion referencial, no es una oferta de ningun banco.)")


@mcp.tool()
def agregar_propiedad(titulo: str, agencia: str, tipo: str, operacion: str, zona: str,
                      precio_usd: float, m2: float, dormitorios: int = 0, banos: int = 0,
                      parqueos: int = 0) -> str:
    """Registra una propiedad nueva (queda 'disponible'). tipo: depto, casa, terreno o local.
    operacion: venta o alquiler. precio_usd > 0 y m2 > 0."""
    if not all(x.strip() for x in (titulo, agencia, zona)):
        return "Error: titulo, agencia y zona son obligatorios."
    if tipo.strip().lower() not in TIPOS or operacion.strip().lower() not in OPERACIONES:
        return f"Error: tipo debe ser uno de {TIPOS} y operacion una de {OPERACIONES}."
    if precio_usd <= 0 or m2 <= 0 or min(dormitorios, banos, parqueos) < 0:
        return "Error: precio y m2 deben ser > 0, y dormitorios/banos/parqueos no pueden ser negativos."
    with _conn() as c:
        cur = c.execute("""INSERT INTO propiedades (titulo, agencia, tipo, operacion, zona, precio_usd,
                           m2, dormitorios, banos, parqueos) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                        (titulo.strip(), agencia.strip(), tipo.strip().lower(), operacion.strip().lower(),
                         zona.strip(), precio_usd, m2, dormitorios, banos, parqueos))
    return f"Propiedad agregada con id {cur.lastrowid}."


@mcp.tool()
def actualizar_estado(id: int, estado: str) -> str:
    """Cambia el estado de una propiedad: disponible, reservada o vendida."""
    if estado.strip().lower() not in ESTADOS:
        return f"Error: estado debe ser uno de {ESTADOS}."
    with _conn() as c:
        n = c.execute("UPDATE propiedades SET estado = ? WHERE id = ?", (estado.strip().lower(), id)).rowcount
    return f"Propiedad {id} marcada como {estado.strip().lower()}." if n else f"No existe la propiedad {id}."


@mcp.resource("inmo://esquema")
def esquema() -> str:
    """Describe la tabla propiedades."""
    return ("Tabla propiedades(id, titulo, agencia, tipo, operacion, zona, precio_usd, m2, dormitorios, "
            "banos, parqueos, estado). Tipos: depto, casa, terreno, local. Operaciones: venta, alquiler. "
            "Estados: disponible, reservada, vendida.")


if __name__ == "__main__":
    # No usar print() aqui: en modo stdio, stdout es el canal del protocolo MCP.
    mcp.run(transport="stdio")
