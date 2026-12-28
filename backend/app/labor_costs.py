"""One budgeting model. Not a payroll/tax filing or a bank reserve balance."""
from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import unicodedata
import re
from typing import Any

CENT=Decimal("0.01")
ZERO=Decimal(0)
DEFAULT_RATES={
    "Misión":{"patronal_pct":24.0,"art_pct":None},
    "Il Comendatori":{"patronal_pct":24.0,"art_pct":None},
}
RESERVE_KEYS=("sac","cargas_sociales","art","plus_vacacional","vacaciones_liquidez","reserva_adicional")

def _decimal(value):
    if value is None or isinstance(value,bool): return None
    try:
        v=Decimal(str(value))
        return v if v.is_finite() else None
    except (InvalidOperation,ValueError,TypeError):
        return None

def _money(v):
    return float(v.quantize(CENT,rounding=ROUND_HALF_UP)) if v is not None else None

def _norm(value):
    return "".join(c for c in unicodedata.normalize("NFKD",str(value or "")).lower() if not unicodedata.combining(c)).replace(" ","")

def employer(e):
    """Use declared legal employer if recognizable; fall back to operational employer."""
    for field in ("empleador_legal_recibo","empleador_legal_excel","razon_social"):
        n=_norm(e.get(field))
        if n in ("mision","misions.a.","misionsa"):return "Misión",field
        if n in ("ilcomendatori","ilcomendatoris.r.l.","ilcomendatorisrl","ilcommendatori","ilcommendatorisrl"):return "Il Comendatori",field
    return None,None

def validate_rates(payload):
    if not isinstance(payload,dict) or set(payload)!=set(DEFAULT_RATES):
        raise ValueError("Indica las dos razones sociales: Misión e Il Comendatori.")
    out={}
    for entity, item in payload.items():
        if not isinstance(item,dict):raise ValueError("Tasas inválidas.")
        p=_decimal(item.get("patronal_pct")); a=_decimal(item.get("art_pct"))
        if p not in (Decimal("24"),Decimal("26.4")):
            raise ValueError("La tasa patronal debe ser 24% o 26,4%.")
        if item.get("art_pct") not in (None,"") and (a is None or not ZERO<=a<=100):
            raise ValueError("ART debe estar entre 0 y 100, o quedar sin informar.")
        out[entity]={"patronal_pct":float(p),"art_pct":float(a) if a is not None else None}
    return out

def configured_rates(saved=None):
    if not saved:return {k:dict(v) for k,v in DEFAULT_RATES.items()}
    try:return validate_rates(saved)
    except ValueError:return {k:dict(v) for k,v in DEFAULT_RATES.items()}

def positive(value):
    n=_decimal(value)
    return n if n is not None and n>0 else None


