"""Versioned individual employer contributions: receipt facts and labelled budget estimates."""
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

CENT = Decimal("0.01")
ZERO = Decimal("0")
CONCEPTS = (
    ("jubilacion", "Jubilación", "variable", "ordinaria"),
    ("pami", "PAMI (Ley 19.032)", "variable", "ordinaria"),
    ("fne", "Fondo Nacional de Empleo", "variable", "ordinaria"),
    ("aaff", "Asignaciones familiares", "variable", "ordinaria"),
    ("obra_social", "Obra social", "variable", "ordinaria"),
    ("diferencial_os", "Diferencial de obra social", "variable", "adicional"),
    ("diferencial_os_nr", "Diferencial de obra social s/ no remunerativos", "variable", "adicional"),
    ("osecac", "Contribución adicional OSECAC", "fijo", "adicional"),
    ("art_variable", "ART variable", "variable", "art"),
    ("art_fija", "ART cuota fija", "fijo", "art"),
    ("seguro_vida", "Seguro colectivo de vida", "fijo", "adicional"),
)
BY_CODE = {code: (label, kind, group) for code, label, kind, group in CONCEPTS}


def decimal(value, field="importe", maximum=Decimal("1000000000000"), optional=False):
    if value is None and optional:
        return None
    if isinstance(value, bool):
        raise ValueError(f"{field}: valor numérico inválido.")
    try:
        v = Decimal(str(value))
        if not v.is_finite() or not ZERO <= v <= maximum:
            raise ValueError(f"{field}: valor fuera de rango.")
        return v
    except (InvalidOperation, TypeError):
        raise ValueError(f"{field}: valor numérico inválido.") from None


def money(value):
    return float(value.quantize(CENT, rounding=ROUND_HALF_UP)) if value is not None else None


def period(value):
    if not isinstance(value, str) or len(value) != 7:
        raise ValueError("Usa un período AAAA-MM.")
    try:
        return date.fromisoformat(value + "-01").strftime("%Y-%m")
    except ValueError:
        raise ValueError("Período inválido.") from None


def validate_profile(payload, source, prior=None):
    """Never infer absent entries. Receipt snapshots reconcile to the declared subtotal."""
    if source not in ("recibo", "manual"):
        raise ValueError("Origen inválido.")
    p = period(payload.get("periodo"))
    employer = payload.get("empleador")
    if employer not in ("Misión", "Il Comendatori"):
        raise ValueError("Indica el empleador legal.")
    items = payload.get("conceptos")
    if not isinstance(items, list) or not items:
        raise ValueError("Indica al menos un concepto confirmado.")
    out = []
    seen = set()
    for line in items:
        if not isinstance(line, dict) or line.get("codigo") not in BY_CODE:
            raise ValueError("Concepto no reconocido.")
        code = line["codigo"]
        if code in seen:
            raise ValueError("Concepto duplicado.")
        seen.add(code)
        label, kind, group = BY_CODE[code]
        if kind == "fijo":
            rate, base = None, None
            total = decimal(line.get("importe_ars"), label)
        else:
            rate = decimal(line.get("tasa_pct"), label + " tasa", Decimal(100))
            base = decimal(line.get("base_ars"), label + " base")
            previous=next((r for r in (prior or {}).get("conceptos",[]) if r["codigo"]==code),None)
            unchanged=previous and decimal(previous["tasa_pct"])==rate and decimal(previous["base_ars"])==base
            # A printed rate (notably ART) may be rounded. Preserve the invoice
            # amount and any unchanged reference, rather than silently replacing it.
            total = decimal(line.get("importe_ars"), label) if source == "recibo" else decimal(previous["importe_ars"]) if unchanged else base * rate / 100
        difference=money(Decimal(str(money(total)))-Decimal(str(money(base*rate/100)))) if kind=="variable" else 0.0
        out.append({"codigo": code, "concepto": label, "tipo": kind, "grupo": group,
                    "tasa_pct": float(rate) if rate is not None else None,
                    "base_ars": money(base), "importe_ars": money(total), "ajuste_formula_ars":difference})
    out.sort(key=lambda x: list(BY_CODE).index(x["codigo"]))
    total = sum((Decimal(str(r["importe_ars"])) for r in out), ZERO)
    ref = payload.get("recibo") if source == "recibo" else (prior or {}).get("recibo")
    receipt = None
    if source == "recibo":
        if not isinstance(ref, dict) or period(ref.get("periodo")) != p:
            raise ValueError("Falta el período del recibo.")
        subtotal = decimal(ref.get("subtotal_contribuciones_ars"), "Subtotal del recibo")
        if total != subtotal:
            raise ValueError("El desglose no coincide con el subtotal del recibo.")
        receipt = {"periodo": p, "subtotal_contribuciones_ars": money(subtotal)}
        for k in ("bruto_ars", "remunerativo_ars", "neto_ars", "descuentos_ars", "costo_total_ars"):
            receipt[k] = money(decimal(ref.get(k), k, optional=True))
        receipt["archivo"] = str(ref.get("archivo") or "")[:200]
        receipt["pagina"] = int(ref.get("pagina") or 0)
    elif ref:
        receipt = dict(ref)
    increment = decimal(payload.get("base_incremental_ars"), "Base remunerativa SAC/plus", optional=True)
    if source == "recibo" and receipt:
        increment = decimal(receipt.get("remunerativo_ars"), optional=True)
    return {"periodo": p, "empleador": employer, "fuente": source, "conceptos": out,
            "base_incremental_ars": money(increment), "recibo": receipt,
            "total_base_ars": money(total),
            "nota": str(payload.get("nota") or "")[:500]}


