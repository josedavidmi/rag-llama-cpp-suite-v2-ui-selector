# Suite local de IA con llama.cpp: chat, RAG y agente SQL

Este repositorio reúne **tres modos de aplicación** dentro del mismo proyecto:

- **chat**: conversación simple con el modelo local.
- **rag**: chatbot con recuperación de contexto desde una base de conocimiento.
- **agentia**: asistente que intenta traducir preguntas a SQL sobre un CSV y, si no puede, responde como chat normal.

El backend del modelo usa **llama.cpp** con su servidor HTTP en Docker, y la app web está hecha con **FastAPI**.

## 1. Qué incluye el proyecto

- `docker-compose.yml`: levanta `llama-server` y la aplicación web.
- `Dockerfile.app`: construye la app FastAPI.
- `app/main.py`: backend unificado con los tres modos.
- `app/static/`: interfaz web mínima.
- `docs/knowledge_base.txt`: base de conocimiento del modo RAG.
- `docs/system_prompt_*.txt`: prompts para los distintos modos.
- `data/facturas.csv`: dataset de ejemplo para el modo agente SQL.
- `models/`: carpeta donde debes colocar tu modelo GGUF.
- `scripts/`: scripts de arranque y parada para Windows y Linux.

## 2. Requisitos

### Windows
- Docker Desktop instalado y funcionando.
- PowerShell o terminal compatible.

### Linux
- Docker Engine y Docker Compose Plugin.
- Permisos para ejecutar `docker compose`.

## 3. Modelo recomendado

Para replicar lo que ya has probado, el modelo recomendado es:

- `Llama-3.2-3B-Instruct-Q4_K_M.gguf`

Debes colocarlo en la carpeta `models/`:

```text
models/
└── Llama-3.2-3B-Instruct-Q4_K_M.gguf
```

## 4. Primer arranque

### Paso 1. Clonar el repositorio

```bash
git clone <TU_REPO_GIT>
cd <TU_REPO_GIT>
```

### Paso 2. Crear el archivo `.env`

#### Linux

```bash
cp .env.example .env
```

#### Windows PowerShell

```powershell
Copy-Item .env.example .env
```

### Paso 3. Revisar `.env`

Contenido de ejemplo:

```env
APP_MODE=rag
MODEL_FILE=Llama-3.2-3B-Instruct-Q4_K_M.gguf
LLM_BASE_URL=http://llama-server:8080/v1
LLM_PORT=8080
APP_PORT=8000
LLAMA_CTX_SIZE=2048
TEMPERATURE=0.6
TOP_P=0.9
MAX_TOKENS=512
RAG_TOP_K=2
```

## 5. Levantar el proyecto

### Linux

```bash
docker compose up --build -d
```

### Windows PowerShell

```powershell
docker compose up --build -d
```

## 6. URLs útiles

- App web: `http://localhost:8000`
- Estado de la app: `http://localhost:8000/health`
- Modelos expuestos por llama.cpp: `http://localhost:8080/v1/models`

## 7. Cómo cambiar de modo

Todo el proyecto usa la misma app. Solo cambia el valor de `APP_MODE` en `.env`.

### Chat simple

```env
APP_MODE=chat
```

### RAG

```env
APP_MODE=rag
```

### Agente SQL

```env
APP_MODE=agentia
```

Después de cambiarlo:

```bash
docker compose up --build -d ai-app
```

## 8. Qué hace cada modo

### Modo `chat`
Envía directamente la conversación al modelo con un prompt base.

### Modo `rag`
1. Lee los textos de `docs/knowledge_base.txt`.
2. Los indexa en Chroma.
3. Recupera los fragmentos más relevantes para la pregunta.
4. Construye un contexto.
5. Envía la conversación enriquecida al modelo.

### Modo `agentia`
1. Intenta generar SQL con el LLM.
2. Si obtiene SQL válido, ejecuta la consulta sobre `data/facturas.csv` usando DuckDB.
3. Si no puede responder con los datos, cae al modo chat.

## 9. Cómo editar la base de conocimiento

