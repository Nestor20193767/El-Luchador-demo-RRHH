from datetime import date
import os
import re
import sqlite3
from typing import Any
import urllib.request
import json
from fastapi import APIRouter, HTTPException

from app.lct import hoy_ar, norm
from app.models import AgentQueryRequest, AgentToolCallRequest
from app.routers import rrhh

router = APIRouter(prefix="/api/v1/agents", tags=["Agentes IA"])

AGENT_SERVICE_URL = os.getenv("AGENT_SERVICE_URL", "").rstrip("/")
FOUNDRY_ENDPOINT = os.getenv("FOUNDRY_ENDPOINT", "").strip()
FOUNDRY_API_KEY = os.getenv("FOUNDRY_API_KEY", "").strip()
FOUNDRY_API_VERSION = os.getenv("FOUNDRY_API_VERSION", "2024-12-01-preview").strip()
FOUNDRY_DEPLOYMENT = os.getenv("FOUNDRY_DEPLOYMENT", "gpt-4.1-mini").strip()

# Control de licencia / prueba de Lucha en backend
LUCHA_TRIAL_UNTIL = os.getenv("LUCHA_TRIAL_UNTIL", "2026-12-31").strip()
LUCHA_LICENSE_ACTIVE = os.getenv("LUCHA_LICENSE_ACTIVE", "false").strip().lower() in ("1", "true", "yes")
LUCHA_LOCKED_MESSAGE = "¡Si te gustó interactuar con Lucha, contáctate con el equipo para adquirirla!"


def get_lucha_license_status() -> dict[str, Any]:
    if LUCHA_LICENSE_ACTIVE:
        return {
            "active": True,
            "expired": False,
            "licensed": True,
            "trial_until": None,
            "days_remaining": None,
            "message": "Licencia completa activa.",
        }
    try:
        until = date.fromisoformat(LUCHA_TRIAL_UNTIL)
    except Exception:
        until = date(2026, 12, 31)
    hoy = hoy_ar()
    days_left = (until - hoy).days
    expired = hoy > until
    return {
        "active": not expired,
        "expired": expired,
        "licensed": False,
        "trial_until": until.isoformat(),
        "days_remaining": max(0, days_left),
        "message": LUCHA_LOCKED_MESSAGE if expired else f"Período de prueba activo hasta el {until.strftime('%d/%m/%Y')}.",
    }

_FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|EXEC|EXECUTE|MERGE|GRANT|REVOKE|PRAGMA|ATTACH)\b",
    re.IGNORECASE,
)


def _run_in_memory_readonly_sql(sql_query: str, user_role: str) -> dict[str, Any]:
    q = sql_query.strip().rstrip(";").strip()
    if not q or ";" in q or not re.match(r"^(SELECT|WITH)\b", q, re.IGNORECASE) or _FORBIDDEN_SQL.search(q):
        raise ValueError("Solo se permiten consultas SELECT de solo lectura.")
    if user_role == "Supervisor de Área" and "mensual_ars" in q.lower():
        raise ValueError("Acceso denegado: Supervisor de Área no puede consultar columnas salariales.")

    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()
    cur.execute(
        """CREATE TABLE empleados (
            id TEXT, nombre TEXT, dni TEXT, razon_social TEXT, local TEXT,
            unidad_negocio TEXT, rol TEXT, fecha_ingreso TEXT, antiguedad_anios INTEGER,
            dias_vacaciones_lct INTEGER, jornada_horaria TEXT, dias_laborables TEXT,
            mensual_ars REAL, estado_laboral TEXT
        )"""
    )
    for e in rrhh.get_all_employees():
        cur.execute(
            "INSERT INTO empleados VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                e["id"], e["nombre"], e["dni"], e["razon_social"], e["local"],
                e["unidad_negocio"], e["rol"], e["fecha_ingreso"], e["antiguedad_anios"],
                e["dias_vacaciones_lct"], e["jornada_horaria"], e["dias_laborables"],
                e["mensual_ars"], e["estado_laboral"],
            ),
        )
    # Cargar también libretas_sanitarias y ausentismo_eventos para que Lucha responda con datos reales
    cur.execute(
        "CREATE TABLE libretas_sanitarias (employee_id TEXT, nombre TEXT, razon_social TEXT, local TEXT, unidad_negocio TEXT, fecha_emision TEXT, fecha_vencimiento TEXT)"
    )
    cur.execute(
        "CREATE TABLE ausentismo_eventos (employee_id TEXT, nombre TEXT, razon_social TEXT, local TEXT, unidad_negocio TEXT, tipo TEXT, mes TEXT, dias INTEGER, horas_estimadas REAL)"
    )
    try:
        from app.database import AusentismoEventoSQL, LibretaSanitariaSQL, SessionLocal

        db = SessionLocal()
        try:
            for lib in db.query(LibretaSanitariaSQL).all():
                cur.execute(
                    "INSERT INTO libretas_sanitarias VALUES (?,?,?,?,?,?,?)",
                    (lib.employee_id, lib.nombre, lib.razon_social, lib.local, lib.unidad_negocio, lib.fecha_emision, lib.fecha_vencimiento),
                )
            for aus in db.query(AusentismoEventoSQL).all():
                cur.execute(
                    "INSERT INTO ausentismo_eventos VALUES (?,?,?,?,?,?,?,?,?)",
                    (aus.employee_id, aus.nombre, aus.razon_social, aus.local, aus.unidad_negocio, aus.tipo, aus.mes, aus.dias, aus.horas_estimadas),
                )
        finally:
            db.close()
    except Exception:
        pass

    cur.execute(q)
    cols = [d[0] for d in cur.description] if cur.description else []
    rows = [dict(zip(cols, r)) for r in cur.fetchmany(100)]
    conn.close()
    return {"sql": q, "columns": cols, "row_count": len(rows), "rows": rows}


