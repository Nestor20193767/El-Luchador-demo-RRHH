"""Pure budgeting/ledger calculations. No bank access and no payroll settlement."""
from calendar import monthrange
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

CONCEPTS = ("sac", "cargas_sociales", "vacaciones_liquidez", "art")
MAX_CENTS = 10**14


def month_key(day):
    return day.strftime("%Y-%m")


def month_start(value):
    if not isinstance(value, str) or len(value) != 7:
        raise ValueError("Mes inválido. Usa AAAA-MM.")
    try:
        parsed = date.fromisoformat(value + "-01")
    except ValueError as exc:
        raise ValueError("Mes inválido. Usa AAAA-MM.") from exc
    if not 2000 <= parsed.year <= 2099:
        raise ValueError("Mes fuera de rango (2000–2099).")
    return parsed


def next_month(day):
    return (day.replace(day=28) + timedelta(days=4)).replace(day=1)


def months_between(start, end):
    while start <= end:
        yield month_key(start)
        start = next_month(start)


def default_deadline(concept, month):
    # Cecilia's operational saving goal, NOT a legal due date.
    if concept == "sac" and month.month == 12:
        return month.replace(day=18)
    return next_month(month) - timedelta(days=1)


def target_days(target, month):
    return date.fromisoformat(target["fecha_limite"]).day if target.get("fecha_limite") else monthrange(month.year, month.month)[1]


def cycle_bounds(concept, day):
    if concept == "sac":
        start = date(day.year, 1 if day.month <= 6 else 7, 1)
        end = date(day.year, 6, 30) if day.month <= 6 else date(day.year, 12, 31)
    elif concept == "vacaciones_liquidez":
        year = day.year if day.month >= 10 else day.year - 1
        start, end = date(year, 10, 1), date(year + 1, 9, 30)
    else:
        start = day.replace(day=1)
        end = next_month(start) - timedelta(days=1)
    return start, end


def cents(value, *, positive=False):
    """Reject extra decimals rather than silently rounding user-entered money."""
    if value is None or isinstance(value, bool):
        raise ValueError("Importe inválido.")
    try:
        number = Decimal(str(value))
        if (not number.is_finite() or number < 0 or number > Decimal(MAX_CENTS) / 100
                or (positive and number == 0)):
            raise ValueError("Importe fuera de rango.")
        amount = number * 100
        if amount != amount.to_integral_value():
            raise ValueError("El importe admite hasta dos decimales.")
        return int(amount)
    except (InvalidOperation, TypeError, OverflowError) as exc:
        raise ValueError("Importe inválido.") from exc


def daily_target(monthly_cents, days, day):
    """Distribute whole cents evenly; exact sum at month-end."""
    quotient, remainder = divmod(monthly_cents, days)
    return quotient + int(day <= remainder)


def accrued(monthly_cents, days, through):
    quotient, remainder = divmod(monthly_cents, days)
    return quotient * through + min(through, remainder)


def reference_for(rows, concept, rates):
    """Only the exact concept from the existing cost engine, never sum total+parts."""
    from app.labor_costs import summarize
    summary = summarize(rows)
    values = [r["provisiones"][concept]["mensual"] for r in rows]
    known = sum(value is not None for value in values)
    value = summary["provisiones"][concept]["mensual"]
    calendars=[]
    for row in rows:
        cal=row.get("costo",{}).get("calendario_pago")
        if cal:
            item={k:cal[k] for k in ("frecuencia","dia_pago","cantidad_pagos","mes")}
            if item not in calendars:calendars.append(item)

    return {
        "centavos": cents(value) if value is not None else None,
        "trabajadores": len(rows),
        "con_base": known,
        "sin_base": len(rows) - known,
        "sin_salario": summary["sin_salario"],
        "sin_art": summary["sin_art"],
        "sin_dias_vacaciones": summary["sin_dias_vacaciones"],
        "sin_empleador": summary["sin_empleador"],
        "tasas": rates,
        "calendarios_pago": calendars,
        "con_base_remunerativa": summary["con_base_remunerativa"],
        "con_bruto_sin_desglose": summary["con_bruto_sin_desglose"],
        "con_base_total_provisional": summary["con_base_total_provisional"],
        "metodo": "Motor v4: SAC de caja dinámico (mayor mes computable estimado del semestre / 2 / 6); calendario de pagos, registros y extras. Patronal/ART conservan su referencia declarada o provisional y SAC/plus teórico sobre esa base. Plus/liquidez sobre promedio anual del sueldo total, distribuidos por pagos programados. No es nómina histórica.",
    }


def effective_movements(movements):
    reversed_ids = {m["reversa_de"] for m in movements if m["tipo"] == "reversion"}
    return [m for m in movements if m["tipo"] != "reversion" and m["id"] not in reversed_ids]


def daily_movements(movements):
    totals = {}
    for m in effective_movements(movements):
        bucket = totals.setdefault(m["fecha"], {"ahorro": 0, "pago": 0, "retiro": 0})
        bucket[m["tipo"]] += m["centavos"]
    return totals


