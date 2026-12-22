"""Documentary controls, not legal/occupational fitness determinations."""
from datetime import date
import re
import unicodedata

SANITARY = "Libreta Sanitaria"
DRIVING = "Licencia de conducir"


def normalize(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value or "")) if not unicodedata.combining(c)).casefold().split())


def category(value):
    """Canonical key and display name shared by registry and legajo."""
    clean = " ".join(str(value or "").split())
    normalized = normalize(clean)
    if normalized in ("libreta sanitaria", "libreta sanitaria vigente"):
        return "sanitaria", SANITARY
    if normalized in ("licencia de conducir", "licencia conducir", "registro de conducir"):
        return "conducir", DRIVING
    if normalized == "habilitacion":
        return "habilitacion", "Habilitación"
    if normalized.startswith("habilitacion:"):
        name = clean.split(":", 1)[1].strip()
        if name and len(name) <= 65:
            return "habilitacion:" + normalize(name), "Habilitación: " + name
    return None


def parse_date(value):
    if not value:
        return None
    try:
        parsed = date.fromisoformat(str(value))
        return parsed if parsed.isoformat() == value else None
    except (ValueError, TypeError):
        return None


def validate_dates(emission, expiry, today):
    issued, expires = parse_date(emission), parse_date(expiry)
    if (emission and not issued) or (expiry and not expires):
        raise ValueError("Las fechas deben ser válidas (AAAA-MM-DD).")
    if issued and issued > today:
        raise ValueError("La fecha de emisión no puede ser futura.")
    if issued and expires and expires < issued:
        raise ValueError("El vencimiento no puede ser anterior a la emisión.")


def driver_role(employee):
    # Only current explicit job descriptions; do not infer from prior experience, names or logistics area.
    return any(re.search(r"\b(chofer(?:es)?|conductor(?:a|es)?|ch[oó]fer)\b", normalize(employee.get(field)))
               for field in ("rol", "puesto_operativo_excel"))


def status(required, expiry, today, warning_days, has_record):
    if not required:
        return "No requerido", None
    parsed = parse_date(expiry)
    if not parsed:
        return ("Sin vencimiento informado" if has_record else "Sin registrar"), None
    remaining = (parsed - today).days
    return ("Vencida" if remaining < 0 else "Próxima" if remaining <= warning_days else "Vigente"), remaining


def collect(employees, controls, sanitary, docs, today, warning_days, anonymize=False):
    active = {e["id"]: e for e in employees if (e.get("estado_laboral") or "Activo") != "Desvinculado"}
    records = {}
    # Explicit driver-role requirements can be overridden by the manager.
    for eid, e in active.items():
        if driver_role(e):
            records[(eid, "conducir")] = {"categoria": DRIVING, "requerida": True}
    for control in controls:
        if control["employee_id"] in active:
            records[(control["employee_id"], control["categoria_key"])] = dict(control)
    # Never allow simulated sanitary dates to become real compliance evidence.
    for lib in sanitary:
        if lib["employee_id"] not in active or lib.get("es_simulacion"):
            continue
        row = records.setdefault((lib["employee_id"], "sanitaria"), {"categoria": SANITARY, "requerida": True})
        row.update(fecha_emision=lib.get("fecha_emision"), fecha_vencimiento=lib.get("fecha_vencimiento"), registrado=True)
    by_doc = {}
    for doc in docs:
        cat = category(doc.get("categoria"))
        if not cat or doc["employee_id"] not in active:
            continue
        key = (doc["employee_id"], cat[0])
        records.setdefault(key, {"categoria": cat[1], "requerida": True})
        by_doc.setdefault(key, []).append(doc)
    items = []
    for (eid, key), row in records.items():
        emp = active[eid]
        attachments = sorted(by_doc.get((eid, key), []), key=lambda d: str(d.get("fecha_subida") or ""), reverse=True)
        # A manually registered date is authoritative, even when intentionally left blank.
        expiry = row.get("fecha_vencimiento")
        if not row.get("registrado") and attachments:
            expiry = next((d["fecha_vencimiento"] for d in attachments if parse_date(d.get("fecha_vencimiento"))), None)
        state, remaining = status(row.get("requerida", True), expiry, today, warning_days,
                                  bool(attachments or row.get("fecha_emision") or row.get("clases") or expiry))
        items.append({
            "employee_id": eid, "nombre": f"Trabajador {eid}" if anonymize else (emp.get("nombre_oficial") or emp.get("nombre")),
            "local": emp.get("local"), "razon_social": emp.get("razon_social"),
            "unidad_negocio": emp.get("unidad_negocio"), "rol": emp.get("rol"),
            "categoria_key": key, "categoria": row["categoria"], "requerida": bool(row.get("requerida", True)),
            "fecha_emision": row.get("fecha_emision"), "fecha_vencimiento": expiry if parse_date(expiry) else None,
            "clases": row.get("clases") or "", "estado": state, "dias_restantes": remaining,
            "archivos": len(attachments),
            "adjuntos": [] if anonymize else [{"id": d["id"], "nombre_archivo": d["nombre_archivo"]} for d in attachments],
        })
    ranking = {"Vencida": 0, "Sin registrar": 1, "Sin vencimiento informado": 2, "Próxima": 3, "Vigente": 4, "No requerido": 5}
    return sorted(items, key=lambda r: (ranking[r["estado"]], r["dias_restantes"] if r["dias_restantes"] is not None else 0, r["nombre"] or "", r["categoria"]))
