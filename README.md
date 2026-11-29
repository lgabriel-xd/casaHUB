# 🏠 CasaHUB

**Equipo NexView** · Asistente con IA para asesores inmobiliarios que trabajan con propiedades de varias agencias.

El asesor conversa en lenguaje natural ("depto de 2 dormitorios en Cala Cala hasta 150.000 USD") y CasaHUB consulta a todas las agencias a la vez, compara propiedades, evalúa precios, estima rentabilidad y recomienda opciones según el perfil del cliente. Lo que encuentra se **resalta en un mapa interactivo**.

> ⚠️ Es un prototipo: las propiedades son **datos de ejemplo** y las ubicaciones del mapa son **aproximadas por zona**.

## Cómo funciona

```
Navegador → app.py (:5000) → hub MCP (:8000) → agencia 1..4 (:8101-8104), cada una con su base SQLite
```

- **Un servidor MCP por agencia** (`agencia_server.py`): cada una conserva su propia base de datos.
- **Hub MCP** (`hub_server.py`): es servidor para el LLM y cliente de las agencias. Consolida sus catálogos y expone las tools.
- **Agente** (`agente_llm.py`): entrega las tools al LLM, ejecuta las que elige y devuelve la respuesta.
- **App web** (`app.py` + `index.html`): chat y mapa con Leaflet y OpenStreetMap.

El LLM **no escribe SQL** y no existe ninguna tool para borrar datos. Los cálculos (puntajes, rentabilidad, cuotas) se hacen en código, no en el modelo.

### Tools del hub (11)

| Tool | Qué hace |
|---|---|
| `listar_zonas` | Zonas, tipos y agencias disponibles |
| `buscar_propiedades` | Búsqueda con filtros en todas las agencias |
| `comparar_propiedades` | Compara de 2 a 5 propiedades, aunque sean de agencias distintas |
| `resumen_zona` | Rango de precios y precio por m² de una zona |
| `propiedades_similares` | Alternativas parecidas a una propiedad |
| `calcular_cuota_credito` | Cuota mensual estimada de un crédito |
| `evaluar_precio` | Dice si un precio está caro, en línea o barato frente a su zona |
| `analisis_rentabilidad` | Ranking de zonas por rentabilidad bruta anual de alquiler |
| `recomendar_para_cliente` | Top 5 para el perfil de un cliente, con puntaje y razones |
| `agregar_propiedad` / `actualizar_estado` | Se envían a la agencia dueña de la propiedad |

## Requisitos

- **Python 3.10 a 3.13** (recomendado 3.12). No uses Python 3.14: `pydantic-core` aún no lo soporta.
- Acceso a un modelo de **Azure OpenAI** (o una clave de OpenAI).
- Conexión a internet: el mapa y los mosaicos se cargan desde la web.

## Instalación

En PowerShell (Windows), dentro de la carpeta del proyecto:

```powershell
py -3.12 -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

En Linux o macOS:

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

Si PowerShell bloquea la activación, ejecuta `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` y vuelve a intentar.

## Configurar las claves (`.env`)

El proyecto **no incluye claves**. Cada persona debe crear su propio archivo `.env` en la **misma carpeta que `app.py`**.

### Opción A: Azure OpenAI (por defecto)

```
LLM_PROVIDER=azure
AZURE_OPENAI_API_KEY=pon_aqui_tu_clave
ENDPOINT_URL=https://TU-RECURSO.openai.azure.com/openai/v1
DEPLOYMENT_NAME=nombre_exacto_del_deployment
```

**Dónde conseguir cada valor:**

| Variable | Dónde está |
|---|---|
| `AZURE_OPENAI_API_KEY` | Portal de Azure → tu recurso de Azure OpenAI → **Claves y punto de conexión** (Keys and Endpoint) → KEY 1 |
| `ENDPOINT_URL` | En la misma pantalla, copia el **Endpoint** (`https://TU-RECURSO.openai.azure.com/`) y agrégale `openai/v1` al final |
| `DEPLOYMENT_NAME` | Azure AI Foundry → **Models + endpoints** → columna **Name**. Es el nombre con el que desplegaste el modelo, que no siempre coincide con el nombre del modelo |

