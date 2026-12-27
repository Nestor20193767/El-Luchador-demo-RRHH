"""One-time local SQLite import. Not used by the FastAPI runtime."""
import csv
import re
import unicodedata
from app.sac_budget import amount
from app.payroll_calendar import money

def csv_amount(value):
    value = str(value or "").strip().replace("$", "").replace(" ", "").replace("\xa0", "")
    if not value:
        return None
    if "," in value:
        value = value.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", value):
        value = value.replace(".", "")
    return amount(value)


def norm(value):
    return " ".join("".join(c for c in unicodedata.normalize("NFKD", str(value or "").lower())
                            if not unicodedata.combining(c)).split())


def read_reference_csv(path):
    """Read only nominal salary fields from an explicit import. Never create employees."""
    if not path.is_file():
        raise FileNotFoundError(path)
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f))
    expected = {24: "semanal", 25: "salario mensual calculo", 26: "aguinaldo junio", 27: "aguinaldo diciembre"}
    if len(rows) < 2 or len(rows[1]) < 28 or any(norm(rows[1][k]) != v for k, v in expected.items()):
        raise ValueError("CSV SAC: encabezados inesperados; usa la exportación de Hoja1.")
    output = {}
    for row in rows[2:]:
        if len(row) < 28:
            continue
        branch = re.fullmatch(r"sucursal\s+(\d+)", norm(row[1]))
        employee = re.fullmatch(r"empleado\s+(\d+)", norm(row[3]))
        # Only stable roster IDs. Shared managers and anonymous positions need
        # explicit individual confirmation; never sum duplicate branch lines.
        if not branch or not employee or not (norm(row[6]) or norm(row[7])):
            continue
        identity = f"S{branch[1]}-E{int(employee[1]):02d}"
        item = {"nombre": norm(row[6]+" "+row[7]), "dni": re.sub(r"\D", "", row[9]),
                "local": norm(row[2]), "semanal_excel_ars": csv_amount(row[24]),
                "aguinaldo_junio": csv_amount(row[26]), "aguinaldo_diciembre": csv_amount(row[27])}
        if identity in output:
            output[identity] = None
        else:
            output[identity] = item
    return output


SOURCE = "SQL · Hoja1 importada"
FIELDS = {"semanal_excel_ars":"semanal_ars", "aguinaldo_junio":"aguinaldo_junio", "aguinaldo_diciembre":"aguinaldo_diciembre"}


def plan_import(employees, state, references):
    """Validate SQL roster by stable ID, branch and DNI/name. Only fill or
    confirm selected fields; different existing overrides require review.
    No salary total, vacation or historical remuneration field is touched."""
    overrides = state.get("employee_overrides", {})
    if not isinstance(overrides, dict):
        raise ValueError("employee_overrides inválido; detener importación.")
    by_id = {e["id"]: e for e in employees}
    updates, reviews, unchanged = {}, [], 0
    for identity, ref in references.items():
        e = by_id.get(identity)
        if ref is None:
            reviews.append((identity, "ID duplicado en CSV"))
            continue
        if e is None:
            reviews.append((identity, "No figura en empleados SQL; no se crea legajo"))
            continue
        dni = re.sub(r"\D", "", str(e.get("dni") or ""))
        name = norm(e.get("nombre"))
        if norm(e.get("local")) != ref["local"]:
            reviews.append((identity, "Sucursal SQL distinta; confirmar identidad"))
            continue
        if (dni and ref["dni"] and dni != ref["dni"]) or not (
            (dni and ref["dni"] and dni == ref["dni"]) or (name and name == ref["nombre"])
        ):
            reviews.append((identity, "DNI/nombre no coincide; confirmar identidad"))
            continue
        if norm(e.get("estado_laboral")) in ("desvinculado", "baja"):
            reviews.append((identity, "Legajo no activo"))
            continue
        current = overrides.get(identity, {})
        if not isinstance(current, dict):
            reviews.append((identity, "Legajo operativo inválido"))
            continue
        delta = {}
        for source, target in FIELDS.items():
            value = ref.get(source)
            if value is None:
                continue
            if target == "semanal_ars" and value <= 0:
                reviews.append((identity, "Semanal no positivo; confirmar"))
                continue
            previous = current.get(target)
            prior = amount(previous)
            if previous is not None and prior != value:
                reviews.append((identity, f"{target}: valor existente distinto; se conserva ({previous} vs {money(value)})"))
                continue
            proposed = money(value)
            if prior != value:
                delta[target] = proposed
            marker = f"fuente_{target}"
            if current.get(marker) != SOURCE:
                delta[marker] = SOURCE
        if delta:
            updates[identity] = delta
        else:
            unchanged += 1
    return updates, reviews, unchanged