Edita `docs/knowledge_base.txt`. Cada línea no vacía se trata como un documento independiente.

Ejemplo:

```text
En Lostsys ofrecemos desarrollo de aplicaciones corporativas.
En Lostsys impartimos formación en IA y DevOps.
En Lostsys desarrollamos tiendas online y eCommerce.
```

Tras modificarlo, reinicia la app:

```bash
docker compose up --build -d ai-app
```

## 10. Cómo editar el dataset SQL

El archivo de ejemplo está en:

```text
data/facturas.csv
```

Columnas esperadas:

- `fecha`
- `cliente`
- `pais`
- `importe`

Puedes sustituirlo por tus propios datos si mantienes la misma estructura o ajustas el prompt del agente.

## 11. Estructura del repositorio

```text
.
├── app/
│   ├── main.py
│   └── static/
│       ├── css/app.css
│       ├── js/app.js
│       └── index.html
├── data/
│   └── facturas.csv
├── docs/
│   ├── knowledge_base.txt
│   ├── system_prompt_agentia.txt
│   ├── system_prompt_chat.txt
│   └── system_prompt_rag.txt
├── models/
│   └── .gitkeep
├── scripts/
│   ├── start.ps1
│   ├── start.sh
│   ├── stop.ps1
│   └── stop.sh
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile.app
└── requirements.txt
```

## 12. Comandos rápidos

### Arrancar todo

```bash
docker compose up --build -d
```

### Parar todo

```bash
docker compose down
```

### Ver logs de la app

```bash
docker compose logs -f ai-app
```

### Ver logs del modelo

```bash
docker compose logs -f llama-server
```

### Reiniciar solo la app

```bash
docker compose up --build -d ai-app
```

## 13. Problemas frecuentes

### La web abre pero no responde
Comprueba:

```bash
docker compose logs -f llama-server
```

Y revisa que `http://localhost:8080/v1/models` responda.

### El modelo no carga
Verifica:

- nombre exacto del archivo en `models/`
- valor de `MODEL_FILE` en `.env`
- memoria RAM disponible

### El agente SQL devuelve `No`
Es intencionado si la pregunta no puede responderse con `facturas.csv` o si no está relacionada con Lostsys.

## 14. Qué subir a GitHub

Sube todo **excepto** el modelo `.gguf`.

No subas:

- `.env`
- archivos `.gguf`
- cachés locales

Sí debes subir:

- `models/.gitkeep`
- `docs/`
- `data/`
- `app/`
- `docker-compose.yml`
- `README.md`

## 15. Siguientes mejoras recomendadas

- Añadir selección de modo desde la propia interfaz web.
- Sustituir `knowledge_base.txt` por documentos PDF o Markdown.
- Guardar conversaciones en una base de datos.
- Añadir autenticación para uso multiusuario.


## Selector de modo en la interfaz (versión 2)

Esta versión ya no obliga a editar `.env` para cambiar entre **chat**, **rag** y **agentia**.

Cómo funciona:

- El backend expone `GET /config` con los modos disponibles.
- La interfaz web muestra un selector en la cabecera.
- Cada envío por WebSocket incluye `mode` y `messages`.
- El historial se guarda por separado para cada modo dentro del navegador.
- `APP_MODE` sigue existiendo en `.env`, pero ahora actúa solo como **modo por defecto** al abrir la aplicación.

Ejemplo de uso:

1. Abre `http://localhost:8000`.
2. Elige el modo en el selector superior derecho.
3. Escribe una consulta.
4. Cambia de modo y prueba otro flujo sin reiniciar la app.

### Modos

- **Chat simple**: conversación directa con el modelo.
- **RAG**: recupera contexto desde `docs/knowledge_base.txt` antes de responder.
- **Agente SQL**: intenta generar SQL para consultar `data/facturas.csv`.

### Compatibilidad hacia atrás

El backend sigue aceptando el formato anterior del WebSocket, que enviaba solo una lista de mensajes. En ese caso usa el modo por defecto configurado en `APP_MODE`.