def calculate(salary, patronal_pct=24.0, art_pct=None, vacation_days=None,
              sac_base_salary=None, contribution_base_salary=None,
              vacation_base_salary=None, vacation_share=None):
    """Budgeting only. Cash salary/vacation and remuneration bases may differ.

    Direct calls without separate bases retain the full-salary scenario.
    Contributions and ART use a shared provisional remuneration base, not an
    F.931 calculation; ART may legally have a different base.
    """
    s=positive(salary); p=_decimal(patronal_pct); a=_decimal(art_pct); days=_decimal(vacation_days)
    sb=positive(sac_base_salary)
    cb=positive(contribution_base_salary)
    if sb is None:sb=s
    if cb is None:cb=s
    if p is None or p<0:p=None
    if a is None or a<0:a=None
    if days is None or days<0 or days!=days.to_integral_value():days=None
    r=p/100 if p is not None else None
    ar=a/100 if a is not None else None
    sac=sb/12 if sb is not None else None
    # Cash: the old total salary is preserved. Only additional vacation premium
    # goes into incremental cost; full vacation payment is a separate liquidity target.
    vac_base=positive(vacation_base_salary) or s
    share=positive(vacation_share) or Decimal(1)/12
    full=vac_base/25*days if vac_base is not None and days is not None else None
    plus=(vac_base/25-vac_base/30)*days if vac_base is not None and days is not None else None
    plus_m=plus*share if plus is not None else None
    # For a declared-reference scenario use the premium on that remuneration
    # base, not on the entire cash salary. No assumptions about NR agreements.
    plus_base=(cb/25-cb/30)*days/12 if cb is not None and days is not None else None
    cargas=cb*r if cb is not None and r is not None else None
    cargas_sac=sac*r if sac is not None and r is not None else None
    cargas_plus=plus_base*r if plus_base is not None and r is not None else None
    art=cb*ar if cb is not None and ar is not None else None
    art_sac=sac*ar if sac is not None and ar is not None else None
    art_plus=plus_base*ar if plus_base is not None and ar is not None else None
    cargas_res=cargas+(cargas_sac or ZERO)+(cargas_plus or ZERO) if cargas is not None else None
    art_res=art+(art_sac or ZERO)+(art_plus or ZERO) if art is not None else None
    factor_base=(s+sac+cargas+(cargas_sac or ZERO)+(art or ZERO)+(art_sac or ZERO))/s if s is not None and sac is not None and cargas is not None else None
    reserva=sac+cargas_res+(art_res or ZERO)+(plus_m or ZERO) if sac is not None and cargas_res is not None else None
    total=s+reserva if reserva is not None and s is not None else None
    warnings=[]
    if s is None:warnings.append("Sin salario mensual positivo; costo de caja incompleto")
    if p is None:warnings.append("Empleador/tasa sin identificar")
    if a is None:warnings.append("ART sin informar, no incluida")
    if days is None:warnings.append("Días de vacaciones sin confirmar, plus no incluido")
    result={
        "bruto":s,"cargas_patronales":cargas,"art":art,"art_sac":art_sac,
        "base_sac_ars":sb,"base_patronal_ars":cb,"base_plus_patronal_mensual_ars":plus_base,
        "provision_sac":sac,"cargas_sac":cargas_sac,
        "provision_cargas_sociales":cargas_res,"provision_art":art_res,
        "vacaciones_pago_completo_anual":full,"plus_vacacional_anual":plus,
        "provision_vacaciones_liquidez":full*share if full is not None else None,
        "provision_plus_vacacional":plus_m,"cargas_plus":cargas_plus,"art_plus":art_plus,
        "reserva_adicional_mensual":reserva,"costo_total_mensual":total,
        "costo_total_anual":total*12 if total is not None else None,
    }
    return {**{k:_money(v) for k,v in result.items()},
            "patronal_pct":float(p) if p is not None else None,"art_pct":float(a) if a is not None else None,
            "sac_pct":100/12,"dias_vacaciones_referencia":int(days) if days is not None else None,
            "factor_base":float(round(factor_base,6)) if factor_base is not None else None,
            "factor_total":float(round(total/s,6)) if total is not None else None,
            "advertencias":warnings,"base_provisional":True}


def vacation_cash_plan(employee, plan, year, month):
    """Liquidity target only: normal pay for days off, not legal vacation pay."""
    days=_decimal(employee.get("dias_vacaciones_lct"))
    if days is None or days<0 or days!=days.to_integral_value():
        days=None
    months=employee.get("meses_ahorro_vacaciones")
    if type(months) is not int or not 1<=months<=12:
        months=12
    weekly=plan["frecuencia"]=="semanal"
    base=positive(plan["semanal_ars"] if weekly else plan["mensual_ficha_ars"])
    divisor=7 if weekly else 30
    target=base*days/divisor if base is not None and days is not None else None
    monthly=target/months if target is not None else None
    calendar_days=monthrange(year,month)[1]
    monthly_rounded=_decimal(_money(monthly))
    return {
        "base_ars":_money(base),"frecuencia":plan["frecuencia"],
        "divisor_base":divisor,"fuente_importe":plan["fuente_importe"],
        "dias_vacaciones":int(days) if days is not None else None,
        "meses_ahorro":months,"dias_mes":calendar_days,
        "objetivo_ars":_money(target),"mensual_ars":_money(monthly),
        "diario_ars":_money(monthly_rounded/calendar_days) if monthly_rounded is not None else None,
    }


