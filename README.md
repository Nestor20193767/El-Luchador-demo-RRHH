# El Luchador — Plataforma Web de Recursos Humanos (Etapa 1)

Aplicación web moderna de RRHH construida con **React + Vite + TypeScript + Tailwind CSS v4 + Framer Motion + Lucide + Recharts** y backend **FastAPI**, preparada para despliegue estático en **Azure Static Web Apps** y migración de datos desde Excel local hacia **Microsoft Fabric**.

## Requisitos previos para pruebas locales

- **Node.js** `>= 20` y `npm`
- **Python** `3.11+` (recomendado `uv` o `pip`)
- Archivo de datos `backend/data/sueldos.xlsx` (incluido para demo local)

## Configuración inicial (`.env`)

1. **Backend**:
   ```powershell
   cd backend
   Copy-Item .env.example .env
   ```
2. **Frontend**:
   ```powershell
   cd frontend
   Copy-Item .env.example .env
   ```
   *(En local `VITE_API_BASE_URL` puede quedar vacío porque Vite hace proxy automático a `http://127.0.0.1:8000`.)*

## Cómo levantar en local

### 1. Backend (FastAPI)
```powershell
cd backend
uv venv --python 3.11
uv pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe main:app --reload --host 127.0.0.1 --port 8000
```
- Health check: `http://127.0.0.1:8000/health`
- Documentación OpenAPI (Swagger): `http://127.0.0.1:8000/docs`

### 2. Frontend (React + Vite)
```powershell
cd frontend
npm install
npm run dev
```
- Aplicación web: `http://localhost:5173`

### 3. Build estático (Azure Static Web Apps)
```powershell
cd frontend
npm run build
```
Genera `frontend/dist/` junto con `staticwebapp.config.json` listo para desplegar en Azure Static Web Apps.

## Endpoints de Agentes IA (FastAPI)

- `GET /api/v1/agents/manifest` — Manifiesto de capacidades
- `GET /api/v1/agents/tools` — Esquema JSON Tool Calling (compatible con Azure AI Foundry / Copilot Studio / LangGraph / MCP)
- `GET /api/v1/agents/context` — Contexto estructurado (KPIs + alertas)
- `POST /api/v1/agents/tools/execute` — Ejecución auditada de herramientas
- `POST /api/v1/agents/query` — Gateway conversacional
