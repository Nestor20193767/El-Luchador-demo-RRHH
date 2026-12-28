"""Administrative completeness only; not a determination of legal compliance.

A worker may have multiple observations. An unavailable document source never
makes a legajo complete. No DNI, names, addresses or document contents are returned.
"""
from collections import Counter
from datetime import date
import re
import unicodedata


def norm(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value or "")) if not unicodedata.combining(c)).casefold().split())


def present(value):
    return norm(value) not in ("", "-", "—", "sin registrar", "sin informar", "sin datos", "sin confirmar", "sin asignar", "sin especificar", "sin identificar", "pendiente", "pendiente de confirmar", "no informado", "n/a", "none", "nan", "0")


def valid_date(value, today):
    try:
        return date.fromisoformat(str(value)) <= today
    except (ValueError, TypeError):
        return False


def number(value, lengths):
    # Accept separators, not arbitrary letters or dummy repeated digits.
    s = str(value or "").strip()
    if not re.fullmatch(r"[\d.\s-]+", s):
        return False
    digits = re.sub(r"\D", "", s)
    return len(digits) in lengths and len(set(digits)) > 1


def doc_number(e):
    if number(e.get("dni"), (7, 8)):
        return re.sub(r"\D", "", str(e["dni"])).lstrip("0")
    if number(e.get("cuil"), (11,)):
        return re.sub(r"\D", "", str(e["cuil"]))[2:10].lstrip("0")
    return ""


CATEGORIES = {
    "identidad": "Identidad", "dni": "DNI", "cuil": "CUIL",
    "nacimiento": "Fecha de nacimiento", "domicilio": "Domicilio",
    "contacto": "Contacto", "ingreso": "Fecha de ingreso",
    "puesto": "Datos laborales", "registracion": "Situación registral",
    "art": "Información ART", "sanitaria": "Libreta sanitaria",
    "conducir": "Licencia de conducir", "habilitaciones": "Habilitaciones",
}


