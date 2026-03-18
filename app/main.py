import json
import os
from pathlib import Path
from typing import List, Tuple

import chromadb
import duckdb
import uvicorn
from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from openai import AsyncOpenAI
from websockets.exceptions import ConnectionClosed

BASE_DIR = Path(__file__).resolve().parent.parent
DOCS_DIR = BASE_DIR / "docs"
DATA_DIR = BASE_DIR / "data"
STATIC_DIR = Path(__file__).resolve().parent / "static"

DEFAULT_MODE = os.getenv("APP_MODE", "rag").strip().lower()
MODEL = os.getenv("MODEL_FILE", "Llama-3.2-3B-Instruct-Q4_K_M.gguf")
LLM_BASE_URL = os.getenv("LLM_BASE_URL", "http://127.0.0.1:8080/v1")
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.6"))
TOP_P = float(os.getenv("TOP_P", "0.9"))
MAX_TOKENS = int(os.getenv("MAX_TOKENS", "512"))
RAG_TOP_K = int(os.getenv("RAG_TOP_K", "2"))
VALID_MODES = {"chat", "rag", "agentia"}
MODE_LABELS = {
    "chat": "Chat simple",
    "rag": "RAG",
    "agentia": "Agente SQL",
}
MODE_DESCRIPTIONS = {
    "chat": "Conversación general usando solo el modelo.",
    "rag": "Busca contexto en la base de conocimiento antes de responder.",
    "agentia": "Intenta traducir la pregunta a SQL sobre el CSV de facturas.",
}

app = FastAPI(title="RAG + llama.cpp suite")
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

client = AsyncOpenAI(base_url=LLM_BASE_URL, api_key="not-needed")
chroma_client = chromadb.Client()
collection = chroma_client.get_or_create_collection("all-my-documents")


def read_text_file(path: Path, fallback: str) -> str:
    if path.exists():
        return path.read_text(encoding="utf-8").strip()
    return fallback


def load_knowledge_base() -> List[str]:
    kb_path = DOCS_DIR / "knowledge_base.txt"
    if not kb_path.exists():
        return []
    return [line.strip() for line in kb_path.read_text(encoding="utf-8").splitlines() if line.strip()]


def refresh_collection() -> None:
    docs = load_knowledge_base()
    existing = collection.get()
    ids = existing.get("ids", []) if existing else []
    if ids:
        collection.delete(ids=ids)
    if docs:
        collection.add(documents=docs, ids=[f"doc_{i}" for i in range(len(docs))])


refresh_collection()

SYSTEM_PROMPTS = {
    "chat": read_text_file(DOCS_DIR / "system_prompt_chat.txt", "Eres un asistente útil y claro."),
    "rag": read_text_file(DOCS_DIR / "system_prompt_rag.txt", "Usa solo el contexto proporcionado."),
    "agentia": read_text_file(DOCS_DIR / "system_prompt_agentia.txt", "Responde solo SQL o 'No'."),
}


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return RedirectResponse("/static/index.html")


@app.get("/health")
async def health():
    return {
        "status": "ok",
        "default_mode": DEFAULT_MODE,
        "model": MODEL,
        "llm_base_url": LLM_BASE_URL,
        "available_modes": sorted(list(VALID_MODES)),
    }


@app.get("/config")
async def config():
    return {
        "default_mode": DEFAULT_MODE,
        "model": MODEL,
        "available_modes": [
            {"id": mode, "label": MODE_LABELS[mode], "description": MODE_DESCRIPTIONS[mode]}
            for mode in ["chat", "rag", "agentia"]
        ],
    }


