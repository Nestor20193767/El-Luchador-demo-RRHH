import os
from datetime import date, timedelta
from typing import Any, Optional
from fastapi import APIRouter, HTTPException, Query

from app.config import (
    DIAS_SEMANA,
    DOTACION_MINIMA_DEFECTO,
    RAZONES_SOCIALES,
    ROLES_RBAC,
    SUCURSALES_INFO,
    UNIDADES_NEGOCIO,
)
from app.lct import (
    calcular_plus_vacacional,
    feriados_argentina,
    hoy_ar,
    norm,
    semilla,
)
from app.models import (
    AdvanceAction,
    AdvanceCreate,
    AlertAction,
    EmployeeUpdate,
    ReplacementCreate,
    VacationAction,
    VacationCreate,
)
from app.repository import ExcelEmployeeRepository
from app.labor_costs import configured_rates, validate_rates, employee_cost, eligible, provision_row, summarize, vacation_october_cycle
from app.schedule_templates import (
    DEFAULT_BRANCH_RULES,
    DEFAULT_LABOR_PARAMS,
    lookup_worker_template,
)
from app.state import RuntimeStateStore
from app.vacation_entitlement import entitlement, calendar_balance, legal_balance, interval_days, is_vacation, reserve_status, parse_date
from app.payroll_calendar import configured_payment_rules, validate_payment_rules, branch_calendar, payroll_projection, habitual_monthly
from app.worker_profiles_seed import enrich_employee_with_pdf
from app.sac_budget import monthly_sac_budget, validate_month_record

router = APIRouter(prefix="/api/v1", tags=["RRHH"])

repo = ExcelEmployeeRepository()
store = RuntimeStateStore()

# These are display-compatible canonical values. Accept historical capitalization
# and the old pending-identity label, but never conflate distinct contract types.
CONTRACT_MODES = {
    "Sin registrar", "Tiempo indeterminado", "Período de prueba", "A plazo fijo",
    "Eventual / Temporada", "Eventual / Franquero", "Monotributo",
}
IDENTITY_STATES = {"Validado", "Pendiente", "Sin identificar", "Posible duplicado"}


def _profile_enum_value(field: str, value: Any, options: set[str]) -> str:
    raw = str(value or "").strip()
    if field == "estado_validacion" and raw.casefold() == "pendiente de datos":
        return "Pendiente"
    return next((option for option in options if option.casefold() == raw.casefold()), raw)



def get_all_employees() -> list[dict[str, Any]]:
    raw = list(repo.load_employees())
    hired = store.data.get("hired_employees", [])
    if hired:
        raw.extend(hired)
    with_overrides = store.apply_employee_overrides(raw)
    from app.patronal_registry import load_profiles
    patronal_profiles = load_profiles()
    enriched: list[dict[str, Any]] = []
    rates = configured_rates(store.data.get("labor_cost_rates"))
    payment_rules = configured_payment_rules(store.data.get("payment_calendar"))
    today = hoy_ar()
    for e in with_overrides:
        item = enrich_employee_with_pdf(e)
        item["patronal_perfiles"] = patronal_profiles.get(item["id"], [])
        item.setdefault("situacion_registral", "Pendiente de confirmar")
        item["modalidad_contratacion"] = _profile_enum_value(
            "modalidad_contratacion", item.get("modalidad_contratacion") or "Sin registrar", CONTRACT_MODES
        )
        item.setdefault("salario_recibo_ars", None)
        item.setdefault("salario_informal_ars", None)
        item.setdefault("franco_fijo", "")
        item.setdefault("email", "")
        item.setdefault("letra_balanza", "")
        item.setdefault("apodo", "")
        # Never invent an official payroll number. The immutable employee ID
        # provides a distinct, reversible internal reference until reconciliation.
        official = str(item.get("numero_legajo",item.get("nro_legajo")) or "").strip()
        item["numero_legajo"] = official or None
        item["legajo_interno"] = "AUTO-" + str(item["id"])
        raw_extra = item.get("sucursales_adicionales")
        if isinstance(raw_extra, list):
            item["sucursales_adicionales"] = [
                str(s).strip() for s in raw_extra if str(s).strip() and str(s).strip() != item.get("local")
            ]
        else:
            item["sucursales_adicionales"] = []
        # Identidad estructurada Argentina: 1 o 2 nombres + 1 o 2 apellidos + apodo
        pn = str(item.get("primer_nombre") or "").strip()
        sn = str(item.get("segundo_nombre") or "").strip()
        pa = str(item.get("primer_apellido") or "").strip()
        sa = str(item.get("segundo_apellido") or "").strip()
        if pn or pa:
            item["primer_nombre"] = pn
            item["segundo_nombre"] = sn
            item["primer_apellido"] = pa
            item["segundo_apellido"] = sa
            item["nombres"] = f"{pn} {sn}".strip()
            item["apellidos"] = f"{pa} {sa}".strip()
            item["nombre"] = f"{item['nombres']} {item['apellidos']}".strip()
        elif item.get("nombres") or item.get("apellidos"):
            n_parts = str(item.get("nombres") or "").strip().split()
            a_parts = str(item.get("apellidos") or "").strip().split()
            item["primer_nombre"] = n_parts[0] if n_parts else ""
            item["segundo_nombre"] = " ".join(n_parts[1:]) if len(n_parts) > 1 else ""
            item["primer_apellido"] = a_parts[0] if a_parts else ""
            item["segundo_apellido"] = " ".join(a_parts[1:]) if len(a_parts) > 1 else ""
            item["nombre"] = f"{str(item.get('nombres') or '').strip()} {str(item.get('apellidos') or '').strip()}".strip()
        else:
            full_n = str(item.get("nombre") or "").strip()
            parts = full_n.split()
            if len(parts) >= 4:
                item["primer_nombre"] = parts[0]
                item["segundo_nombre"] = " ".join(parts[1:-2])
                item["primer_apellido"] = parts[-2]
                item["segundo_apellido"] = parts[-1]
            elif len(parts) == 3:
                item["primer_nombre"] = parts[0]
                item["segundo_nombre"] = parts[1]
                item["primer_apellido"] = parts[2]
                item["segundo_apellido"] = ""
            elif len(parts) == 2:
                item["primer_nombre"] = parts[0]
                item["segundo_nombre"] = ""
                item["primer_apellido"] = parts[1]
                item["segundo_apellido"] = ""
            else:
                item["primer_nombre"] = full_n
                item["segundo_nombre"] = ""
                item["primer_apellido"] = ""
                item["segundo_apellido"] = ""
            item["nombres"] = f"{item['primer_nombre']} {item['segundo_nombre']}".strip()
            item["apellidos"] = f"{item['primer_apellido']} {item['segundo_apellido']}".strip()
        n_low = norm(item.get("nombre", ""))
        default_val = (
            "Sin identificar"
            if ("sin nombre" in n_low or "sin identificar" in n_low or n_low.startswith("produccion "))
            else "Pendiente"
        )
        item["estado_validacion"] = _profile_enum_value(
            "estado_validacion", item.get("estado_validacion") or default_val, IDENTITY_STATES
        )
        vacation = entitlement(item, today.year)
        item["dias_vacaciones_lct"] = vacation["dias_lct"]
        item["criterio_vacaciones_lct"] = vacation["criterio"]
        item["fecha_base_antiguedad"] = vacation["fecha_base_antiguedad"]
        item["fuente_antiguedad"] = vacation["fuente_antiguedad"]
        item["vacation_reserve_status"]=reserve_status(item,store.data.get("vacations",[]),today.year,today)
        item["costo_laboral"] = employee_cost(item, rates, today.year, today.month, payment_rules, _sac_history(item["id"]),
            vacation_cycle=vacation_october_cycle(today.year,today.month), vacation_records=store.data.get("vacations",[]), vacation_today=today)
        item["costo_laboral_mensual_ars"] = item["costo_laboral"]["costo_total_mensual"]
        enriched.append(item)
    return enriched


def filter_employees(
    employees: list[dict[str, Any]],
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    unidad: Optional[str] = None,
    search: Optional[str] = None,
    situacion_registral: Optional[str] = None,
) -> list[dict[str, Any]]:
    res = employees
    if razon_social and razon_social != "Todas":
        res = [e for e in res if e["razon_social"] == razon_social]
    if local and local != "Todas":
        res = [
            e
            for e in res
            if e["local"] == local or local in (e.get("sucursales_adicionales") or [])
        ]
    if unidad and unidad != "Todas":
        res = [e for e in res if e["unidad_negocio"] == unidad]
    if situacion_registral and situacion_registral not in ("Todas", "Todos"):
        if situacion_registral in ("Blanco (provisional Excel)", "Negro (provisional Excel)"):
            label = situacion_registral.split(" ")[0]
            res = [e for e in res if (e.get("situacion_registral") or "Pendiente de confirmar") == "Pendiente de confirmar" and e.get("clasificacion_registral_excel") == label]
        else:
            res = [e for e in res if e.get("situacion_registral") == situacion_registral]
    if search:
        tokens = [t for t in norm(search).split() if t]
        if tokens:
            def _matches_emp(e: dict[str, Any]) -> bool:
                haystack = norm(
                    " ".join(
                        [
                            str(e.get("nombre") or ""),
                            str(e.get("numero_legajo") or ""),
                            str(e.get("legajo_interno") or ""),
                            str(e.get("primer_nombre") or ""),
                            str(e.get("segundo_nombre") or ""),
                            str(e.get("primer_apellido") or ""),
                            str(e.get("segundo_apellido") or ""),
                            str(e.get("nombres") or ""),
                            str(e.get("apellidos") or ""),
                            str(e.get("apodo") or ""),
                            str(e.get("nombre_oficial") or ""),
                            str(e.get("id") or ""),
                            str(e.get("dni") or ""),
                            str(e.get("rol") or ""),
                            str(e.get("local") or ""),
                            str(e.get("unidad_negocio") or ""),
                            " ".join(e.get("sucursales_adicionales") or []),
                        ]
                    )
                )
                return all(tok in haystack for tok in tokens)

            res = [e for e in res if _matches_emp(e)]
    return res


def _turno_base(emp: dict[str, Any], dia: date) -> str:
    # 1. Respetar franco fijo configurado explícitamente en el legajo
    from app.auto_planner import workdays
    franco_fijo = workdays(emp.get("franco_fijo", "")) or set()
    if dia.weekday() in franco_fijo:
        return "Descanso"
    # 2. Plantilla real por trabajador (El_Luchador_Horarios_Semanales_Por_Sucursal.xlsx)
    tpl = lookup_worker_template(emp.get("nombre", ""))
    if tpl and len(tpl) == 7:
        return tpl[dia.weekday()]
    # 3. Fallback: días laborables del Excel o rotación estándar
    dias_txt = workdays(emp.get("dias_laborables", ""))
    if dias_txt is not None:
        if dia.weekday() not in dias_txt:
            return "Descanso"
        return emp.get("jornada_horaria") or "Laborable"
    descanso = semilla("descanso-" + emp["id"]) % 7
    if dia.weekday() == descanso:
        return "Descanso"
    semana = dia.isocalendar().week
    tipo = (semilla("turno-" + emp["id"]) + semana) % 3
    return [
        "Apertura (07:00-15:00)",
        "Cierre (14:00-22:00)",
        "Cortado (08:30-12:30 / 16:30-20:30)",
    ][tipo]


def _turno_efectivo(emp: dict[str, Any], dia: date) -> dict[str, Any]:
    d_iso = dia.isoformat()
    key = f"{d_iso}|{emp['id']}"

    # 1. Ausencia de jornada completa registrada en el planificador
    p_aus = store.data.get("planner_absences", {}).get(key)
    if p_aus and p_aus.get("jornada_completa"):
        return {"turno": f"Ausencia ({p_aus.get('tipo', 'Inasistencia')})", "tipo": "licencia", "reemplazo_por": ""}

    # 2. Vacaciones / licencias aprobadas
    for vac in store.data.get("vacations", []):
        if (
            vac["employee_id"] == emp["id"]
            and vac["estado"] == "Aprobada"
            and vac["inicio"] <= d_iso <= vac["fin"]
        ):
            return {"turno": vac["tipo"], "tipo": "licencia", "reemplazo_por": ""}

    # 3. Traslado temporal del planificador
    p_tr = store.data.get("planner_transfers", {}).get(key)
    tr_suffix = f" [Traslado: {p_tr['destino']}]" if (p_tr and p_tr.get("destino") and p_tr.get("destino") != emp.get("local")) else ""

    # 4. Asignación manual del planificador (prioridad sobre reemplazo heredado)
    p_assign = store.data.get("planner_assignments", {}).get(key)
    if p_assign and p_assign.get("turno"):
        t_val = str(p_assign["turno"])
        if t_val.strip().lower()=="sin asignar":
            return {"turno": t_val, "tipo": "pendiente", "reemplazo_por": ""}
        if "descanso" in t_val.lower() or "franco" in t_val.lower():
            return {"turno": t_val, "tipo": "descanso", "reemplazo_por": ""}
        return {"turno": f"{t_val}{tr_suffix}", "tipo": "reemplazo" if tr_suffix else "laboral", "reemplazo_por": ""}

    # 5. Reemplazo heredado
    rep = store.data.get("replacements", {}).get(key)
    if rep:
        return {"turno": f"{rep['turno']}{tr_suffix}", "tipo": "reemplazo", "reemplazo_por": rep.get("reemplazo_por", "")}

    # 6. Plantilla confirmada del planificador
    p_tpl = (store.data.get("planner_templates") or {}).get(emp["id"])
    if isinstance(p_tpl, list) and len(p_tpl) == 7 and p_tpl[dia.weekday()]:
        t_val = str(p_tpl[dia.weekday()].get("turno") or "")
        if t_val:
            if "descanso" in t_val.lower() or "franco" in t_val.lower():
                return {"turno": t_val, "tipo": "descanso", "reemplazo_por": ""}
            return {"turno": f"{t_val}{tr_suffix}", "tipo": "laboral", "reemplazo_por": ""}

    base = _turno_base(emp, dia)
    if "Descanso" in base:
        return {"turno": base, "tipo": "descanso", "reemplazo_por": ""}
    return {"turno": f"{base}{tr_suffix}", "tipo": "laboral", "reemplazo_por": ""}


def _match_area_rule(emp_unidad: str, emp_rol: str, rule_area: str) -> bool:
    """Empareja la unidad/rol del empleado con las áreas configuradas en minimos_area de la sucursal."""
    u = norm(emp_unidad)
    r = norm(emp_rol)
    a = norm(rule_area)
    if not a or not u:
        return False
    if a == u or a in u or u in a:
        return True
    if "administracion" in a and ("administracion" in u or "encargado" in u or "encargado" in r):
        return True
    if "produccion" in a and ("produccion" in u or "avicola" in u or "produccion" in r or "deposito" in u):
        return True
    if "caja" in a and ("caja" in u or "facturacion" in u or "cajer" in r):
        return True
    return False


def _is_valid_for_coverage(emp: dict[str, Any]) -> bool:
    return not emp.get("planner_provisional") and emp.get("estado_validacion") not in ("Sin identificar", "Posible duplicado")


def _has_fixed_day_off(emp: dict[str, Any]) -> bool:
    ff = norm(emp.get("franco_fijo", ""))
    if ff and ff != "rotativo":
        return True
    if lookup_worker_template(emp.get("nombre", "")):
        return True
    if norm(emp.get("dias_laborables", "")):
        return True
    return False


def _build_branch_week_with_minima(
    branch: str,
    sub_emps: list[dict[str, Any]],
    fechas: list[date],
    branch_rule: dict[str, Any],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[str], int]:
    """Construye la matriz semanal de una sucursal respetando dotación mínima por área:
    1) Rebalancea francos rotativos (trabajadores sin franco fijo ni plantilla cerrada) si un día cae bajo el mínimo.
    2) Excluye registros 'Sin identificar' / 'Posible duplicado' de la cobertura real.
    3) Devuelve (rows, coverage_report, deficit_alerts, rebalanced_count).
    """
    rows: list[dict[str, Any]] = []
    for e in sub_emps:
        cells = [_turno_efectivo(e, d) for d in fechas]
        rows.append(
            {
                "employee_id": e["id"],
                "nombre": e["nombre"],
                "unidad_negocio": e["unidad_negocio"],
                "rol": e["rol"],
                "estado_validacion": e.get("estado_validacion", "Validado"),
                "_emp": e,
                "cells": cells,
            }
        )

    minimos_area: dict[str, int] = branch_rule.get("minimos_area") or {}
    rebalanced_count = 0

    # Paso 1: Rebalancear francos rotativos para cubrir mínimos por área cuando la dotación lo permite
    for area_name, min_req in minimos_area.items():
        min_val = int(min_req)
        area_rows = [
            r for r in rows
            if _is_valid_for_coverage(r["_emp"])
            and _match_area_rule(r["unidad_negocio"], r["rol"], area_name)
        ]
        if not area_rows:
            continue

        for day_idx in range(len(fechas)):
            active_count = sum(1 for r in area_rows if r["cells"][day_idx]["tipo"] in ("laboral", "reemplazo"))
            if active_count >= min_val:
                continue

            # Buscar trabajadores flexibles que estén de descanso este día y mover su franco a un día con excedente
            for r in area_rows:
                if active_count >= min_val:
                    break
                if r["cells"][day_idx]["tipo"] != "descanso":
                    continue
                if _has_fixed_day_off(r["_emp"]):
                    continue

                # Buscar mejor día destino con excedente estricto sobre el mínimo donde este trabajador esté laboral
                best_alt = None
                best_surplus = 0
                for alt_idx in range(len(fechas)):
                    if alt_idx == day_idx:
                        continue
                    if r["cells"][alt_idx]["tipo"] != "laboral":
                        continue
                    alt_active = sum(1 for rr in area_rows if rr["cells"][alt_idx]["tipo"] in ("laboral", "reemplazo"))
                    surplus = alt_active - min_val
                    if surplus > best_surplus:
                        best_surplus = surplus
                        best_alt = alt_idx

                if best_alt is not None:
                    # Intercambiar turno laboral y descanso entre day_idx y best_alt
                    turno_trabajado = r["cells"][best_alt]["turno"]
                    r["cells"][day_idx] = {"turno": turno_trabajado, "tipo": "laboral", "reemplazo_por": ""}
                    r["cells"][best_alt] = {"turno": "Descanso (rebalanceado)", "tipo": "descanso", "reemplazo_por": ""}
                    active_count += 1
                    rebalanced_count += 1

    # Paso 2: Calcular reporte de cobertura real por área × día (Lun–Dom)
    coverage_report: list[dict[str, Any]] = []
    deficit_alerts: list[str] = []
    for area_name, min_req in minimos_area.items():
        min_val = int(min_req)
        area_rows = [
            r for r in rows
            if _is_valid_for_coverage(r["_emp"])
            and _match_area_rule(r["unidad_negocio"], r["rol"], area_name)
        ]
        dias_info = []
        deficit_days = []
        for day_idx, d in enumerate(fechas):
            activos = sum(1 for r in area_rows if r["cells"][day_idx]["tipo"] in ("laboral", "reemplazo"))
            deficit = max(0, min_val - activos)
            cumple = activos >= min_val
            dias_info.append(
                {
                    "fecha": d.isoformat(),
                    "dia": DIAS_SEMANA[d.weekday()][:3],
                    "activos": activos,
                    "minimo": min_val,
                    "deficit": deficit,
                    "cumple": cumple,
                }
            )
            if not cumple:
                deficit_days.append(f"{DIAS_SEMANA[d.weekday()][:3]} {activos}/{min_val}")
        coverage_report.append({"area": area_name, "minimo": min_val, "dias": dias_info})
        if deficit_days:
            deficit_alerts.append(f"{area_name}: {', '.join(deficit_days)}")

    # Limpiar referencia interna antes de devolver
    for r in rows:
        r.pop("_emp", None)

    return rows, coverage_report, deficit_alerts, rebalanced_count


