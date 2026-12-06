import uuid
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field

from .agent import ask_agent
from .config import FOUNDRY_DEPLOYMENT, FOUNDRY_ENDPOINT
from .db import get_session_messages, init_db_and_seed
from .sql_tool import SCHEMA_DESCRIPTION

app = FastAPI(
    title="El Luchador — Agente IA RRHH (Desacoplado)",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def startup_event():
    init_db_and_seed()


class ChatRequest(BaseModel):
    prompt: str = Field(..., min_length=2)
    session_id: str | None = None
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


@app.get("/health")
def health():
    return {
        "status": "ok",
        "foundry_configured": bool(FOUNDRY_ENDPOINT),
        "model": FOUNDRY_DEPLOYMENT,
    }


@app.get("/api/agent/schema")
def get_schema():
    return {"schema": SCHEMA_DESCRIPTION}


@app.get("/api/agent/sessions/{session_id}")
def get_history(session_id: str):
    return {"session_id": session_id, "messages": get_session_messages(session_id)}


@app.post("/api/agent/chat")
def chat(payload: ChatRequest):
    sid = payload.session_id or f"sess-{str(uuid.uuid4())[:8]}"
    return ask_agent(payload.prompt, session_id=sid, usuario=payload.usuario, rol=payload.rol)


@app.get("/", response_class=HTMLResponse)
def mini_chat_ui():
    return """<!doctype html>
<html lang="es">
<head>
  <meta charset="utf-8" />
  <title>Agente IA RRHH · El Luchador (Sandbox Independiente)</title>
  <style>
    body { font-family: system-ui, sans-serif; background: #090c14; color: #f8fafc; margin: 0; display: flex; justify-content: center; padding: 32px 16px; }
    .box { width: 100%; max-width: 760px; background: #111623; border: 1px solid #1f293d; border-radius: 16px; padding: 24px; }
    h1 { margin: 0 0 6px; font-size: 20px; }
    .sub { color: #94a3b8; font-size: 13px; margin-bottom: 18px; }
    #log { min-height: 260px; max-height: 420px; overflow-y: auto; display: flex; flex-direction: column; gap: 12px; margin-bottom: 16px; }
    .msg { padding: 12px 14px; border-radius: 12px; font-size: 14px; white-space: pre-wrap; }
    .user { background: #2563eb; align-self: flex-end; max-width: 80%; }
    .bot { background: #171e2e; border: 1px solid #263147; align-self: flex-start; max-width: 92%; }
    .sql { margin-top: 8px; padding: 8px 10px; background: #090c14; border-radius: 8px; font-family: monospace; font-size: 11px; color: #60a5fa; }
    form { display: flex; gap: 8px; }
    input { flex: 1; padding: 10px 14px; border-radius: 10px; border: 1px solid #2b354c; background: #090c14; color: #fff; font-size: 14px; }
    button { padding: 10px 18px; border-radius: 10px; border: 0; background: #2563eb; color: #fff; font-weight: 600; cursor: pointer; }
  </style>
</head>
<body>
  <div class="box">
    <h1>Agente IA RRHH · Servicio Independiente</h1>
    <div class="sub">Microsoft Foundry (gpt-4.1-mini) + Tool SQL Solo Lectura + Memoria SQL</div>
    <div id="log"></div>
    <form id="f">
      <input id="q" placeholder="Ej: ¿Cuántos empleados y cuánta masa salarial hay por sucursal?" required />
      <button type="submit">Enviar</button>
    </form>
  </div>
  <script>
    const sid = 'sess-' + Math.random().toString(36).slice(2, 10);
    const log = document.getElementById('log');
    document.getElementById('f').onsubmit = async (e) => {
      e.preventDefault();
      const input = document.getElementById('q');
      const prompt = input.value.trim();
      if (!prompt) return;
      input.value = '';
      log.innerHTML += `<div class="msg user">${prompt}</div>`;
      const res = await fetch('/api/agent/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ prompt, session_id: sid })
      }).then(r => r.json());
      const sqlHtml = res.sql_ejecutado ? `<div class="sql">SQL: ${res.sql_ejecutado}</div>` : '';
      log.innerHTML += `<div class="msg bot">${res.answer}${sqlHtml}</div>`;
      log.scrollTop = log.scrollHeight;
    };
  </script>
</body>
</html>"""
