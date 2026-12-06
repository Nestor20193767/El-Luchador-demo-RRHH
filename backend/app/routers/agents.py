import os
from typing import Any
import urllib.request
import json
from fastapi import APIRouter, HTTPException

from app.lct import norm
from app.models import AgentQueryRequest, AgentToolCallRequest
from app.routers import rrhh

router = APIRouter(prefix="/api/v1/agents", tags=["Agentes IA"])

AGENT_SERVICE_URL = os.getenv("AGENT_SERVICE_URL", "http://127.0.0.1:8001").rstrip("/")

AGENT_TOOLS = [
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
    Si el servicio independiente agente-rrhh está disponible en AGENT_SERVICE_URL,
    delega la consulta a Microsoft Foundry + Tool SQL; si no, usa el fallback determinista.
    """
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