def patronal_cash_exclusion(e, gross, rem):
    """Operational cash assumption, not an exemption or change in registration.
    A receipt/base contradicting an informal label is flagged, not silently zeroed.
    """
    status=_norm(e.get("situacion_registral") or "Pendiente de confirmar")
    if gross is not None or rem is not None:
        return None
    if status=="informal(ennegro)":
        return "registral_confirmada"
    if status=="pendientedeconfirmar" and _norm(e.get("clasificacion_registral_excel"))=="negro":
        return "padron_excel_provisional"
    return None


def employee_cost(e,rates,year=None,month=None,payment_rules=None,sac_history=None):
    entity, source=employer(e)
    rate=rates.get(entity,{})
    from app.payroll_calendar import payroll_projection, habitual_monthly
    plan=payroll_projection(e,year,month,payment_rules) if year is not None and month is not None else None
    salary=positive(plan["mensual_proyectado_ars"]) if plan is not None else positive(e.get("mensual_ars"))
    gross=positive(e.get("salario_bruto_recibo_ars")) or positive(e.get("salario_recibo_ars"))
    rem=positive(e.get("salario_remunerativo_recibo_ars"))
    exclusion=patronal_cash_exclusion(e,gross,rem)
    # Company-level ART rates are not evidence of individual coverage.
    def recorded(value):
        return _norm(value) not in ("","sinregistrar","sininformar","no","ninguna","-","—","n/a","na")
    art_review=bool(exclusion and not (recorded(e.get("art_aseguradora")) or recorded(e.get("art_poliza"))))
    rate={**rate}
    if exclusion:
        rate["patronal_pct"]=0
        if art_review:
            rate["art_pct"]=None
    def cash_calculate(*args,**kwargs):
        result=calculate(*args,**kwargs)
        if exclusion:
            for key in ("base_patronal_ars","base_plus_patronal_mensual_ars",
                        "cargas_patronales","cargas_sac","cargas_plus","provision_cargas_sociales"):
                result[key]=0.0
        return result
    # A receipt split takes precedence. Missing receipts alone do not imply
    # no cash contributions; the explicit registration/padron rule is separate.
    if rem is not None and (gross is None or rem<=gross):
        base,base_source=rem,"remunerativo_declarado"
    elif gross is not None:
        base,base_source=gross,"bruto_declarado_sin_desglose"
    else:
        base,base_source=(habitual_monthly(plan) if plan is not None and sac_history is not None else salary),"salario_total_provisional"
    args=(salary,rate.get("patronal_pct"),rate.get("art_pct"),e.get("dias_vacaciones_lct"))
    def for_plan(current_plan, declared=True):
        pay=positive(current_plan["mensual_proyectado_ars"])
        annual=positive(current_plan["anual_proyectado_ars"])
        average=annual/12 if annual is not None else None
        share=Decimal(current_plan["cantidad_pagos"])/Decimal(current_plan["pagos_anio"])
        # Monthly reference for budget charges, without artificial fifth-Friday
        # cash distortion; leave legacy callers without SAC plan unchanged.
        b=base if declared and base_source!="salario_total_provisional" else (habitual_monthly(current_plan) if sac_history is not None else pay)
        return cash_calculate(pay,rate.get("patronal_pct"),rate.get("art_pct"),e.get("dias_vacaciones_lct"),
                         sac_base_salary=b,contribution_base_salary=b,
                         vacation_base_salary=average,vacation_share=share)
    if plan is not None:
        full=for_plan(plan,False)
        cost=for_plan(plan)
        # Annual and semester projections use the real 52/53 scheduled
        # paydays, not current month multiplied by 12 or 6.
        projections=[for_plan(payroll_projection(e,year,m,payment_rules)) for m in range(1,13)]
        annual=[_decimal(c["costo_total_mensual"]) for c in projections]
        half_start=0 if month<=6 else 6
        half=[_decimal(c["provision_sac"]) for c in projections[half_start:half_start+6]]
        cost["costo_total_anual"]=_money(sum(annual,ZERO)) if all(v is not None for v in annual) else None
        cost["provision_sac_semestral"]=_money(sum(half,ZERO)) if all(v is not None for v in half) else None
        cost["calendario_pago"]=plan
        cost["salario_anual_proyectado_ars"]=plan["anual_proyectado_ars"]
        cost["salario_semanal_ars"]=plan["semanal_ars"] if plan["frecuencia"]=="semanal" else _money(salary*12/52) if salary is not None else None
    else:
        full=cash_calculate(*args)
        cost=cash_calculate(*args,sac_base_salary=base,contribution_base_salary=base)
    warnings=cost["advertencias"]
    if plan is not None:
        if plan["fuente_importe"]=="mensual_dividido_4":
            warnings.append("Importe semanal estimado como sueldo mensual de ficha / 4: confirmar el pago semanal real.")
        elif plan["fuente_importe"] in ("semanal_ars","semanal_excel_ars"):
            warnings.append("Caja según importe semanal registrado y fechas de pago programadas; no equivale a remuneración devengada.")
        vacation=vacation_cash_plan(e,plan,year,month)
        cost["vacation_cash_plan"]=vacation
        cost["provision_vacaciones_liquidez"]=vacation["mensual_ars"]
        warnings.append("No se desplazan feriados ni se prorratean altas/bajas. Vacaciones de caja: sueldo semanal / 7 (o mensual fijo / 30) por días de vacaciones; objetivo dividido por plazo de ahorro y días reales del mes. No es liquidación legal ni costo extra; el plus sigue separado.")

    if exclusion:
        label="situación registral confirmada" if exclusion=="registral_confirmada" else "padrón Excel pendiente de confirmar"
        warnings.append(f"Sin desembolso patronal previsto: {label}. Solo proyección de caja; revisar contingencias y obligaciones con el contador.")
        if art_review:
            warnings.append("ART individual sin cobertura informada; importe pendiente, no incluido en caja.")
    elif base_source=="remunerativo_declarado":
        warnings.append("Patronal y ART de referencia sobre remunerativo declarado; revisar conceptos no remunerativos, F.931 y ART. No limita obligaciones sobre la remuneración real.")
    elif base_source=="bruto_declarado_sin_desglose":
        warnings.append("Recibo sin desglose remunerativo válido: bruto declarado como estimación provisional.")
    else:
        warnings.append("Sin base declarada verificable: se usa sueldo habitual total como escenario provisional, no como liquidación ni como exención de cargas.")
    if not exclusion and (gross is not None or rem is not None) and (
        _norm(e.get("situacion_registral"))=="informal(ennegro)" or
        (_norm(e.get("situacion_registral") or "Pendiente de confirmar")=="pendientedeconfirmar" and _norm(e.get("clasificacion_registral_excel"))=="negro")
    ):
        warnings.append("Padrón no registrado en conflicto con importe de recibo: se mantiene la estimación de cargas; revisar situación registral.")
    if salary is not None and base is not None and base>salary:
        warnings.append("Base declarada superior al sueldo total informado: revisar ambas fuentes.")
    if rate.get("art_pct") is not None:
        warnings.append("ART estimada sobre la misma base provisional; validar base y componentes de póliza.")
    h=e.get("liquidaciones_sac") or {}
    hist=h.get("2026-S2") if isinstance(h,dict) else None
    nr=positive(hist.get("sac_no_remunerativo_ars")) if isinstance(hist,dict) else None
    cost.update(
        empleador_calculo=entity,fuente_empleador=source,
        fuente_base_sac=base_source,fuente_base_patronal="sin_desembolso_patronal_previsto" if exclusion else base_source,
        patronal_excluida_caja=bool(exclusion),fuente_exclusion_patronal=exclusion,
        bruto_declarado_ars=_money(gross),remunerativo_declarado_ars=_money(rem),
        periodo_base_declarada=e.get("periodo_salario_recibo"),
        sac_nr_historico_2026_s2_ars=_money(nr),
        fecha_base_antiguedad=e.get("fecha_base_antiguedad"),
        fuente_antiguedad=e.get("fuente_antiguedad"),
        escenario_total={k:full[k] for k in ("provision_sac","provision_cargas_sociales","provision_art",
           "provision_plus_vacacional","reserva_adicional_mensual","costo_total_mensual","factor_base","factor_total")},
    )
    if plan is not None and sac_history is not None:
        # The cash SAC estimate is independent from the declared contribution
        # reference. Do not recalculate patronal/ART on the cash figure here.
        from app.sac_budget import monthly_sac_budget, semester_budget
        budget=monthly_sac_budget(e,year,month,payment_rules,sac_history)
        cash_sac=_decimal(budget["ahorro_mensual_ars"])
        def replace_cash_sac(values):
            old=_decimal(values.get("provision_sac"))
            values["provision_sac"]=_money(cash_sac)
            if old is None or cash_sac is None:
                return
            delta=cash_sac-old
            for key in ("reserva_adicional_mensual","costo_total_mensual"):
                v=_decimal(values.get(key))
                if v is not None: values[key]=_money(v+delta)
            if salary is not None:
                for key in ("factor_base","factor_total"):
                    v=_decimal(values.get(key))
                    if v is not None: values[key]=float(round(v+delta/salary,6))
        replace_cash_sac(cost)
        replace_cash_sac(cost["escenario_total"])
        cost["base_sac_ars"]=budget["ahorro_base_ars"]
        cost["fuente_base_sac"]="sueldo_habitual_mas_extras_registrados"
        cost["provision_sac_semestral"]=budget["ahorro_ars"]
        cost["sac_plan"]=budget
        first=semester_budget(e,year,1,payment_rules,sac_history)
        second=semester_budget(e,year,2,payment_rules,sac_history)
        projected_annual=_decimal(cost.get("costo_total_anual"))
        old_sac=[_decimal(c.get("provision_sac")) for c in projections]
        targets=[_decimal(x["ahorro_ars"]) for x in (first,second)]
        if projected_annual is not None and all(x is not None for x in old_sac+targets):
            cost["costo_total_anual"]=_money(projected_annual-sum(old_sac,ZERO)+sum(targets,ZERO))
        warnings.append("Ahorro SAC: sueldo habitual (4 semanas o mensual fijo) más el máximo extra mensual registrado, dividido por 12. Meta semestral: mitad de esa base. La vista de pagos y la referencia fija se conservan para comparar. No es liquidación legal; validar devengamiento, proporcionalidad y remuneraciones computables.")
    return cost


