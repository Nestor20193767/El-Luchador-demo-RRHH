"""Local-only import of validated receipt profiles. Dry-run unless --apply."""
import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import sys


def identifier(value):
    raw = str(value or "").strip()
    if re.fullmatch(r"\d+\.0+", raw):
        raw = raw.split(".")[0]
    return re.sub(r"\D", "", raw)


def match_roster(records, employees):
    matches, unresolved = [], []
    for item in records:
        cuil=identifier(item["cuil"])
        dni=identifier(item["dni"])
        candidates={}
        for e in employees:
            ec,ed=identifier(e.get("cuil")),identifier(e.get("dni"))
            if (ec == cuil or ed == dni) and not (ec and ec!=cuil or ed and ed!=dni):
                candidates[e["id"]]=e
        if len(candidates)==1:
            matches.append((item,next(iter(candidates.values()))))
        else:
            unresolved.append((item,"sin coincidencia exacta" if not candidates else "coincidencias múltiples"))
    return matches,unresolved


def main():
    here=Path(__file__).resolve().parents[1]
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input",required=True,type=Path)
    parser.add_argument("--database",type=Path,default=here/"data"/"rrhh_local.db")
    parser.add_argument("--apply",action="store_true",help="Guardar en SQLite; primero crea una copia de seguridad.")
    args=parser.parse_args()
    database=args.database.resolve()
    if not database.is_file():
        raise SystemExit("No existe la base SQLite indicada. No se crea una nueva base.")
    os.environ["DATABASE_URL"]="sqlite:///"+database.as_posix()
    os.environ["RRHH_BLOCK_NOTIFICATIONS"]="1"
    sys.path.insert(0,str(here))
    from app.repository import ExcelEmployeeRepository
    from app.worker_profiles_seed import enrich_employee_with_pdf
    from app.database import ContribucionPatronalSQL, SessionLocal
    from app.patronal_registry import ensure_table,load_profiles
    from app.patronal import validate_profile
    data=json.loads(args.input.read_text(encoding="utf-8"))
    if data.get("formato")!="rrhh_patronal_recibos_v1":
        raise SystemExit("Formato de archivo no reconocido.")
    records=data.get("registros") or []
    seen=set()
    for item in records:
        item["perfil"]=validate_profile(item["perfil"],"recibo")
        key=(identifier(item["cuil"]),item["perfil"]["periodo"])
        if not re.fullmatch(r"\d{11}",key[0]) or identifier(item["dni"])!=key[0][2:10] or key in seen:
            raise SystemExit("Identidad duplicada o inválida; no se importa ningún dato.")
        seen.add(key)
    # Same roster sources used by RRHH; do not seed, call the web API, or start the app.
    from app.config import STATE_PATH
    with sqlite3.connect(database.as_uri()+"?mode=ro",uri=True) as conn:
        table=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='estado_operativo'").fetchone()
        row=conn.execute("SELECT payload_json FROM estado_operativo WHERE clave='rrhh_runtime'").fetchone() if table else None
    state=json.loads(row[0]) if row else json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {}
    employees=list(ExcelEmployeeRepository().load_employees())+list(state.get("hired_employees") or [])
    overrides=state.get("employee_overrides") or {}
    employees=[enrich_employee_with_pdf({**e,**overrides.get(e["id"],{})}) for e in employees]
    matches,unresolved=match_roster(records,employees)
    existing=load_profiles()
    pending=[]; skipped=[]
    seen_targets=set()
    for item,e in matches:
        profile=item["perfil"]
        target=(e["id"],profile["periodo"])
        if target in seen_targets:
            raise SystemExit("Dos recibos coinciden con el mismo legajo y período; revisar antes de importar.")
        seen_targets.add(target)
        if any(p["periodo"]==profile["periodo"] for p in existing.get(e["id"],[])):
            skipped.append((item,e))
        else:
            pending.append((item,e))
    print(f"Recibos únicos: {len(records)} | para importar: {len(pending)} | vigencias existentes (omitidas): {len(skipped)} | pendientes de identidad: {len(unresolved)}")
    for item,e in pending:
        print(f"CREAR {e['id']} | {e.get('nombre')} | {e.get('local')} | {item['perfil']['empleador']} | {item['perfil']['total_base_ars']:,.2f}")
    for item,e in skipped:
        print(f"OMITIR {e['id']} {item['perfil']['periodo']} (ya existe; no se modifica)")
    for item,reason in unresolved:
        print(f"REVISAR {item['nombre_recibo']} | DNI termina en {identifier(item['dni'])[-4:]} | {reason}")
    if not args.apply:
        print("Vista previa únicamente. Si el cotejo es correcto, repetir con --apply.")
        return
    if not pending:
        print("No hay registros nuevos para guardar.")
        return
    backup=database.with_name(database.stem+"_antes_patronal_"+datetime.now().strftime("%Y%m%d_%H%M%S_%f")+database.suffix)
    with sqlite3.connect(database) as src,sqlite3.connect(backup) as dst:
        src.backup(dst)
    print("Copia de seguridad:",backup)
    ensure_table()
    with SessionLocal() as db:
        for item,e in pending:
            profile=item["perfil"]
            if db.get(ContribucionPatronalSQL,(e["id"],profile["periodo"])) is not None:
                raise RuntimeError("Cambió el perfil durante la importación; se cancela la transacción.")
            db.add(ContribucionPatronalSQL(employee_id=e["id"],periodo=profile["periodo"],
                fuente="recibo",payload_json=json.dumps(profile,ensure_ascii=False),
                actualizado_por="Importación local de recibos"))
        db.commit()
    print(f"Importación confirmada en SQLite: {len(pending)} perfiles.")


if __name__=="__main__":
    main()
