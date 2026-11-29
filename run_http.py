"""Ejecuta un servidor MCP por HTTP en localhost (en vez de stdio).
Uso:  python run_http.py weather | db | inmo [puerto]   (servidores sueltos de la clase)
      python run_http.py agencia 1..4                   (servidor de una agencia, puerto 8101..8104)
      python run_http.py hub [puerto]                   (hub que consolida las agencias, puerto 8000)
"""
import sys

which = sys.argv[1] if len(sys.argv) > 1 else "weather"
arg = sys.argv[2] if len(sys.argv) > 2 else None
port = int(arg) if arg else 8000

if which == "weather":
    from weather_server import mcp
elif which == "db":
    from db_server import mcp
elif which == "inmo":
    from inmobiliaria_server import mcp
elif which == "hub":
    from hub_server import mcp
elif which == "agencia":
    from agencias import AGENCIAS
    from agencia_server import crear
    ag = AGENCIAS[int(arg or 1) - 1]
    mcp, port = crear(ag), ag["puerto"]
else:
    sys.exit("Uso: python run_http.py [weather|db|inmo|hub|agencia] [puerto o numero de agencia]")

mcp.settings.host = "127.0.0.1"   # solo accesible desde tu propia PC
mcp.settings.port = port
# Modo sin estado: cada peticion es independiente (necesario con mcp 1.9.3).
mcp.settings.stateless_http = True
print(f"Servidor MCP '{which}' en http://127.0.0.1:{port}/mcp  (Ctrl+C para detener)", file=sys.stderr)
mcp.run(transport="streamable-http")
