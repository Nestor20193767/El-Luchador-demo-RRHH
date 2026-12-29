"""Cash-flow projection from weekly payroll dates, independent of payroll records."""
from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

BRANCHES=("Entrada","Ruta 26","Colectora","Savio")
WEEKDAYS=("Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo")
DEFAULT_PAYMENT_RULE={"frecuencia":"semanal","dia_pago":4}  # user confirmed Friday


def validate_payment_rules(value):
    if not isinstance(value,dict) or set(value)!=set(BRANCHES):
        raise ValueError("Configura las cuatro sucursales.")
    out={}
    for branch, rule in value.items():
        if not isinstance(rule,dict) or rule.get("frecuencia") not in ("semanal","quincenal","mensual"):
            raise ValueError("Frecuencia inválida: semanal, quincenal o mensual.")
        day=rule.get("dia_pago")
        if type(day) is not int or not 0<=day<=6:
            raise ValueError("El día de pago debe estar entre lunes (0) y domingo (6).")
        out[branch]={"frecuencia":rule["frecuencia"],"dia_pago":day}
    return out


def configured_payment_rules(saved=None):
    try:
        return validate_payment_rules(saved)
    except ValueError:
        return {b:dict(DEFAULT_PAYMENT_RULE) for b in BRANCHES}


def payment_dates(year,month,weekday):
    if type(weekday) is not int or not 0<=weekday<=6:
        raise ValueError("Día de pago inválido.")
    return [date(year,month,d).isoformat() for d in range(1,monthrange(year,month)[1]+1)
            if date(year,month,d).weekday()==weekday]


def branch_calendar(rule,year,month):
    weekly=rule["frecuencia"]=="semanal"
    dates=payment_dates(year,month,rule["dia_pago"]) if weekly else []
    fortnight=rule["frecuencia"]=="quincenal"
    # Two installments per calendar month; business can confirm this convention.
    if fortnight:
        dates=[date(year,month,15).isoformat(),date(year,month,monthrange(year,month)[1]).isoformat()]
    count=len(dates) if weekly or fortnight else 1
    annual=sum(len(payment_dates(year,m,rule["dia_pago"])) for m in range(1,13)) if weekly else 24 if fortnight else 12
    return {"mes":f"{year:04d}-{month:02d}","frecuencia":rule["frecuencia"],
            "dia_pago":rule["dia_pago"] if weekly else None,
            "dia_nombre":WEEKDAYS[rule["dia_pago"]] if weekly else "15 y fin de mes" if fortnight else "Mensual",
            "fechas_pago":dates,"cantidad_pagos":count,"pagos_anio":annual}


def positive(value):
    if value is None or isinstance(value,bool):
        return None
    try:
        v=Decimal(str(value))
        return v if v.is_finite() and v>0 else None
    except (InvalidOperation,ValueError,TypeError):
        return None


def money(value):
    return float(value.quantize(Decimal(".01"),rounding=ROUND_HALF_UP)) if value is not None else None


def payroll_projection(employee,year,month,rules=None):
    rules=configured_payment_rules(rules)
    rule=dict(rules.get(employee.get("local"),DEFAULT_PAYMENT_RULE))
    exception=employee.get("frecuencia_pago")
    if exception in ("semanal","quincenal","mensual"):
        rule["frecuencia"]=exception
    individual_day=employee.get("dia_pago_semanal")
    if type(individual_day) is int and 0<=individual_day<=6:
        rule["dia_pago"]=individual_day
    cal=branch_calendar(rule,year,month)
    nominal=positive(employee.get("mensual_ars"))
    weekly=None
    source="mensual_ficha"
    if rule["frecuencia"]=="semanal":
        # Use the nominal Semanal column, never the annualized semanal real.
        for field in ("semanal_ars","semanal_excel_ars"):
            weekly=positive(employee.get(field))
            if weekly is not None:
                source=field
                break
        if weekly is None:
            weekly=nominal/4 if nominal is not None else None
            source="mensual_dividido_4" if weekly is not None else "sin_importe"
        if weekly is not None:
            weekly=weekly.quantize(Decimal(".01"),rounding=ROUND_HALF_UP)
        cash=weekly*cal["cantidad_pagos"] if weekly is not None else None
        annual=weekly*cal["pagos_anio"] if weekly is not None else None
    else:
        cash=nominal
        annual=cash*12 if cash is not None else None
        if cash is None:source="sin_importe"
    quincenal=nominal/2 if rule["frecuencia"]=="quincenal" and nominal is not None else None
    average=annual/12 if annual is not None else None
    return {**cal,"fuente_importe":source,"semanal_ars":money(weekly),"quincenal_ars":money(quincenal),
            "mensual_ficha_ars":money(nominal),"mensual_proyectado_ars":money(cash),
            "anual_proyectado_ars":money(annual),"promedio_mensual_ars":money(average),
            "fraccion_anual":cal["cantidad_pagos"]/cal["pagos_anio"],
            "diferencia_ficha_ars":money(cash-nominal) if cash is not None and nominal is not None else None}

def habitual_monthly(plan):
    """Operational four-week reference, distinct from actual scheduled cash."""
    if plan["frecuencia"]=="semanal":
        weekly=positive(plan.get("semanal_ars"))
        return weekly*4 if weekly is not None else None
    return positive(plan.get("mensual_ficha_ars"))