def build_alerts(employees: list[dict[str, Any]]) -> list[dict[str, Any]]:
    alerts: list[dict[str, Any]] = []
    states = store.data.get("alerts_state", {})

    # 0. Solicitudes públicas/pendientes de empleados (separadas por tipo exacto)
    for req in store.data.get("employee_requests", []):
        if req["estado"] == "Pendiente":
            aid = f"ALR-REQ-{req['id']}"
            st = states.get(aid, {})
            extra = (
                f" — Monto: ARS {req['monto_solicitado']:,.0f}"
                if req.get("monto_solicitado")
                else (f" — {req['horario_solicitado']}" if req.get("horario_solicitado") else "")
            )
            alerts.append(
                {
                    "id": aid,
                    "tipo": req["tipo"],
                    "prioridad": "Alta",
                    "local": req["local"],
                    "empleado": req["nombre"],
                    "employee_id": req["employee_id"],
                    "mensaje": f"Nueva solicitud {req['id']} de {req['nombre']} ({req['unidad_negocio']}) para el {req['fecha']}{extra}.",
                    "estado": st.get("estado", "Pendiente"),
                    "enviada_whatsapp": st.get("enviada_whatsapp", False),
                    "enviada_correo": True,
                    "whatsapp_enviado_en": st.get("whatsapp_enviado_en"),
                }
            )

    # 0b. Alertas / comunicados manuales creados desde el Centro de Alertas
    for custom in store.data.get("custom_alerts", []):
        aid = custom["id"]
        st = states.get(aid, {})
        alerts.append(
            {
                **custom,
                "estado": st.get("estado", custom.get("estado", "Pendiente")),
                "enviada_whatsapp": st.get("enviada_whatsapp", custom.get("enviada_whatsapp", False)),
            }
        )

    # Actual documentary deadlines, shared with monitor and KPI. New personnel controls
    # stay in the alert center locally; they are excluded from external digest delivery.
    try:
        from hashlib import sha256
        from app.document_registry import document_snapshot
        warning = int(get_labor_params_settings().get("alerta_vencimiento_dias") or 30)
        for item in document_snapshot(employees, hoy_ar(), warning):
            if item["estado"] not in ("Vencida", "Próxima", "Sin registrar", "Sin vencimiento informado"):
                continue
            key = item["categoria_key"]
            suffix = sha256(f"{key}|{item['fecha_vencimiento']}|{item['estado']}".encode()).hexdigest()[:12]
            aid = f"ALR-DOC-{item['employee_id']}-{suffix}"
            st = states.get(aid, {})
            dates = f" ({item['fecha_vencimiento']})" if item["fecha_vencimiento"] else ""
            alerts.append({
                "id": aid, "tipo": item["categoria"], "prioridad": "Alta" if item["estado"] == "Vencida" else "Media",
                "local": item["local"], "empleado": item["nombre"], "employee_id": item["employee_id"],
                "mensaje": f"{item['categoria']}: {item['estado']}{dates} — {item['nombre']}.",
                "estado": st.get("estado", "Pendiente"), "enviada_whatsapp": False, "enviada_correo": False,
                "solo_local": True,
            })
    except Exception:
        pass

    # Controls de sede: preserve month precision if the exact day is not supplied.
    for item in store.data.get("site_expirations", []):
        raw=item.get("fecha_vencimiento","")
        try:
            from calendar import monthrange
            parts=raw.split("-")
            if len(parts)==2:
                yy,mm=map(int,parts); venc=date(yy,mm,monthrange(yy,mm)[1])
            else:venc=date.fromisoformat(raw)
            remaining=(venc-hoy_ar()).days
            if remaining<=30:
                aid=f"ALR-SEDE-{item['local']}-{item['control']}"
                st=states.get(aid,{})
                alerts.append({"id":aid,"tipo":"Vencimiento sucursal","prioridad":"Alta" if remaining<0 else "Media","local":item["local"],"empleado":item["control"],"employee_id":None,"mensaje":f"{item['control']} · {item['local']} · vencimiento {raw}"+(" (día pendiente)" if len(parts)==2 else ""),"estado":st.get("estado","Pendiente"),"enviada_whatsapp":False})
        except (ValueError,KeyError):continue

    # 0e. Pendiente anual de Enero: cargar fechas oficiales de pago del SAC (Junio y Diciembre)
    hoy = hoy_ar()
    sac_dates_all = store.data.get("sac_official_dates") or {}
    if hoy.month == 1 and str(hoy.year) not in sac_dates_all:
        aid = f"ALR-SAC-FECHAS-{hoy.year}"
        st = states.get(aid, {})
        alerts.append(
            {
                "id": aid,
                "tipo": "SAC Anual",
                "prioridad": "Alta",
                "local": "Todas",
                "empleado": f"Calendario SAC {hoy.year}",
                "employee_id": None,
                "mensaje": f"Pendiente de enero: cargar las fechas oficiales de pago del SAC {hoy.year} (junio y diciembre) en Salarios & Anticipos.",
                "estado": st.get("estado", "Pendiente"),
                "enviada_whatsapp": st.get("enviada_whatsapp", False),
                "whatsapp_enviado_en": st.get("whatsapp_enviado_en"),
            }
        )

    # 0d. Pólizas ART con fecha de vencimiento vencida o <= 30 días
    hoy = hoy_ar()
    for emp in employees:
        art_v = emp.get("art_vencimiento")
        if art_v:
            try:
                dias_art = (date.fromisoformat(art_v) - hoy).days
                if dias_art <= 30:
                    aid = f"ALR-ARTVENC-{emp['id']}"
                    st = states.get(aid, {})
                    alerts.append(
                        {
                            "id": aid,
                            "tipo": "Vencimiento ART",
                            "prioridad": "Alta" if dias_art < 0 else "Media",
                            "local": emp["local"],
                            "empleado": emp["nombre"],
                            "employee_id": emp["id"],
                            "mensaje": (
                                f"Póliza ART vencida ({art_v}) — {emp['nombre']}."
                                if dias_art < 0
                                else f"Póliza ART vence en {dias_art} días ({art_v}) — {emp['nombre']}."
                            ),
                            "estado": st.get("estado", "Pendiente"),
                            "enviada_whatsapp": st.get("enviada_whatsapp", False),
                            "enviada_correo": st.get("enviada_correo", False),
                        }
                    )
            except Exception:
                pass

    # 1. Vacaciones pendientes
    for vac in store.data.get("vacations", []):
        if vac["estado"] == "Pendiente":
            aid = f"ALR-VAC-{vac['id']}"
            st = states.get(aid, {})
            alerts.append(
                {
                    "id": aid,
                    "tipo": "Vacaciones",
                    "prioridad": "Alta",
                    "local": vac["local"],
                    "empleado": vac["nombre"],
                    "employee_id": vac["employee_id"],
                    "mensaje": f"Solicitud {vac['id']} ({vac['tipo']}) pendiente de aprobación: {vac['inicio']} a {vac['fin']} ({vac['dias']} días).",
                    "estado": st.get("estado", "Pendiente"),
                    "solo_local": bool(vac.get("solo_local")),
                    "enviada_whatsapp": st.get("enviada_whatsapp", False),
                    "whatsapp_enviado_en": st.get("whatsapp_enviado_en"),
                }
            )

    # 2. Anticipos que superan tope 30%
    for adv in store.data.get("advances", []):
        if adv["estado"] == "Solicitado" and adv.get("supera_tope_30"):
            aid = f"ALR-ADV-{adv['id']}"
            st = states.get(aid, {})
            alerts.append(
                {
                    "id": aid,
                    "tipo": "Anticipo",
                    "prioridad": "Alta",
                    "local": adv["local"],
                    "empleado": adv["nombre"],
                    "employee_id": adv["employee_id"],
                    "mensaje": f"Anticipo {adv['id']} supera el tope del 30% salarial ({adv.get('porcentaje_sueldo')}%).",
                    "estado": st.get("estado", "Pendiente"),
                    "enviada_whatsapp": st.get("enviada_whatsapp", False),
                    "whatsapp_enviado_en": st.get("whatsapp_enviado_en"),
                }
            )

    # 3. Legajos con domicilio sin confirmar o ART sin registrar (agrupado por sucursal para no saturar)
    for local_name in SUCURSALES_INFO:
        sub = [e for e in employees if e["local"] == local_name]
        if not sub:
            continue
        sin_art = [e for e in sub if e.get("art_aseguradora") in ("", "Sin registrar", None)]
        sin_dom = [e for e in sub if not e.get("ultima_confirmacion_domicilio")]
        if sin_art:
            aid = f"ALR-ART-{norm(local_name).upper()}"
            st = states.get(aid, {})
            alerts.append(
                {
                    "id": aid,
                    "tipo": "Cobertura",
                    "prioridad": "Media",
                    "local": local_name,
                    "empleado": f"{len(sin_art)} empleados",
                    "employee_id": None,
                    "mensaje": f"{len(sin_art)} legajos en {local_name} no tienen póliza ART / obra social cargada.",
                    "estado": st.get("estado", "Pendiente"),
                    "enviada_whatsapp": st.get("enviada_whatsapp", False),
                    "whatsapp_enviado_en": st.get("whatsapp_enviado_en"),
                }
            )
        if sin_dom:
            aid = f"ALR-DOM-{norm(local_name).upper()}"
            st = states.get(aid, {})
            alerts.append(
                {
                    "id": aid,
                    "tipo": "Domicilio",
                    "prioridad": "Baja",
                    "local": local_name,
                    "empleado": f"{len(sin_dom)} empleados",
                    "employee_id": None,
                    "mensaje": f"{len(sin_dom)} legajos en {local_name} requieren confirmación semestral de domicilio.",
                    "estado": st.get("estado", "Pendiente"),
                    "enviada_whatsapp": st.get("enviada_whatsapp", False),
                    "whatsapp_enviado_en": st.get("whatsapp_enviado_en"),
                }
            )

    return alerts


@router.get("/meta")
def get_metadata():
    return {
        "razones_sociales": RAZONES_SOCIALES,
        "sucursales": SUCURSALES_INFO,
        "unidades_negocio": UNIDADES_NEGOCIO,
        "roles_rbac": ROLES_RBAC,
        "dotacion_minima": DOTACION_MINIMA_DEFECTO,
        "data_source": repo.source_name,
        "hoy_ar": hoy_ar().isoformat(),
    }


@router.get("/employees")
def list_employees(
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    unidad: Optional[str] = None,
    search: Optional[str] = None,
    situacion_registral: Optional[str] = None,
):
    all_emps = get_all_employees()
    filtered = filter_employees(all_emps, razon_social, local, unidad, search, situacion_registral)
    return {"total": len(filtered), "items": filtered}


@router.get("/employees/{emp_id}")
def get_employee(emp_id: str):
    for e in get_all_employees():
        if e["id"] == emp_id:
            return e
    raise HTTPException(status_code=404, detail=f"Empleado {emp_id} no encontrado.")


@router.patch("/employees/{emp_id}")
def update_employee(emp_id: str, payload: EmployeeUpdate):
    emps = get_all_employees()
    if not any(e["id"] == emp_id for e in emps):
        raise HTTPException(status_code=404, detail=f"Empleado {emp_id} no encontrado.")
    updates = payload.model_dump(exclude={"usuario", "rol"}, exclude_none=True)
    store.update_employee(emp_id, updates, payload.usuario, payload.rol)
    return get_employee(emp_id)


@router.get("/employees/{emp_id}/patronal")
def get_patronal_profile(emp_id: str):
    from app.patronal import CONCEPTS
    from app.patronal_registry import load_profiles
    get_employee(emp_id)
    return {"perfiles": load_profiles().get(emp_id, []),
            "catalogo": [{"codigo": c, "concepto": label, "tipo": kind, "grupo": group}
                         for c,label,kind,group in CONCEPTS]}


@router.put("/employees/{emp_id}/patronal/{periodo}")
def put_patronal_profile(emp_id: str, periodo: str, payload: dict[str, Any]):
    from app.patronal_registry import save_manual
    if payload.get("rol") == "Supervisor de Área":
        raise HTTPException(403, "No puede editar datos salariales.")
    get_employee(emp_id)
    try:
        profile=save_manual(emp_id, {**payload, "periodo": periodo}, payload.get("usuario"))
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc
    store.log_audit(usuario=str(payload.get("usuario") or "Administrador"),
                    rol=str(payload.get("rol") or "Gerente de Recursos Humanos"),
                    modulo="Legajos / contribuciones patronales",
                    accion="Actualizó perfil patronal individual",
                    detalle=f"{emp_id} · vigencia {periodo}; conserva el histórico de recibos.")
    return {"ok":True, "perfil":profile}


@router.get("/settings/birthday-card")
def get_birthday_card():
    import base64
    from app.storage import is_azure_blob_enabled, read_document_bytes

    meta = store.data.get("birthday_card")
    if not isinstance(meta, dict):
        return {"card": None, "envio_automatico": False, "storage": "azure_blob" if is_azure_blob_enabled() else "local"}
    mime = meta.get("mime")
    blob_path = meta.get("blob_path")
    if blob_path and mime:
        try:
            raw = read_document_bytes(blob_path)
        except Exception:
            raw = None
        if raw:
            return {
                "card": {
                    "mime": mime,
                    "image": base64.b64encode(raw).decode("ascii"),
                    "blob_path": blob_path,
                    "storage": meta.get("storage") or ("azure_blob" if is_azure_blob_enabled() else "local"),
                    "size_bytes": len(raw),
                },
                "envio_automatico": False,
                "storage": meta.get("storage") or ("azure_blob" if is_azure_blob_enabled() else "local"),
            }
        return {"card": None, "envio_automatico": False, "storage": meta.get("storage") or "azure_blob"}
    # Compatibilidad con tarjetas guardadas previamente inline
    if meta.get("image") and mime:
        return {"card": {"mime": mime, "image": meta["image"], "storage": "inline"}, "envio_automatico": False, "storage": "inline"}
    return {"card": None, "envio_automatico": False, "storage": "azure_blob" if is_azure_blob_enabled() else "local"}


@router.get("/settings/birthday-card/image")
def get_birthday_card_image():
    import base64
    from fastapi.responses import Response
    from app.storage import read_document_bytes

    meta = store.data.get("birthday_card")
    if not isinstance(meta, dict) or not meta.get("mime"):
        raise HTTPException(404, "No hay tarjeta de cumpleaños configurada.")
    blob_path = meta.get("blob_path")
    raw = read_document_bytes(blob_path) if blob_path else None
    if not raw and meta.get("image"):
        raw = base64.b64decode(meta["image"])
    if not raw:
        raise HTTPException(404, "Archivo de tarjeta no encontrado en almacenamiento.")
    return Response(content=raw, media_type=meta["mime"])


@router.put("/settings/birthday-card")
def save_birthday_card(payload: dict[str, Any]):
    import base64
    import binascii
    from app.lct import ahora_ar_str
    from app.storage import delete_document_bytes, is_azure_blob_enabled, upload_document_bytes

    image = payload.get("image")
    mime = payload.get("mime")
    if not isinstance(image, str) or len(image) > 1_400_000 or mime not in ("image/png", "image/jpeg"):
        raise HTTPException(400, "Usa una tarjeta PNG o JPG de hasta 1 MB.")
    try:
        raw = base64.b64decode(image, validate=True)
    except (ValueError, binascii.Error):
        raise HTTPException(400, "Archivo inválido.")
    if len(raw) > 1_048_576 or not (
        (mime == "image/png" and raw.startswith(b"\x89PNG\r\n\x1a\n"))
        or (mime == "image/jpeg" and raw.startswith(b"\xff\xd8\xff"))
    ):
        raise HTTPException(400, "Formato o tamaño de imagen inválido.")

    ext = "png" if mime == "image/png" else "jpg"
    blob_path = f"branding/birthday_card.{ext}"
    prev = store.data.get("birthday_card")
    if isinstance(prev, dict) and prev.get("blob_path") and prev["blob_path"] != blob_path:
        delete_document_bytes(prev["blob_path"])

    upload_document_bytes(blob_path, raw, content_type=mime)
    storage_kind = "azure_blob" if is_azure_blob_enabled() else "local"
    # Solo se guarda el puntero liviano en estado_operativo (el binario vive en Azure Blob Storage)
    store.data["birthday_card"] = {
        "blob_path": blob_path,
        "mime": mime,
        "size_bytes": len(raw),
        "storage": storage_kind,
        "updated_at": ahora_ar_str(),
    }
    store.log_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        modulo="Configuración",
        accion="Actualizó tarjeta predeterminada de cumpleaños",
        detalle=f"Almacenada en {storage_kind} ({blob_path}, {round(len(raw)/1024, 1)} KB).",
    )
    store.save()
    return {
        "card": {
            "mime": mime,
            "image": image,
            "blob_path": blob_path,
            "storage": storage_kind,
            "size_bytes": len(raw),
        },
        "envio_automatico": False,
        "storage": storage_kind,
    }


@router.get("/staff-by-unit")
def staff_by_unit(razon_social: Optional[str] = None, local: Optional[str] = None,
                  unidad: Optional[str] = None, locales: Optional[str] = None):
    employees = filter_employees(get_all_employees(), razon_social, local, unidad)
    selected = None if locales is None else set(locales.split("|"))
    if local and local != "Todas":
        selected = {local} if selected is None else selected & {local}
    counts = {}
    seen = set()
    members = {}
    for e in employees:
        # Count each employee once, by primary branch, not additional assignments.
        if not eligible(e) or e["id"] in seen or (selected is not None and e["local"] not in selected):
            continue
        seen.add(e["id"])
        key = e["unidad_negocio"]
        counts[key] = counts.get(key, 0) + 1
        members.setdefault(key, []).append({"id":e["id"],"nombre":e["nombre"],"local":e["local"]})
    return {"headcount":len(seen),"por_unidad":[{"unidad":k,"headcount":v,"personas": sorted(members[k], key=lambda x:x["nombre"])} for k,v in counts.items()]}


