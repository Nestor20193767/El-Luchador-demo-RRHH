"""Vacation entitlement projection and calendar accounting, independent of persistence."""
from datetime import date, timedelta
import unicodedata


def parse_date(value):
    try:
        return date.fromisoformat(str(value)[:10])
    except (ValueError, TypeError):
        return None


def is_vacation(value):
    normalized = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().lower()
    return "vacacion" in normalized


def entitlement(employee, year):
    """LCT arts. 150–153, calendar-year reference. No invented service days."""
    cutoff = date(year, 12, 31)
    ingreso = parse_date(employee.get("fecha_ingreso")) or parse_date(employee.get("fecha_ingreso_recibo"))
    # Recognized seniority on the receipt is a separate documentary fact.
    # Do not overwrite the effective hiring date or infer service from months.
    hire, source = None, None
    for field in ("fecha_antiguedad_reconocida", "fecha_antiguedad_recibo", "fecha_ingreso_planilla_sac", "fecha_ingreso_recibo", "fecha_ingreso"):
        value = parse_date(employee.get(field))
        if value is not None:
            hire, source = value, field
            break
    base = {"anio": year, "fecha_corte": cutoff.isoformat(), "fecha_ingreso": ingreso.isoformat() if ingreso else None,
            "fecha_base_antiguedad": hire.isoformat() if hire else None, "fuente_antiguedad": source,
            "dias_escala": None, "dias_lct": None, "antiguedad_texto": "Sin registrar",
            "criterio": "Falta fecha de ingreso"}
    if not hire:
        return base
    if hire > cutoff or (ingreso and ingreso > cutoff):
        return {**base, "antiguedad_texto": "No ingresado", "dias_lct": 0, "dias_escala": 0,
                "criterio": "Ingreso posterior al año"}
    # December 31 anniversary: any earlier date in the threshold year exceeds it.
    days = 35 if hire < date(year-20, 12, 31) else 28 if hire < date(year-10, 12, 31) else 21 if hire < date(year-5, 12, 31) else 14
    months = (cutoff.year-hire.year)*12 + cutoff.month-hire.month
    years, months = divmod(months, 12)
    base.update(dias_escala=days, antiguedad_texto=f"{years}a {months}m {cutoff.day-hire.day}d", criterio="Estimación: validar servicios computables" + ("; antigüedad documental" if source != "fecha_ingreso" else ""))
    if any(employee.get(k) for k in ("fecha_reingreso", "fecha_reingreso_1", "fecha_reingreso_2")):
        return {**base, "dias_escala": None, "criterio": "Reingreso: conciliar servicios previos"}
    if employee.get("estado_laboral") == "Desvinculado":
        return {**base, "criterio": "Baja: revisar liquidación y servicios computables"}
    evidence = (employee.get("vacation_eligibility") or {}).get(str(year), {})
    base.update(dias_computables=evidence.get("dias_computables"), dias_habiles=evidence.get("dias_habiles"))
    worked, working = evidence.get("dias_computables"), evidence.get("dias_habiles")
    if type(worked) is int and type(working) is int and 0 <= worked <= working <= 366 and working > 0:
        return {**base, "dias_lct": days if worked * 2 >= working else worked // 20,
                "criterio": "Servicios computables registrados" if worked * 2 >= working else "Proporcional: 1 día cada 20"}
    if hire.year == year or (ingreso and ingreso.year == year):
        return {**base, "criterio": "Ingreso durante el año: validar días computables (arts. 151–153)"}
    return {**base, "dias_lct": days}


def interval_days(record, year):
    start, end = parse_date(record.get("inicio")), parse_date(record.get("fin"))
    if start is None or end is None or end < start:
        return set()
    lo, hi = max(start, date(year, 1, 1)), min(end, date(year, 12, 31))
    return {lo + timedelta(days=i) for i in range(max(0, (hi-lo).days+1))}


def calendar_balance(records, year, today):
    approved, pending, confirmed, paid = set(), set(), set(), set()
    unassigned = set()
    for row in records:
        if not is_vacation(row.get("tipo")):
            continue
        dates = interval_days(row, year)
        if row.get("estado") == "Aprobada":
            approved |= dates
            if row.get("disfrute_confirmado"):
                confirmed |= {d for d in dates if d < today}
            if row.get("pago_confirmado"):
                paid |= dates
            if row.get("periodo_vacacional") is None:
                unassigned |= dates
        elif row.get("estado") == "Pendiente":
            pending |= dates
    return {"dias_aprobados": len(approved), "dias_programados": sum(d >= today for d in approved),
            "dias_transcurridos_sin_confirmar": sum(d < today and d not in confirmed for d in approved),
            "dias_tomados": len(confirmed), "dias_pagados": len(paid),
            "dias_pendientes_solicitud": len(pending - approved),
            "dias_sin_periodo_asignado": len(unassigned)}


def legal_balance(records, year):
    """Only explicitly attributed approved days, including dates in other calendar years."""
    approved, pending = set(), set()
    for row in records:
        if row.get("periodo_vacacional") != year or not is_vacation(row.get("tipo")):
            continue
        start, end = parse_date(row.get("inicio")), parse_date(row.get("fin"))
        if not start or not end or end < start:
            continue
        dates = {start+timedelta(days=i) for i in range((end-start).days+1)}
        if row.get("estado") == "Aprobada":
            approved |= dates
        elif row.get("estado") == "Pendiente":
            pending |= dates
    return len(approved), len(pending-approved)

def reserve_status(employee, records, year, today):
    """Vacation balance from attributed approvals; never infer payment or use."""
    own=[r for r in records if r.get("employee_id")==employee.get("id") and is_vacation(r.get("tipo"))]
    right=entitlement(employee,year)
    calendar=calendar_balance(own,year,today)
    assigned,pending=legal_balance(own,year)
    taken,paid=set(),set()
    for r in own:
        if r.get("periodo_vacacional")!=year or r.get("estado")!="Aprobada":
            continue
        start,end=parse_date(r.get("inicio")),parse_date(r.get("fin"))
        if start is None or end is None or end<start:continue
        dates={start+timedelta(days=i) for i in range((end-start).days+1)}
        if r.get("disfrute_confirmado"):taken|={d for d in dates if d<today}
        if r.get("pago_confirmado"):paid|=dates
    days=right["dias_lct"]
    return {"anio":year,"fecha_base_antiguedad":right["fecha_base_antiguedad"],"antiguedad_texto":right["antiguedad_texto"],
            "criterio":right["criterio"],"dias_derecho":days,"dias_imputados":assigned,
            "dias_tomados_confirmados":len(taken),"dias_pagados_confirmados":len(paid),
            "dias_pendientes_imputados":pending,"dias_calendario_sin_periodo":calendar["dias_sin_periodo_asignado"],
            "saldo_periodo":max(0,days-assigned) if days is not None else None}