def eligible(e):
    return not e.get("planner_provisional") and (e.get("estado_laboral") or "Activo")!="Desvinculado"

def provisions(cost,year,month):
    days=monthrange(year,month)[1]
    values={
        "sac":cost.get("provision_sac"),"cargas_sociales":cost.get("provision_cargas_sociales"),
        "art":cost.get("provision_art"),"plus_vacacional":cost.get("provision_plus_vacacional"),
        "vacaciones_liquidez":cost.get("provision_vacaciones_liquidez"),
        "reserva_adicional":cost.get("reserva_adicional_mensual"),
    }
    # Daily and weekly are calendar-day equivalents, not amounts already transferred.
    result={}
    for key,value in values.items():
        v=_decimal(value)
        result[key]={"mensual":value,"diario":_money(v/days) if v is not None else None,
                     "semanal":_money(v*7/days) if v is not None else None}
    budget=cost.get("sac_plan")
    if budget:
        result["sac"]={"mensual":budget["ahorro_mensual_ars"],
                       "diario":budget["ahorro_diario_ars"],
                       "semanal":budget["ahorro_semanal_ars"]}
    return result

def provision_row(e,year,month):
    cost=e["costo_laboral"]
    return {"employee_id":e["id"],"nombre":e.get("nombre_oficial") or e.get("nombre"),
            "local":e.get("local"),"razon_social_operativa":e.get("razon_social"),
            "empleador_calculo":cost.get("empleador_calculo"),
            "unidad_negocio":e.get("unidad_negocio"),
            "situacion_registral":e.get("situacion_registral"),
            "clasificacion_registral_excel":e.get("clasificacion_registral_excel"),
            "costo":cost,"provisiones":provisions(cost,year,month)}