@router.get("/kpis")
def get_kpis(
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    unidad: Optional[str] = None,
    situacion_registral: Optional[str] = None,
):
    emps = [e for e in filter_employees(get_all_employees(), razon_social, local, unidad, None, situacion_registral) if eligible(e)]
    headcount = len(emps)
    edades = [e["edad"] for e in emps if e["edad"] is not None]
    antiguedades = [e["antiguedad_anios"] for e in emps if e["antiguedad_anios"] is not None]
    mensuales = [e["costo_laboral"]["bruto"] for e in emps if e["costo_laboral"]["bruto"] is not None]
    costos_totales = [
        e["costo_laboral"]["costo_total_mensual"]
        for e in emps
        if e["costo_laboral"]["costo_total_mensual"] is not None
    ]

    # Por sucursal
    by_local: dict[str, dict[str, Any]] = {}
    for e in emps:
        loc = e["local"]
        entry = by_local.setdefault(
            loc,
            {"local": loc, "razon_social": e["razon_social"], "headcount": 0, "masa_mensual": 0.0, "costo_total_mensual": 0.0, "provision_sac_mensual": 0.0, "provision_sac_semestral": 0.0},
        )
        entry["headcount"] += 1
        entry["masa_mensual"] += e["costo_laboral"]["bruto"] or 0.0
        entry["costo_total_mensual"] += e["costo_laboral"]["costo_total_mensual"] or 0.0
        entry["provision_sac_mensual"] += e["costo_laboral"]["provision_sac"] or 0.0
        entry["provision_sac_semestral"] += e["costo_laboral"].get("provision_sac_semestral") or 0.0

    # Por unidad
    by_unit: dict[str, dict[str, Any]] = {}
    for e in emps:
        u = e["unidad_negocio"]
        entry = by_unit.setdefault(u, {"unidad": u, "headcount": 0, "masa_mensual": 0.0})
        entry["headcount"] += 1
        entry["masa_mensual"] += e["costo_laboral"]["bruto"] or 0.0

    emp_ids = {e["id"] for e in emps}
    vacaciones_pendientes = sum(
        1 for v in store.data.get("vacations", []) if v["employee_id"] in emp_ids and v["estado"] == "Pendiente"
    ) + sum(
        1
        for r in store.data.get("employee_requests", [])
        if r["employee_id"] in emp_ids and r["estado"] == "Pendiente" and r["tipo"] == "Vacaciones LCT"
    )
    vacaciones_aprobadas = sum(
        1 for v in store.data.get("vacations", []) if v["employee_id"] in emp_ids and v["estado"] == "Aprobada"
    )
    anticipos_activos = sum(
        a["saldo_pendiente"] for a in store.data.get("advances", []) if a["employee_id"] in emp_ids and a["saldo_pendiente"] > 0
    )

    active_emps = [e for e in emps if (e.get("estado_laboral") or "Activo") != "Desvinculado"]
    active_emp_ids = {e["id"] for e in active_emps}

    # Cargar documentos de legajo (ART y Libreta Sanitaria) para contrastar cumplimiento real
    docs_art_ids: set[str] = set()
    try:
        from app.database import LegajoDocumentoSQL, SessionLocal

        db_docs = SessionLocal()
        try:
            for doc in db_docs.query(LegajoDocumentoSQL).all():
                if doc.employee_id not in active_emp_ids:
                    continue
                cat_low = norm(doc.categoria or "")
                if "art" in cat_low or "obra social" in cat_low:
                    docs_art_ids.add(doc.employee_id)
        finally:
            db_docs.close()
    except Exception:
        pass

    sin_art_list = [
        {
            "id": e["id"],
            "nombre": e["nombre"],
            "local": e["local"],
            "unidad_negocio": e["unidad_negocio"],
            "situacion_registral": e.get("situacion_registral", "Pendiente de confirmar"),
        }
        for e in active_emps
        if e.get("art_aseguradora") in ("", "Sin registrar", None) and e["id"] not in docs_art_ids
    ]
    sin_dom_list = [
        {
            "id": e["id"],
            "nombre": e["nombre"],
            "local": e["local"],
            "unidad_negocio": e["unidad_negocio"],
            "domicilio": e.get("domicilio") or "Sin dirección registrada",
        }
        for e in active_emps
        if not e.get("ultima_confirmacion_domicilio")
    ]
    sin_art = len(sin_art_list)
    sin_domicilio_conf = len(sin_dom_list)
    identidad_incompleta = sum(1 for e in active_emps if not e.get("identidad_completa"))

    # Simultaneous confirmed + projected coverage in the unified planner.
    hoy = hoy_ar()
    from app.planner_engine import build_plan
    concurrent = build_plan(get_all_employees(), [hoy], get_branch_rules_settings(), store.data, _turno_base, _match_area_rule)
    relevant = [
        c for c in concurrent["coverage"]
        if (not razon_social or razon_social == "Todas" or c["razon_social"] == razon_social)
        and (not local or local == "Todas" or c["local"] == local)
        and (not unidad or unidad == "Todas" or _match_area_rule(unidad, "", c["area"]))
    ]
    required_minutes = sum(c["fin"] - c["inicio"] for c in relevant)
    confirmed_minutes = sum(c["fin"] - c["inicio"] for c in relevant if c["deficit_confirmado"] == 0)
    projected_minutes = sum(c["fin"] - c["inicio"] for c in relevant if c["deficit_proyectado"] == 0)
    cobertura_confirmada_pct = round(confirmed_minutes / required_minutes * 100, 1) if required_minutes else 0.0
    cobertura_proyectada_pct = round(projected_minutes / required_minutes * 100, 1) if required_minutes else 0.0
    cobertura_real_pct = cobertura_confirmada_pct if cobertura_confirmada_pct > 0 else cobertura_proyectada_pct

    # Use the same documentary calculation as the monitor (no simulated dates).
    labor_params_top = get_labor_params_settings()
    alerta_dias = int(labor_params_top.get("alerta_vencimiento_dias") or 30)
    document_items = []
    document_error = False
    try:
        from app.document_registry import document_snapshot
        document_items = document_snapshot(active_emps, hoy, alerta_dias)
    except Exception:
        document_error = True
    libretas_vencidas_detalle = [r for r in document_items if r["categoria_key"] == "sanitaria" and r["estado"] == "Vencida"]
    libretas_proximas_detalle = [r for r in document_items if r["categoria_key"] == "sanitaria" and r["estado"] == "Próxima"]
    libretas_vencidas = len(libretas_vencidas_detalle)
    libretas_proximas = len(libretas_proximas_detalle)
    doc_vencidas = [r for r in document_items if r["estado"] == "Vencida"]
    doc_proximas = [r for r in document_items if r["estado"] == "Próxima"]
    doc_pendientes = [r for r in document_items if r["estado"] in ("Sin registrar", "Sin vencimiento informado")]

    masa_mensual = round(sum(mensuales), 2)
    costo_mensual_total = round(sum(costos_totales), 2)

    # Provisión económica sobre toda la remuneración de referencia, sin inferir recibos.
    cost_rows = [provision_row(e, hoy.year, hoy.month) for e in emps]
    cost_summary = summarize(cost_rows)

    for loc, entry in by_local.items():
        rows = [r for r in cost_rows if r["local"] == loc]
        summary = summarize(rows)
        entry["sueldos_con_base"] = summary["sueldos_con_base"]
        entry["salario_promedio_mensual"] = summary["salario_promedio_mensual"]
        entry["masa_salarial_pct"] = round(entry["masa_mensual"] / masa_mensual * 100, 2) if masa_mensual > 0 and summary["sueldos_con_base"] else None
        entry["provision_cargas_sociales_mensual"] = summary["costos"]["provision_cargas_sociales"]
        entry["contribuciones_sin_base"] = sum(r["costo"].get("provision_cargas_sociales") is None for r in rows)
        entry["contribuciones_base_provisional"] = summary["con_bruto_sin_desglose"] + summary["con_base_total_provisional"]
    reg_buckets: dict[str, dict[str, Any]] = {}
    masa_blanco = 0.0
    masa_no_reg = 0.0
    cargas_blanco = 0.0
    base_registral_desconocida = 0
    for e in emps:
        sr = e.get("situacion_registral") or "Pendiente de confirmar"
        declarado_excel = e.get("clasificacion_registral_excel")
        etiqueta = f"{declarado_excel} (provisional Excel)" if sr == "Pendiente de confirmar" and declarado_excel in ("Blanco", "Negro") else sr
        m = e["costo_laboral"]["bruto"] or 0.0
        b = reg_buckets.setdefault(etiqueta, {"situacion": etiqueta, "headcount": 0, "masa_mensual": 0.0})
        b["headcount"] += 1
        b["masa_mensual"] = round(b["masa_mensual"] + m, 2)
        cost = e["costo_laboral"]
        rec = cost.get("bruto_declarado_ars")
        base = rec if isinstance(rec, (int, float)) and rec > 0 else None
        if base is not None:
            masa_blanco += base
            cargas_blanco += cost.get("cargas_patronales") or 0.0
            if sr == "Mixto (Recibo + Adicional)":
                masa_no_reg += max(0.0, m - base)
        elif sr == "Informal (En negro)":
            masa_no_reg += m
        else:
            base_registral_desconocida += 1

    # Brechas de cobertura por Sucursal × Área (referencia de plantilla, no cobertura simultánea).
    from app.planner_engine import minimums_for_day
    branch_rules = get_branch_rules_settings()
    brechas_cobertura = []
    for loc_name, rule in branch_rules.items():
        if razon_social and razon_social != "Todas" and rule.get("razon_social") != razon_social:
            continue
        if local and local != "Todas" and loc_name != local:
            continue
        sub_loc = [e for e in emps if e["local"] == loc_name and (e.get("estado_laboral") or "Activo") != "Desvinculado"]
        validos = [e for e in sub_loc if e.get("estado_validacion") not in ("Sin identificar", "Posible duplicado")]
        sin_id = len(sub_loc) - len(validos)
        requerido_total = sum(int(v) for v in minimums_for_day(branch_rules,store.data,loc_name,hoy).values())
        brechas_cobertura.append(
            {
                "local": loc_name,
                "razon_social": rule.get("razon_social", ""),
                "requerido": requerido_total,
                "validados": len(validos),
                "sin_identificar": sin_id,
                "brecha": max(0, requerido_total - len(validos)),
            }
        )

    # Cumpleaños del mes actual (para widget en Resumen Ejecutivo)
    cumpleanos_mes = []
    sin_fecha_nacimiento = 0
    for e in active_emps:
        fn = str(e.get("fecha_nacimiento") or "").strip()
        if not fn or len(fn) < 10:
            sin_fecha_nacimiento += 1
            continue
        try:
            bdate = date.fromisoformat(fn[:10])
        except ValueError:
            sin_fecha_nacimiento += 1
            continue
        if bdate.month == hoy.month:
            delta = bdate.day - hoy.day
            cumpleanos_mes.append(
                {
                    "id": e["id"],
                    "nombre": e["nombre"],
                    "apodo": e.get("apodo") or "",
                    "local": e["local"],
                    "razon_social": e.get("razon_social", ""),
                    "fecha_nacimiento": fn[:10],
                    "dia": bdate.day,
                    "mes": bdate.month,
                    "es_hoy": delta == 0,
                    "dias_faltantes": delta,
                    "edad_que_cumple": max(0, hoy.year - bdate.year),
                }
            )
    cumpleanos_mes.sort(key=lambda x: (x["dia"], x["nombre"]))

    return {
        "headcount": headcount,
        "cumpleanos_mes": cumpleanos_mes,
        "sin_fecha_nacimiento": sin_fecha_nacimiento,
        "edad_promedio": round(sum(edades) / len(edades), 1) if edades else None,
        "antiguedad_promedio": round(sum(antiguedades) / len(antiguedades), 1) if antiguedades else None,
        "masa_salarial_mensual": masa_mensual,
        "masa_salarial_semanal": cost_summary["costos"].get("salario_semanal_ars") or 0.0,
        "mes_proyeccion_nomina": hoy.strftime("%Y-%m"),
        "calendarios_pago": {b: branch_calendar(r, hoy.year, hoy.month) for b,r in configured_payment_rules(store.data.get("payment_calendar")).items()},
        "masa_en_blanco": round(masa_blanco, 2),
        "masa_no_registrada": round(masa_no_reg, 2),
        "cargas_sociales_blanco": round(cargas_blanco, 2),
        "base_registral_desconocida": base_registral_desconocida,
        "costos_y_provisiones": cost_summary,
        "costo_laboral_mensual": costo_mensual_total,
        "costo_laboral_anual": cost_summary["costos"]["costo_total_anual"] or 0.0,
        "provision_sac_mensual": cost_summary["costos"]["provision_sac"],
        "provision_sac_semestral": cost_summary["costos"].get("provision_sac_semestral") or 0.0,
        "anticipos_en_circulacion": round(anticipos_activos, 2),
        "vacaciones_pendientes": vacaciones_pendientes,
        "vacaciones_aprobadas": vacaciones_aprobadas,
        "cobertura_operativa_pct": cobertura_real_pct,
        "cobertura_confirmada_pct": cobertura_confirmada_pct,
        "cobertura_proyectada_pct": cobertura_proyectada_pct,
        "semaforo": {
            "sin_art": sin_art,
            "sin_domicilio_confirmado": sin_domicilio_conf,
            "identidad_incompleta": identidad_incompleta,
            "libretas_vencidas": libretas_vencidas,
            "libretas_proximas": libretas_proximas,
            "alerta_vencimiento_dias": alerta_dias,
            "sin_art_detalle": sin_art_list,
            "sin_domicilio_detalle": sin_dom_list,
            "libretas_vencidas_detalle": libretas_vencidas_detalle,
            "libretas_proximas_detalle": libretas_proximas_detalle,
            "documentos_vencidos": len(doc_vencidas),
            "documentos_proximos": len(doc_proximas),
            "documentos_pendientes": len(doc_pendientes),
            "documentos_vencidos_detalle": [{k: v for k, v in r.items() if k != "adjuntos"} for r in doc_vencidas],
            "documentos_proximos_detalle": [{k: v for k, v in r.items() if k != "adjuntos"} for r in doc_proximas],
            "documentos_error": document_error,

        },
        "por_sucursal": sorted(by_local.values(), key=lambda x: x["headcount"], reverse=True),
        "por_unidad": sorted(by_unit.values(), key=lambda x: x["headcount"], reverse=True),
        "por_registracion": list(reg_buckets.values()),
        "brechas_cobertura": brechas_cobertura,
    }


@router.get("/schedule")
def get_schedule(
    start_date: Optional[str] = None,
    days: int = Query(default=7, ge=1, le=31),
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    unidad: Optional[str] = None,
):
    start = date.fromisoformat(start_date) if start_date else hoy_ar()
    fechas = [start + timedelta(days=i) for i in range(days)]
    years = sorted({d.year for d in fechas})
    feriados: dict[str, str] = {}
    for y in years:
        feriados.update(feriados_argentina(y))

    emps = filter_employees(get_all_employees(), razon_social, local, unidad)
    matrix = []
    for e in emps:
        cells = []
        for d in fechas:
            eff = _turno_efectivo(e, d)
            cells.append(
                {
                    "fecha": d.isoformat(),
                    "es_feriado": d.isoformat() in feriados,
                    "feriado_nombre": feriados.get(d.isoformat()),
                    **eff,
                }
            )
        matrix.append(
            {
                "employee_id": e["id"],
                "nombre": e["nombre"],
                "local": e["local"],
                "unidad_negocio": e["unidad_negocio"],
                "rol": e["rol"],
                "cells": cells,
            }
        )

    # Use the same planner and weekly minima for the legacy endpoint.
    from app.planner_engine import build_plan
    coverage_plan=build_plan(get_all_employees(),[start],get_branch_rules_settings(),store.data,_turno_base,_match_area_rule)
    groups={}
    for c in coverage_plan["coverage"]:
        if razon_social and razon_social!="Todas" and c["razon_social"]!=razon_social:continue
        if local and local!="Todas" and c["local"]!=local:continue
        if unidad and unidad!="Todas" and not _match_area_rule(unidad,"",c["area"]):continue
        key=(c["local"],c["area"])
        if key not in groups:
            groups[key]={"local":c["local"],"unidad":c["area"],"activos":c["confirmados"],"minimo":c["minimo"],"cumple":c["deficit_confirmado"]==0}
        else:
            groups[key]["activos"]=min(groups[key]["activos"],c["confirmados"])
            groups[key]["cumple"]=groups[key]["cumple"] and c["deficit_confirmado"]==0
    cobertura=list(groups.values())

    return {
        "start_date": start.isoformat(),
        "fechas": [
            {
                "fecha": d.isoformat(),
                "dia_semana": DIAS_SEMANA[d.weekday()],
                "es_feriado": d.isoformat() in feriados,
                "feriado_nombre": feriados.get(d.isoformat()),
            }
            for d in fechas
        ],
        "feriados": feriados,
        "matrix": matrix,
        "cobertura": cobertura,
    }


@router.post("/schedule/replacements")
def create_replacement(payload: ReplacementCreate):
    return store.set_replacement(
        fecha=payload.fecha,
        employee_id=payload.employee_id,
        turno=payload.turno,
        reemplazo_por=payload.reemplazo_por,
        usuario=payload.usuario,
        rol=payload.rol,
    )


