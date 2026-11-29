"""Servidor MCP de UNA agencia. Solo conoce su propio catalogo.
Se inicia con:  python run_http.py agencia 1   (1 a 4; cada una en su puerto: 8101, 8102...)
"""
import json
from mcp.server.fastmcp import FastMCP
from agencias import conectar
from inmobiliaria_server import TIPOS, OPERACIONES, ESTADOS


def crear(ag):
    mcp = FastMCP("agencia-" + ag["nombre"].lower().replace(" ", "-"))

    @mcp.tool()
    def catalogo() -> str:
        """Devuelve en JSON todas las propiedades de esta agencia (el hub las consolida)."""
        c = conectar(ag)
        try:
            return json.dumps([dict(r) for r in c.execute("SELECT * FROM propiedades ORDER BY id")])
        finally:
            c.close()

    @mcp.tool()
    def agregar_propiedad(titulo: str, tipo: str, operacion: str, zona: str, precio_usd: float,
                          m2: float, dormitorios: int = 0, banos: int = 0, parqueos: int = 0) -> str:
        """Registra una propiedad nueva de esta agencia (queda 'disponible')."""
        if not titulo.strip() or not zona.strip():
            return "Error: titulo y zona son obligatorios."
        if tipo.strip().lower() not in TIPOS or operacion.strip().lower() not in OPERACIONES:
            return f"Error: tipo debe ser uno de {TIPOS} y operacion una de {OPERACIONES}."
        if precio_usd <= 0 or m2 <= 0 or min(dormitorios, banos, parqueos) < 0:
            return "Error: precio y m2 deben ser > 0 y los ambientes no pueden ser negativos."
        c = conectar(ag)
        try:
            with c:
                cur = c.execute("""INSERT INTO propiedades (titulo, agencia, tipo, operacion, zona, precio_usd,
                                   m2, dormitorios, banos, parqueos) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                                (titulo.strip(), ag["nombre"], tipo.strip().lower(), operacion.strip().lower(),
                                 zona.strip(), precio_usd, m2, dormitorios, banos, parqueos))
            return f"Propiedad agregada con id {cur.lastrowid} en {ag['nombre']}."
        finally:
            c.close()

    @mcp.tool()
    def actualizar_estado(id: int, estado: str) -> str:
        """Cambia el estado de una propiedad de esta agencia: disponible, reservada o vendida."""
        if estado.strip().lower() not in ESTADOS:
            return f"Error: estado debe ser uno de {ESTADOS}."
        c = conectar(ag)
        try:
            with c:
                n = c.execute("UPDATE propiedades SET estado = ? WHERE id = ?",
                              (estado.strip().lower(), id)).rowcount
            return f"Propiedad {id} marcada como {estado.strip().lower()}." if n else f"No existe la propiedad {id}."
        finally:
            c.close()

    return mcp
