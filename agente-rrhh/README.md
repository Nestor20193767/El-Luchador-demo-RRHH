# Agente IA de RRHH — Servicio Independiente (Microsoft Foundry + SQL)

Módulo **100% desacoplado** de la plataforma principal de El Luchador (`backend/` y `frontend/`). Puede ejecutarse, probarse o desplegarse de forma independiente sin afectar el entregable del cliente.

## Características
- **Modelo recomendado:** `gpt-4.1-mini` en **Microsoft Foundry** (Pay-As-You-Go).
- **Tool SQL de solo lectura (`run_readonly_sql`):** bloquea `INSERT/UPDATE/DELETE/DROP/ALTER/EXEC`, limita a 100 filas y aplica RBAC (oculta salarios a supervisores si corresponde).
- **Memoria económica (\$0 extra):** tablas `agent_sessions` y `agent_messages` en la misma base de datos (**Azure SQL `db-luchador-rrhh`** en producción, o **SQLite local** para pruebas inmediatas).
- **Mini UI de pruebas integrada:** abre `http://127.0.0.1:8001` para chatear con el agente y ver el SQL exacto ejecutado.

## Cómo ejecutar en local
```powershell
cd agente-rrhh
Copy-Item .env.example .env
uv venv --python 3.11
uv pip install -r requirements.txt
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8001
```
Luego abre `http://127.0.0.1:8001` (UI de chat) o `http://127.0.0.1:8001/docs` (Swagger).