@router.get("/schedule/check")
def check_schedule_assignment(employee_id: str, fecha: str, target_branch: Optional[str] = None):
    """Coteja vacaciones, feriados AR y compañeros asignados ese día en la sucursal origen o destino."""
    all_emps = get_all_employees()
    emp = next((e for e in all_emps if e["id"] == employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Empleado no encontrado.")

    eval_branch = target_branch if (target_branch and target_branch != "Todas") else emp["local"]

    d = date.fromisoformat(fecha)
    feriados = feriados_argentina(d.year)
    es_feriado = fecha in feriados
    feriado_nombre = feriados.get(fecha)

    # Cotejar vacaciones/licencias programadas (aprobadas o pendientes)
    vacaciones_conflicto = [
        {
            "id": v["id"],
            "tipo": v["tipo"],
            "inicio": v["inicio"],
            "fin": v["fin"],
            "estado": v["estado"],
        }
        for v in store.data.get("vacations", [])
        if v["employee_id"] == employee_id and v["inicio"] <= fecha <= v["fin"] and v["estado"] != "Rechazada"
    ]

    turno_actual = _turno_efectivo(emp, d)

    # Compañeros en la sucursal destino (o base) que trabajan ese día
    companeros = []
    activos_misma_unidad = 0
    for other in all_emps:
        if other["local"] != eval_branch or other["id"] == employee_id:
            continue
        eff = _turno_efectivo(other, d)
        if eff["tipo"] in ("laboral", "reemplazo"):
            if other["unidad_negocio"] == emp["unidad_negocio"]:
                activos_misma_unidad += 1
            companeros.append(
                {
                    "employee_id": other["id"],
                    "nombre": other["nombre"],
                    "rol": other["rol"],
                    "unidad_negocio": other["unidad_negocio"],
                    "turno": eff["turno"],
                    "tipo": eff["tipo"],
                }
            )

    minimo_unidad = DOTACION_MINIMA_DEFECTO.get(emp["unidad_negocio"], 1)

    return {
        "employee": {
            "id": emp["id"],
            "nombre": emp["nombre"],
            "razon_social": emp.get("razon_social", ""),
            "local": emp["local"],
            "sucursal_evaluada": eval_branch,
            "unidad_negocio": emp["unidad_negocio"],
            "rol": emp["rol"],
        },
        "fecha": fecha,
        "dia_semana": DIAS_SEMANA[d.weekday()],
        "es_feriado": es_feriado,
        "feriado_nombre": feriado_nombre,
        "turno_actual": turno_actual,
        "vacaciones_conflicto": vacaciones_conflicto,
        "companeros_dia": companeros,
        "activos_misma_unidad": activos_misma_unidad,
        "minimo_unidad": minimo_unidad,
    }


@router.get("/vacations")
def list_vacations(local: Optional[str] = None, anio: Optional[int] = Query(None, ge=1900, le=2100),
                   razon_social: Optional[str] = None, unidad: Optional[str] = None):
    year = anio or hoy_ar().year
    emps = filter_employees(get_all_employees(), razon_social, local, unidad)
    emp_map = {e["id"]: e for e in emps}
    records = store.data.get("vacations", [])
    solicitudes = [
        {**s, "nombre": emp_map[s["employee_id"]].get("nombre_oficial") or emp_map[s["employee_id"]]["nombre"],
         "local": emp_map[s["employee_id"]]["local"]}
        for s in records if s.get("employee_id") in emp_map and
        (anio is None or interval_days(s, year) or s.get("periodo_vacacional") == year)
    ]
    saldos = []
    for e in emps:
        if e.get("estado_laboral") == "Desvinculado":
            continue
        own = [r for r in records if r.get("employee_id") == e["id"]]
        right = entitlement(e, year)
        cal = calendar_balance(own, year, hoy_ar())
        assigned, pending_assigned = legal_balance(own, year)
        days = right["dias_lct"]
        # Calendar projection is not a confirmed legal balance for unassigned records.
        projected = max(0, days-cal["dias_aprobados"]) if days is not None else None
        legal = max(0, days-assigned) if days is not None else None
        pay_plan = payroll_projection(e, year, hoy_ar().month, configured_payment_rules(store.data.get("payment_calendar")))
        jornal, total, plus = calcular_plus_vacacional(habitual_monthly(pay_plan), days) if days is not None else (None, None, None)
        saldos.append({
            "employee_id": e["id"], "nombre": e.get("nombre_oficial") or e["nombre"],
            "local": e["local"], "unidad_negocio": e["unidad_negocio"],
            **right, **cal, "saldo_disponible": projected,
            "dias_imputados": assigned, "dias_pendientes_imputados": pending_assigned,
            "saldo_periodo": legal, "exceso_calendario": max(0, cal["dias_aprobados"]-days) if days is not None else None,
            "exceso_periodo": max(0, assigned-days) if days is not None else None,
            "jornal_vacacional": jornal, "monto_vacaciones_est": total, "plus_vacacional_est": plus,
        })
    return {"anio": year, "hoy": hoy_ar().isoformat(), "solicitudes": solicitudes, "saldos": saldos}


@router.put("/vacation-eligibility/{employee_id}/{year}")
def update_vacation_eligibility(employee_id: str, year: int, payload: dict):
    employee = next((e for e in get_all_employees() if e["id"] == employee_id), None)
    if not employee:
        raise HTTPException(404, "Trabajador no encontrado.")
    if not 1900 <= year <= 2100:
        raise HTTPException(400, "Año inválido.")
    evidence = dict(employee.get("vacation_eligibility") or {})
    if payload.get("quitar") is True:
        evidence.pop(str(year), None)
    else:
        worked, working = payload.get("dias_computables"), payload.get("dias_habiles")
        if type(worked) is not int or type(working) is not int or not 0 <= worked <= working <= 366 or working == 0:
            raise HTTPException(400, "Registra días enteros: 0 <= computables <= hábiles <= 366; hábiles mayor a cero.")
        evidence[str(year)] = {"dias_computables": worked, "dias_habiles": working}
    store.update_employee_override(employee_id, {"vacation_eligibility": evidence},
        usuario=str(payload.get("usuario") or "Administrador"), rol=str(payload.get("rol") or "Gerente de Recursos Humanos"))
    return entitlement({**employee, "vacation_eligibility": evidence}, year)


@router.patch("/vacations/{vac_id}/seguimiento")
def vacation_followup(vac_id: str, payload: dict):
    item = next((r for r in store.data.get("vacations", []) if r.get("id") == vac_id), None)
    if not item:
        raise HTTPException(404, "Solicitud no encontrada.")
    if not is_vacation(item.get("tipo")) or item.get("estado") == "Rechazada":
        raise HTTPException(400, "Seguimiento solo para vacaciones no rechazadas.")
    changes = {}
    if "periodo_vacacional" in payload:
        period = payload["periodo_vacacional"]
        if period is not None and (type(period) is not int or not 1900 <= period <= 2100):
            raise HTTPException(400, "Año de derecho inválido.")
        changes["periodo_vacacional"] = period
    for key in ("disfrute_confirmado", "pago_confirmado"):
        if key in payload:
            if type(payload[key]) is not bool or item.get("estado") != "Aprobada":
                raise HTTPException(400, "Seguimiento de disfrute/pago solo para vacaciones aprobadas.")
            if key == "disfrute_confirmado" and payload[key] and item["fin"] >= hoy_ar().isoformat():
                raise HTTPException(400, "El período debe haber finalizado antes de confirmar el disfrute.")
            changes[key] = payload[key]
    if changes:
        item.update(changes)
        store.add_audit(usuario=str(payload.get("usuario") or "Administrador"),
                        rol=str(payload.get("rol") or "Gerente de Recursos Humanos"), accion="SEGUIMIENTO_VACACIONES",
                        entidad=item["employee_id"], detalle=f"{vac_id}: {changes}")
    return item


@router.post("/vacations")
def create_vacation(payload: VacationCreate):
    try:
        inicio, fin = date.fromisoformat(payload.inicio), date.fromisoformat(payload.fin)
    except ValueError:
        raise HTTPException(400, "Fechas inválidas.")
    if fin < inicio:
        raise HTTPException(400, "La fecha final debe ser igual o posterior al inicio.")
    if any(v["employee_id"]==payload.employee_id and v["estado"]!="Rechazada" and v["inicio"]<=payload.fin and payload.inicio<=v["fin"] for v in store.data.get("vacations",[])):
        raise HTTPException(409, "El trabajador ya tiene una licencia pendiente o aprobada en esas fechas.")
    emp = next((e for e in get_all_employees() if e["id"] == payload.employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Empleado no encontrado.")
    return store.create_vacation(
        employee=emp,
        tipo=payload.tipo,
        inicio=payload.inicio,
        fin=payload.fin,
        observacion=payload.observacion,
        usuario=payload.usuario,
        rol=payload.rol,
    )


@router.patch("/vacations/{vac_id}")
def resolve_vacation(vac_id: str, payload: VacationAction):
    if payload.estado not in ("Aprobada", "Rechazada"):
        raise HTTPException(400, "Estado inválido.")
    item = next((v for v in store.data.get("vacations", []) if v.get("id") == vac_id), None)
    if payload.estado == "Rechazada" and item and (item.get("disfrute_confirmado") or item.get("pago_confirmado")):
        raise HTTPException(409, "Retira primero las confirmaciones de disfrute y pago.")
    if payload.estado == "Aprobada" and item:
        if item.get("auto_vacaciones") and item["estado"] != "Aprobada":
            from app.routers.planner import recheck_auto_vacation
            recheck_auto_vacation(item)
        if any(v.get("id") != vac_id and v.get("employee_id") == item["employee_id"]
               and v.get("estado") == "Aprobada" and v.get("inicio", "") <= item["fin"]
               and item["inicio"] <= v.get("fin", "") for v in store.data.get("vacations", [])):
            raise HTTPException(409, "Ya existe una licencia aprobada para esas fechas.")
        if any(a.get("employee_id") == item["employee_id"] and item["inicio"] <= a.get("fecha", "") <= item["fin"]
               for a in store.data.get("planner_absences", {}).values()):
            raise HTTPException(409, "Existe ausentismo registrado para esas fechas. Revisa el cruce antes de aprobar.")
    updated = store.update_vacation_status(
        vac_id=vac_id,
        estado=payload.estado,
        observacion=payload.observacion,
        usuario=payload.usuario,
        rol=payload.rol,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Solicitud no encontrada.")
    return updated


@router.get("/advances")
def list_advances(local: Optional[str] = None):
    items = store.data.get("advances", [])
    if local and local != "Todas":
        items = [i for i in items if i["local"] == local]
    return {"items": items}


@router.post("/advances")
def create_advance(payload: AdvanceCreate):
    emp = next((e for e in get_all_employees() if e["id"] == payload.employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Empleado no encontrado.")
    return store.create_advance(
        employee=emp,
        monto=payload.monto,
        fecha_pago_prevista=payload.fecha_pago_prevista,
        motivo=payload.motivo,
        usuario=payload.usuario,
        rol=payload.rol,
    )


@router.patch("/advances/{adv_id}")
def resolve_advance(adv_id: str, payload: AdvanceAction):
    updated = store.update_advance_status(
        adv_id=adv_id,
        estado=payload.estado,
        usuario=payload.usuario,
        rol=payload.rol,
    )
    if not updated:
        raise HTTPException(status_code=404, detail="Anticipo no encontrado.")
    return updated


@router.get("/alerts")
def list_alerts(local: Optional[str] = None):
    emps = get_all_employees()
    alerts = build_alerts(emps)
    if local and local != "Todas":
        alerts = [a for a in alerts if a["local"] == local]
    return {"total": len(alerts), "items": alerts}


@router.patch("/alerts/{alert_id}")
def resolve_alert(alert_id: str, payload: AlertAction):
    return store.update_alert_state(
        alert_id=alert_id,
        estado=payload.estado,
        enviar_whatsapp=payload.enviar_whatsapp and not alert_id.startswith("ALR-DOC-") and not any(v.get("solo_local") and alert_id==f"ALR-VAC-{v.get('id')}" for v in store.data.get("vacations",[])),
        usuario=payload.usuario,
        rol=payload.rol,
    )


@router.post("/alerts/dispatch-digest")
def dispatch_alerts_digest():
    from app.notifier import notifications_blocked
    if notifications_blocked():
        raise HTTPException(409,"Envíos bloqueados en entorno de prueba.")
    """Envía por correo real (YAML) un resumen de las alertas críticas/pendientes activas."""
    from app.notifier import send_email_acs
    from app.routers.requests import load_notifications_config

    alerts = [a for a in build_alerts(get_all_employees()) if a["estado"] != "Resuelto" and not a.get("solo_local")]
    criticas = [a for a in alerts if a["prioridad"] in ("Alta", "Media")]
    if not criticas:
        return {"sent": False, "reason": "No hay alertas críticas o medias pendientes."}

    cfg = load_notifications_config()
    emails = cfg.get("notifications", {}).get("email", {}).get("recipients", ["nestor.allende@outlook.com"])
    lines = [f"- [{a['prioridad']}] ({a['tipo']} · {a['local']}) {a['mensaje']}" for a in criticas[:25]]
    res = send_email_acs(
        to_emails=emails,
        subject=f"[El Luchador RRHH] Resumen de {len(criticas)} alertas activas (vencimientos y solicitudes)",
        plain_text="Resumen automático de alertas activas en El Luchador RRHH:\n\n" + "\n".join(lines) + "\n\nVer en: https://witty-island-0859de90f.4.azurestaticapps.net",
    )
    store.add_audit(
        usuario="Sistema",
        rol="Motor de Alertas",
        accion="DESPACHO_RESUMEN_ALERTAS",
        entidad="Centro de Alertas",
        detalle=f"{len(criticas)} alertas enviadas a {', '.join(emails)} (sent={res.get('sent')})",
    )
    return {"count": len(criticas), "recipients": emails, **res}


@router.post("/alerts/custom")
def create_custom_alert(payload: dict[str, Any]):
    import uuid
    from app.notifier import send_email_acs
    from app.routers.requests import load_notifications_config

    canal = payload.get("canal", "correo")  # correo | whatsapp | ambos
    local = payload.get("local", "Todas")
    tipo = payload.get("tipo", "Comunicado")
    prioridad = payload.get("prioridad", "Media")
    destinatario_tipo = payload.get("destinatario_tipo", "todos")  # todos | empleado | manual
    destinatario_valor = str(payload.get("destinatario_valor", "")).strip()
    mensaje = str(payload.get("mensaje", "")).strip()
    if not mensaje:
        raise HTTPException(status_code=400, detail="El mensaje es obligatorio.")

    cfg = load_notifications_config()
    default_emails = cfg.get("notifications", {}).get("email", {}).get("recipients", ["nestor.allende@outlook.com"])
    target_emails: list[str] = []
    destinatario_label = "Todos (YAML)"

    if destinatario_tipo == "manual" and destinatario_valor:
        destinatario_label = destinatario_valor
        if "@" in destinatario_valor:
            target_emails = [destinatario_valor]
        else:
            target_emails = default_emails
    elif destinatario_tipo == "empleado" and destinatario_valor:
        emp = next((e for e in get_all_employees() if e["id"] == destinatario_valor), None)
        destinatario_label = f"{emp['nombre']} ({emp['id']})" if emp else destinatario_valor
        target_emails = default_emails
    else:
        target_emails = default_emails

    email_result = {"sent": False, "reason": "Canal sin correo"}
    if canal in ("correo", "ambos"):
        email_result = send_email_acs(
            to_emails=target_emails,
            subject=f"[El Luchador RRHH] {tipo} — {destinatario_label}",
            plain_text=(
                f"Aviso desde el Centro de Alertas de El Luchador RRHH:\n\n"
                f"Tipo: {tipo}\n"
                f"Sucursal: {local}\n"
                f"Destinatario: {destinatario_label}\n"
                f"Mensaje:\n{mensaje}\n"
            ),
        )

    aid = f"ALR-MAN-{str(uuid.uuid4())[:6].upper()}"
    item = {
        "id": aid,
        "tipo": tipo,
        "prioridad": prioridad,
        "local": local,
        "empleado": destinatario_label,
        "employee_id": destinatario_valor if destinatario_tipo == "empleado" else None,
        "mensaje": f"[Para: {destinatario_label}] {mensaje}",
        "estado": "Pendiente",
        "canal": canal,
        "enviada_whatsapp": canal in ("whatsapp", "ambos"),
        "enviada_correo": email_result.get("sent", False),
        "email_detalle": email_result,
    }
    store.data.setdefault("custom_alerts", []).insert(0, item)
    store.add_audit(
        usuario=payload.get("usuario", "Administrador"),
        rol=payload.get("rol", "Gerente de Recursos Humanos"),
        accion="CREAR_ALERTA_MANUAL",
        entidad=aid,
        detalle=f"[{tipo}] Para: {destinatario_label} | Canal: {canal} | Email enviado: {email_result.get('sent')}",
    )
    return item


@router.get("/audit")
def list_audit(limit: int = Query(default=100, ge=1, le=500)):
    from datetime import timezone
    from app.database import ActividadAuditoriaSQL, Base, SessionLocal, engine

    sql_items: list[dict[str, Any]] = []
    try:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            rows = (
                db.query(ActividadAuditoriaSQL)
                .order_by(ActividadAuditoriaSQL.id.desc())
                .limit(limit)
                .all()
            )
            for r in rows:
                sql_items.append(
                    {
                        "id": f"SQL-{r.id}",
                        "timestamp": r.fecha_hora,
                        "usuario": r.usuario,
                        "modulo": r.seccion,
                        "accion": r.accion,
                        "detalle": r.detalle,
                    }
                )
        finally:
            db.close()
    except Exception:
        pass

    legacy = store.data.get("audit_log", [])[:limit]
    combined = sql_items + [
        {
            "id": x.get("id", ""),
            "timestamp": x.get("timestamp", ""),
            "usuario": x.get("usuario", "Administrador"),
            "modulo": x.get("modulo", "RRHH"),
            "accion": x.get("accion", "").replace("_", " ").title(),
            "detalle": x.get("detalle", ""),
        }
        for x in legacy
    ]
    return {"items": combined[:limit]}


@router.post("/audit/events")
def log_audit_event(payload: dict[str, Any]):
    """Guarda en Azure SQL una interacción relevante del usuario logueado."""
    from datetime import datetime, timedelta, timezone
    from app.database import ActividadAuditoriaSQL, Base, SessionLocal, engine

    tz_ar = timezone(timedelta(hours=-3))
    ahora_ar = datetime.now(tz_ar).strftime("%d/%m/%Y %H:%M:%S")

    usuario = str(payload.get("usuario") or "Usuario autenticado").strip()
    seccion = str(payload.get("seccion") or "Plataforma RRHH").strip()
    accion = str(payload.get("accion") or "Actividad registrada").strip()
    detalle = str(payload.get("detalle") or "").strip()

    try:
        Base.metadata.create_all(bind=engine)
        db = SessionLocal()
        try:
            row = ActividadAuditoriaSQL(
                fecha_hora=ahora_ar,
                usuario=usuario,
                seccion=seccion,
                accion=accion,
                detalle=detalle,
            )
            db.add(row)
            db.commit()
            return {"ok": True, "id": row.id, "fecha_hora": ahora_ar}
        finally:
            db.close()
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


@router.get("/settings/notifications")
def get_notification_settings():
    """Devuelve los correos de administradores persistidos en Azure SQL (o fallback de notifications.yaml)."""
    saved = store.data.get("admin_emails")
    if isinstance(saved, list) and len(saved) > 0:
        return {"emails": saved, "source": "azure_sql"}

    # Fallback inicial desde notifications.yaml
    import yaml
    from app.config import BASE_DIR

    cfg_path = BASE_DIR / "config" / "notifications.yaml"
    emails: list[str] = []
    if cfg_path.exists():
        try:
            cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
            emails = cfg.get("notifications", {}).get("email", {}).get("recipients", []) or []
        except Exception:
            emails = []
    return {"emails": emails, "source": "notifications_yaml"}


@router.put("/settings/notifications")
def update_notification_settings(payload: dict[str, Any]):
    """Guarda los correos de administradores en Azure SQL para alertas y solicitudes."""
    raw = payload.get("emails") or []
    clean = []
    for item in raw:
        e = str(item).strip().lower()
        if e and "@" in e and e not in clean:
            clean.append(e)

    store.data["admin_emails"] = clean
    store.log_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol") or "Gerente de Recursos Humanos"),
        modulo="Configuración",
        accion="Actualizó correos de administradores",
        detalle=f"Destinatarios configurados ({len(clean)}): {', '.join(clean)}",
    )
    store.save()
    return {"ok": True, "emails": clean, "source": "azure_sql"}


# Modo de pruebas controlado por variable de entorno (false en producción, true solo si se define en .env local)
WEEKLY_SCHEDULE_TEST_MODE = os.getenv("WEEKLY_SCHEDULE_TEST_MODE", "false").strip().lower() == "true"

DEFAULT_SCHEDULE_DISPATCH = {
    "enabled": not WEEKLY_SCHEDULE_TEST_MODE,
    "day_of_week": "friday",  # Viernes 16:00 AR (acuerdo Cecilia/Cristian)
    "hour_ar": "16:00",       # Hora Argentina (UTC-3)
    "channels": {"email": not WEEKLY_SCHEDULE_TEST_MODE, "whatsapp": False},
    "format": "xlsx",
    "link_ttl_hours": 24,
    "last_sent_week": None,
    "test_mode": WEEKLY_SCHEDULE_TEST_MODE,
}


@router.get("/settings/schedule-dispatch")
def get_schedule_dispatch_settings():
    cfg = dict(DEFAULT_SCHEDULE_DISPATCH)
    saved = store.data.get("schedule_dispatch_config")
    if isinstance(saved, dict):
        cfg.update(saved)
    cfg["test_mode"] = WEEKLY_SCHEDULE_TEST_MODE
    if WEEKLY_SCHEDULE_TEST_MODE:
        cfg.update(enabled=False, channels={"email": False, "whatsapp": False}, test_mode=True)
    return cfg


@router.put("/settings/schedule-dispatch")
def update_schedule_dispatch_settings(payload: dict[str, Any]):
    cfg = get_schedule_dispatch_settings()
    if "enabled" in payload:
        cfg["enabled"] = bool(payload["enabled"])
    if payload.get("day_of_week") in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"):
        cfg["day_of_week"] = payload["day_of_week"]
    if isinstance(payload.get("hour_ar"), str) and ":" in payload["hour_ar"]:
        cfg["hour_ar"] = payload["hour_ar"].strip()[:5]
    if isinstance(payload.get("channels"), dict):
        cfg["channels"] = {
            "email": bool(payload["channels"].get("email", True)),
            "whatsapp": bool(payload["channels"].get("whatsapp", False)),
        }
    if payload.get("format") in ("xlsx", "pdf", "both"):
        cfg["format"] = payload["format"]
    cfg.setdefault("format", "xlsx")
    cfg["link_ttl_hours"] = 24
    # Ninguna configuración guardada ni petición de API puede activar envíos en pruebas.
    if WEEKLY_SCHEDULE_TEST_MODE:
        cfg.update(enabled=False, channels={"email": False, "whatsapp": False}, test_mode=True)
    else:
        cfg["last_sent_week"] = None
    store.data["schedule_dispatch_config"] = cfg
    store.log_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol") or "Gerente de Recursos Humanos"),
        modulo="Configuración",
        accion="Actualizó programación de envío de horarios",
        detalle=f"Envío automático {'activo' if cfg['enabled'] else 'pausado'}: {cfg['day_of_week']} {cfg['hour_ar']} hs (AR) · Formato: {cfg['format'].upper()}.",
    )
    store.save()
    return {"ok": True, **cfg}


@router.post("/schedule/dispatch-weekly")
def dispatch_weekly_schedules(payload: Optional[dict[str, Any]] = None):
    from app.notifier import notifications_blocked
    if notifications_blocked():
        raise HTTPException(409,"Envíos bloqueados en entorno de prueba.")
    """Genera los horarios semanales (Excel y/o PDF):
    - En modo de pruebas solo genera archivos; no envía mensajes a nadie.
    - Fuera de modo de pruebas, empleados reciben el archivo de su sucursal.
    - Administradores: reciben UN solo Excel unificado (pestañas por sucursal + 'Cobertura Diaria') y/o UN solo PDF unificado,
      generados exactamente desde la misma matriz semanal para garantizar 100% de coincidencia.
    """
    from app.notifier import send_email_acs, send_whatsapp_meta
    from app.schedule_exporter import (
        build_branch_schedule_pdf,
        build_branch_schedule_xlsx,
        build_consolidated_schedule_pdf,
        build_consolidated_schedule_xlsx,
        next_monday,
        store_schedule_and_get_24h_url,
    )

    body = payload or {}
    cfg = get_schedule_dispatch_settings()
    file_format = str(body.get("format") or cfg.get("format") or "xlsx").lower()
    if file_format not in ("xlsx", "pdf", "both"):
        file_format = "xlsx"

    week_start = next_monday()
    date_tag = week_start.strftime("%d-%m-%Y")
    fechas = [week_start + timedelta(days=i) for i in range(7)]
    all_emps = [e for e in get_all_employees() if (e.get("estado_laboral") or "Activo") != "Desvinculado"]
    api_base = str(body.get("api_base_url") or "").strip()

    branches_out: list[dict[str, Any]] = []
    branches_data: list[dict[str, Any]] = []
    admin_emails = get_notification_settings().get("emails", [])
    branch_rules_map = get_branch_rules_settings()

    for branch in sorted({e["local"] for e in all_emps}):
        sub_emps = [e for e in all_emps if e["local"] == branch]
        if not sub_emps:
            continue
        rs = sub_emps[0].get("razon_social", "")
        b_rule = branch_rules_map.get(branch) or {"minimos_area": DOTACION_MINIMA_DEFECTO}
        rows, coverage_report, deficit_alerts, rebalanced_count = _build_branch_week_with_minima(
            branch, sub_emps, fechas, b_rule
        )
        # Guardar exactamente la misma matriz calculada para el consolidado de administradores
        branches_data.append(
            {
                "branch": branch,
                "razon_social": rs,
                "rows": rows,
                "coverage_report": coverage_report,
                "rebalanced_count": rebalanced_count,
            }
        )

        safe_branch = branch.replace(" ", "_")
        xlsx_bytes = build_branch_schedule_xlsx(
            branch,
            rs,
            week_start,
            rows,
            coverage_report=coverage_report,
            rebalanced_count=rebalanced_count,
        )
        link_info = store_schedule_and_get_24h_url(
            branch=branch,
            week_start=week_start,
            xlsx_bytes=xlsx_bytes,
            ttl_hours=24,
            api_base_url=api_base,
        )

        emps_with_email = [e for e in sub_emps if e.get("email") and "@" in str(e.get("email"))]
        emp_phones = [str(e.get("celular") or "") for e in sub_emps if e.get("celular")]

        fmt_label = {"xlsx": "Excel (.xlsx)", "pdf": "PDF (.pdf)", "both": "Excel y PDF"}[file_format]
        email_results: list[dict[str, Any]] = []
        if not WEEKLY_SCHEDULE_TEST_MODE and cfg["channels"].get("email") and emps_with_email:
            for emp_target in emps_with_email:
                personal_attachments: list[dict[str, Any]] = []
                if file_format in ("xlsx", "both"):
                    emp_xlsx = build_branch_schedule_xlsx(
                        branch,
                        rs,
                        week_start,
                        rows,
                        coverage_report=coverage_report,
                        rebalanced_count=rebalanced_count,
                        highlight_employee_id=emp_target["id"],
                    )
                    personal_attachments.append(
                        {
                            "name": f"Horario_{safe_branch}_{date_tag}.xlsx",
                            "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                            "content_bytes": emp_xlsx,
                        }
                    )
                if file_format in ("pdf", "both"):
                    emp_pdf = build_branch_schedule_pdf(
                        branch,
                        rs,
                        week_start,
                        rows,
                        coverage_report=coverage_report,
                        rebalanced_count=rebalanced_count,
                        highlight_employee_id=emp_target["id"],
                    )
                    personal_attachments.append(
                        {
                            "name": f"Horario_{safe_branch}_{date_tag}.pdf",
                            "content_type": "application/pdf",
                            "content_bytes": emp_pdf,
                        }
                    )
                res_emp = send_email_acs(
                    to_emails=[str(emp_target["email"]).strip()],
                    subject=f"El Luchador · Tu horario semanal ({branch} — desde {week_start.strftime('%d/%m/%Y')})",
                    plain_text=(
                        f"Hola {emp_target['nombre']},\n\n"
                        f"Adjuntamos en formato {fmt_label} el horario semanal de {branch} del {week_start.strftime('%d/%m/%Y')} al "
                        f"{(week_start + timedelta(days=6)).strftime('%d/%m/%Y')}.\n"
                        f"Tu fila aparece resaltada en amarillo para que ubiques rápidamente tus turnos y los de tus compañeros.\n\n"
                        f"El Luchador · RRHH"
                    ),
                    attachments=personal_attachments,
                )
                email_results.append({"employee_id": emp_target["id"], "email": emp_target["email"], **res_emp})
        email_res = {"sent_count": sum(1 for r in email_results if r.get("sent")), "details": email_results} if email_results else None

        wa_res = None
        if not WEEKLY_SCHEDULE_TEST_MODE and cfg["channels"].get("whatsapp") and emp_phones:
            wa_res = send_whatsapp_meta(
                to_phones=emp_phones,
                message=(
                    f"*El Luchador · Horario Semanal ({branch})*\n"
                    f"Semana del {week_start.strftime('%d/%m/%Y')}.\n"
                    f"Descarga el horario (válido 24h): {link_info['url']}"
                ),
            )

        branches_out.append(
            {
                "branch": branch,
                "razon_social": rs,
                "employees_count": len(sub_emps),
                "employee_emails_sent": sum(1 for r in email_results if r.get("sent")),
                "format": file_format,
                "rebalanced_days_off": rebalanced_count,
                "deficits": deficit_alerts,
                "coverage_ok": len(deficit_alerts) == 0,
                "filename": link_info["filename"],
                "download_url": link_info["url"],
                "expires_at": link_info["expires_at"],
                "storage": link_info["storage"],
                "email_result": email_res,
                "whatsapp_result": wa_res,
            }
        )

    # Generar UN solo Excel consolidado y/o UN solo PDF consolidado para administradores (misma fuente de verdad)
    admin_attachments: list[dict[str, Any]] = []
    consolidated_link_info: dict[str, Any] | None = None
    if branches_data:
        consolidated_xlsx = build_consolidated_schedule_xlsx(week_start, branches_data)
        consolidated_link_info = store_schedule_and_get_24h_url(
            branch="consolidado_todas_sucursales",
            week_start=week_start,
            xlsx_bytes=consolidated_xlsx,
            ttl_hours=24,
            api_base_url=api_base,
        )
        if file_format in ("xlsx", "both"):
            admin_attachments.append(
                {
                    "name": f"Horarios_Consolidado_El_Luchador_{date_tag}.xlsx",
                    "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    "content_bytes": consolidated_xlsx,
                }
            )
        if file_format in ("pdf", "both"):
            consolidated_pdf = build_consolidated_schedule_pdf(week_start, branches_data)
            admin_attachments.append(
                {
                    "name": f"Horarios_Consolidado_El_Luchador_{date_tag}.pdf",
                    "content_type": "application/pdf",
                    "content_bytes": consolidated_pdf,
                }
            )

    # Correo resumen a administradores con el archivo consolidado único adjunto
    admin_email_res = None
    if not WEEKLY_SCHEDULE_TEST_MODE and cfg["channels"].get("email") and admin_emails and branches_out:
        fmt_label = {"xlsx": "Excel unificado (.xlsx)", "pdf": "PDF unificado (.pdf)", "both": "Excel y PDF unificados"}[file_format]
        lines = [
            f"Horarios semanales consolidados (semana del {week_start.strftime('%d/%m/%Y')} al {(week_start + timedelta(days=6)).strftime('%d/%m/%Y')}).",
            f"Adjuntamos el documento en formato {fmt_label} con una hoja/sección por cada sucursal y la pestaña/sección final de Cobertura Diaria y Dotación Mínima (100% idéntico a lo enviado a los empleados):\n",
        ]
        for b in branches_out:
            status_txt = (
                "Cobertura mínima cumplida"
                if b["coverage_ok"]
                else f"ALERTA DÉFICIT ({' | '.join(b['deficits'])})"
            )
            lines.append(
                f"- {b['branch']} ({b['razon_social']}, {b['employees_count']} pers.): {status_txt}"
            )
        lines.append("\nNota: Los registros 'Sin identificar' o 'Posible duplicado' no cuentan como cobertura real.")
        lines.append("El Luchador · Plataforma RRHH")
        admin_email_res = send_email_acs(
            to_emails=admin_emails,
            subject=f"El Luchador RRHH · Horarios Consolidados ({week_start.strftime('%d/%m/%Y')})",
            plain_text="\n".join(lines),
            attachments=admin_attachments,
        )

    if not WEEKLY_SCHEDULE_TEST_MODE:
        cfg["last_sent_week"] = week_start.isoformat()
    store.data["schedule_dispatch_config"] = cfg
    store.log_audit(
        usuario=str(body.get("usuario") or "Sistema (Envío Semanal)"),
        rol=str(body.get("rol") or "Gerente de Recursos Humanos"),
        modulo="Turnos & Feriados",
        accion=f"Generó horarios semanales consolidados ({file_format.upper()})" + (" sin envíos (pruebas)" if WEEKLY_SCHEDULE_TEST_MODE else " con intento de envío"),
        detalle=f"Semana {week_start.strftime('%d/%m/%Y')} — {len(branches_out)} sucursales ({len(admin_attachments)} archivo(s) consolidado(s) adjunto(s) para admins).",
    )
    store.save()
    return {
        "ok": True,
        "test_mode": WEEKLY_SCHEDULE_TEST_MODE,
        "week_start": week_start.isoformat(),
        "consolidated_download_url": consolidated_link_info["url"] if consolidated_link_info else None,
        "branches": branches_out,
        "admin_notified": admin_email_res,
    }


@router.get("/schedule/download/{token}")
def download_local_schedule(token: str):
    from fastapi.responses import FileResponse
    from app.schedule_exporter import resolve_local_download_token

    found = resolve_local_download_token(token)
    if not found:
        raise HTTPException(status_code=410, detail="El enlace de descarga expiró (validez máxima: 24 horas).")
    path, filename = found
    return FileResponse(
        path=str(path),
        filename=filename,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.get("/productivity")
def get_productivity(local: Optional[str] = None):
    emps = filter_employees(get_all_employees(), local=local)
    # Estructura preparada para Etapa 2 (conexión POS)
    items = []
    for e in emps:
        if e["atiende_publico"].lower() in ("si", "sí") or e["unidad_negocio"] in ("Cajas / Facturación", "Carnicería", "Verdulería", "Fiambrería"):
            s = semilla("pos-" + e["id"])
            ops = 45 + (s % 95)
            ticket_prom = 18500 + (s % 14000)
            items.append(
                {
                    "employee_id": e["id"],
                    "nombre": e["nombre"],
                    "local": e["local"],
                    "unidad_negocio": e["unidad_negocio"],
                    "rol": e["rol"],
                    "operaciones_turno_est": ops,
                    "ticket_promedio_est": ticket_prom,
                    "volumen_estimado_ars": ops * ticket_prom,
                    "origen_datos": "Simulación preparada para Etapa 2 (POS)",
                }
            )
    return {"items": items}


@router.post("/employees")
def hire_employee(payload: dict[str, Any]):
    """Contrata (da de alta) un nuevo trabajador y lo suma al padrón activo."""
    primer_nombre = str(payload.get("primer_nombre", "")).strip()
    segundo_nombre = str(payload.get("segundo_nombre", "")).strip()
    primer_apellido = str(payload.get("primer_apellido", "")).strip()
    segundo_apellido = str(payload.get("segundo_apellido", "")).strip()
    nombres = str(payload.get("nombres", "")).strip() or f"{primer_nombre} {segundo_nombre}".strip()
    apellidos = str(payload.get("apellidos", "")).strip() or f"{primer_apellido} {segundo_apellido}".strip()
    apodo = str(payload.get("apodo", "")).strip()
    nombre = str(payload.get("nombre", "")).strip()
    if nombres or apellidos:
        nombre = f"{nombres} {apellidos}".strip()
    elif nombre:
        parts = nombre.split()
        nombres = " ".join(parts[:-1]) if len(parts) >= 2 else nombre
        apellidos = parts[-1] if len(parts) >= 2 else ""
    if not primer_nombre and nombres:
        np = nombres.split()
        primer_nombre = np[0]
        segundo_nombre = " ".join(np[1:]) if len(np) > 1 else ""
    if not primer_apellido and apellidos:
        ap = apellidos.split()
        primer_apellido = ap[0]
        segundo_apellido = " ".join(ap[1:]) if len(ap) > 1 else ""
    local = str(payload.get("local", "Entrada")).strip()
    if not nombre:
        raise HTTPException(status_code=400, detail="El nombre del trabajador es obligatorio.")

    extra_raw = payload.get("sucursales_adicionales") or []
    if isinstance(extra_raw, list):
        sucursales_adicionales = [
            str(s).strip() for s in extra_raw if str(s).strip() and str(s).strip() != local
        ]
    else:
        sucursales_adicionales = []

    razon_by_local = {
        "Entrada": ("Misión", "Sucursal 1", "S1"),
        "Ruta 26": ("Il Comendatori", "Sucursal 2", "S2"),
        "Colectora": ("Il Comendatori", "Sucursal 3", "S3"),
        "Savio": ("Misión", "Sucursal 4", "S4"),
    }
    razon_social, sucursal_lbl, prefix = razon_by_local.get(local, ("Misión", "Sucursal 1", "S1"))

    all_emps = get_all_employees()
    same_prefix = [e for e in all_emps if str(e["id"]).startswith(f"{prefix}-E")]
    next_num = len(same_prefix) + 1
    new_id = f"{prefix}-E{next_num:02d}"
    while any(e["id"] == new_id for e in all_emps):
        next_num += 1
        new_id = f"{prefix}-E{next_num:02d}"

    mensual = float(payload.get("mensual_ars") or 0)
    semanal = float(payload.get("semanal_ars") or (mensual / 4.0 if mensual else 0))
    if mensual <= 0 and semanal > 0:
        mensual = semanal * 4.0

    acts_raw = payload.get("actividades_responsabilidades") or []
    if isinstance(acts_raw, str):
        acts_list = [line.strip() for line in acts_raw.splitlines() if line.strip()]
    else:
        acts_list = [str(a).strip() for a in acts_raw if str(a).strip()]

    new_emp: dict[str, Any] = {
        "id": new_id,
        "nombre": nombre,
        "primer_nombre": primer_nombre,
        "segundo_nombre": segundo_nombre,
        "primer_apellido": primer_apellido,
        "segundo_apellido": segundo_apellido,
        "nombres": nombres,
        "apellidos": apellidos,
        "apodo": apodo,
        "nombre_oficial": str(payload.get("nombre_oficial") or nombre).strip(),
        "dni": str(payload.get("dni") or "Sin registrar").strip(),
        "cuil": str(payload.get("cuil") or "").strip(),
        "celular": str(payload.get("celular") or "").strip(),
        "domicilio": str(payload.get("domicilio") or "").strip(),
        "razon_social": razon_social,
        "sucursal": sucursal_lbl,
        "local": local,
        "sucursales_adicionales": sucursales_adicionales,
        "unidad_negocio": str(payload.get("unidad_negocio") or "Carnicería").strip(),
        "rol": str(payload.get("rol") or "Operario").strip(),
        "puesto_ficha": str(payload.get("puesto_ficha") or payload.get("rol") or "Operario").strip(),
        "atiende_publico": "Sí" if payload.get("atiende_publico", True) else "No",
        "fecha_nacimiento": payload.get("fecha_nacimiento") or None,
        "edad": None,
        "fecha_ingreso": str(payload.get("fecha_ingreso") or hoy_ar().isoformat()),
        "antiguedad_anios": 0.0,
        "antiguedad_label": "Recién ingresado",
        "dias_vacaciones_lct": 0,
        "semanal_ars": round(semanal, 2),
        "mensual_ars": round(mensual, 2),
        "costo_laboral_mensual_ars": None,
        "estado_laboral": "Activo",
        "art_aseguradora": str(payload.get("art_aseguradora") or "Sin registrar").strip(),
        "art_poliza": str(payload.get("art_poliza") or "").strip(),
        "obra_social": str(payload.get("obra_social") or "").strip(),
        "areas_funcionales": str(payload.get("areas_funcionales") or payload.get("unidad_negocio") or "").strip(),
        "experiencia_previa": str(payload.get("experiencia_previa") or "").strip(),
        "actividades_responsabilidades": acts_list,
        "sugerencias_trabajador": "",
        "vacaciones_2027": "Sin información disponible.",
        "observaciones_pdf": str(payload.get("observaciones_pdf") or "Alta registrada desde plataforma RRHH.").strip(),
    }

    # 2. Catálogo dinámico de unidades y roles: registrar automáticamente nuevos valores
    custom_units = list(store.data.get("custom_units") or [])
    if new_emp["unidad_negocio"] and new_emp["unidad_negocio"] not in UNIDADES_NEGOCIO and new_emp["unidad_negocio"] not in custom_units:
        custom_units.append(new_emp["unidad_negocio"])
        store.data["custom_units"] = custom_units
    custom_roles = list(store.data.get("custom_roles") or [])
    if new_emp["rol"] and new_emp["rol"] not in custom_roles:
        custom_roles.append(new_emp["rol"])
        store.data["custom_roles"] = custom_roles

    hired_list = store.data.setdefault("hired_employees", [])
    hired_list.append(new_emp)
    store.add_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol_usuario") or "Gerente de Recursos Humanos"),
        accion="ALTA_TRABAJADOR",
        entidad=new_id,
        detalle=f"Contratación de {nombre} ({new_id}) en {local} ({razon_social}) — {new_emp['rol']}"
        + (f" · Multisucursal: {', '.join(sucursales_adicionales)}" if sucursales_adicionales else ""),
    )
    store.save()
    return {"ok": True, "employee": get_employee(new_id)}


@router.post("/admin/import-definitive-state")
def import_definitive_state(payload: dict[str, Any]):
    """Sincroniza (o sobrescribe con overwrite=True) en Azure SQL los datos definitivos."""
    from app.database import EmpleadoSQL, SessionLocal

    overwrite = bool(payload.get("overwrite", False))
    empleados_in = payload.get("empleados") or []
    hired_in = payload.get("hired_employees") or []
    overrides_in = payload.get("employee_overrides") or {}
    vacations_in = payload.get("vacations") or []

    def _split_full_name(full_name: str) -> dict[str, str]:
        parts = [p for p in str(full_name or "").strip().split() if p]
        if len(parts) >= 4:
            pn, sn, pa, sa = parts[0], " ".join(parts[1:-2]), parts[-2], parts[-1]
        elif len(parts) == 3:
            pn, sn, pa, sa = parts[0], parts[1], parts[2], ""
        elif len(parts) == 2:
            pn, sn, pa, sa = parts[0], "", parts[1], ""
        elif len(parts) == 1:
            pn, sn, pa, sa = parts[0], "", "", ""
        else:
            pn, sn, pa, sa = "", "", "", ""
        return {
            "primer_nombre": pn,
            "segundo_nombre": sn,
            "primer_apellido": pa,
            "segundo_apellido": sa,
            "nombres": f"{pn} {sn}".strip(),
            "apellidos": f"{pa} {sa}".strip(),
        }

    upserted_sql = 0
    if isinstance(empleados_in, list) and empleados_in:
        db = SessionLocal()
        try:
            for e in empleados_in:
                eid = str(e.get("id") or "").strip()
                if not eid:
                    continue
                ov_match = overrides_in.get(eid) if isinstance(overrides_in, dict) else None
                best_name = str(
                    (ov_match.get("nombre_oficial") if isinstance(ov_match, dict) else "")
                    or e.get("nombre")
                    or ""
                ).strip()
                row = db.query(EmpleadoSQL).filter_by(id=eid).first()
                if row:
                    row.nombre = best_name or row.nombre or ""
                    row.dni = str(e.get("dni") or "")
                    row.razon_social = str(e.get("razon_social") or row.razon_social or "")
                    row.sucursal = str(e.get("sucursal") or row.sucursal or "")
                    row.local = str(e.get("local") or row.local or "")
                    row.unidad_negocio = str(e.get("unidad_negocio") or row.unidad_negocio or "")
                    row.rol = str(e.get("rol") or row.rol or "")
                    row.fecha_ingreso = e.get("fecha_ingreso")
                    row.jornada_horaria = str(e.get("jornada_horaria") or "")
                    row.dias_laborables = str(e.get("dias_laborables") or "")
                    row.mensual_ars = e.get("mensual_ars")
                    row.estado_laboral = str(e.get("estado_laboral") or "Activo")
                else:
                    db.add(
                        EmpleadoSQL(
                            id=eid,
                            nombre=best_name,
                            dni=str(e.get("dni") or ""),
                            razon_social=str(e.get("razon_social") or ""),
                            sucursal=str(e.get("sucursal") or ""),
                            local=str(e.get("local") or ""),
                            unidad_negocio=str(e.get("unidad_negocio") or ""),
                            rol=str(e.get("rol") or ""),
                            fecha_ingreso=e.get("fecha_ingreso"),
                            jornada_horaria=str(e.get("jornada_horaria") or ""),
                            dias_laborables=str(e.get("dias_laborables") or ""),
                            mensual_ars=e.get("mensual_ars"),
                            estado_laboral=str(e.get("estado_laboral") or "Activo"),
                        )
                    )
                upserted_sql += 1
            db.commit()
        finally:
            db.close()

    # hired_employees
    if overwrite and isinstance(hired_in, list):
        store.data["hired_employees"] = [h for h in hired_in if isinstance(h, dict) and h.get("id")]
    else:
        hired_map = {str(x.get("id")): x for x in store.data.get("hired_employees", []) if x.get("id")}
        if isinstance(hired_in, list):
            for h in hired_in:
                if h.get("id"):
                    hired_map[str(h["id"])] = h
        store.data["hired_employees"] = list(hired_map.values())

    # employee_overrides (si overwrite=True reemplaza completamente y normaliza nombre desde nombre_oficial)
    if overwrite and isinstance(overrides_in, dict):
        new_ov: dict[str, Any] = {}
        for eid, ov in overrides_in.items():
            if not isinstance(ov, dict):
                continue
            clean = dict(ov)
            oficial = str(clean.get("nombre_oficial") or "").strip()
            if oficial:
                clean["nombre"] = oficial
                clean.update(_split_full_name(oficial))
            new_ov[eid] = clean
        store.data["employee_overrides"] = new_ov
        cur_ov = new_ov
    else:
        cur_ov = store.data.setdefault("employee_overrides", {})
        if isinstance(overrides_in, dict):
            for eid, ov in overrides_in.items():
                if isinstance(ov, dict):
                    existing = cur_ov.get(eid) if isinstance(cur_ov.get(eid), dict) else {}
                    merged = {**existing, **ov}
                    oficial = str(merged.get("nombre_oficial") or "").strip()
                    if oficial:
                        merged["nombre"] = oficial
                        merged.update(_split_full_name(oficial))
                    cur_ov[eid] = merged

    # vacations
    if overwrite and isinstance(vacations_in, list):
        store.data["vacations"] = [v for v in vacations_in if isinstance(v, dict) and v.get("id")]
    else:
        vac_map = {str(v.get("id")): v for v in store.data.get("vacations", []) if v.get("id")}
        if isinstance(vacations_in, list):
            for v in vacations_in:
                if v.get("id"):
                    vac_map[str(v["id"])] = v
        store.data["vacations"] = list(vac_map.values())

    # Merge o reemplazo de claves operativas adicionales
    if isinstance(payload.get("planner_templates"), dict):
        store.data["planner_templates"] = (
            payload["planner_templates"]
            if overwrite
            else {**(store.data.get("planner_templates") or {}), **payload["planner_templates"]}
        )
    if isinstance(payload.get("planner_unfilled_positions"), list):
        store.data["planner_unfilled_positions"] = payload["planner_unfilled_positions"]
    if isinstance(payload.get("site_expirations"), list):
        store.data["site_expirations"] = payload["site_expirations"]
    if isinstance(payload.get("planner_absences"), (list, dict)):
        store.data["planner_absences"] = payload["planner_absences"]

    # Upsert libretas_sanitarias SQL si vienen en el JSON
    libretas_upserted = 0
    libretas_in = payload.get("libretas_sanitarias") or []
    if isinstance(libretas_in, list) and libretas_in:
        from app.database import LibretaSanitariaSQL
        db_l = SessionLocal()
        try:
            for lb in libretas_in:
                eid = str(lb.get("employee_id") or "").strip()
                if not eid:
                    continue
                row = db_l.query(LibretaSanitariaSQL).filter_by(employee_id=eid).first()
                if row:
                    row.nombre = str(lb.get("nombre") or row.nombre or "")
                    row.razon_social = str(lb.get("razon_social") or row.razon_social or "")
                    row.local = str(lb.get("local") or row.local or "")
                    row.unidad_negocio = str(lb.get("unidad_negocio") or row.unidad_negocio or "")
                    row.fecha_emision = lb.get("fecha_emision")
                    row.fecha_vencimiento = lb.get("fecha_vencimiento")
                    row.es_simulacion = int(lb.get("es_simulacion") or 0)
                else:
                    db_l.add(
                        LibretaSanitariaSQL(
                            employee_id=eid,
                            nombre=str(lb.get("nombre") or ""),
                            razon_social=str(lb.get("razon_social") or ""),
                            local=str(lb.get("local") or ""),
                            unidad_negocio=str(lb.get("unidad_negocio") or ""),
                            fecha_emision=lb.get("fecha_emision"),
                            fecha_vencimiento=lb.get("fecha_vencimiento"),
                            es_simulacion=int(lb.get("es_simulacion") or 0),
                        )
                    )
                libretas_upserted += 1
            db_l.commit()
        finally:
            db_l.close()

    # Guardar metadata de liquidaciones y provisiones SAC si viene en el JSON
    for extra_key in ("periodo_recibos", "periodo_sac", "notas_importacion", "liquidaciones_sac_2026_S2", "provisiones_sac_referencia"):
        if extra_key in payload:
            store.data[extra_key] = payload[extra_key]

    store.add_audit(
        usuario="Administrador",
        rol="Administrador General",
        accion="IMPORTACION_DATOS_DEFINITIVOS",
        entidad="AzureSQL",
        detalle=(
            f"Sync definitivo: {upserted_sql} empleados SQL, "
            f"{len(store.data['hired_employees'])} hired, "
            f"{len(cur_ov)} overrides, "
            f"{len(store.data['vacations'])} vacaciones, "
            f"{len(store.data.get('planner_templates') or {})} templates, "
            f"{len(store.data.get('site_expirations') or [])} site_expirations, "
            f"{libretas_upserted} libretas."
        ),
    )
    store.save()
    return {
        "ok": True,
        "empleados_sql_upserted": upserted_sql,
        "hired_total": len(store.data["hired_employees"]),
        "overrides_total": len(cur_ov),
        "vacations_total": len(store.data["vacations"]),
        "planner_templates_total": len(store.data.get("planner_templates") or {}),
        "planner_unfilled_total": len(store.data.get("planner_unfilled_positions") or []),
        "site_expirations_total": len(store.data.get("site_expirations") or []),
        "planner_absences_total": len(store.data.get("planner_absences") or []),
        "libretas_upserted": libretas_upserted,
    }


@router.post("/employees/{employee_id}/terminate")
def terminate_employee(employee_id: str, payload: dict[str, Any]):
    """Registra la baja / despido / renuncia de un trabajador."""
    emps = get_all_employees()
    emp = next((e for e in emps if e["id"] == employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Trabajador no encontrado.")

    fecha_egreso = str(payload.get("fecha_egreso") or hoy_ar().isoformat())
    motivo = str(payload.get("motivo") or "Desvinculación").strip()
    obs = str(payload.get("observaciones") or "").strip()

    store.update_employee_override(
        employee_id,
        {
            "estado_laboral": "Desvinculado",
            "fecha_egreso": fecha_egreso,
            "motivo_baja": motivo,
            "observaciones_baja": obs,
        },
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol_usuario") or "Gerente de Recursos Humanos"),
    )
    store.log_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol_usuario") or "Gerente de Recursos Humanos"),
        modulo="Altas & Bajas",
        accion="BAJA_TRABAJADOR",
        detalle=f"Baja de {emp['nombre']} ({employee_id}) el {fecha_egreso}. Motivo: {motivo}. {obs}",
    )
    store.save()
    return {"ok": True, "employee_id": employee_id, "estado_laboral": "Desvinculado", "fecha_egreso": fecha_egreso}


@router.post("/employees/{employee_id}/reactivate")
def reactivate_employee(employee_id: str, payload: dict[str, Any]):
    """Reingresa / reactiva un trabajador desvinculado."""
    emps = get_all_employees()
    emp = next((e for e in emps if e["id"] == employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Trabajador no encontrado.")

    fecha_reingreso = str(payload.get("fecha_reingreso") or hoy_ar().isoformat())
    store.update_employee_override(
        employee_id,
        {
            "estado_laboral": "Activo",
            "fecha_reingreso": fecha_reingreso,
        },
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol_usuario") or "Gerente de Recursos Humanos"),
    )
    store.log_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol_usuario") or "Gerente de Recursos Humanos"),
        modulo="Altas & Bajas",
        accion="REINGRESO_TRABAJADOR",
        detalle=f"Reingreso de {emp['nombre']} ({employee_id}) el {fecha_reingreso}.",
    )
    store.save()
    return {"ok": True, "employee_id": employee_id, "estado_laboral": "Activo", "fecha_reingreso": fecha_reingreso}


@router.patch("/employees/{employee_id}/profile")
def update_employee_full_profile(employee_id: str, payload: dict[str, Any]):
    """Actualiza los campos del perfil completo sin resumir (responsabilidades, experiencia, sugerencias, observaciones)."""
    emps = get_all_employees()
    emp = next((e for e in emps if e["id"] == employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Trabajador no encontrado.")

    allowed = [
        "nombre",
        "numero_legajo",
        "primer_nombre",
        "segundo_nombre",
        "primer_apellido",
        "segundo_apellido",
        "nombres",
        "apellidos",
        "apodo",
        "sucursales_adicionales",
        "dni",
        "cuil",
        "fecha_nacimiento",
        "email",
        "celular",
        "telefono_fijo",
        "domicilio",
        "calle",
        "numero",
        "departamento",
        "localidad",
        "codigo_postal",
        "contacto_emergencia",
        "contacto_emergencia_nombre",
        "contacto_emergencia_celular",
        "turno_preferido",
        "disponible_horas_extra",
        "local",
        "razon_social",
        "unidad_negocio",
        "rol",
        "fecha_ingreso",
        "fecha_antiguedad_reconocida",
        "fecha_reingreso_1",
        "fecha_reingreso_2",
        "mensual_ars",
        "semanal_ars",
        "meses_ahorro_vacaciones",
        "frecuencia_pago",
        "situacion_registral",
        "modalidad_contratacion",
        "salario_recibo_ars",
        "salario_informal_ars",
        "jornada_horaria",
        "dias_laborables",
        "franco_fijo",
        "estado_validacion",
        "estado_laboral",
        "nombre_oficial",
        "puesto_ficha",
        "areas_funcionales",
        "experiencia_previa",
        "actividades_responsabilidades",
        "sugerencias_trabajador",
        "vacaciones_2027",
        "observaciones_pdf",
        "letra_balanza",
    ]
    enum_options: dict[str, set[str]] = {
        "frecuencia_pago": {"heredar","semanal","quincenal","mensual"},
        "situacion_registral": {
            "Pendiente de confirmar",
            "Formal (En blanco)",
            "Informal (En negro)",
            "Mixto (Recibo + Adicional)",
        },
        "modalidad_contratacion": CONTRACT_MODES,
        "estado_validacion": IDENTITY_STATES,
        "franco_fijo": {
            "",
            "Lunes",
            "Martes",
            "Miércoles",
            "Jueves",
            "Viernes",
            "Sábado",
            "Domingo",
            "Rotativo",
        },
        "local": {"Entrada", "Ruta 26", "Colectora", "Savio"},
        "letra_balanza": {"", "A", "B", "C", "D", "E", "F", "G", "H", "I", "J", "K", "L", "M"},
        "estado_laboral": {"Activo", "Desvinculado", "Licencia"},
        "turno_preferido": {"", "Rotativo / Flexible", "Solo Mañana", "Solo Tarde", "Solo Cortado"},
        "disponible_horas_extra": {"", "Sí", "No"},
    }

    updates: dict[str, Any] = {}
    for k in allowed:
        if k in payload:
            val = payload[k]
            if k in enum_options:
                val_str = _profile_enum_value(k, val, enum_options[k])
                if val_str not in enum_options[k]:
                    opts = ", ".join(sorted(o for o in enum_options[k] if o))
                    raise HTTPException(
                        status_code=400,
                        detail=f"Valor inválido para '{k}': '{val_str}'. Opciones permitidas: {opts}.",
                    )
                updates[k] = val_str
            elif k == "actividades_responsabilidades" and isinstance(val, str):
                updates[k] = [line.strip() for line in val.splitlines() if line.strip()]
            elif k == "numero_legajo":
                number = str(val or "").strip()
                if number and (not number.isascii() or not number.isdigit() or int(number)<=0 or len(number)>12):
                    raise HTTPException(400,"El número de legajo oficial debe ser un entero positivo.")
                number=number.lstrip("0") if number else ""
                if number and any(e["id"]!=employee_id and e.get("razon_social")==emp.get("razon_social")
                                  and str(e.get("numero_legajo") or "").lstrip("0")==number for e in emps):
                    raise HTTPException(409,"El número de legajo ya existe en la razón social.")
                updates[k]=number
            elif k in ("fecha_ingreso", "fecha_antiguedad_reconocida"):
                val = str(val or "").strip()
                if val and (not parse_date(val) or len(val)!=10):
                    raise HTTPException(400, "Fecha inválida. Usa AAAA-MM-DD.")
                updates[k] = val
            elif k == "meses_ahorro_vacaciones":
                if type(val) is not int or not 1<=val<=12:
                    raise HTTPException(400, "El plazo de ahorro vacacional debe ser un entero de 1 a 12 meses.")
                updates[k] = val
            elif k in ("mensual_ars", "semanal_ars", "salario_recibo_ars", "salario_informal_ars"):
                import math
                try:
                    num = float(val) if val not in ("", None) else None
                except (TypeError,ValueError):
                    raise HTTPException(400, f"Importe inválido para {k}.")
                if num is not None and (isinstance(val,bool) or not math.isfinite(num) or num<0):
                    raise HTTPException(400, f"Importe inválido para {k}.")
                updates[k] = num
            else:
                updates[k] = val

    # Componer nombres, apellidos y nombre completo si se editaron campos de identidad AR
    if any(k in updates for k in ("primer_nombre", "segundo_nombre", "primer_apellido", "segundo_apellido")):
        pn = str(updates.get("primer_nombre", emp.get("primer_nombre") or "")).strip()
        sn = str(updates.get("segundo_nombre", emp.get("segundo_nombre") or "")).strip()
        pa = str(updates.get("primer_apellido", emp.get("primer_apellido") or "")).strip()
        sa = str(updates.get("segundo_apellido", emp.get("segundo_apellido") or "")).strip()
        updates["nombres"] = f"{pn} {sn}".strip()
        updates["apellidos"] = f"{pa} {sa}".strip()
        composed_name = f"{updates['nombres']} {updates['apellidos']}".strip()
        if composed_name:
            updates["nombre"] = composed_name

    # Componer domicilio y contacto_emergencia si se editaron campos estructurados
    if any(k in updates for k in ("calle", "numero", "departamento", "localidad", "codigo_postal")):
        calle = str(updates.get("calle", emp.get("calle") or "")).strip()
        num = str(updates.get("numero", emp.get("numero") or "")).strip()
        depto = str(updates.get("departamento", emp.get("departamento") or "")).strip()
        loc_txt = str(updates.get("localidad", emp.get("localidad") or "")).strip()
        cp = str(updates.get("codigo_postal", emp.get("codigo_postal") or "")).strip()
        parts = [p for p in [f"{calle} {num}".strip(), f"Depto {depto}" if depto else "", loc_txt, f"CP {cp}" if cp else ""] if p]
        if parts:
            updates["domicilio"] = ", ".join(parts)

    if any(k in updates for k in ("contacto_emergencia_nombre", "contacto_emergencia_celular")):
        c_nom = str(updates.get("contacto_emergencia_nombre", emp.get("contacto_emergencia_nombre") or "")).strip()
        c_cel = str(updates.get("contacto_emergencia_celular", emp.get("contacto_emergencia_celular") or "")).strip()
        if c_nom or c_cel:
            updates["contacto_emergencia"] = f"{c_nom} · {c_cel}".strip(" ·")

    # Detectar cambio salarial para disparar alerta de actualización de reserva Mercado Pago
    old_mensual = float(emp.get("mensual_ars") or 0.0)
    new_mensual = float(updates["mensual_ars"]) if ("mensual_ars" in updates and updates["mensual_ars"] is not None) else old_mensual

    # Si cambia de sucursal, asignar Razón Social automáticamente
    if "local" in updates:
        loc = updates["local"]
        if loc in ("Entrada", "Savio"):
            updates["razon_social"] = "Misión"
        elif loc in ("Ruta 26", "Colectora"):
            updates["razon_social"] = "Il Comendatori"

    store.update_employee_override(
        employee_id,
        updates,
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol_usuario") or "Gerente de Recursos Humanos"),
    )
    if abs(new_mensual - old_mensual) >= 1.0 or any(k in updates and updates[k]!=emp.get(k) for k in ("semanal_ars","frecuencia_pago","salario_recibo_ars")):
        import uuid
        target_loc = updates.get("local") or emp.get("local") or "Entrada"
        from calendar import monthrange
        today=hoy_ar()
        rate_config=configured_rates(store.data.get("labor_cost_rates"))
        payment_config=configured_payment_rules(store.data.get("payment_calendar"))
        before=emp["costo_laboral"].get("provision_sac")
        updated_emp={**emp,**{k:v for k,v in updates.items() if v is not None}}
        after=employee_cost(updated_emp,rate_config,today.year,today.month,payment_config,_sac_history(updated_emp["id"])).get("provision_sac")
        delta_sac_diario=round(((after or 0)-(before or 0))/monthrange(today.year,today.month)[1],2)
        signo = "+" if delta_sac_diario >= 0 else ""
        store.data.setdefault("custom_alerts", []).insert(
            0,
            {
                "id": f"ALR-MP-{str(uuid.uuid4())[:6].upper()}",
                "tipo": "Reserva Mercado Pago",
                "prioridad": "Media",
                "local": target_loc,
                "empleado": emp["nombre"],
                "employee_id": employee_id,
                "mensaje": (
                    f"Cambio salarial en {target_loc} ({emp['nombre']}): "
                    f"actualizar reserva diaria de SAC en Mercado Pago ({signo}ARS {delta_sac_diario:,.0f}/día)."
                ),
                "estado": "Pendiente",
                "canal": "correo",
                "enviada_whatsapp": False,
                "enviada_correo": False,
            },
        )
        store.save()
    return {"ok": True, "employee_id": employee_id, "updated_fields": list(updates.keys())}


@router.get("/settings/branch-rules")
def get_branch_rules_settings() -> dict[str, Any]:
    saved = store.data.get("branch_rules")
    if isinstance(saved, dict) and saved:
        return saved
    return DEFAULT_BRANCH_RULES


@router.put("/settings/branch-rules")
def update_branch_rules_settings(payload: dict[str, Any]):
    rules = payload.get("rules") or payload
    if not isinstance(rules, dict):
        raise HTTPException(status_code=400, detail="Formato de reglas por sucursal inválido.")
    store.data["branch_rules"] = rules
    store.log_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol") or "Gerente de Recursos Humanos"),
        modulo="Configuración",
        accion="Actualizó horarios y dotación mínima por sucursal",
        detalle=f"Sucursales actualizadas: {', '.join(rules.keys())}",
    )
    store.save()
    return {"ok": True, "rules": rules}


@router.get("/settings/labor-params")
def get_labor_params_settings() -> dict[str, Any]:
    cfg = dict(DEFAULT_LABOR_PARAMS)
    saved = store.data.get("labor_params")
    if isinstance(saved, dict):
        cfg.update(saved)
    cfg.pop("cargas_sociales_pct", None)
    return cfg


@router.put("/settings/labor-params")
def update_labor_params_settings(payload: dict[str, Any]):
    cfg = get_labor_params_settings()
    for k in ("horas_mensuales_base", "horas_semanales_ref", "tope_anticipo_pct"):
        if k in payload and payload[k] not in ("", None):
            cfg[k] = float(payload[k])
    if "alerta_vencimiento_dias" in payload and payload["alerta_vencimiento_dias"] not in ("", None):
        cfg["alerta_vencimiento_dias"] = int(payload["alerta_vencimiento_dias"])
    store.data["labor_params"] = cfg
    store.log_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        rol=str(payload.get("rol") or "Gerente de Recursos Humanos"),
        modulo="Configuración",
        accion="Actualizó parámetros laborales (Argentina)",
        detalle=f"Base {cfg['horas_mensuales_base']}h/mes · Tope anticipos {cfg['tope_anticipo_pct']}%.",
    )
    store.save()
    return {"ok": True, **cfg}


@router.get("/settings/labor-costs")
def labor_cost_rates():
    return {"rates": configured_rates(store.data.get("labor_cost_rates")), "sac_pct": 100 / 12, "provisional": True}


@router.put("/settings/labor-costs")
def save_labor_cost_rates(payload: dict[str, Any]):
    try:
        rates = validate_rates(payload.get("rates"))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    store.data["labor_cost_rates"] = rates
    store.log_audit(usuario=str(payload.get("usuario") or "Administrador"),
                    modulo="Costos laborales", accion="Actualizó tasas de referencia",
                    detalle="Tasas patronales y ART por empleador para proyección económica (no liquidación fiscal).")
    store.save()
    return labor_cost_rates()


@router.get("/settings/payment-calendar")
def get_payment_calendar():
    return {"rules": configured_payment_rules(store.data.get("payment_calendar"))}


@router.put("/settings/payment-calendar")
def save_payment_calendar(payload: dict[str, Any]):
    try:
        rules = validate_payment_rules(payload.get("rules"))
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    store.data["payment_calendar"] = rules
    store.log_audit(usuario=str(payload.get("usuario") or "Administrador"),
                    modulo="Costos laborales", accion="Actualizó calendario de pagos",
                    detalle="Calendario de proyección por sucursal; no se modifican pagos ni metas fijadas.")
    store.save()
    return get_payment_calendar()


def _sac_history(employee_id):
    return store.data.get("sac_monthly_history", {}).get(employee_id, {})


@router.get("/sac-budget")
def get_sac_budget(mes: Optional[str] = None, razon_social: Optional[str] = None,
                   local: Optional[str] = None, unidad: Optional[str] = None):
    try:
        month = date.fromisoformat(mes + "-01") if mes else hoy_ar().replace(day=1)
    except (ValueError, TypeError):
        raise HTTPException(400, "Usa un mes AAAA-MM.")
    rules = configured_payment_rules(store.data.get("payment_calendar"))
    items = []
    for e in filter_employees(get_all_employees(), razon_social, None, unidad):
        # Monetary totals only on base branch, independent of additional workplaces.
        if not eligible(e) or (local and local != "Todas" and e.get("local") != local):
            continue
        b = monthly_sac_budget(e, month.year, month.month, rules, _sac_history(e["id"]))
        items.append({"employee_id": e["id"], "nombre": e.get("nombre_oficial") or e["nombre"],
                      "local": e.get("local"), "razon_social": e.get("razon_social"), **b})
    return {"mes": month.strftime("%Y-%m"), "hoy": hoy_ar().isoformat(), "items": items,
            "referencias_sql": sum(str(i.get("fuente_fijo", "")).startswith("SQL") for i in items)}


@router.put("/sac-budget/{employee_id}/months/{mes}")
def put_sac_month(employee_id: str, mes: str, payload: dict[str, Any]):
    e = next((e for e in get_all_employees() if e["id"] == employee_id), None)
    if not e or not eligible(e):
        raise HTTPException(404, "Trabajador no encontrado o no activo.")
    try:
        record = validate_month_record(mes, payload, hoy_ar())
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    current = store.data.setdefault("sac_monthly_history", {}).setdefault(employee_id, {})
    previous = current.get(mes)
    current[mes] = record
    store.add_audit(usuario=str(payload.get("usuario") or "Administrador"),
                    rol=str(payload.get("rol") or "Gerente de Recursos Humanos"),
                    accion="CORREGIR_REMUNERACION_SAC" if previous else "REGISTRAR_REMUNERACION_SAC",
                    entidad="Aguinaldo / SAC", detalle=f"{employee_id} {mes}: anterior={previous}; nuevo={record}")
    store.save()
    return {"ok": True, "registro": record}


@router.get("/labor-provisions")
def labor_provisions(
    mes: Optional[str] = None, razon_social: Optional[str] = None,
    local: Optional[str] = None, unidad: Optional[str] = None,
    situacion_registral: Optional[str] = None, empleador_legal: Optional[str] = None,
):
    try:
        month = date.fromisoformat(mes + "-01") if mes else hoy_ar().replace(day=1)
    except (ValueError, TypeError):
        raise HTTPException(400, "Mes inválido. Usa AAAA-MM.")
    emps = [e for e in filter_employees(get_all_employees(), razon_social, None, unidad, None, situacion_registral)
            if eligible(e) and (not local or local=="Todas" or e.get("local")==local)]
    rates = configured_rates(store.data.get("labor_cost_rates"))
    payment_rules = configured_payment_rules(store.data.get("payment_calendar"))
    rows = []
    for e in emps:
        right = entitlement(e, month.year)
        current = {**e, "dias_vacaciones_lct": right["dias_lct"],
                   "fecha_base_antiguedad": right["fecha_base_antiguedad"],
                   "fuente_antiguedad": right["fuente_antiguedad"],
                   "vacation_reserve_status":reserve_status(e,store.data.get("vacations",[]),month.year,hoy_ar())}
        rows.append(provision_row({**current, "costo_laboral": employee_cost(current, rates, month.year, month.month, payment_rules,_sac_history(current["id"]),
            vacation_cycle=vacation_october_cycle(month.year,month.month),vacation_records=store.data.get("vacations",[]),vacation_today=hoy_ar())}, month.year, month.month))
    if empleador_legal and empleador_legal != "Todas":
        if empleador_legal not in (*configured_rates(), "Sin identificar"):
            raise HTTPException(400, "Empleador legal inválido.")
        rows = [r for r in rows if (r["empleador_calculo"] or "Sin identificar") == empleador_legal]
    from calendar import monthrange
    return {
        "mes": month.strftime("%Y-%m"), "dias_mes": monthrange(month.year, month.month)[1],
        "vacation_cash_cycle":vacation_october_cycle(month.year,month.month),
        "payment_rules":payment_rules,
        "calendarios_pago":{b:branch_calendar(r,month.year,month.month) for b,r in payment_rules.items()},
        "rates": configured_rates(store.data.get("labor_cost_rates")),
        "sac_pct": 100 / 12, "items": rows, "resumen": summarize(rows),
        "por_sucursal": [{"local": loc, **summarize([r for r in rows if r["local"] == loc])}
                         for loc in sorted({r["local"] for r in rows if r["local"]})],
        "por_empleador": [{"empleador": key or "Sin identificar",
                           **summarize([r for r in rows if r["empleador_calculo"] == key])}
                          for key in list(configured_rates(store.data.get("labor_cost_rates"))) + [None]
                          if any(r["empleador_calculo"] == key for r in rows)],
        "metodologia": "Proyección de caja según fechas semanales del mes y calendario de sucursal. SAC de ahorro: 50% del mayor mes del semestre registrado o proyectado (ordinario y extras del mismo mes), dividido en 6 meses; proyección habitual sin quinto pago ficticio. Las otras vistas de SAC son comparativas. Patronal: perfiles individuales versionados de recibos cuando están disponibles; conceptos fijos una sola vez, bases por concepto y estimación separada sobre SAC/plus. Sin perfil detallado se mantiene una referencia de caja provisional y no una liquidación. ART según información disponible. Plus = (sueldo mensual habitual / 25 - sueldo mensual habitual / 30) × días de vacaciones; reserva mensual = plus / 12. Liquidez vacacional separada: sueldo semanal / 7 (o mensual fijo / 30) por días de vacaciones pendientes de pago confirmado, dividido por plazo de ahorro y días corridos del mes. Desde enero 2027, objetivo 1 de octubre del ciclo, primera ventana enero-septiembre; siguientes octubre-septiembre. No supone depósitos reales. Escenario total separado, no sumable. Validar conceptos no remunerativos, ART y F.931. El mes distribuye importes por días corridos; no reconstruye nómina ni ahorros reales.",
    }


# Manual reserve tracking: uses SQLite registry in local dev, or SQLAlchemy (Azure SQL) in production.
def _provision_database_path():
    from app.database import engine
    from pathlib import Path
    if engine.url.get_backend_name() != "sqlite":
        return None
    database = engine.url.database
    if not database or database == ":memory:" or str(database).startswith("file:"):
        return None
    path = Path(database).resolve()
    if not path.is_file():
        return None
    return path


def _provision_references(month):
    from app.provision_tracking import CONCEPTS, reference_for
    data = labor_provisions(mes=month)
    return {
        local: {concept: reference_for(
            [r for r in data["items"] if r["local"] == local], concept, data["rates"]
        ) for concept in CONCEPTS}
        for local in SUCURSALES_INFO
    }


def _provision_operation(operation):
    from app.provision_registry import Conflict
    import sqlite3
    try:
        return operation()
    except Conflict as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(503, "No se pudo completar la operación en SQLite. Revisa la conexión local y reintenta.") from exc
    except Exception as exc:
        raise HTTPException(503, f"Error de base de datos en seguimiento de provisiones: {exc}") from exc


@router.get("/provision-tracking")
def provision_tracking(mes: Optional[str] = None):
    from app.provision_tracking import month_start, next_month, current_funding_plan, configured_sac_deadline
    from app.provision_registry import read_tracking, read_tracking_sql
    path = _provision_database_path()
    today = hoy_ar()

    def run():
        month = month_start(mes or today.strftime("%Y-%m"))
        if month > today.replace(day=1):
            raise ValueError("Selecciona el mes actual o uno anterior.")
        cutoff = min(today, next_month(month) - timedelta(days=1))
        refs = _provision_references(month.strftime("%Y-%m"))
        res = read_tracking(path, month, cutoff, SUCURSALES_INFO, refs) if path else read_tracking_sql(month, cutoff, SUCURSALES_INFO, refs)
        from app.financial_reconciliation import list_reconciliations, list_reconciliations_sql, vacation_schedule, vacation_schedule_review
        reconciliations=list_reconciliations(path,cutoff) if path else list_reconciliations_sql(cutoff)
        sac_dates=(store.data.get("sac_official_dates") or {}).get(str(month.year),{})
        vacations=vacation_schedule(get_all_employees(),store.data.get("vacations",[]),today,
                    configured_payment_rules(store.data.get("payment_calendar"))) if cutoff==today else {}
        for item in res["items"]:
            if item["concepto"]=="sac" and month.month in (6,12):
                item["fecha_limite_sugerida"]=configured_sac_deadline(month,sac_dates).isoformat()
            # A current salary does not reconstruct an earlier month.
            item["plan_ajustado"]=current_funding_plan(item,cutoff,sac_dates) if cutoff==today else None
            item["conciliaciones"]=[x for x in reconciliations if x["local"]==item["local"] and x["concepto"]==item["concepto"]][:20]
            item["agenda_vacacional"]=vacation_schedule_review(vacations.get(item["local"]),today,item["saldo_reserva"]) if cutoff==today and item["concepto"]=="vacaciones_liquidez" else None
        return {**res, "hoy": today.isoformat()}
    return _provision_operation(run)


@router.post("/provision-tracking/conciliaciones")
def provision_reconciliation(payload: dict[str, Any]):
    from app.financial_reconciliation import save_reconciliation, save_reconciliation_sql
    from app.provision_registry import valid_scope
    path=_provision_database_path()
    def run():
        local,concept=payload.get("local"),payload.get("concepto")
        valid_scope(local,concept,SUCURSALES_INFO)
        if path is not None:
            return save_reconciliation(path,local,concept,payload,hoy_ar())
        return save_reconciliation_sql(local,concept,payload,hoy_ar())
    return _provision_operation(run)


@router.get("/settings/catalogs")
def get_dynamic_catalogs():
    """Devuelve el catálogo vivo de unidades de negocio y puestos/roles (converge Altas, Legajos, Filtros y Planificador)."""
    emps = get_all_employees()
    units = list(UNIDADES_NEGOCIO)
    for u in list(store.data.get("custom_units") or []) + [str(e.get("unidad_negocio") or "").strip() for e in emps]:
        if u and u not in units and u.lower() not in ("sin registrar", "sin asignar", "pendiente"):
            units.append(u)
    base_roles = [
        "Repartidor",
        "Técnico de Mantenimiento",
        "Cortador",
        "Cajera / Cajero",
        "Verdulero",
        "Fiambrero",
        "Repositor",
        "Administrativa",
        "Encargado de Sucursal",
        "Operario de Producción",
    ]
    roles = list(base_roles)
    for r in list(store.data.get("custom_roles") or []) + [str(e.get("rol") or "").strip() for e in emps]:
        if r and r not in roles and r.lower() not in ("sin registrar", "sin asignar", "pendiente", "pendiente de confirmar"):
            roles.append(r)
    return {"unidades": units, "roles": roles}


def _default_mp_reminder() -> dict[str, Any]:
    return {
        "enabled": True,
        "frequency": "daily",  # daily | weekly
        "day_of_week": "friday",
        "days_of_week": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday"],
        "hour_ar": "18:00",
        "channels": {"email": True, "whatsapp": True},
        "whatsapp_phones": [],
        "custom_note": "Recordatorio diario: transferir la reserva de Aguinaldo (SAC) en cada cuenta de Mercado Pago por sucursal.",
        "last_dispatched_at": None,
        "last_dispatched_by": None,
        "last_dispatched_recipients": [],
    }


@router.get("/settings/mp-reminder")
def get_mp_reminder_settings():
    saved = store.data.get("mp_reminder_config") or {}
    cfg = {**_default_mp_reminder(), **saved}
    cfg["channels"] = {**_default_mp_reminder()["channels"], **(saved.get("channels") or {})}
    return cfg


@router.put("/settings/mp-reminder")
def update_mp_reminder_settings(payload: dict[str, Any]):
    usuario = str(payload.get("usuario") or "Administrador").strip()
    rol = str(payload.get("rol") or "Administrador General").strip()
    cur = get_mp_reminder_settings()
    updated = {
        **cur,
        "enabled": bool(payload.get("enabled", cur["enabled"])),
        "frequency": str(payload.get("frequency") or cur["frequency"]),
        "day_of_week": str(payload.get("day_of_week") or cur["day_of_week"]),
        "days_of_week": payload.get("days_of_week") if isinstance(payload.get("days_of_week"), list) else cur["days_of_week"],
        "hour_ar": str(payload.get("hour_ar") or cur["hour_ar"])[:5],
        "channels": {
            "email": bool((payload.get("channels") or {}).get("email", cur["channels"]["email"])),
            "whatsapp": bool((payload.get("channels") or {}).get("whatsapp", cur["channels"]["whatsapp"])),
        },
        "whatsapp_phones": [
            str(p).strip() for p in (payload.get("whatsapp_phones") if isinstance(payload.get("whatsapp_phones"), list) else cur["whatsapp_phones"]) if str(p).strip()
        ],
        "custom_note": str(payload.get("custom_note") if "custom_note" in payload else cur["custom_note"]).strip(),
    }
    store.data["mp_reminder_config"] = updated
    store.add_audit(
        usuario=usuario,
        rol=rol,
        accion="CONFIGURAR_ALERTA_MERCADO_PAGO",
        entidad="Configuración",
        detalle=f"Alerta MP {'activa' if updated['enabled'] else 'pausada'} · {updated['frequency']} {updated['hour_ar']} AR · Email={updated['channels']['email']} / WhatsApp={updated['channels']['whatsapp']}",
    )
    store.save()
    return {"ok": True, **updated}


@router.post("/settings/mp-reminder/dispatch")
def dispatch_mp_reminder_now(payload: dict[str, Any]):
    from app.notifier import notifications_blocked
    if notifications_blocked():
        raise HTTPException(409,"Envíos bloqueados en entorno de prueba.")
    """Envía el recordatorio de ahorro Mercado Pago por Correo (ACS) + WhatsApp (Meta API / enlaces wa.me) y lo traza en Auditoría."""
    from datetime import datetime, timezone
    from urllib.parse import quote
    from app.notifier import send_email_acs, send_whatsapp_meta

    usuario = str(payload.get("usuario") or "Administrador").strip()
    rol = str(payload.get("rol") or "Administrador General").strip()
    cfg = get_mp_reminder_settings()
    hoy = hoy_ar()
    tz_ar = timezone(timedelta(hours=-3))
    now_ar_str = datetime.now(tz_ar).strftime("%d/%m/%Y %H:%M:%S")
    now_iso_date = hoy.isoformat()

    # Calcular ahorro diario SAC real por sucursal para el cuerpo del aviso
    kpis = get_kpis()
    days_m = 31 if hoy.month in (1, 3, 5, 7, 8, 10, 12) else (30 if hoy.month != 2 else 28)
    lines = []
    for s in kpis.get("por_sucursal") or []:
        sac_mes = float(s.get("provision_sac_mensual") or 0)
        sac_dia = sac_mes / days_m if days_m else 0
        lines.append(f"- {s['local']} ({s['razon_social']}): $ {sac_dia:,.2f} / día (mensual $ {sac_mes:,.2f})")
    resumen_txt = "\n".join(lines) or "- Sin sucursales con base calculable."
    mensaje_wsp = (
        f"Recordatorio Ahorro Mercado Pago (SAC) - {hoy.strftime('%d/%m/%Y')}\n"
        f"{cfg.get('custom_note') or ''}\n\n"
        f"Referencia diaria sugerida por sucursal:\n{resumen_txt}"
    )

    email_recipients = list(get_notification_settings().get("emails", [])) if cfg["channels"].get("email") else []
    email_sent: list[str] = []
    email_errors: list[str] = []
    if email_recipients:
        html_rows = "".join(f"<li>{ln.lstrip('- ')}</li>" for ln in lines)
        html_body = (
            f"<h3>Recordatorio de Ahorro Diario — Mercado Pago (SAC)</h3>"
            f"<p>{cfg.get('custom_note') or ''}</p>"
            f"<p><strong>Fecha:</strong> {hoy.strftime('%d/%m/%Y')} · <strong>Disparado por:</strong> {usuario}</p>"
            f"<ul>{html_rows}</ul>"
        )
        res = send_email_acs(
            to_emails=email_recipients,
            subject=f"El Luchador RRHH · Recordatorio Ahorro Mercado Pago ({hoy.strftime('%d/%m/%Y')})",
            plain_text=mensaje_wsp,
            html_body=html_body,
        )
        if res.get("sent"):
            email_sent = email_recipients
        else:
            email_errors.append(str(res.get("reason") or "Error enviando correo ACS"))

    wsp_links: list[dict[str, str]] = []
    wsp_meta_res = None
    if cfg["channels"].get("whatsapp"):
        encoded = quote(mensaje_wsp)
        phones = [str(p).strip() for p in (cfg.get("whatsapp_phones") or []) if str(p).strip()]
        if phones:
            wsp_meta_res = send_whatsapp_meta(phones, mensaje_wsp)
            for ph in phones:
                digits = "".join(ch for ch in ph if ch.isdigit())
                if digits:
                    wsp_links.append({"phone": ph, "wa_url": f"https://wa.me/{digits}?text={encoded}"})
        else:
            wsp_links.append({"phone": "WhatsApp Web / Grupo", "wa_url": f"https://wa.me/?text={encoded}"})

    all_recips = (email_sent or email_recipients) + [w["phone"] for w in wsp_links]
    cfg["last_dispatched_at"] = now_ar_str
    cfg["last_dispatched_date"] = now_iso_date
    cfg["last_dispatched_by"] = usuario
    cfg["last_dispatched_recipients"] = all_recips
    store.data["mp_reminder_config"] = cfg
    store.log_audit(
        usuario=usuario,
        rol=rol,
        modulo="Salarios & Anticipos",
        accion="Envió recordatorio de ahorro Mercado Pago (Correo + WhatsApp)",
        detalle=(
            f"Usuario logeado: {usuario} · "
            f"Correos ({len(email_sent)}/{len(email_recipients)}): {', '.join(email_recipients) or 'ninguno'} · "
            f"WhatsApp: {', '.join(w['phone'] for w in wsp_links) or 'ninguno'}"
        ),
    )
    store.save()
    return {
        "ok": True,
        "usuario": usuario,
        "dispatched_at": now_ar_str,
        "dispatched_by": usuario,
        "emails_sent": len(email_sent),
        "email_sent": email_sent,
        "email_errors": email_errors,
        "whatsapp_links": wsp_links,
        "whatsapp_meta": wsp_meta_res,
        "recipients": all_recips,
        "mensaje": mensaje_wsp,
    }


@router.post("/provision-tracking/objetivos")
def capture_provision_target(payload: dict[str, Any]):
    from app.provision_tracking import month_start
    from app.provision_registry import capture, capture_sql, valid_scope
    path = _provision_database_path()

    def run():
        local, concept = payload.get("local"), payload.get("concepto")
        valid_scope(local, concept, SUCURSALES_INFO)
        month = month_start(payload.get("mes")).strftime("%Y-%m")
        if payload.get("confirmar") is not True:
            raise ValueError("Confirma que quieres fijar la proyección calculada para ese mes.")
        ref = _provision_references(month)[local][concept]
        if path:
            return capture(path, local, concept, month, ref, payload.get("version"), payload.get("centavos"), payload.get("motivo"), hoy_ar(), payload.get("fecha_limite"))
        return capture_sql(local, concept, month, ref, payload.get("version"), payload.get("centavos"), payload.get("motivo"), hoy_ar(), payload.get("fecha_limite"))
    return _provision_operation(run)


@router.post("/provision-tracking/movimientos")
def register_provision_movement(payload: dict[str, Any]):
    from app.provision_registry import register, register_sql, valid_scope
    path = _provision_database_path()

    def run():
        local, concept = payload.get("local"), payload.get("concepto")
        valid_scope(local, concept, SUCURSALES_INFO)
        return register(path, local, concept, payload, hoy_ar()) if path else register_sql(local, concept, payload, hoy_ar())
    return _provision_operation(run)


@router.post("/provision-tracking/movimientos/{movement_id}/revertir")
def reverse_provision_movement(movement_id: str, payload: dict[str, Any]):
    from app.provision_registry import reverse, reverse_sql, valid_scope
    path = _provision_database_path()

    def run():
        local, concept = payload.get("local"), payload.get("concepto")
        valid_scope(local, concept, SUCURSALES_INFO)
        return reverse(path, local, concept, movement_id, payload) if path else reverse_sql(local, concept, movement_id, payload)
    return _provision_operation(run)


@router.get("/employees/{employee_id}/insights")
def get_employee_insights(employee_id: str, role: str = "Administrador General"):
    """Indicadores micro, costos (+50%/+100% LCT, aporte diario MP) e historial cronológico unificado del trabajador."""
    from app.database import (
        AusentismoEventoSQL,
        HoraExtraSQL,
        LegajoDocumentoSQL,
        LegajoEventoSQL,
        LegajoUniformeSQL,
        SessionLocal,
    )

    emp = next((e for e in get_all_employees() if e["id"] == employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Trabajador no encontrado.")

    is_supervisor = role == "Supervisor de Área"
    labor_params = get_labor_params_settings()
    horas_base_mes = float(labor_params.get("horas_mensuales_base") or 200.0)
    mensual = float(emp.get("mensual_ars") or 0.0)
    costo_tot = float((emp.get("costo_laboral") or {}).get("costo_total_mensual") or mensual)
    valor_hora = round(mensual / horas_base_mes, 2) if mensual > 0 and horas_base_mes > 0 else 0.0
    hora_extra_50 = round(valor_hora * 1.5, 2)
    hora_extra_100 = round(valor_hora * 2.0, 2)
    from calendar import monthrange
    current_cost=emp.get("costo_laboral") or {}
    today=hoy_ar()
    month_days=monthrange(today.year,today.month)[1]
    costo_diario = round(costo_tot / month_days, 2) if costo_tot > 0 else 0.0
    aporte_sac_diario = round(float(current_cost.get("provision_sac") or 0)/month_days,2)
    cargas_mensual = float(current_cost.get("provision_cargas_sociales") or 0.0)
    aporte_cargas_diario = round(cargas_mensual / month_days,2)

    # Historial unificado
    timeline: list[dict[str, Any]] = []
    aus_dias = {"Inasistencia": 0, "Enfermedad": 0, "ART": 0, "Licencia": 0}
    aus_horas = 0.0
    he_horas = 0.0
    he_costo = 0.0

    for v in store.data.get("vacations") or []:
        if v.get("employee_id") == employee_id:
            timeline.append(
                {
                    "fecha": v.get("inicio", ""),
                    "categoria": "Licencias",
                    "titulo": f"{v.get('tipo', 'Vacaciones')} ({v.get('dias', 0)} días · {v.get('estado', '')})",
                    "detalle": f"Del {v.get('inicio', '')} al {v.get('fin', '')}. {v.get('motivo', '')}".strip(),
                }
            )

    for key, tr in (store.data.get("planner_transfers") or {}).items():
        if key.endswith(f"|{employee_id}"):
            f_iso = key.split("|", 1)[0]
            timeline.append(
                {
                    "fecha": f_iso,
                    "categoria": "Traslados",
                    "titulo": f"Traslado temporal → {tr.get('destino', '')}",
                    "detalle": "Seguro revisado" if tr.get("seguro_revisado") else "Traslado registrado",
                }
            )

    anticipos_activos = [
        a for a in (store.data.get("advances") or [])
        if a.get("employee_id") == employee_id and float(a.get("saldo_pendiente") or 0) > 0
    ]

    try:
        db = SessionLocal()
        try:
            q_aus = db.query(AusentismoEventoSQL).filter_by(employee_id=employee_id)
            aus_rows = (
                q_aus.filter(AusentismoEventoSQL.es_simulacion == 0).all()
                if q_aus.filter(AusentismoEventoSQL.es_simulacion == 0).count() > 0
                else q_aus.all()
            )
            for r in aus_rows:
                k = r.tipo if r.tipo in aus_dias else "Licencia"
                aus_dias[k] += int(r.dias or 0)
                aus_horas += float(r.horas_estimadas or 0.0)
                timeline.append(
                    {
                        "fecha": f"{r.mes}-01" if len(str(r.mes or "")) == 7 else str(r.mes or ""),
                        "categoria": "Licencias",
                        "titulo": f"{r.tipo} ({r.dias}d · {r.horas_estimadas}h)",
                        "detalle": f"Sucursal {r.local}",
                    }
                )
            for hx in db.query(HoraExtraSQL).filter_by(employee_id=employee_id).all():
                he_horas += float(hx.horas or 0.0)
                he_costo += float(hx.costo_total_ars or 0.0)
                timeline.append(
                    {
                        "fecha": hx.fecha,
                        "categoria": "Horas Extra",
                        "titulo": f"{hx.horas}h al +{hx.recargo_pct}% ({hx.estado})",
                        "detalle": hx.justificacion or "Hora extra registrada",
                    }
                )
            for ev in db.query(LegajoEventoSQL).filter_by(employee_id=employee_id).all():
                timeline.append(
                    {
                        "fecha": ev.fecha,
                        "categoria": "Eventos",
                        "titulo": ev.clase_evento,
                        "detalle": ev.detalle or "",
                    }
                )
            for uni in db.query(LegajoUniformeSQL).filter_by(employee_id=employee_id).all():
                timeline.append(
                    {
                        "fecha": uni.fecha,
                        "categoria": "Uniformes",
                        "titulo": f"Entrega EPP: {uni.tipo_epp} (x{uni.cantidad})",
                        "detalle": f"Registrado por {uni.registrado_por}",
                    }
                )
            docs_count = db.query(LegajoDocumentoSQL).filter_by(employee_id=employee_id).count()
        finally:
            db.close()
    except Exception:
        docs_count = 0

    timeline.sort(key=lambda x: x.get("fecha", ""), reverse=True)
    costo_perdido_aus = round(aus_horas * valor_hora, 2)

    return {
        "employee_id": employee_id,
        "nombre": emp["nombre"],
        "razon_social": emp.get("razon_social", ""),
        "local": emp.get("local", ""),
        "costos": None if is_supervisor else {
            "mensual_ars": mensual,
            "costo_empresa_mensual_ars": round(costo_tot, 2),
            "costo_diario_ars": costo_diario,
            "valor_hora_normal_ars": valor_hora,
            "valor_hora_extra_50_ars": hora_extra_50,
            "valor_hora_extra_100_ars": hora_extra_100,
            "aporte_sac_diario_mp_ars": aporte_sac_diario,
            "aporte_cargas_diario_mp_ars": aporte_cargas_diario,
            "costo_perdido_ausentismo_ars": costo_perdido_aus,
            "costo_horas_extra_acumulado_ars": round(he_costo, 2),
            "anticipos_saldo_ars": round(sum(float(a.get("saldo_pendiente") or 0) for a in anticipos_activos), 2),
        },
        "metricas": {
            "ausentismo_por_tipo": aus_dias,
            "ausentismo_horas_totales": round(aus_horas, 1),
            "horas_extra_totales": round(he_horas, 1),
            "dias_vacaciones_lct": emp.get("dias_vacaciones_lct"),
            "documentos_subidos": docs_count,
            "turno_preferido": emp.get("turno_preferido") or "Rotativo / Flexible",
            "disponible_horas_extra": emp.get("disponible_horas_extra") or "Sí",
        },
        "timeline": timeline[:60],
    }


@router.get("/settings/sac-dates")
def get_sac_official_dates():
    hoy = hoy_ar()
    all_dates = store.data.get("sac_official_dates") or {}
    mp_accounts = store.data.get("mp_branch_accounts") or {
        "Entrada": "Misiones S.A. · Central 1 (Entrada)",
        "Savio": "Misiones S.A. · Sucursal Savio",
        "Ruta 26": "Il Comendatori · Ruta 26",
        "Colectora": "Il Comendatori · Colectora",
    }
    year_key = str(hoy.year)
    current = all_dates.get(year_key) or {
        "junio": f"{hoy.year}-06-30",
        "diciembre": f"{hoy.year}-12-18",
        "cargado_manualmente": False,
    }
    return {
        "year": hoy.year,
        "current": current,
        "all_years": all_dates,
        "mp_accounts": mp_accounts,
        "pendiente_enero": hoy.month == 1 and year_key not in all_dates,
    }


@router.put("/settings/sac-dates")
def save_sac_official_dates(payload: dict[str, Any]):
    year = str(payload.get("year") or hoy_ar().year)
    junio = str(payload.get("junio") or f"{year}-06-30").strip()
    diciembre = str(payload.get("diciembre") or f"{year}-12-18").strip()
    try:
        j,d=date.fromisoformat(junio),date.fromisoformat(diciembre)
        if (j.year,j.month,d.year,d.month)!=(int(year),6,int(year),12):
            raise ValueError("Las fechas de ahorro deben pertenecer a junio y diciembre del año seleccionado.")
    except (ValueError,TypeError) as exc:
        raise HTTPException(400,"Fechas de ahorro inválidas: selecciona junio y diciembre del año indicado.") from exc
    all_dates = store.data.setdefault("sac_official_dates", {})
    all_dates[year] = {"junio": junio, "diciembre": diciembre, "cargado_manualmente": True}
    if isinstance(payload.get("mp_accounts"), dict):
        store.data["mp_branch_accounts"] = payload["mp_accounts"]
    store.log_audit(
        usuario=str(payload.get("usuario") or "Administrador"),
        modulo="Salarios & Anticipos",
        accion=f"Configuró fechas oficiales de SAC {year}",
        detalle=f"1ª Cuota: {junio} · 2ª Cuota: {diciembre}",
    )
    store.save()
    return {"ok": True, **get_sac_official_dates()}


@router.get("/settings/data-quality")
def get_data_quality_summary():
    emps = [e for e in get_all_employees() if (e.get("estado_laboral") or "Activo") != "Desvinculado"]
    return {
        "total_activos": len(emps),
        "sin_correo": sum(1 for e in emps if not e.get("email") or "@" not in str(e.get("email"))),
        "sin_celular": sum(1 for e in emps if not e.get("celular")),
        "sin_dni": sum(1 for e in emps if not e.get("dni") or str(e.get("dni")) == "Sin registrar"),
        "sin_art": sum(1 for e in emps if e.get("art_aseguradora") in ("", "Sin registrar", None)),
        "registracion_pendiente": sum(
            1 for e in emps if (e.get("situacion_registral") or "Pendiente de confirmar") == "Pendiente de confirmar"
        ),
        "identidad_pendiente": sum(
            1 for e in emps if e.get("estado_validacion") in ("Sin identificar", "Posible duplicado")
        ),
    }


@router.post("/settings/test-email")
def send_test_email(payload: Optional[dict[str, Any]] = None):
    from app.notifier import send_email_acs

    body = payload or {}
    recipients = get_notification_settings().get("emails", [])
    if not recipients:
        return {"sent": False, "reason": "No hay correos de administradores configurados."}
    res = send_email_acs(
        to_emails=recipients,
        subject="El Luchador RRHH · Correo de Prueba",
        plain_text="Este es un correo de prueba enviado desde el panel de Configuración de El Luchador RRHH.",
    )
    store.log_audit(
        usuario=str(body.get("usuario") or "Administrador"),
        rol=str(body.get("rol") or "Gerente de Recursos Humanos"),
        modulo="Configuración",
        accion="Envió correo de prueba",
        detalle=f"Destinatarios: {', '.join(recipients)} — Resultado: {'Enviado' if res.get('sent') else res.get('reason')}",
    )
    return res