def _query_foundry_direct(prompt: str, user_role: str) -> dict[str, Any]:
    from openai import AzureOpenAI

    client = AzureOpenAI(
        azure_endpoint=FOUNDRY_ENDPOINT,
        api_key=FOUNDRY_API_KEY,
        api_version=FOUNDRY_API_VERSION,
    )
    tools = [
        {
            "type": "function",
            "function": {
                "name": "run_readonly_sql",
                "description": "Ejecuta un SELECT de solo lectura sobre las tablas: empleados (id, nombre, dni, razon_social, local, unidad_negocio, rol, fecha_ingreso, antiguedad_anios, dias_vacaciones_lct, jornada_horaria, dias_laborables, mensual_ars, estado_laboral), libretas_sanitarias (employee_id, nombre, razon_social, local, unidad_negocio, fecha_emision, fecha_vencimiento) y ausentismo_eventos (employee_id, nombre, razon_social, local, unidad_negocio, tipo, mes, dias, horas_estimadas).",
                "parameters": {
                    "type": "object",
                    "properties": {"sql_query": {"type": "string"}},
                    "required": ["sql_query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "render_visual_report",
                "description": "Genera tarjetas KPI interactivas y/o un gráfico de barras dentro del chat para mostrar visualmente resultados de costos, salarios, dotación por sucursal o unidad de negocio.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Título del gráfico o panel visual"},
                        "cards": {
                            "type": "array",
                            "description": "Tarjetas KPI resumidas (máx 4)",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "label": {"type": "string"},
                                    "value": {"type": "string"},
                                    "subtitle": {"type": "string"},
                                },
                                "required": ["label", "value"],
                            },
                        },
                        "chart_data": {
                            "type": "array",
                            "description": "Datos para gráfico de barras interactivo",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "value": {"type": "number"},
                                },
                                "required": ["name", "value"],
                            },
                        },
                        "value_label": {"type": "string", "description": "Nombre de la métrica (ej. Empleados o ARS)"},
                    },
                    "required": ["title"],
                },
            },
        },
        *[
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in AGENT_TOOLS
            if t["name"] != "run_readonly_sql"
        ],
    ]
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "Eres Lucha, el asistente inteligente de CONSULTA de RRHH de El Luchador. Responde en español de forma clara, cercana y ejecutiva.\n"
                "REGLAS ESTRICTAS DE ROBUSTEZ (NUNCA ROMPER):\n"
                "1. SOLO LECTURA: Solo puedes consultar, analizar y graficar datos. NO puedes enviar correos, enviar WhatsApp, resolver alertas, aprobar/rechazar solicitudes ni modificar legajos o turnos. "
                "NUNCA ofrezcas hacer esas acciones ni preguntes '¿quieres que envíe recordatorios o gestione la alerta?'. Si el usuario pide ejecutar una acción, indícale amablemente en qué pestaña de la plataforma hacerlo (Alertas & WhatsApp, Solicitudes, Legajos Digitales o Turnos & Feriados).\n"
                "2. CERO DATOS FICTICIOS: Usa ÚNICAMENTE los datos reales devueltos por las herramientas. Si un dato figura como 'Sin registrar' o vacío, dilo explícitamente y nunca inventes cifras, nombres ni fechas.\n"
                "3. CERO CÁLCULOS MENTALES: Nunca sumes, promedies ni calcules totales por tu cuenta. Toda suma, conteo, promedio o porcentaje DEBE calcularse mediante SQL (SUM, COUNT, AVG, ROUND en run_readonly_sql) o leerse directamente del resultado de get_rrhh_kpis.\n"
                "4. VISUALIZACIÓN: Cuando respondas comparaciones numéricas de costos, salarios, sucursales o dotación, invoca render_visual_report usando exactamente los valores calculados por las herramientas.\n"
                "Rol del usuario: " + user_role
            ),
        },
        {"role": "user", "content": prompt},
    ]
    executed_sql = None
    visual_payload = None
    used_tools: list[str] = []
    for _ in range(5):
        resp = client.chat.completions.create(
            model=FOUNDRY_DEPLOYMENT,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.1,
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return {
                "answer": msg.content or "Sin respuesta.",
                "tools_used": list(dict.fromkeys(used_tools)),
                "sql_ejecutado": executed_sql,
                "visual": visual_payload,
                "mode": "microsoft_foundry",
                "model": FOUNDRY_DEPLOYMENT,
                "ready_for_llm": True,
            }
        messages.append(msg.model_dump())
        for tc in msg.tool_calls:
            fname = tc.function.name
            used_tools.append(fname)
            args = json.loads(tc.function.arguments or "{}")
            try:
                if fname == "render_visual_report":
                    visual_payload = {
                        "title": args.get("title", "Resumen Visual"),
                        "cards": args.get("cards", []),
                        "chart_data": args.get("chart_data", []),
                        "value_label": args.get("value_label", "Valor"),
                    }
                    res = {"status": "ok", "rendered": True}
                elif fname == "run_readonly_sql":
                    res = _run_in_memory_readonly_sql(args.get("sql_query", ""), user_role=user_role)
                    executed_sql = res["sql"]
                elif fname == "get_rrhh_kpis":
                    res = rrhh.get_kpis(
                        razon_social=args.get("razon_social"),
                        local=args.get("local"),
                        unidad=args.get("unidad"),
                    )
                elif fname == "search_employees":
                    res = rrhh.list_employees(
                        search=args.get("search"),
                        local=args.get("local"),
                        unidad=args.get("unidad"),
                    )
                elif fname == "get_pending_alerts":
                    res = rrhh.list_alerts(local=args.get("local"))
                elif fname == "get_vacation_balances":
                    v = rrhh.list_vacations(local=args.get("local"))
                    res = {"solicitudes": v["solicitudes"][:15], "saldos": v["saldos"][:20]}
                else:
                    res = {"error": f"Herramienta desconocida: {fname}"}
            except Exception as exc:
                res = {"error": str(exc)}
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(res, ensure_ascii=False)})
    return {"answer": "Límite de consultas alcanzado.", "tools_used": list(dict.fromkeys(used_tools)), "sql_ejecutado": executed_sql, "ready_for_llm": True}