def build_quality(employees, selected, today, controls, attachments):
    """Use the entire current roster to detect duplicate identities across filters.

    controls and attachments are independent optional read sources. Selected is
    the scoped list of employee rows, not a list of guessed identities.
    """
    active = [e for e in employees if e.get("estado_laboral") != "Desvinculado"]
    id_counts = Counter(str(e.get("id") or "") for e in active)
    doc_counts = Counter(doc_number(e) for e in active if doc_number(e))
    names = Counter((e.get("local"), norm(e.get("nombre"))) for e in active)
    control_map = {}
    for row in controls or []:
        if row.get("requerida"):
            control_map.setdefault(str(row["employee_id"]), []).append(row)
    file_map = {}
    for row in attachments or []:
        file_map.setdefault(str(row["employee_id"]), set()).add(norm(row.get("categoria")))
    rows, excluded = [], []
    for e in selected:
        eid = str(e.get("id") or "")
        if e.get("estado_laboral") == "Desvinculado":
            continue
        name = norm(e.get("nombre"))
        doc = doc_number(e)
        if (not eid or id_counts[eid] != 1 or e.get("planner_provisional")
                or e.get("estado_validacion") in ("Sin identificar", "Posible duplicado")
                or not name or re.search(r"sin (nombre|identificar)|^produccion \d+$|^pendiente$|^unfilled", name)
                or (doc and doc_counts[doc] > 1)
                or (not doc and names[(e.get("local"), name)] > 1)):
            excluded.append(eid)
            continue
        issues, warnings = [], []
        expired = 0
        def add(key, label, tab):
            issues.append({"categoria": key, "detalle": label, "tab": tab})
        def check(condition, key, label, tab):
            if not condition:
                add(key, label, tab)
        check(present(e.get("primer_nombre")) and present(e.get("primer_apellido")),
              "identidad", "Nombre y apellido incompletos", "personales")
        check(number(e.get("dni"), (7, 8)), "dni", "Número de DNI faltante o con formato inválido", "personales")
        check(number(e.get("cuil"), (11,)), "cuil", "CUIL faltante o con formato inválido", "personales")
        check(valid_date(e.get("fecha_nacimiento"), today), "nacimiento", "Fecha de nacimiento sin registrar o inválida", "personales")
        if not present(e.get("domicilio")):
            add("domicilio", "Domicilio sin registrar", "personales")
        elif not valid_date(e.get("ultima_confirmacion_domicilio"), today):
            add("domicilio", "Domicilio sin confirmar", "personales")
        check(present(e.get("celular")) or present(e.get("telefono_fijo")) or present(e.get("email")),
              "contacto", "Sin medio de contacto registrado", "personales")
        check(valid_date(e.get("fecha_ingreso"), today), "ingreso", "Fecha de ingreso faltante o futura", "laborales")
        check(all(present(e.get(k)) for k in ("local", "razon_social", "unidad_negocio", "rol")),
              "puesto", "Sucursal, razón social, unidad o puesto sin registrar", "laborales")
        registral = e.get("situacion_registral")
        check(registral in ("Formal (En blanco)", "Informal (En negro)", "Mixto (Recibo + Adicional)"),
              "registracion", "Situación registral por confirmar", "laborales")
        files = file_map.get(eid, set())
        if attachments is not None:
            check("dni" in files, "dni", "Archivo DNI sin adjuntar", "documentos")
            check("constancia cuil" in files, "cuil", "Constancia CUIL sin adjuntar", "documentos")
        # This is merely a data-quality signal for confirmed formal/mixed records,
        # not an assertion that other workers do not require coverage.
        if registral in ("Formal (En blanco)", "Mixto (Recibo + Adicional)"):
            if not present(e.get("art_aseguradora")):
                add("art", "Aseguradora ART sin registrar", "salud")
            if not present(e.get("art_poliza")):
                add("art", "Número de póliza ART sin registrar", "salud")
        for control in control_map.get(eid, []):
            key = control["categoria_key"]
            cat = key if key in ("sanitaria", "conducir") else "habilitaciones"
            label = control["categoria"]
            if control["estado"] == "Vencida":
                expired += 1
            if control["estado"] in ("Vencida", "Sin registrar", "Sin vencimiento informado"):
                add(cat, f"{label}: {control['estado']}", "documentos")
            elif control["estado"] == "Próxima":
                warnings.append({"categoria": cat, "detalle": f"{label}: próxima a vencer", "tab": "documentos"})
            # A date alone is not an attached document.
            if not control.get("archivos"):
                add(cat, f"{label}: archivo sin adjuntar", "documentos")
        unverified = controls is None or attachments is None
        rows.append({
            "employee_id": eid, "local": e.get("local") or "Sin sucursal",
            "razon_social": e.get("razon_social") or "Sin razón social",
            "estado": "pendiente" if issues else "sin_verificar" if unverified else "completo",
            "sin_verificar_documentos": unverified, "pendientes": issues, "alertas": warnings, "documentos_vencidos": expired,
        })
    def totals(rs):
        return {"total": len(rs), "completos": sum(r["estado"] == "completo" for r in rs),
                "pendientes": sum(r["estado"] == "pendiente" for r in rs),
                "sin_verificar": sum(r["estado"] == "sin_verificar" for r in rs),
                "por_vencer": sum(bool(r["alertas"]) for r in rs),
                "documentos_vencidos": sum(r["documentos_vencidos"] for r in rs),
                "observaciones": sum(len(r["pendientes"]) for r in rs)}
    categories = []
    for key, label in CATEGORIES.items():
        counts = [sum(i["categoria"] == key for i in r["pendientes"]) for r in rows]
        if any(counts):
            categories.append({"key": key, "label": label, "items": sum(counts), "trabajadores": sum(n > 0 for n in counts)})
    branches = []
    for local, razon in sorted({(r["local"], r["razon_social"]) for r in rows}):
        branches.append({"local": local, "razon_social": razon,
                         **totals([r for r in rows if r["local"] == local and r["razon_social"] == razon])})
    return {"fecha": today.isoformat(), **totals(rows), "registros_excluidos": len(excluded),
            "excluidos_ids": sorted(set(excluded)), "documentos_disponibles": controls is not None and attachments is not None,
            "categorias": sorted(categories, key=lambda r: (-r["items"], r["label"])),
            "por_sucursal": branches, "items": rows}
