"""Local SQLite-only, append-only provision goals and effective funding movements."""
from contextlib import contextmanager
from datetime import date, datetime, timezone
import json
from pathlib import Path
import sqlite3
import uuid

from app.provision_tracking import CONCEPTS, cents, default_deadline, ensure_nonnegative_balance, month_start, tracking_summary

SCHEMA = """
CREATE TABLE IF NOT EXISTS rrhh_provision_objetivos (
    local TEXT NOT NULL,
    concepto TEXT NOT NULL,
    mes TEXT NOT NULL,
    version INTEGER NOT NULL CHECK(version > 0),
    centavos INTEGER NOT NULL CHECK(centavos >= 0),
    fecha_limite TEXT NOT NULL,
    base_json TEXT NOT NULL,
    motivo TEXT NOT NULL,
    creado_en TEXT NOT NULL,
    PRIMARY KEY(local, concepto, mes, version)
);
CREATE TABLE IF NOT EXISTS rrhh_provision_movimientos (
    id TEXT PRIMARY KEY,
    local TEXT NOT NULL,
    concepto TEXT NOT NULL,
    fecha TEXT NOT NULL,
    tipo TEXT NOT NULL CHECK(tipo IN ('ahorro','pago','retiro','reversion')),
    centavos INTEGER NOT NULL CHECK(centavos > 0),
    nota TEXT NOT NULL,
    creado_en TEXT NOT NULL,
    reversa_de TEXT UNIQUE REFERENCES rrhh_provision_movimientos(id)
);
CREATE INDEX IF NOT EXISTS ix_rrhh_provision_movimientos_fecha
    ON rrhh_provision_movimientos(local, concepto, fecha);
"""


class Conflict(ValueError):
    pass


def now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def valid_scope(local, concept, branches):
    if not isinstance(local, str) or local not in branches:
        raise ValueError("Selecciona una sucursal válida.")
    if not isinstance(concept, str) or concept not in CONCEPTS:
        raise ValueError("Concepto de provisión inválido.")


def valid_date(raw, today):
    if not isinstance(raw, str) or len(raw) != 10:
        raise ValueError("Fecha inválida. Usa AAAA-MM-DD.")
    try:
        day = date.fromisoformat(raw)
    except ValueError as exc:
        raise ValueError("Fecha inválida.") from exc
    if day > today or day.year < 2000:
        raise ValueError("Solo registra movimientos efectivos con fecha no futura.")
    return day.isoformat()


def valid_id(raw):
    try:
        return str(uuid.UUID(str(raw)))
    except (ValueError, AttributeError, TypeError) as exc:
        raise ValueError("Identificador de movimiento inválido.") from exc


def note(raw, *, optional=False):
    if raw is None and optional:
        return ""
    if not isinstance(raw, str) or len(raw.strip()) > 500 or (not optional and not raw.strip()):
        raise ValueError("Indica una nota de hasta 500 caracteres.")
    return raw.strip()


@contextmanager
def connect(db_path, *, write=False):
    # Open ONLY the same pre-existing configured SQLite file; never create a second DB.
    path = Path(db_path).resolve()
    if not path.is_file():
        raise ValueError("No se encontró el SQLite local configurado. Inicia el backend primero.")
    db = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True, timeout=10)
    db.row_factory = sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript(SCHEMA)  # idempotent, only affects the two new tables
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def decode_target(row):
    if row is None:
        return None
    item = dict(row)
    item["base"] = json.loads(item.pop("base_json"))
    return item


def load_movements(db, local, concept):
    return [dict(r) for r in db.execute(
        "SELECT * FROM rrhh_provision_movimientos WHERE local=? AND concepto=? ORDER BY fecha, creado_en, id",
        (local, concept))]