def select_profile(profiles, year=None, month=None):
    if not isinstance(profiles, list):
        return None
    limit = f"{year:04d}-{month:02d}" if year is not None and month is not None else "9999-12"
    candidates = [p for p in profiles if isinstance(p, dict) and str(p.get("periodo", "")) <= limit and p.get("conceptos")]
    return max(candidates, key=lambda p: p["periodo"], default=None)


def contribution_detail(profile, days, year=None, month=None):
    """Receipt base and incremental budget are separate; fixed charges are added once."""
    base = decimal(profile.get("base_incremental_ars"), optional=True)
    days = decimal(days, "Días de vacaciones", Decimal(366), optional=True)
    sac_base = base / 12 if base is not None else None
    plus_base = (base / 25 - base / 30) * days / 12 if base is not None and days is not None else None
    rows = []
    for item in profile["conceptos"]:
        r = dict(item)
        amount = Decimal(str(r["importe_ars"]))
        # A non-remunerative differential needs its own documented agreement;
        # it cannot automatically be applied to a remunerative SAC or plus.
        incremental = r["tipo"] == "variable" and r["codigo"] != "diferencial_os_nr"
        pct = Decimal(str(r["tasa_pct"])) / 100 if incremental else ZERO
        s = money(sac_base * pct) if incremental and sac_base is not None else None if incremental else 0.0
        v = money(plus_base * pct) if incremental and plus_base is not None else None if incremental else 0.0
        reserve = amount + sum((Decimal(str(x)) for x in (s, v) if x is not None), ZERO)
        r.update(sobre_sac_ars=s, sobre_plus_ars=v, reserva_mensual_ars=money(reserve))
        rows.append(r)
    def sum_field(field, group=None, exclude=None):
        selected = [r[field] for r in rows if (group is None or r["grupo"] == group) and r["grupo"] != exclude and r.get(field) is not None]
        return money(sum((Decimal(str(x)) for x in selected), ZERO)) if selected else None
    target = f"{year:04d}-{month:02d}" if year is not None and month is not None else None
    missing = [c for c in BY_CODE if not any(r["codigo"] == c for r in rows)]
    return {"periodo_perfil": profile["periodo"], "fuente": profile["fuente"], "empleador": profile["empleador"],
            "estado_base": "recibo_confirmado" if profile["fuente"] == "recibo" and target == profile["periodo"] else "proyeccion_referencia",
            "recibo": profile.get("recibo"), "base_incremental_ars": profile.get("base_incremental_ars"),
            "base_sac_mensual_ars": money(sac_base), "base_plus_mensual_ars": money(plus_base),
            "conceptos": rows, "no_informados": missing,
            "subtotal_ordinario_ars": sum_field("importe_ars", "ordinaria"),
            "subtotal_ordinario_pct": 24 if all(c not in missing for c in ("jubilacion","pami","fne","aaff","obra_social")) and sum(Decimal(str(r["tasa_pct"])) for r in rows if r["grupo"]=="ordinaria")==Decimal(24) else None,
            "total_base_ars": sum_field("importe_ars"), "total_reserva_ars": sum_field("reserva_mensual_ars"),
            "no_art_base_ars": sum_field("importe_ars", exclude="art"),
            "no_art_sac_ars": sum_field("sobre_sac_ars", exclude="art"),
            "no_art_plus_ars": sum_field("sobre_plus_ars", exclude="art"),
            "no_art_reserva_ars": sum_field("reserva_mensual_ars", exclude="art"),
            "art_base_ars": sum_field("importe_ars", "art"), "art_sac_ars": sum_field("sobre_sac_ars", "art"),
            "art_plus_ars": sum_field("sobre_plus_ars", "art"), "art_reserva_ars": sum_field("reserva_mensual_ars", "art"),
            "art_pct": next((r["tasa_pct"] for r in rows if r["codigo"]=="art_variable"), None)}