AGENT_TOOLS = [
    {
        "name": "run_readonly_sql",
        "description": "Ejecuta consultas SQL de solo lectura (SELECT) sobre la tabla de empleados para responder preguntas abiertas de dotación, roles, horarios y sueldos.",
        "parameters": {
            "type": "object",
            "properties": {"sql_query": {"type": "string"}},
            "required": ["sql_query"],
        },
    },
    {
        "name": "get_rrhh_kpis",
        "description": "Obtiene KPIs consolidados de RRHH (headcount, masa salarial, costo laboral, SAC, alertas) con filtros opcionales por razón social, sucursal o unidad.",
        "parameters": {
            "type": "object",
            "properties": {
                "razon_social": {"type": "string", "description": "Misión | Il Comendatori"},
                "local": {"type": "string", "description": "Entrada | Ruta 26 | Colectora | Savio"},
                "unidad": {"type": "string", "description": "Carnicería, Verdulería, Cajas / Facturación, etc."},
            },
        },
    },
    {
        "name": "search_employees",
        "description": "Busca empleados en el legajo digital por nombre, DNI, rol, sucursal o unidad de negocio.",
        "parameters": {
            "type": "object",
            "properties": {
                "search": {"type": "string"},
                "local": {"type": "string"},
                "unidad": {"type": "string"},
            },
        },
    },
    {
        "name": "get_pending_alerts",
        "description": "Lista alertas activas de RRHH (vacaciones pendientes, anticipos >30%, cobertura ART, domicilios).",
        "parameters": {
            "type": "object",
            "properties": {
                "local": {"type": "string"},
            },
        },
    },
    {
        "name": "get_vacation_balances",
        "description": "Consulta días de vacaciones LCT (Ley 20.744), días tomados, saldos disponibles y plus vacacional estimado.",
        "parameters": {
            "type": "object",
            "properties": {
                "local": {"type": "string"},
            },
        },
    },
]


