"""Configuracion compartida de las agencias: cada una tiene SU base de datos y SU servidor MCP.
Los ids no se repiten entre agencias: la agencia n usa ids n*100+1, n*100+2, ... (ej. 101, 102, 201...).
Los datos de ejemplo salen de EJEMPLOS (inmobiliaria_server.py) repartidos por agencia.
"""
import os
import sqlite3
from inmobiliaria_server import EJEMPLOS

BASE = os.path.dirname(os.path.abspath(__file__))
NOMBRES = sorted({e[1] for e in EJEMPLOS})
AGENCIAS = [{"nombre": n, "puerto": 8101 + i, "base_id": (i + 1) * 100,
             "db": os.path.join(BASE, f"agencia_{i + 1}.db")} for i, n in enumerate(NOMBRES)]

COLS = ["id", "titulo", "agencia", "tipo", "operacion", "zona", "precio_usd", "m2",
        "dormitorios", "banos", "parqueos", "estado"]
ESQUEMA = """CREATE TABLE IF NOT EXISTS propiedades (
    id INTEGER PRIMARY KEY AUTOINCREMENT, titulo TEXT NOT NULL, agencia TEXT NOT NULL,
    tipo TEXT NOT NULL, operacion TEXT NOT NULL, zona TEXT NOT NULL,
    precio_usd REAL NOT NULL, m2 REAL NOT NULL, dormitorios INTEGER NOT NULL DEFAULT 0,
    banos INTEGER NOT NULL DEFAULT 0, parqueos INTEGER NOT NULL DEFAULT 0,
    estado TEXT NOT NULL DEFAULT 'disponible')"""


def conectar(ag):
    """Abre la base de la agencia (la crea con sus propiedades de ejemplo la primera vez)."""
    c = sqlite3.connect(ag["db"])
    c.row_factory = sqlite3.Row
    c.execute(ESQUEMA)
    if c.execute("SELECT COUNT(*) FROM propiedades").fetchone()[0] == 0:
        mias = [e for e in EJEMPLOS if e[1] == ag["nombre"]]
        c.executemany(f"INSERT INTO propiedades ({','.join(COLS)}) VALUES ({','.join('?' * len(COLS))})",
                      [(ag["base_id"] + i + 1,) + e for i, e in enumerate(mias)])
        c.commit()
    return c
