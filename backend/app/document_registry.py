"""SQL adapter: one shared snapshot for the monitor, dashboard and alert center."""
from app.database import ControlDocumentoSQL, LegajoDocumentoSQL, LibretaSanitariaSQL, SessionLocal
from app.document_controls import collect


def _fields(row, fields):
    return {field: getattr(row, field, None) for field in fields.split()}


def document_snapshot(employees, today, warning_days, anonymize=False):
    db = SessionLocal()
    try:
        controls = [
            {**_fields(r, "employee_id categoria_key categoria requerida fecha_emision fecha_vencimiento clases"),
             "registrado": r.categoria_key != "sanitaria"}
            for r in db.query(ControlDocumentoSQL).all()
        ]
        sanitary = [_fields(r, "employee_id fecha_emision fecha_vencimiento es_simulacion")
                    for r in db.query(LibretaSanitariaSQL).filter(LibretaSanitariaSQL.es_simulacion == 0).all()]
        docs = [_fields(r, "id employee_id categoria nombre_archivo fecha_vencimiento fecha_subida")
                for r in db.query(LegajoDocumentoSQL).all()]
        return collect(employees, controls, sanitary, docs, today, warning_days, anonymize)
    finally:
        db.close()


def write_control(db, emp, key, display, required, emission, expiry, classes):
    control = db.query(ControlDocumentoSQL).filter_by(employee_id=emp["id"], categoria_key=key).first()
    if not control:
        control = ControlDocumentoSQL(employee_id=emp["id"], categoria_key=key)
        db.add(control)
    control.categoria = display
    control.requerida = int(required)
    if key == "sanitaria":
        # Existing sanitary table remains the only source of real sanitary dates.
        lib = db.query(LibretaSanitariaSQL).filter_by(employee_id=emp["id"]).first()
        if not lib:
            lib = LibretaSanitariaSQL(employee_id=emp["id"])
            db.add(lib)
        for field in ("nombre", "razon_social", "local", "unidad_negocio"):
            setattr(lib, field, emp.get(field) or "")
        lib.fecha_emision = emission
        lib.fecha_vencimiento = expiry
        lib.es_simulacion = 0
        control.fecha_emision = control.fecha_vencimiento = control.clases = None
    else:
        control.fecha_emision = emission
        control.fecha_vencimiento = expiry
        control.clases = classes if key == "conducir" else None
    return control