El `ENDPOINT_URL` **debe terminar en `/openai/v1`**: el agente usa ese formato.

### Opción B: OpenAI directo

```
LLM_PROVIDER=openai
OPENAI_API_KEY=pon_aqui_tu_clave
OPENAI_MODEL=gpt-4o-mini
```

### Opcional: personalizar el asistente

```
SYSTEM_PROMPT=Eres un asistente para asesores inmobiliarios de varias agencias. Usa las herramientas para buscar, comparar, evaluar precios, analizar rentabilidad y recomendar propiedades; no inventes datos. Cuando listes propiedades muestra el id, la agencia y el precio, en tabla, y responde en español, breve y claro.
```

> 🔒 **Nunca subas tu `.env` ni compartas tu clave.** Si una clave se filtra, regenérala en Azure.

## Ejecutar

Con el entorno activado:

```powershell
python app.py
```

Esto levanta los 4 servidores de agencias, el hub y la web. Abre **http://localhost:5000**. Para detener todo, pulsa `Ctrl+C`.

Puertos usados: `5000` (web), `8000` (hub) y `8101` a `8104` (agencias). Si alguno está ocupado, ciérralo antes de iniciar.

### Preguntas para probar

- "Busco un depto de 2 dormitorios en Cala Cala hasta 150000 USD"
- "Compara las propiedades 401, 101 y 402" (son de agencias distintas)
- "¿El precio de la propiedad 401 está caro o barato?"
- "¿En qué zonas conviene invertir para alquilar?"
- "Tengo un cliente con 150000 USD, mínimo 3 dormitorios, prefiere Queru Queru y le importa el parqueo. ¿Qué le recomiendas?"

Los ids dependen de la agencia: 101–108 (Andes Propiedades), 201–208 (Casa Segura), 301–307 (Urbano Bienes Raices) y 401–407 (Valle Verde Inmuebles).

## Estructura

| Archivo | Rol |
|---|---|
| `app.py`, `index.html` | App web: mapa, filtros y chat |
| `hub_server.py` | Hub MCP con las 11 tools |
| `agencias.py`, `agencia_server.py` | Configuración y servidor MCP de cada agencia |
| `inmobiliaria_server.py` | Datos de ejemplo y consultas que reutiliza el hub |
| `run_http.py` | Lanza un servidor MCP por HTTP |
| `agente_llm.py` | Cliente que conecta el LLM con las tools |
| `requirements.txt` | Dependencias |

Las bases `agencia_1.db` a `agencia_4.db` se crean solas la primera vez. Para volver a los datos originales, detén la app, bórralas y vuelve a ejecutar `python app.py`.

## Problemas comunes

| Síntoma | Solución |
|---|---|
| `Falta AZURE_OPENAI_API_KEY...` | No existe el `.env` o le faltan variables, o no está junto a `app.py` |
| Error 401 de Azure | La clave no corresponde a ese recurso |
| Error 404 de Azure | `DEPLOYMENT_NAME` distinto al nombre del despliegue en Azure |
| Falla `pip install` con `pydantic-core` | El entorno usa Python 3.14. Créalo con 3.12 |
| `Address already in use` | Hay otro programa en el puerto 5000, 8000 u 8101–8104 |
| El mapa sale en blanco | Revisa la conexión a internet |

## Limitaciones y siguientes pasos

- Los datos son de ejemplo; el siguiente paso es cargar catálogos reales de cada agencia.
- Las ubicaciones son aproximadas por zona; falta guardar latitud y longitud exactas.
- La cuota de crédito y la rentabilidad son estimaciones referenciales, no una oferta bancaria ni asesoría financiera.
- El recomendador debe validarse con asesores inmobiliarios en campo.
# casaHUB