def receipt_recorded(cost):
    """Count monthly receipt data, not registration status or a SAC-only receipt."""
    period = cost.get("periodo_base_declarada")
    return bool(isinstance(period,str) and re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])",period)
                and (positive(cost.get("bruto_declarado_ars")) is not None
                     or positive(cost.get("remunerativo_declarado_ars")) is not None))


def documented_contribution_base(cost):
    return receipt_recorded(cost) and cost.get("fuente_base_patronal") == "remunerativo_declarado"


def monthly_cost_breakdown(rows):
    # Reconcile only the workers contributing to the displayed total. Unknown
    # components remain unknown; a small rounding difference is explicit.
    fields=("bruto","provision_sac","provision_cargas_sociales","provision_art","provision_plus_vacacional")
    included=[r["costo"] for r in rows if r["costo"].get("costo_total_mensual") is not None]
    def total(field):
        known=[_decimal(c[field]) for c in included if c.get(field) is not None]
        return sum(known,ZERO) if known else None
    parts={f:total(f) for f in fields}
    amount=total("costo_total_mensual")
    rounding=amount-sum((x for x in parts.values() if x is not None),ZERO) if amount is not None else None
    return {**{f:_money(v) for f,v in parts.items()},
            "total":_money(amount),"ajuste_redondeo":_money(rounding),
            "trabajadores_incluidos":len(included),"trabajadores_sin_total":len(rows)-len(included),
            "sin_art":sum(c.get("provision_art") is None for c in included),
            "sin_plus":sum(c.get("provision_plus_vacacional") is None for c in included)}


