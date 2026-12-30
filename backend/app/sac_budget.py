"""Two SAC budgeting views. No receipt, payment or reserve movement is created."""
from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from app.payroll_calendar import payroll_projection, money, habitual_monthly
import re

ZERO = Decimal(0)
CENT = Decimal(".01")


def amount(value):
    """Accept numeric ARS, including zero, reject invalid or negative amounts."""
    if value is None or isinstance(value, bool):
        return None
    try:
        n = Decimal(str(value))
        if n.is_finite() and ZERO <= n <= Decimal("1000000000000"):
            return n.quantize(CENT, rounding=ROUND_HALF_UP)
    except (InvalidOperation, ValueError, TypeError):
        pass
    return None


def validate_month_record(mes, payload, today):
    if not isinstance(mes, str) or not re.fullmatch(r"\d{4}-\d{2}", mes):
        raise ValueError("Usa un período AAAA-MM.")
    try:
        month = date.fromisoformat(mes+"-01")
    except ValueError as exc:
        raise ValueError("Período inválido.") from exc
    if month > today.replace(day=1):
        raise ValueError("No se puede registrar remuneración de un mes futuro.")
    regular = amount(payload.get("ordinario_ars"))
    extra = amount(payload.get("extras_ars"))
    if regular is None or extra is None:
        raise ValueError("Indica importes no negativos válidos, incluso 0 si corresponde.")
    closed = payload.get("cerrado")
    if type(closed) is not bool:
        raise ValueError("Indica si el mes está cerrado.")
    return {"ordinario_ars": money(regular), "extras_ars": money(extra),
            "total_ars": money(regular+extra), "cerrado": closed}


def semester_budget(employee, year, semester, rules, history=None):
    if semester not in (1, 2):
        raise ValueError("Semestre inválido.")
    field = "aguinaldo_junio" if semester == 1 else "aguinaldo_diciembre"
    fixed = amount(employee.get(field))
    fixed_source = employee.get(f"fuente_{field}") or "Ficha / referencia inicial"
    if fixed is None:
        nominal = amount(employee.get("mensual_ars"))
        weekly = amount(payroll_projection(employee, year, 1, rules)["semanal_ars"])
        fixed = nominal/2 if nominal is not None and nominal > 0 else weekly*2 if weekly is not None else None
        fixed_source = "Estimado (referencia / 2)" if fixed is not None else "Sin dato"
    months = []
    ordinary_base=habitual_monthly(payroll_projection(employee,year,1,rules))
    history = history if isinstance(history, dict) else {}
    for m in range(1+(semester-1)*6, 7+(semester-1)*6):
        key = f"{year:04d}-{m:02d}"
        cal = payroll_projection(employee, year, m, rules)
        forecast = amount(cal["mensual_proyectado_ars"])
        rec = history.get(key)
        regular = amount(rec.get("ordinario_ars")) if isinstance(rec, dict) else None
        extra = amount(rec.get("extras_ars")) if isinstance(rec, dict) else None
        if regular is not None and extra is not None:
            closed = rec.get("cerrado") is True
            actual = regular+extra
            projected = actual if closed else max(regular, forecast or ZERO)+extra
            status = "Cerrado" if closed else "Parcial"
        else:
            actual = None
            projected = forecast
            status = "Proyectado" if forecast is not None else "Sin dato"
        # Cash saving uses the greatest monthly remuneration, not a sum of
        # different months' ordinary salary and overtime. Forecasts use the
        # habitual monthly amount instead of an artificial fifth payment.
        if actual is not None:
            saving_month=actual if closed else max(regular,ordinary_base if ordinary_base is not None else regular)+extra
        else:
            saving_month=ordinary_base
        months.append({"mes": key, "cantidad_pagos": cal["cantidad_pagos"],
                       "semanal_ars": cal["semanal_ars"], "fuente_semanal": cal["fuente_importe"],
                       "proyectado_ordinario_ars": money(forecast), "registrado": rec if actual is not None else None,
                       "real_ars": money(actual), "computable_estimado_ars": money(projected),
                       "base_ahorro_mes_ars": money(saving_month), "estado": status})
    candidates = [amount(m["computable_estimado_ars"]) for m in months if m["computable_estimado_ars"] is not None]
    registered = [amount(m["real_ars"]) for m in months if m["real_ars"] is not None]
    best = max(candidates) if candidates else None
    dynamic = best/2 if best is not None else None
    # Select the best complete monthly amount (ordinary + extras in that
    # SAME month). A closed record overrides the forecast, including zero.
    saving_candidates=[m for m in months if m["base_ahorro_mes_ars"] is not None]
    winner=max(saving_candidates,key=lambda m:(amount(m["base_ahorro_mes_ars"]),m["estado"]=="Cerrado",m["estado"]=="Parcial"),default=None)
    saving_base=amount(winner["base_ahorro_mes_ars"]) if winner else None
    saving=saving_base/2 if saving_base is not None else None
    closed_amounts=[amount(m["real_ars"]) for m in months if m["estado"]=="Cerrado"]
    closed_best=max(closed_amounts,default=None)
    # Legacy metadata remains available to callers, not an addend of the new target.
    extras=[amount(m["registrado"].get("extras_ars")) for m in months if m["registrado"]]
    max_extra=max((x for x in extras if x is not None),default=ZERO)
    return {"anio": year, "semestre": semester, "fijo_ars": money(fixed), "fuente_fijo": fixed_source,
            "ahorro_base_habitual_ars":money(ordinary_base),
            "ahorro_extra_max_ars":money(max_extra),
            "ahorro_base_ars":money(saving_base),
            "ahorro_mes_mayor":winner["mes"] if winner else None,
            "ahorro_estado_mayor":winner["estado"] if winner else "Sin dato",
            "ahorro_mayor_cerrado_ars":money(closed_best),
            "ahorro_meta_cerrada_ars":money(closed_best/2 if closed_best is not None and len(closed_amounts)==6 else None),
            "ahorro_ars":money(saving),
            "ahorro_mensual_ars":money(saving/6 if saving is not None else None),
            "dinamico_ars": money(dynamic), "mayor_proyectado_ars": money(best),
            "mayor_registrado_ars": money(max(registered)) if registered else None,
            "mes_mayor": next((m["mes"] for m in months if best is not None and amount(m["computable_estimado_ars"]) == best), None),
            "fijo_mensual_ars": money(fixed/6 if fixed is not None else None),
            "dinamico_mensual_ars": money(dynamic/6 if dynamic is not None else None),
            "meses_cerrados": sum(m["estado"] == "Cerrado" for m in months),
            "meses_sin_dato": sum(m["estado"] == "Sin dato" for m in months),
            "meses": months}


def monthly_sac_budget(employee, year, month, rules, history=None):
    result = semester_budget(employee, year, 1 if month <= 6 else 2, rules, history)
    days = monthrange(year, month)[1]
    for mode in ("fijo", "dinamico", "ahorro"):
        # Keep division exact before rounding rather than compounding cents.
        target = amount(result[f"{mode}_ars"])
        result[f"{mode}_diario_ars"] = money(target/6/days if target is not None else None)
        result[f"{mode}_semanal_ars"] = money(target/6*7/days if target is not None else None)
    return result