def capture(db_path, local, concept, month, reference, expected_version, expected_cents, reason, today, deadline=None):
    """Optimistic version check; changed engine preview must be explicitly reviewed."""
    start = month_start(month)
    if start > today.replace(day=1):
        raise ValueError("Solo se fijan metas del mes actual o anteriores.")
    if type(expected_version) is not int or expected_version < 0:
        raise ValueError("Versión de objetivo inválida.")
    amount = reference["centavos"]
    if amount is None:
        raise ValueError("No hay una base calculable para este concepto.")
    if type(expected_cents) is not int or expected_cents != amount:
        raise Conflict("Cambió la proyección del motor. Actualiza la vista antes de fijar la meta.")
    if deadline is None:
        deadline = default_deadline(concept, start).isoformat()
    try:
        limit = date.fromisoformat(deadline)
    except (TypeError, ValueError) as exc:
        raise ValueError("Fecha límite inválida.") from exc
    if limit.replace(day=1) != start or limit.isoformat() != deadline:
        raise ValueError("La fecha límite de ahorro debe estar dentro del mes seleccionado.")
    reason = note(reason, optional=expected_version == 0)
    with connect(db_path, write=True) as db:
        row = db.execute(
            "SELECT * FROM rrhh_provision_objetivos WHERE local=? AND concepto=? AND mes=? ORDER BY version DESC LIMIT 1",
            (local, concept, month)).fetchone()
        version = row["version"] if row is not None else 0
        if version != expected_version:
            raise Conflict("La meta ya cambió. Actualiza el seguimiento.")
        if row is not None and row["centavos"] == amount and row["fecha_limite"] == deadline and json.loads(row["base_json"]) == reference:
            raise Conflict("La meta y su base ya están fijadas sin cambios.")
        db.execute(
            "INSERT INTO rrhh_provision_objetivos VALUES (?,?,?,?,?,?,?,?,?)",
            (local, concept, month, version + 1, amount, deadline, json.dumps(reference, ensure_ascii=False), reason, now()))
        return {"ok": True, "version": version + 1}


def _insert_movement(db, item):
    db.execute(
        """INSERT INTO rrhh_provision_movimientos
           (id, local, concepto, fecha, tipo, centavos, nota, creado_en, reversa_de) VALUES
           (:id,:local,:concepto,:fecha,:tipo,:centavos,:nota,:creado_en,:reversa_de)""", item)


def register(db_path, local, concept, payload, today):
    identifier = valid_id(payload.get("id"))
    kind = payload.get("tipo")
    if kind not in ("ahorro", "pago", "retiro"):
        raise ValueError("Tipo de movimiento inválido.")
    item = {"id": identifier, "local": local, "concepto": concept,
            "fecha": valid_date(payload.get("fecha"), today), "tipo": kind,
            "centavos": cents(payload.get("importe"), positive=True),
            "nota": note(payload.get("nota")), "creado_en": now(), "reversa_de": None}
    with connect(db_path, write=True) as db:
        existing = db.execute("SELECT * FROM rrhh_provision_movimientos WHERE id=?", (identifier,)).fetchone()
        if existing is not None:
            if all(existing[k] == v for k, v in item.items() if k != "creado_en"):
                return {"ok": True, "id": identifier, "duplicado": True}
            raise Conflict("El identificador ya está asociado a otro movimiento.")
        ensure_nonnegative_balance(load_movements(db, local, concept) + [item])
        _insert_movement(db, item)
    return {"ok": True, "id": identifier}


def reverse(db_path, local, concept, identifier, payload):
    identifier = valid_id(identifier)
    reason = note(payload.get("nota"))
    reversal_id = valid_id(payload.get("id"))
    with connect(db_path, write=True) as db:
        row = db.execute("SELECT * FROM rrhh_provision_movimientos WHERE id=?", (identifier,)).fetchone()
        if row is None or row["local"] != local or row["concepto"] != concept or row["tipo"] == "reversion":
            raise ValueError("Movimiento original no encontrado para esta sucursal y concepto.")
        previous = db.execute("SELECT * FROM rrhh_provision_movimientos WHERE reversa_de=?", (identifier,)).fetchone()
        if previous is not None:
            if previous["id"] == reversal_id and previous["nota"] == reason:
                return {"ok": True, "id": reversal_id, "duplicado": True}
            raise Conflict("El movimiento ya fue revertido.")
        if db.execute("SELECT 1 FROM rrhh_provision_movimientos WHERE id=?", (reversal_id,)).fetchone():
            raise Conflict("El identificador ya existe.")
        item = {"id": reversal_id, "local": local, "concepto": concept, "fecha": row["fecha"],
                "tipo": "reversion", "centavos": row["centavos"], "nota": reason,
                "creado_en": now(), "reversa_de": identifier}
        ensure_nonnegative_balance(load_movements(db, local, concept) + [item])
        _insert_movement(db, item)
    return {"ok": True, "id": reversal_id}