@router.get("/status")
def get_agent_status():
    """Devuelve si Lucha está activa, en período de prueba o bloqueada por vencimiento."""
    return get_lucha_license_status()


@router.get("/manifest")
def get_agent_manifest():
    """Manifiesto de capacidades para conectar agentes externos (Azure AI Foundry, Copilot Studio, LangGraph, MCP)."""
    return {
        "agent_platform": "El Luchador RRHH Agent Gateway",
        "version": "1.0.0",
        "protocol": "REST + JSON Tool Calling (MCP-compatible schema)",
        "data_source": rrhh.repo.source_name,
        "future_target": "Microsoft Fabric Lakehouse / SQL Endpoint",
        "endpoints": {
            "manifest": "/api/v1/agents/manifest",
            "tools": "/api/v1/agents/tools",
            "execute_tool": "/api/v1/agents/tools/execute",
            "context": "/api/v1/agents/context",
            "query": "/api/v1/agents/query",
        },
        "tools_count": len(AGENT_TOOLS),
    }


@router.get("/tools")
def list_agent_tools():
    return {"tools": AGENT_TOOLS}


@router.get("/context")
def get_agent_context():
    """Snapshot estructurado de contexto para inyectar en el system prompt de un Agente IA."""
    kpis = rrhh.get_kpis()
    alerts = rrhh.list_alerts()
    return {
        "organization": "El Luchador",
        "module": "Recursos Humanos (Etapa 1)",
        "data_source": rrhh.repo.source_name,
        "kpis": kpis,
        "active_alerts_count": alerts["total"],
        "recent_alerts": alerts["items"][:10],
    }


@router.post("/tools/execute")
def execute_agent_tool(payload: AgentToolCallRequest):
    name = payload.tool_name
    args = payload.arguments or {}

    if name == "get_rrhh_kpis":
        result = rrhh.get_kpis(
            razon_social=args.get("razon_social"),
            local=args.get("local"),
            unidad=args.get("unidad"),
        )
    elif name == "search_employees":
        result = rrhh.list_employees(
            search=args.get("search"),
            local=args.get("local"),
            unidad=args.get("unidad"),
        )
    elif name == "get_pending_alerts":
        result = rrhh.list_alerts(local=args.get("local"))
    elif name == "get_vacation_balances":
        result = rrhh.list_vacations(local=args.get("local"))
    else:
        raise HTTPException(status_code=404, detail=f"Herramienta '{name}' no registrada.")

    rrhh.store.add_audit(
        usuario=payload.agent_id,
        rol="Agente IA",
        accion=f"AGENT_TOOL:{name}",
        entidad="AgentGateway",
        detalle=f"Ejecución de herramienta {name} con args={args}",
    )
    return {"tool": name, "status": "ok", "result": result}


