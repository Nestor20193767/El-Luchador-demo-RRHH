"""One budgeting model. Not a payroll/tax filing or a bank reserve balance."""
from calendar import monthrange
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
import unicodedata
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
    for field in ("empleador_legal_excel","razon_social"):
        n=_norm(e.get(field))
        if n=="mision":return "Misión",field
        if n=="ilcomendatori":return "Il Comendatori",field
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

def calculate(salary, patronal_pct=24.0, art_pct=None, vacation_days=None, sac_base_salary=None):
    """Assume reference pay is gross solely for a budgeting scenario.
    If sac_base_salary (sueldo bruto declarado en recibo) is provided, SAC is calculated on it.
    ART unknown => null (not a zero rate); full vacation cash reserve is not incremental cost.
    """
    s=_decimal(salary); p=_decimal(patronal_pct); a=_decimal(art_pct); days=_decimal(vacation_days)
    sb=_decimal(sac_base_salary)
    if s is None or s<=0:s=None
    if sb is None or sb<=0:sb=None
    if p is None or p<0:p=None
    if a is None or a<0:a=None
    if days is None or days<0 or days!=days.to_integral_value():days=None
    r=p/100 if p is not None else None
    ar=a/100 if a is not None else None
    sac_base = sb if sb is not None else s
    sac=sac_base/12 if sac_base is not None else None
    # Annual gross vacation payment vs salary already budgeted; only the premium is incremental.
    full=s/25*days if s is not None and days is not None else None
    plus=(s/25-s/30)*days if s is not None and days is not None else None
    plus_m=plus/12 if plus is not None else None
    cargas=s*r if s is not None and r is not None else None
    cargas_sac=sac*r if sac is not None and r is not None else None
    cargas_plus=plus_m*r if plus_m is not None and r is not None else None
    art=s*ar if s is not None and ar is not None else None
    art_sac=sac*ar if sac is not None and ar is not None else None
    art_plus=plus_m*ar if plus_m is not None and ar is not None else None
    # Unknown vacation days -> base-only estimates with explicit warnings.
    cargas_res=cargas+cargas_sac+(cargas_plus or ZERO) if cargas is not None else None
    art_res=art+art_sac+(art_plus or ZERO) if art is not None else None
    factor_base=(Decimal(1)+Decimal(1)/12)*(Decimal(1)+r+(ar or ZERO)) if r is not None else None
    reserva=sac+cargas_res+(art_res or ZERO)+(plus_m or ZERO) if sac is not None and cargas_res is not None else None
    total=s+reserva if reserva is not None else None
    warnings=[]
    if s is None:warnings.append("Sin salario mensual positivo")
    if p is None:warnings.append("Empleador/tasa sin identificar")
    if a is None:warnings.append("ART sin informar, no incluida")
    if days is None:warnings.append("Días de vacaciones sin confirmar, plus no incluido")
    result={
        "bruto":s,"cargas_patronales":cargas,"art":art,"art_sac":art_sac,
        "provision_sac":sac,"cargas_sac":cargas_sac,
        "provision_cargas_sociales":cargas_res,"provision_art":art_res,
        "vacaciones_pago_completo_anual":full,"plus_vacacional_anual":plus,
        "provision_vacaciones_liquidez":full/12 if full is not None else None,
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

def employee_cost(e,rates):
    entity, source=employer(e)
    rate=rates.get(entity,{})
    # El aguinaldo (SAC) se calcula sobre el sueldo bruto declarado en recibo si está disponible.
    bruto_declarado = e.get("salario_bruto_recibo_ars") or e.get("salario_recibo_ars")
    cost=calculate(
        e.get("mensual_ars"),
        rate.get("patronal_pct"),
        rate.get("art_pct"),
        e.get("dias_vacaciones_lct"),
        sac_base_salary=bruto_declarado,
    )
    cost.update(
        empleador_calculo=entity,
        fuente_empleador=source,
        base_sac_ars=float(bruto_declarado) if bruto_declarado else e.get("mensual_ars"),
        fuente_base_sac="sueldo_bruto_declarado" if bruto_declarado else "salario_referencia",
    )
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

def summarize(rows):
    def sum_known(vals):
        known=[_decimal(v) for v in vals if v is not None]
        return _money(sum(known,ZERO)) if known else None
    cost_fields=("bruto","costo_total_mensual","costo_total_anual","provision_sac","provision_cargas_sociales","provision_art","provision_plus_vacacional","provision_vacaciones_liquidez")
    return {
        "trabajadores":len(rows),
        "sin_salario":sum(r["costo"]["bruto"] is None for r in rows),
        "sin_art":sum(r["costo"]["art_pct"] is None for r in rows),
        "sin_dias_vacaciones":sum(r["costo"]["dias_vacaciones_referencia"] is None for r in rows),
        "sin_empleador":sum(r["costo"]["empleador_calculo"] is None for r in rows),
        "costos":{k:sum_known([r["costo"].get(k) for r in rows]) for k in cost_fields},
        "provisiones":{k:{
            p:sum_known([r["provisiones"][k][p] for r in rows]) for p in ("mensual","diario","semanal")
        } for k in RESERVE_KEYS}
    }
