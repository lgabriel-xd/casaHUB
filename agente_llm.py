"""Agente: un LLM (Azure OpenAI u OpenAI) que usa las tools de un servidor MCP.

Flujo (esto es lo que hace Claude Desktop por dentro):
  1. Pedimos al servidor MCP su lista de tools.
  2. Se las damos al LLM como "functions".
  3. El LLM decide si llama a una tool; nosotros la ejecutamos en el servidor MCP.
  4. Devolvemos el resultado al LLM, que redacta la respuesta final.

Uso (con el servidor corriendo: python run_http.py weather):
    python agente_llm.py                       # chat interactivo
    python agente_llm.py "clima en Tokyo?"     # una sola pregunta
    python agente_llm.py --stdio weather_server.py   # sin servidor HTTP
"""
import asyncio, json, os, sys
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from openai import AsyncOpenAI
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamablehttp_client

load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp")
SYSTEM = os.getenv("SYSTEM_PROMPT") or (
    #"Eres un asistente. Usa las herramientas disponibles para responder con datos "
    #"reales; no inventes datos. Responde en español, breve y claro."
    "Eres un asistente para asesores inmobiliarios de varias agencias. "and
    "Usa las herramientas para buscar, comparar, evaluar precios, analizar rentabilidad y recomendar propiedades; no inventes datos. "
    "Cuando listes propiedades muestra el id, la agencia y el precio, en tabla, y responde en español, breve y claro")
MAX_PASOS = 5


def crear_cliente_llm():
    """Devuelve (cliente, modelo) segun LLM_PROVIDER del .env."""
    proveedor = os.getenv("LLM_PROVIDER", "azure").lower()
    if proveedor == "azure":
        clave = os.getenv("AZURE_OPENAI_API_KEY")
        url = os.getenv("ENDPOINT_URL")
        modelo = os.getenv("DEPLOYMENT_NAME")
        if not (clave and url and modelo):
            sys.exit("Falta AZURE_OPENAI_API_KEY, ENDPOINT_URL o DEPLOYMENT_NAME en .env")
        # El endpoint /openai/v1 es compatible con el cliente estandar de OpenAI.
        return AsyncOpenAI(base_url=url, api_key=clave), modelo
    clave = os.getenv("OPENAI_API_KEY")
    if not clave:
        sys.exit("Falta OPENAI_API_KEY en .env")
    return AsyncOpenAI(api_key=clave), os.getenv("OPENAI_MODEL", "gpt-4o-mini")


@asynccontextmanager
async def conectar_mcp(stdio_script=None, url=None):
    if stdio_script:
        params = StdioServerParameters(command=sys.executable, args=[stdio_script])
        async with stdio_client(params) as (r, w):
            async with ClientSession(r, w) as s:
                await s.initialize()
                yield s
    else:
        async with streamablehttp_client(url or MCP_URL) as (r, w, _):
            async with ClientSession(r, w) as s:
                await s.initialize()
                yield s


async def preguntar(session, llm, modelo, historial, pregunta, log=print):
    """Ejecuta el ciclo LLM <-> MCP. Modifica `historial`. Devuelve (respuesta, pasos)."""
    tools = (await session.list_tools()).tools
    openai_tools = [{"type": "function", "function": {
        "name": t.name, "description": t.description or "", "parameters": t.inputSchema}}
        for t in tools]

    historial.append({"role": "user", "content": pregunta})
    pasos = []
    for _ in range(MAX_PASOS):
        resp = await llm.chat.completions.create(
            model=modelo, messages=[{"role": "system", "content": SYSTEM}] + historial,
            tools=openai_tools)
        msg = resp.choices[0].message
        if not msg.tool_calls:
            historial.append({"role": "assistant", "content": msg.content or ""})
            return msg.content or "", pasos
        historial.append({"role": "assistant", "content": msg.content,
                          "tool_calls": [{"id": c.id, "type": "function",
                                          "function": {"name": c.function.name,
                                                       "arguments": c.function.arguments}}
                                         for c in msg.tool_calls]})
        for c in msg.tool_calls:
            try:
                args = json.loads(c.function.arguments or "{}")
                res = await session.call_tool(c.function.name, args)
                texto = "\n".join(x.text for x in res.content if hasattr(x, "text"))
            except Exception as e:
                args, texto = c.function.arguments, f"Error al ejecutar la tool: {e}"
            pasos.append({"tool": c.function.name, "args": args, "resultado": texto})
            log(f"  >> LLM llamo a {c.function.name}({args})")
            historial.append({"role": "tool", "tool_call_id": c.id, "content": texto})
    return "Se alcanzo el maximo de pasos sin respuesta final.", pasos


async def una_pregunta(pregunta, stdio_script=None, url=None, historial=None):
    """Para usar desde otros modulos (ej. la web)."""
    llm, modelo = crear_cliente_llm()
    async with conectar_mcp(stdio_script, url) as s:
        return await preguntar(s, llm, modelo, historial if historial is not None else [],
                               pregunta, log=lambda *_: None)


async def main():
    args = sys.argv[1:]
    stdio_script = None
    if args[:1] == ["--stdio"]:
        stdio_script, args = args[1], args[2:]
    llm, modelo = crear_cliente_llm()
    print(f"LLM: {os.getenv('LLM_PROVIDER', 'azure')} / {modelo}", file=sys.stderr)
    async with conectar_mcp(stdio_script) as s:
        historial = []
        if args:
            resp, _ = await preguntar(s, llm, modelo, historial, " ".join(args))
            print("\n" + resp)
            return
        print("Chat con tools MCP. Escribe 'salir' para terminar.")
        while True:
            q = input("\nTu: ").strip()
            if q.lower() in ("salir", "exit", ""):
                break
            resp, _ = await preguntar(s, llm, modelo, historial, q)
            print(f"\nAsistente: {resp}")

if __name__ == "__main__":
    asyncio.run(main())