@app.websocket("/init")
async def init(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_json()
            mode, messages = parse_payload(data)
            await websocket.send_json({"action": "init_system_response", "mode": mode})
            await process_messages(mode, messages, websocket)
            await websocket.send_json({"action": "finish_system_response", "mode": mode})
    except (WebSocketDisconnect, ConnectionClosed):
        print("Conexión cerrada")


def parse_payload(data) -> Tuple[str, List[dict]]:
    if isinstance(data, list):
        return DEFAULT_MODE, data

    if isinstance(data, dict):
        mode = str(data.get("mode", DEFAULT_MODE)).strip().lower()
        if mode not in VALID_MODES:
            mode = DEFAULT_MODE
        messages = data.get("messages", [])
        if not isinstance(messages, list):
            messages = []
        return mode, messages

    return DEFAULT_MODE, []


async def process_messages(mode: str, messages: List[dict], websocket: WebSocket):
    if not messages:
        await websocket.send_json({
            "action": "append_system_response",
            "content": "No se recibió ningún mensaje.",
        })
        return

    if mode == "chat":
        await run_chat(messages, websocket)
    elif mode == "rag":
        await run_rag(messages, websocket)
    elif mode == "agentia":
        await run_agentia(messages, websocket)
    else:
        await websocket.send_json({
            "action": "append_system_response",
            "content": f"Modo no válido: {mode}. Usa chat, rag o agentia.",
        })


async def stream_completion(messages: List[dict], websocket: WebSocket):
    response = await client.chat.completions.create(
        model=MODEL,
        messages=messages,
        top_p=TOP_P,
        temperature=TEMPERATURE,
        max_tokens=MAX_TOKENS,
        stream=True,
    )

    async for chunk in response:
        if not chunk.choices or not chunk.choices[0].delta or not chunk.choices[0].delta.content:
            continue
        await websocket.send_json({
            "action": "append_system_response",
            "content": chunk.choices[0].delta.content,
        })


async def run_chat(messages: List[dict], websocket: WebSocket):
    payload = [{"role": "system", "content": SYSTEM_PROMPTS["chat"]}] + messages
    await stream_completion(payload, websocket)


async def run_rag(messages: List[dict], websocket: WebSocket):
    question = messages[-1]["content"]
    results = collection.query(query_texts=[question], n_results=RAG_TOP_K)
    retrieved = results["documents"][0] if results and results.get("documents") else []
    context = json.dumps(retrieved, ensure_ascii=False)
    payload = [{
        "role": "system",
        "content": SYSTEM_PROMPTS["rag"] + "\n\nContexto recuperado: " + context,
    }] + messages
    print(json.dumps(payload, indent=2, ensure_ascii=False))
    await stream_completion(payload, websocket)


async def run_agentia(messages: List[dict], websocket: WebSocket):
    user_message = messages[-1]["content"]
    planner_messages = [
        {"role": "system", "content": SYSTEM_PROMPTS["agentia"]},
        {"role": "user", "content": user_message},
    ]
    plan_response = await client.chat.completions.create(
        model=MODEL,
        messages=planner_messages,
        top_p=TOP_P,
        temperature=0.2,
        max_tokens=200,
        stream=False,
    )
    sql = plan_response.choices[0].message.content or "No"
    sql = clean_sql(sql)
    print("SQL generado:", sql)

    if not sql.startswith("No"):
        await websocket.send_json({"action": "append_system_response", "content": sql})
        result = execute_query(sql)
        await websocket.send_json({
            "action": "append_system_response",
            "content": f"\n\n<b>Resultado:</b> {result}",
        })
        return

    payload = [{"role": "system", "content": SYSTEM_PROMPTS["chat"]}] + messages
    await stream_completion(payload, websocket)


def execute_query(sql: str) -> str:
    csv_path = str((DATA_DIR / "facturas.csv").resolve()).replace("\\", "/")
    safe_sql = sql.replace("FROM facturas", f"FROM read_csv_auto('{csv_path}')")
    safe_sql = safe_sql.replace("fecha", "CAST(fecha AS VARCHAR)")
    return str(duckdb.sql(safe_sql).fetchall())


def clean_sql(sql: str) -> str:
    sql = sql.strip()
    for marker in ["<|end_of_text|>", "</think>"]:
        if marker in sql:
            sql = sql.split(marker, 1)[1].strip()
    if sql.startswith("```sql"):
        sql = sql[6:]
    if sql.startswith("```"):
        sql = sql[3:]
    if sql.endswith("```"):
        sql = sql[:-3]
    return sql.strip()


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
