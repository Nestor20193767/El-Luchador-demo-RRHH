import json
from typing import Any
from openai import AzureOpenAI

from .config import FOUNDRY_API_KEY, FOUNDRY_API_VERSION, FOUNDRY_DEPLOYMENT, FOUNDRY_ENDPOINT
from .db import ensure_session, get_session_messages, save_message
from .sql_tool import SCHEMA_DESCRIPTION, run_readonly_sql

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "run_readonly_sql",
            "description": "Ejecuta una consulta SQL de solo lectura (SELECT) sobre la base de RRHH de El Luchador para responder preguntas de KPIs, empleados, sucursales, horarios y salarios.",
            "parameters": {
                "type": "object",
                "properties": {
                    "sql_query": {
                        "type": "string",
                        "description": "Consulta SQL válida de solo lectura (solo SELECT).",
                    }
                },
                "required": ["sql_query"],
            },
        },
    }
]


def _local_fallback(prompt: str, user_role: str) -> tuple[str, str]:
    """Modo demo local sin costo de tokens cuando aún no se configura FOUNDRY_API_KEY."""
    p = prompt.lower()
    if any(k in p for k in ["masa", "sueldo", "salario", "costo"]) and user_role != "Supervisor de Área":
        sql = "SELECT local, COUNT(*) AS empleados, ROUND(SUM(mensual_ars), 2) AS masa_mensual_ars FROM empleados GROUP BY local ORDER BY empleados DESC"
        res = run_readonly_sql(sql, user_role=user_role)
        lines = [f"- {r['local']}: {r['empleados']} empleados (ARS {r['masa_mensual_ars']:,.0f}/mes)" for r in res["rows"]]
        return "Resumen de dotación y masa salarial por sucursal:\n" + "\n".join(lines), sql
    if any(k in p for k in ["unidad", "carnic", "verdul", "caja"]):
        sql = "SELECT unidad_negocio, COUNT(*) AS empleados FROM empleados GROUP BY unidad_negocio ORDER BY empleados DESC"
        res = run_readonly_sql(sql, user_role=user_role)
        lines = [f"- {r['unidad_negocio']}: {r['empleados']} empleados" for r in res["rows"]]
        return "Distribución por unidad de negocio:\n" + "\n".join(lines), sql
    sql = "SELECT local, razon_social, COUNT(*) AS empleados FROM empleados GROUP BY local, razon_social ORDER BY empleados DESC"
    res = run_readonly_sql(sql, user_role=user_role)
    total = sum(r["empleados"] for r in res["rows"])
    lines = [f"- {r['local']} ({r['razon_social']}): {r['empleados']} empleados" for r in res["rows"]]
    return (
        f"Total de dotación activa: {total} empleados.\n"
        + "\n".join(lines)
        + "\n\n(Modo local activo: configura FOUNDRY_ENDPOINT y FOUNDRY_API_KEY en .env para habilitar gpt-4.1-mini).",
        sql,
    )


def ask_agent(prompt: str, session_id: str, usuario: str, rol: str) -> dict[str, Any]:
    ensure_session(session_id, usuario=usuario, rol=rol)
    history = get_session_messages(session_id, limit=8)
    save_message(session_id, "user", prompt)

    if not FOUNDRY_ENDPOINT or not FOUNDRY_API_KEY:
        answer, executed_sql = _local_fallback(prompt, user_role=rol)
        save_message(session_id, "assistant", answer, sql_ejecutado=executed_sql)
        return {
            "session_id": session_id,
            "mode": "local_sql_fallback",
            "model": FOUNDRY_DEPLOYMENT,
            "answer": answer,
            "sql_ejecutado": executed_sql,
        }

    client = AzureOpenAI(
        azure_endpoint=FOUNDRY_ENDPOINT,
        api_key=FOUNDRY_API_KEY,
        api_version=FOUNDRY_API_VERSION,
    )

    system_msg = (
        "Eres Lucha, el asistente inteligente de CONSULTA de RRHH de El Luchador. Responde en español de forma clara y precisa.\n"
        "REGLAS ESTRICTAS:\n"
        "1. SOLO LECTURA: Nunca ofrezcas enviar correos, WhatsApp, resolver alertas ni modificar datos.\n"
        "2. CERO DATOS FICTICIOS: Usa únicamente los datos reales devueltos por run_readonly_sql.\n"
        "3. CERO CÁLCULOS MENTALES: Toda suma, conteo o promedio debe calcularse en SQL (SUM, COUNT, AVG, ROUND).\n"
        f"Rol actual del usuario: {rol}.\n\n{SCHEMA_DESCRIPTION}"
    )

    messages: list[dict[str, Any]] = [{"role": "system", "content": system_msg}]
    for h in history:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": prompt})

    executed_sql: str | None = None
    for _ in range(3):
        resp = client.chat.completions.create(
            model=FOUNDRY_DEPLOYMENT,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            temperature=0.1,
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            answer = msg.content or "No pude generar una respuesta."
            save_message(session_id, "assistant", answer, sql_ejecutado=executed_sql)
            return {
                "session_id": session_id,
                "mode": "microsoft_foundry",
                "model": FOUNDRY_DEPLOYMENT,
                "answer": answer,
                "sql_ejecutado": executed_sql,
            }

        messages.append(msg.model_dump())
        for tc in msg.tool_calls:
            args = json.loads(tc.function.arguments or "{}")
            sql_q = args.get("sql_query", "")
            try:
                tool_res = run_readonly_sql(sql_q, user_role=rol)
                executed_sql = tool_res["sql"]
            except Exception as exc:
                tool_res = {"error": str(exc)}
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(tool_res, ensure_ascii=False),
                }
            )

    answer = "Alcanzado el límite de pasos de consulta SQL."
    save_message(session_id, "assistant", answer, sql_ejecutado=executed_sql)
    return {
        "session_id": session_id,
        "mode": "microsoft_foundry",
        "model": FOUNDRY_DEPLOYMENT,
        "answer": answer,
        "sql_ejecutado": executed_sql,
    }