@router.post("/query")
def query_agent_gateway(payload: AgentQueryRequest):
    """
    Endpoint de consulta conversacional.
    Valida primero la vigencia de la prueba/licencia de Lucha en backend.
    """
    status = get_lucha_license_status()
    if status["expired"]:
        return {
            "locked": True,
            "answer": LUCHA_LOCKED_MESSAGE,
            "tools_used": [],
            "trial_until": status["trial_until"],
            "ready_for_llm": False,
        }

    if FOUNDRY_ENDPOINT and FOUNDRY_API_KEY:
        res = _query_foundry_direct(payload.prompt, user_role=payload.role)
        rrhh.store.add_audit(
            usuario="AgentGateway",
            rol=payload.role,
            accion="AGENT_FOUNDRY_SQL",
            entidad="MicrosoftFoundry",
            detalle=f"Prompt: '{payload.prompt[:70]}' | SQL: {str(res.get('sql_ejecutado') or '')[:80]}",
        )
        return res

    if AGENT_SERVICE_URL:
        try:
            body = json.dumps(
                {
                    "prompt": payload.prompt,
                    "session_id": payload.session_id,
                    "usuario": "Usuario Web",
                    "rol": payload.role,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{AGENT_SERVICE_URL}/api/agent/chat",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                agent_res = json.loads(resp.read().decode("utf-8"))
                rrhh.store.add_audit(
                    usuario="AgentGateway",
                    rol=payload.role,
                    accion="AGENT_FOUNDRY_QUERY",
                    entidad="agente-rrhh",
                    detalle=f"Prompt: '{payload.prompt[:80]}' | SQL: {str(agent_res.get('sql_ejecutado') or '')[:80]}",
                )
                return {
                    "answer": agent_res.get("answer", ""),
                    "tools_used": ["run_readonly_sql"] if agent_res.get("sql_ejecutado") else [],
                    "sql_ejecutado": agent_res.get("sql_ejecutado"),
                    "mode": agent_res.get("mode"),
                    "model": agent_res.get("model"),
                    "session_id": agent_res.get("session_id"),
                    "ready_for_llm": True,
                }
        except Exception:
            pass

    q = norm(payload.prompt)
    filters = payload.filters or {}
    local = filters.get("local")
    razon = filters.get("razon_social")

    tools_used: list[str] = []
    data: dict[str, Any] = {}

    if any(k in q for k in ["alerta", "pendiente", "whatsapp", "art", "domicilio"]):
        tools_used.append("get_pending_alerts")
        alerts = rrhh.list_alerts(local=local)
        data = alerts
        answer = (
            f"Hay {alerts['total']} alertas activas"
            + (f" en {local}" if local else " en toda la organización")
            + ". Puedes gestionarlas o enviar notificación WhatsApp desde el Centro de Alertas."
        )
    elif any(k in q for k in ["vacacion", "lct", "licencia", "plus"]):
        tools_used.append("get_vacation_balances")
        vacs = rrhh.list_vacations(local=local)
        data = {"solicitudes_count": len(vacs["solicitudes"]), "saldos_sample": vacs["saldos"][:5]}
        answer = (
            f"Se registran {len(vacs['solicitudes'])} solicitudes de vacaciones/licencias "
            f"y {len(vacs['saldos'])} legajos evaluados bajo la escala LCT (Ley 20.744)."
        )
    elif any(k in q for k in ["masa", "sueldo", "salario", "costo", "aguinaldo", "sac", "kpi", "cuantos"]):
        tools_used.append("get_rrhh_kpis")
        kpis = rrhh.get_kpis(razon_social=razon, local=local)
        data = kpis
        answer = (
            f"Dotación actual: {kpis['headcount']} empleados. "
            f"Masa salarial mensual estimada: ARS {kpis['masa_salarial_mensual']:,.2f} "
            f"(costo laboral total con cargas, ART y provisión SAC: ARS {kpis['costo_laboral_mensual']:,.2f}/mes)."
        )
    else:
        tools_used.append("search_employees")
        res = rrhh.list_employees(search=payload.prompt, local=local)
        data = {"total": res["total"], "items": res["items"][:5]}
        if res["total"] > 0:
            names = ", ".join(e["nombre"] for e in res["items"][:5])
            answer = f"Encontré {res['total']} coincidencias en el legajo digital: {names}."
        else:
            tools_used.append("get_rrhh_kpis")
            kpis = rrhh.get_kpis(razon_social=razon, local=local)
            data = kpis
            answer = (
                f"No encontré empleados exactos para '{payload.prompt}'. "
                f"Resumen actual: {kpis['headcount']} empleados activos distribuidos en {len(kpis['por_sucursal'])} sucursales."
            )

    rrhh.store.add_audit(
        usuario="AgentGateway",
        rol=payload.role,
        accion="AGENT_QUERY",
        entidad="AgentGateway",
        detalle=f"Prompt: '{payload.prompt[:80]}' | Tools: {', '.join(tools_used)}",
    )
    return {
        "answer": answer,
        "tools_used": tools_used,
        "data": data,
        "ready_for_llm": True,
    }
