"""SQL-backed profiles. Writes are explicit and never overwrite receipt snapshots."""
import json
from datetime import datetime
from sqlalchemy import inspect
from app.database import ContribucionPatronalSQL, SessionLocal, engine
from app.patronal import validate_profile, select_profile


def ensure_table():
    ContribucionPatronalSQL.__table__.create(bind=engine, checkfirst=True)


def load_profiles():
    """Return all profile histories in one query; older databases may not yet have the table."""
    if not inspect(engine).has_table(ContribucionPatronalSQL.__tablename__):
        return {}
    with SessionLocal() as db:
        result = {}
        for row in db.query(ContribucionPatronalSQL).all():
            profile = json.loads(row.payload_json)
            profile["actualizado_por"] = row.actualizado_por
            profile["actualizado_en"] = row.actualizado_en.isoformat() if row.actualizado_en else None
            result.setdefault(row.employee_id, []).append(profile)
        for profiles in result.values():
            profiles.sort(key=lambda p: p["periodo"])
        return result


def save_manual(employee_id, payload, usuario):
    ensure_table()
    with SessionLocal() as db:
        rows = db.query(ContribucionPatronalSQL).filter_by(employee_id=employee_id).all()
        profiles = [json.loads(r.payload_json) for r in rows]
        current = next((r for r in rows if r.periodo == payload.get("periodo")), None)
        if current is not None and current.fuente == "recibo":
            raise ValueError("El recibo histórico no se sobrescribe. Elige el período de vigencia del cambio.")
        prior = select_profile([p for p in profiles if p["periodo"] <= str(payload.get("periodo", ""))])
        profile = validate_profile(payload, "manual", prior)
        if current is None:
            current = ContribucionPatronalSQL(employee_id=employee_id, periodo=profile["periodo"])
            db.add(current)
        current.fuente = "manual"
        current.payload_json = json.dumps(profile, ensure_ascii=False)
        current.actualizado_por = str(usuario or "Administrador")[:120]
        current.actualizado_en = datetime.utcnow()
        db.commit()
        return profile