def read_tracking(db_path, month, cutoff, branches, references):
    key = month.strftime("%Y-%m")
    with connect(db_path) as db:
        all_targets = [decode_target(r) for r in db.execute(
            "SELECT * FROM rrhh_provision_objetivos WHERE mes<=? ORDER BY mes, version", (key,))]
        all_moves = [dict(r) for r in db.execute(
            "SELECT * FROM rrhh_provision_movimientos WHERE fecha<=? ORDER BY fecha, creado_en, id", (cutoff.isoformat(),))]
    items = []
    for local in branches:
        for concept in CONCEPTS:
            versions = [r for r in all_targets if r["local"] == local and r["concepto"] == concept]
            latest = {r["mes"]: r for r in versions}
            movements = [r for r in all_moves if r["local"] == local and r["concepto"] == concept]
            item = tracking_summary(concept, month, cutoff, latest, movements)
            item.update(local=local, concepto=concept, referencia=references[local][concept],
                        fecha_limite_sugerida=default_deadline(concept, month).isoformat(),
                        versiones=[r for r in versions if r["mes"] == key])
            items.append(item)
    return {"mes": key, "corte": cutoff.isoformat(), "items": items, "modo": "sqlite_local_manual"}


# --- Soporte SQLAlchemy (Azure SQL + SQLite) ---

def _row_to_target(r) -> dict:
    return {
        "local": r.local,
        "concepto": r.concepto,
        "mes": r.mes,
        "version": int(r.version),
        "centavos": int(r.centavos),
        "fecha_limite": r.fecha_limite,
        "base": json.loads(r.base_json),
        "motivo": r.motivo,
        "creado_en": r.creado_en,
    }


def _row_to_move(r) -> dict:
    return {
        "id": r.id,
        "local": r.local,
        "concepto": r.concepto,
        "fecha": r.fecha,
        "tipo": r.tipo,
        "centavos": int(r.centavos),
        "nota": r.nota,
        "creado_en": r.creado_en,
        "reversa_de": r.reversa_de,
    }


def read_tracking_sql(month, cutoff, branches, references):
    from app.database import Base, ProvisionMovimientoSQL, ProvisionObjetivoSQL, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    key = month.strftime("%Y-%m")
    db = SessionLocal()
    try:
        all_targets = [
            _row_to_target(r)
            for r in db.query(ProvisionObjetivoSQL)
            .filter(ProvisionObjetivoSQL.mes <= key)
            .order_by(ProvisionObjetivoSQL.mes, ProvisionObjetivoSQL.version)
            .all()
        ]
        all_moves = [
            _row_to_move(r)
            for r in db.query(ProvisionMovimientoSQL)
            .filter(ProvisionMovimientoSQL.fecha <= cutoff.isoformat())
            .order_by(ProvisionMovimientoSQL.fecha, ProvisionMovimientoSQL.creado_en, ProvisionMovimientoSQL.id)
            .all()
        ]
    finally:
        db.close()

    items = []
    for local in branches:
        for concept in CONCEPTS:
            versions = [r for r in all_targets if r["local"] == local and r["concepto"] == concept]
            latest = {r["mes"]: r for r in versions}
            movements = [r for r in all_moves if r["local"] == local and r["concepto"] == concept]
            item = tracking_summary(concept, month, cutoff, latest, movements)
            item.update(
                local=local,
                concepto=concept,
                referencia=references[local][concept],
                fecha_limite_sugerida=default_deadline(concept, month).isoformat(),
                versiones=[r for r in versions if r["mes"] == key],
            )
            items.append(item)
    return {"mes": key, "corte": cutoff.isoformat(), "items": items, "modo": "azure_sql_manual"}


def capture_sql(local, concept, month_key, reference, expected_version, expected_cents, reason, today, deadline=None):
    from app.database import Base, ProvisionObjetivoSQL, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    month = month_start(month_key)
    if month > today.replace(day=1):
        raise ValueError("Solo se pueden fijar metas del mes actual o anteriores.")
    if reference.get("centavos") is None:
        raise ValueError("No hay proyección disponible para este concepto.")
    target_cents = int(reference["centavos"])
    if expected_cents is not None and int(expected_cents) != target_cents:
        raise Conflict("La proyección cambió antes de guardar. Actualiza la pantalla y vuelve a confirmar.")
    dl = deadline or default_deadline(concept, month).isoformat()
    db = SessionLocal()
    try:
        existing = (
            db.query(ProvisionObjetivoSQL)
            .filter_by(local=local, concepto=concept, mes=month_key)
            .order_by(ProvisionObjetivoSQL.version.desc())
            .first()
        )
        current_v = int(existing.version) if existing else 0
        if expected_version is not None and int(expected_version) != current_v:
            raise Conflict("La meta ya fue actualizada por otra operación. Recarga para ver la última versión.")
        next_v = current_v + 1
        clean_reason = note(reason, optional=(next_v == 1)) or "Meta inicial capturada"
        row = ProvisionObjetivoSQL(
            local=local,
            concepto=concept,
            mes=month_key,
            version=next_v,
            centavos=target_cents,
            fecha_limite=dl,
            base_json=json.dumps(reference, ensure_ascii=False),
            motivo=clean_reason,
            creado_en=now(),
        )
        db.add(row)
        db.commit()
        return {"ok": True, "version": next_v, "centavos": target_cents, "fecha_limite": dl}
    finally:
        db.close()