def apply_profile(cost, profile, days, year=None, month=None):
    """Keep legacy cost keys, while replacing their estimated global rate with itemized amounts."""
    detail = contribution_detail(profile, days, year, month)
    cost["patronal_detalle"] = detail
    # The top-level ART provision remains separate internally for compatibility
    # with reserve tracking. The UI's combined detail can sum the two once.
    for key, dk in (("cargas_patronales", "no_art_base_ars"), ("cargas_sac", "no_art_sac_ars"),
                    ("cargas_plus", "no_art_plus_ars"), ("provision_cargas_sociales", "no_art_reserva_ars"),
                    ("art", "art_base_ars"), ("art_sac", "art_sac_ars"), ("art_plus", "art_plus_ars"),
                    ("provision_art", "art_reserva_ars")):
        cost[key] = detail[dk]
    cost.update(patronal_pct=detail["subtotal_ordinario_pct"], art_pct=detail["art_pct"],
                base_plus_patronal_mensual_ars=detail["base_plus_mensual_ars"])
    def dec(x):
        return Decimal(str(x)) if x is not None else ZERO
    salary, sac = cost.get("bruto"), cost.get("provision_sac")
    if salary is not None and sac is not None:
        reserve = dec(sac) + dec(detail["total_reserva_ars"]) + dec(cost.get("provision_plus_vacacional"))
        total = dec(salary) + reserve
        cost["reserva_adicional_mensual"] = money(reserve)
        cost["costo_total_mensual"] = money(total)
        cost["costo_total_anual"] = money(total * 12)
        if salary > 0:
            cost["factor_total"] = float(round(total / dec(salary), 6))
            cost["factor_base"] = float(round((dec(salary) + dec(sac) + dec(detail["total_base_ars"]) + dec(detail["no_art_sac_ars"]) + dec(detail["art_sac_ars"])) / dec(salary), 6))
    cost["advertencias"] = [w for w in cost["advertencias"] if not w.startswith("ART sin informar")]
    cost["advertencias"].append("Contribuciones por concepto según perfil individual. Importe base de recibo separado de reservas estimadas sobre SAC/plus; los conceptos fijos se cuentan una sola vez.")
    if detail["estado_base"] != "recibo_confirmado":
        cost["advertencias"].append(f"Proyección con perfil vigente {detail['periodo_perfil']}; actualizar si cambia el recibo.")
    if detail["no_informados"]:
        cost["advertencias"].append("Conceptos no informados en el perfil: no se agregan ni se interpretan como exención. Revisar aplicabilidad, especialmente ART variable y diferencial.")
    if detail["base_incremental_ars"] is None:
        cost["advertencias"].append("Base remunerativa para estimar contribuciones sobre SAC/plus pendiente.")
    return cost