def ensure_nonnegative_balance(movements):
    """End-of-day ledger balance cannot go below zero, including backdated moves."""
    balance = 0
    totals = daily_movements(movements)
    for day in sorted(totals):
        m = totals[day]
        balance += m["ahorro"] - m["pago"] - m["retiro"]
        if balance < 0:
            raise ValueError(f"El saldo registrado quedaría negativo el {day}. Revisa los movimientos y sus fechas.")


def tracking_summary(concept, month, cutoff, targets, movements):
    """Continuous funding history; cycle boundaries are reports, not balance resets.

    targets: latest captured version per month. Uncaptured periods are unknown.
    movements: same branch/concept, effective dates no later than cutoff.
    """
    end = next_month(month) - timedelta(days=1)
    key = month_key(month)
    current = targets.get(key)
    dates = daily_movements([m for m in movements if m["fecha"] <= cutoff.isoformat()])
    previous = {k: t for k, t in targets.items() if k < key}
    goal = sum(t["centavos"] for t in previous.values())
    known = bool(previous)
    savings = payments = withdrawals = 0
    for d, totals in dates.items():
        if d < month.isoformat():
            savings += totals["ahorro"]
            payments += totals["pago"]
            withdrawals += totals["retiro"]
    days = end.day
    plan_days = target_days(current, month) if current is not None else days
    daily = []
    for d in range(1, days + 1):
        day = date(month.year, month.month, d)
        when = day.isoformat()
        target = (daily_target(current["centavos"], plan_days, d) if d <= plan_days else 0) if current is not None else None
        if day > cutoff:
            daily.append({"fecha": when, "meta": target, "ahorro": None, "pago": None, "retiro": None,
                          "meta_acumulada": None, "saldo": None, "pendiente": None, "sugerido_inicio": None})
            continue
        if target is not None:
            known = True
            goal += target
        suggested = max(0, goal - savings + withdrawals) if target is not None else None
        totals = dates.get(when, {"ahorro": 0, "pago": 0, "retiro": 0})
        savings += totals["ahorro"]
        payments += totals["pago"]
        withdrawals += totals["retiro"]
        funded = savings - withdrawals
        daily.append({"fecha": when, "meta": target, **totals,
                      "meta_acumulada": goal if known else None, "saldo": funded - payments,
                      "pendiente": max(0, goal - funded) if known else None,
                      "sugerido_inicio": suggested})

    funded = savings - withdrawals
    last = daily[cutoff.day - 1]
    cycle_start, cycle_end = cycle_bounds(concept, cutoff)
    cycle_months = list(months_between(cycle_start, cutoff.replace(day=1)))
    tracked_months = sorted(k for k in targets if k <= key)
    missing = list(months_between(month_start(tracked_months[0]), month)) if tracked_months else [key]
    missing = [k for k in missing if k not in targets]
    cycle_known = [k for k in cycle_months if k in targets]
    cycle_goal = sum(targets[k]["centavos"] if k != key else accrued(targets[k]["centavos"], plan_days, min(cutoff.day, plan_days))
                     for k in cycle_known)
    cycle_funding = sum(t["ahorro"] - t["retiro"] for d, t in dates.items() if d >= cycle_start.isoformat())
    cycle_payments = sum(t["pago"] for d, t in dates.items() if d >= cycle_start.isoformat())

    weekly = []
    for row in daily:
        day = date.fromisoformat(row["fecha"])
        if not weekly or day.weekday() == 0:
            weekly.append({"inicio": row["fecha"], "fin": row["fecha"], "meta": None, "ahorro": None,
                           "pago": None, "retiro": None, "pendiente": None})
        week = weekly[-1]
        week["fin"] = row["fecha"]
        for field in ("meta", "ahorro", "pago", "retiro"):
            if row[field] is not None:
                week[field] = (week[field] or 0) + row[field]
        if day <= cutoff:
            week["pendiente"] = row["pendiente"]

    reversed_ids = {m["reversa_de"] for m in movements if m["tipo"] == "reversion" and m["fecha"] <= cutoff.isoformat()}
    history = [{**m, "revertido": m["id"] in reversed_ids}
               for m in movements if month.isoformat() <= m["fecha"] <= cutoff.isoformat()]
    return {
        "objetivo": current,
        "inicio_seguimiento": tracked_months[0] if tracked_months else None,
        "meses_sin_objetivo": missing,
        "meta_mes": current["centavos"] if current else None,
        "meta_mes_al_corte": accrued(current["centavos"], plan_days, min(cutoff.day, plan_days)) if current else None,
        "meta_acumulada": goal if known else None,
        "ahorro_acumulado": savings,
        "retiros_acumulados": withdrawals,
        "financiado_acumulado": funded,
        "pagos_acumulados": payments,
        "saldo_reserva": funded - payments,
        "pendiente": max(0, goal - funded) if known else None,
        "excedente": max(0, funded - goal) if known else None,
        "sugerido_inicio": last["sugerido_inicio"],
        "sugerido_restante": last["pendiente"] if current is not None else None,
        "ciclo": {"inicio": cycle_start.isoformat(), "fin": cycle_end.isoformat(),
                  "meta_al_corte": cycle_goal if cycle_known else None,
                  "aporte_neto": cycle_funding, "pagos": cycle_payments,
                  "meses_sin_objetivo": [k for k in cycle_months if k not in targets]},
        "dias": daily, "semanas": weekly, "movimientos": history,
    }