def summarize(rows):
    def sum_known(vals):
        known=[_decimal(v) for v in vals if v is not None]
        return _money(sum(known,ZERO)) if known else None
    documented = [r for r in rows if documented_contribution_base(r["costo"])]
    excluded = [r for r in rows if r["costo"].get("patronal_excluida_caja")]
    provisional = [r for r in rows if not documented_contribution_base(r["costo"]) and not r["costo"].get("patronal_excluida_caja")]
    def patronal(group):
        return {p:sum_known([r["provisiones"]["cargas_sociales"][p] for r in group])
                for p in ("mensual","diario","semanal")}
    known_salaries=[_decimal(r["costo"]["bruto"]) for r in rows if r["costo"].get("bruto") is not None]
    cost_fields=("cargas_patronales","cargas_sac","cargas_plus","bruto","salario_semanal_ars","salario_anual_proyectado_ars","provision_sac_semestral","costo_total_mensual","costo_total_anual","provision_sac","provision_cargas_sociales","provision_art","provision_plus_vacacional","provision_vacaciones_liquidez")
    return {
        "trabajadores":len(rows),
        "sin_desembolso_patronal_previsto":len(excluded),
        "sin_desembolso_patronal_excel":sum(r["costo"].get("fuente_exclusion_patronal")=="padron_excel_provisional" for r in excluded),
        "sueldos_con_base":len(known_salaries),
        "salario_promedio_mensual":_money(sum(known_salaries,ZERO)/len(known_salaries)) if known_salaries else None,
        "desglose_costo_mensual":monthly_cost_breakdown(rows),
        "con_recibo_registrado":sum(receipt_recorded(r["costo"]) for r in rows),
        "con_patronal_documentada":len(documented),
        "patronal_documentada":patronal(documented),
        "patronal_provisional":patronal(provisional),
        "con_base_remunerativa":sum(r["costo"].get("fuente_base_patronal")=="remunerativo_declarado" for r in rows),
        "con_bruto_sin_desglose":sum(r["costo"].get("fuente_base_patronal")=="bruto_declarado_sin_desglose" for r in rows),
        "con_base_total_provisional":sum(r["costo"].get("fuente_base_patronal")=="salario_total_provisional" for r in rows),
        "escenario_total":{k:sum_known([r["costo"].get("escenario_total",{}).get(k) for r in rows]) for k in ("provision_sac","provision_cargas_sociales","provision_art","provision_plus_vacacional","reserva_adicional_mensual","costo_total_mensual")},
        "sin_salario":sum(r["costo"]["bruto"] is None for r in rows),
        "sin_art":sum(r["costo"]["art_pct"] is None for r in rows),
        "sin_dias_vacaciones":sum(r["costo"]["dias_vacaciones_referencia"] is None for r in rows),
        "sin_empleador":sum(r["costo"]["empleador_calculo"] is None for r in rows),
        "costos":{k:sum_known([r["costo"].get(k) for r in rows]) for k in cost_fields},
        "provisiones":{k:{
            p:sum_known([r["provisiones"][k][p] for r in rows]) for p in ("mensual","diario","semanal")
        } for k in RESERVE_KEYS}
    }
