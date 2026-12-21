"""Explicit local-only import of private contacts, validated shifts, and expirations.

Run from backend/: python -m jobs.import_private_rrhh --file path.json
Add --apply after reviewing the dry run. Refuses a non-SQLite DATABASE_URL.
The input file is excluded from git; never put actual contacts in a public repository.
"""
import argparse
import json
import os
from pathlib import Path
from datetime import date

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--file",required=True)
    ap.add_argument("--apply",action="store_true")
    args=ap.parse_args()
    from app.config import SUCURSALES_INFO
    from app.database import DATABASE_URL, Base, engine, SessionLocal, LibretaSanitariaSQL, EmpleadoSQL
    if not DATABASE_URL.startswith("sqlite"):
        raise SystemExit("Importador de pruebas: no se permite usar una base de producción.")
    from app.routers import rrhh
    from app.lct import costo_laboral_total
    payload=json.loads(Path(args.file).read_text(encoding="utf-8"))
    employees={e["id"]:e for e in rrhh.get_all_employees()}
    updates=payload.get("contacts",[])
    schedules=payload.get("templates",{})
    provisional=payload.get("provisional",[])
    expired=payload.get("sanitary",[])
    print(f"Contactos por ID: {len(updates)}; registros provisionales: {len(provisional)}; plantillas: {len(schedules)}; libretas: {len(expired)}.")
    for item in updates:
        eid=item["id"]
        if eid not in employees:
            raise SystemExit(f"ID no encontrado: {eid}. No se aplicó el archivo.")
        print(f"{eid}: {employees[eid]['nombre']} -> {item.get('local',employees[eid]['local'])}; campos {', '.join(k for k in item if k!='id')}")
    if not args.apply:
        print("Vista previa. Agrega --apply para guardar en la base local.")
        return
    Base.metadata.create_all(bind=engine)
    rrhh.init_sql_database(rrhh.repo.load_employees()) if hasattr(rrhh,"init_sql_database") else None
    # Use stable identifiers, not name substring, to avoid overwriting another worker.
    for c in updates:
        record=dict(c); eid=record.pop("id")
        if record.get("local"):
            site=SUCURSALES_INFO[record["local"]]
            record.update({"razon_social":site["razon_social"],"sucursal":site["nombre_completo"]})
        rrhh.store.data.setdefault("employee_overrides",{}).setdefault(eid,{}).update(record)
    hired=rrhh.store.data.setdefault("hired_employees",[])
    existing={e["id"] for e in rrhh.get_all_employees()}
    for c in provisional:
        eid=c["id"]
        record=dict(c)
        if eid not in existing:
            site=SUCURSALES_INFO[record["local"]]
            defaults={"fila_excel":0,"nombre_excel":"","apellido":"","identidad_completa":False,"dni":"","cuil":"Sin registrar",
                "sucursal":site["nombre_completo"],"razon_social":site["razon_social"],"unidad_negocio":"Pendiente de confirmar","rol":"Pendiente de confirmar","atiende_publico":"Sin registrar",
                "fecha_nacimiento":None,"edad":None,"fecha_ingreso":None,"fecha_reingreso_1":None,"fecha_reingreso_2":None,
                "antiguedad_anios":None,"antiguedad_meses":None,"antiguedad_dias":None,"antiguedad_texto":"Sin registrar","dias_vacaciones_lct":None,
                "domicilio":"Sin registrar","localidad":"","celular":"","telefono_fijo":"","horas_diarias":None,"horas_semanales":None,"jornada_horaria":"","dias_laborables":"",
                "salario_recibo":None,"mensual_ars":None,"mensual_real_ars":None,"semanal_real_ars":None,"aguinaldo_junio":None,"aguinaldo_diciembre":None,
                "costo_laboral":costo_laboral_total(None),"art_aseguradora":"Sin registrar","art_poliza":"Sin registrar","art_vencimiento":None,"obra_social":"Sin registrar","prepaga":"Sin registrar",
                "contacto_emergencia":"Sin registrar","estado_laboral":"Activo","ultima_confirmacion_domicilio":None,"estado_validacion":"Pendiente de datos","planner_provisional":True}
            hired.append({**defaults,**record})
        else:
            rrhh.store.data.setdefault("employee_overrides",{}).setdefault(eid,{}).update(record)
    employees={e["id"]:e for e in rrhh.get_all_employees()}
    for eid,entries in schedules.items():
        if eid not in employees or len(entries)!=7:raise SystemExit(f"Plantilla inválida: {eid}")
        rrhh.store.data.setdefault("planner_templates",{})[eid]=entries
    rrhh.store.data["planner_unfilled_positions"]=payload.get("unfilled_positions",[])
    rrhh.store.data["site_expirations"]=payload.get("site_expirations",[])
    db=SessionLocal()
    try:
        for item in expired:
            eid=item["id"]; e=employees.get(eid)
            if not e:raise ValueError(f"Legajo no identificado: {eid}")
            expiration=date.fromisoformat(item["fecha_vencimiento"]).isoformat()
            lib=db.query(LibretaSanitariaSQL).filter_by(employee_id=eid).first()
            if not lib:lib=LibretaSanitariaSQL(employee_id=eid,nombre=e["nombre"],es_simulacion=0);db.add(lib)
            lib.nombre=e["nombre"];lib.razon_social=e["razon_social"];lib.local=e["local"];lib.unidad_negocio=e["unidad_negocio"]
            lib.fecha_vencimiento=expiration;lib.fecha_emision=None;lib.es_simulacion=0
        # Synchronize branch only for matching existing SQL employee records.
        for c in updates:
            if c.get("local"):
                row=db.query(EmpleadoSQL).filter_by(id=c["id"]).first()
                if row:
                    row.local=employees[c["id"]]["local"];row.razon_social=employees[c["id"]]["razon_social"];row.sucursal=employees[c["id"]]["sucursal"]
        db.commit()
    finally:db.close()
    rrhh.store.log_audit(usuario="Importación local",modulo="RRHH",accion="Importó datos privados confirmados",detalle=f"{len(updates)} contactos y {len(expired)} libretas; {len(provisional)} provisionales.")
    rrhh.store.save()
    print("Importación local aplicada. Revisar los provisionales antes de asociarlos a legajos existentes.")

if __name__=="__main__":main()