def register_sql(local, concept, payload, today):
    from app.database import Base, ProvisionMovimientoSQL, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    kind = payload.get("tipo")
    if kind not in ("ahorro", "pago", "retiro"):
        raise ValueError("Tipo de movimiento inválido (ahorro, pago o retiro).")
    day = valid_date(payload.get("fecha"), today)
    amount = cents(payload.get("monto"))
    if amount <= 0:
        raise ValueError("El importe debe ser mayor a cero.")
    clean_note = note(payload.get("nota"), optional=(kind == "ahorro"))
    move_id = valid_id(payload.get("id") or uuid.uuid4())
    db = SessionLocal()
    try:
        existing = db.query(ProvisionMovimientoSQL).filter_by(id=move_id).first()
        if existing is not None:
            if (
                existing.local == local
                and existing.concepto == concept
                and existing.fecha == day
                and existing.tipo == kind
                and int(existing.centavos) == amount
                and existing.nota == clean_note
            ):
                return {"ok": True, "id": move_id, "duplicado": True}
            raise Conflict("El identificador de movimiento ya existe con otros datos.")
        current_moves = [
            _row_to_move(r)
            for r in db.query(ProvisionMovimientoSQL)
            .filter_by(local=local, concepto=concept)
            .order_by(ProvisionMovimientoSQL.fecha, ProvisionMovimientoSQL.creado_en, ProvisionMovimientoSQL.id)
            .all()
        ]
        item = {
            "id": move_id,
            "local": local,
            "concepto": concept,
            "fecha": day,
            "tipo": kind,
            "centavos": amount,
            "nota": clean_note,
            "creado_en": now(),
            "reversa_de": None,
        }
        ensure_nonnegative_balance(current_moves + [item])
        db.add(ProvisionMovimientoSQL(**item))
        db.commit()
        return {"ok": True, "id": move_id}
    finally:
        db.close()


def reverse_sql(local, concept, movement_id, payload):
    from app.database import Base, ProvisionMovimientoSQL, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    identifier = valid_id(movement_id)
    reversal_id = valid_id(payload.get("id") or uuid.uuid4())
    reason = note(payload.get("motivo") or payload.get("nota"), optional=False)
    db = SessionLocal()
    try:
        row = db.query(ProvisionMovimientoSQL).filter_by(id=identifier).first()
        if row is None or row.local != local or row.concepto != concept or row.tipo == "reversion":
            raise ValueError("Movimiento original no encontrado para esta sucursal y concepto.")
        prev = db.query(ProvisionMovimientoSQL).filter_by(reversa_de=identifier).first()
        if prev is not None:
            if prev.id == reversal_id and prev.nota == reason:
                return {"ok": True, "id": reversal_id, "duplicado": True}
            raise Conflict("El movimiento ya fue revertido.")
        if db.query(ProvisionMovimientoSQL).filter_by(id=reversal_id).first():
            raise Conflict("El identificador ya existe.")
        current_moves = [
            _row_to_move(r)
            for r in db.query(ProvisionMovimientoSQL)
            .filter_by(local=local, concepto=concept)
            .order_by(ProvisionMovimientoSQL.fecha, ProvisionMovimientoSQL.creado_en, ProvisionMovimientoSQL.id)
            .all()
        ]
        item = {
            "id": reversal_id,
            "local": local,
            "concepto": concept,
            "fecha": row.fecha,
            "tipo": "reversion",
            "centavos": int(row.centavos),
            "nota": reason,
            "creado_en": now(),
            "reversa_de": identifier,
        }
        ensure_nonnegative_balance(current_moves + [item])
        db.add(ProvisionMovimientoSQL(**item))
        db.commit()
        return {"ok": True, "id": reversal_id}
    finally:
        db.close()
