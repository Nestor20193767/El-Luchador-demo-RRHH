"""One-time import of Hoja1 nominal amounts into local SQLite.

Stop FastAPI before running. Dry-run by default. Does not import the app or
connect to the configured remote database. Back up the complete SQL state.
"""
from argparse import ArgumentParser
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
import copy
import json
import os
import sqlite3
import sys

BACKEND = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND))
from app.sac_reference_import import read_reference_csv, plan_import


def read_state(conn):
    conn.row_factory = sqlite3.Row
    row = conn.execute("SELECT payload_json FROM estado_operativo WHERE clave=?", ("rrhh_runtime",)).fetchone()
    if not row:
        raise ValueError("No existe rrhh_runtime en SQL. Inicia primero la plataforma con la base correcta.")
    state = json.loads(row["payload_json"])
    if not isinstance(state, dict):
        raise ValueError("Estado SQL inválido.")
    workers = [dict(r) for r in conn.execute("SELECT id,nombre,dni,local,estado_laboral FROM empleados")]
    return state, workers


def run(db, csv_file, apply=False):
    db, csv_file = Path(db).resolve(), Path(csv_file).resolve()
    refs = read_reference_csv(csv_file)
    if not refs:
        raise ValueError("CSV sin filas con IDs estables.")
    if not db.is_file():
        raise FileNotFoundError(f"No existe la base local: {db}")
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro", uri=True)) as c, c:
        before, workers = read_state(c)
    updates, reviews, unchanged = plan_import(workers, before, refs)
    print(f"Base SQLite: {db}")
    for identity, fields in updates.items():
        shown = " | ".join(f"{k}={v:,.2f}" for k,v in fields.items() if isinstance(v,(int,float)))
        print(f"ACTUALIZAR {identity}: {shown or 'confirmar origen SQL'}")
    for identity, why in reviews:
        print(f"REVISAR {identity}: {why}")
    print(f"IDs CSV: {len(refs)} | Legajos con cambios: {len(updates)} | Sin cambios: {unchanged}")
    print(f"Vacaciones antes: {len(before.get('vacations', []))} | Historial SAC antes: {len(before.get('sac_monthly_history', {}))}")
    print("Filas sin ID estable/identidad no se importan ni crean trabajadores.")
    if not apply:
        print("VISTA PREVIA: no se modificó SQL. Detén el backend y repite con --apply.")
        return updates, reviews
    if not updates:
        print("Sin cambios para guardar.")
        return updates, reviews

    # A consistent online backup, with no private data added to the Git tree
    # by the script itself. Backend must be shut down before import.
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup = db.with_name(f"private_sac_referencia_backup_{stamp}.db")
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as source, closing(sqlite3.connect(backup)) as dest, dest:
        source.backup(dest)
    mirror = db.with_name("runtime_state.json")
    if mirror.is_file():
        mirror_backup = db.with_name(f"private_sac_referencia_runtime_{stamp}.json")
        mirror_backup.write_bytes(mirror.read_bytes())
    with closing(sqlite3.connect(db.as_uri()+"?mode=rw",uri=True)) as c, c:
        c.execute("BEGIN IMMEDIATE")
        current, current_workers = read_state(c)
        if current != before or current_workers != workers:
            raise RuntimeError("SQL cambió desde la vista previa; no se escribió. Detén el backend y vuelve a revisar.")
        updated = copy.deepcopy(current)
        overrides = updated.setdefault("employee_overrides", {})
        for identity, delta in updates.items():
            overrides.setdefault(identity, {}).update(delta)
        # Assert everything outside the employee override block stays identical.
        assert {k:v for k,v in updated.items() if k!="employee_overrides"} == {k:v for k,v in current.items() if k!="employee_overrides"}
        text = json.dumps(updated, ensure_ascii=False, indent=2, allow_nan=False)
        count = c.execute("UPDATE estado_operativo SET payload_json=?, actualizado_en=? WHERE clave=?",
                          (text,datetime.now(timezone.utc).isoformat(),"rrhh_runtime")).rowcount
        if count != 1:
            raise RuntimeError("No se actualizó exactamente una fila de estado_operativo.")
        verified, _ = read_state(c)
        if verified != updated:
            raise RuntimeError("Verificación SQL fallida.")
    # SQL is canonical. Maintain the existing mirror only after a successful commit.
    if mirror.exists():
        tmp = mirror.with_name(f".runtime_state_{stamp}.tmp")
        try:
            tmp.write_text(text,encoding="utf-8")
            os.replace(tmp,mirror)
        except OSError as exc:
            if tmp.exists():tmp.unlink()
            print(f"AVISO: SQL guardado; no pudo actualizarse espejo JSON: {exc}")
    with closing(sqlite3.connect(db.as_uri()+"?mode=ro",uri=True)) as c, c:
        persisted, _ = read_state(c)
        if persisted != updated:
            raise RuntimeError("Verificación posterior al commit fallida.")
    print(f"SQL VERIFICADO: {len(updates)} legajos; {len(persisted.get('vacations', []))} vacaciones conservadas.")
    print(f"Respaldo SQLite: {backup}")
    print("Ya puedes quitar el CSV: la API usa los datos guardados en SQL.")
    return updates, reviews


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--csv",required=True,type=Path,help="CSV original de Hoja1, fuera del repositorio")
    parser.add_argument("--db",type=Path,default=BACKEND / "data" / "rrhh_local.db")
    parser.add_argument("--apply",action="store_true",help="Guardar (detener backend antes)")
    args = parser.parse_args()
    try:
        run(args.db,args.csv,args.apply)
    except (OSError,ValueError,RuntimeError,sqlite3.Error) as exc:
        print(f"ERROR: {exc}",file=sys.stderr)
        sys.exit(1)
