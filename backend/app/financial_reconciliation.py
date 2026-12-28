"""Local manual bank-balance comparisons. Never creates funding movements."""
from app.provision_registry import connect, valid_id, valid_date, note, now, Conflict
from app.provision_tracking import cents, daily_movements

TABLE = "rrhh_provision_conciliaciones"
SCHEMA = """
CREATE TABLE IF NOT EXISTS rrhh_provision_conciliaciones (
    id TEXT PRIMARY KEY, local TEXT NOT NULL, concepto TEXT NOT NULL,
    fecha TEXT NOT NULL, saldo_externo_centavos INTEGER NOT NULL,
    saldo_sistema_centavos INTEGER NOT NULL, diferencia_centavos INTEGER NOT NULL,
    nota TEXT NOT NULL, creado_en TEXT NOT NULL
)
"""


def save_reconciliation(path, local, concept, payload, today):
    identifier=valid_id(payload.get("id"))
    day=valid_date(payload.get("fecha"),today)
    external=cents(payload.get("saldo_externo_ars"))
    expected=payload.get("saldo_sistema_centavos")
    if type(expected) is not int or expected<0:
        raise ValueError("Recarga el saldo del sistema antes de conciliar.")
    reason=note(payload.get("nota"))
    with connect(path,write=True) as db:
        db.execute(SCHEMA)
        prior=db.execute(f"SELECT * FROM {TABLE} WHERE id=?",(identifier,)).fetchone()
        if prior:
            if (prior["local"],prior["concepto"],prior["fecha"],prior["saldo_externo_centavos"],prior["saldo_sistema_centavos"],prior["nota"])==(local,concept,day,external,expected,reason):
                return dict(prior)
            raise Conflict("El identificador ya pertenece a otra conciliación.")
        movements=[dict(r) for r in db.execute(
            "SELECT * FROM rrhh_provision_movimientos WHERE local=? AND concepto=? AND fecha<=?",
            (local,concept,day))]
        ledger=sum(t["ahorro"]-t["pago"]-t["retiro"] for t in daily_movements(movements).values())
        if ledger!=expected:
            raise Conflict("El saldo del sistema cambió. Actualiza el seguimiento y vuelve a conciliar.")
        item={"id":identifier,"local":local,"concepto":concept,"fecha":day,
              "saldo_externo_centavos":external,"saldo_sistema_centavos":ledger,
              "diferencia_centavos":external-ledger,"nota":reason,"creado_en":now()}
        db.execute(f"""INSERT INTO {TABLE} (id,local,concepto,fecha,saldo_externo_centavos,
            saldo_sistema_centavos,diferencia_centavos,nota,creado_en) VALUES
            (:id,:local,:concepto,:fecha,:saldo_externo_centavos,:saldo_sistema_centavos,
             :diferencia_centavos,:nota,:creado_en)""",item)
        return item


def list_reconciliations(path, cutoff):
    with connect(path) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(TABLE,)).fetchone():
            return []
        return [dict(r) for r in db.execute(f"SELECT * FROM {TABLE} WHERE fecha<=? ORDER BY fecha DESC, creado_en DESC, rowid DESC",(cutoff.isoformat(),))]


def save_reconciliation_sql(local, concept, payload, today):
    """Equivalente SQLAlchemy para Azure SQL (y SQLite sin ruta directa)."""
    from app.database import Base, ConciliacionProvisionSQL, ProvisionMovimientoSQL, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    identifier = valid_id(payload.get("id"))
    day = valid_date(payload.get("fecha"), today)
    external = cents(payload.get("saldo_externo_ars"))
    expected = payload.get("saldo_sistema_centavos")
    if type(expected) is not int or expected < 0:
        raise ValueError("Recarga el saldo del sistema antes de conciliar.")
    reason = note(payload.get("nota"))

    db = SessionLocal()
    try:
        prior = db.query(ConciliacionProvisionSQL).filter_by(id=identifier).first()
        if prior:
            if (
                prior.local,
                prior.concepto,
                prior.fecha,
                prior.saldo_externo_centavos,
                prior.saldo_sistema_centavos,
                prior.nota,
            ) == (local, concept, day, external, expected, reason):
                return {
                    "id": prior.id,
                    "local": prior.local,
                    "concepto": prior.concepto,
                    "fecha": prior.fecha,
                    "saldo_externo_centavos": prior.saldo_externo_centavos,
                    "saldo_sistema_centavos": prior.saldo_sistema_centavos,
                    "diferencia_centavos": prior.diferencia_centavos,
                    "nota": prior.nota,
                    "creado_en": prior.creado_en,
                }
            raise Conflict("El identificador ya pertenece a otra conciliación.")

        mov_rows = (
            db.query(ProvisionMovimientoSQL)
            .filter(
                ProvisionMovimientoSQL.local == local,
                ProvisionMovimientoSQL.concepto == concept,
                ProvisionMovimientoSQL.fecha <= day,
            )
            .all()
        )
        movements = [
            {
                "id": m.id,
                "local": m.local,
                "concepto": m.concepto,
                "fecha": m.fecha,
                "tipo": m.tipo,
                "centavos": m.centavos,
                "nota": m.nota,
                "creado_en": m.creado_en,
                "reversa_de": m.reversa_de,
            }
            for m in mov_rows
        ]
        ledger = sum(t["ahorro"] - t["pago"] - t["retiro"] for t in daily_movements(movements).values())
        if ledger != expected:
            raise Conflict("El saldo del sistema cambió. Actualiza el seguimiento y vuelve a conciliar.")
        item = {
            "id": identifier,
            "local": local,
            "concepto": concept,
            "fecha": day,
            "saldo_externo_centavos": external,
            "saldo_sistema_centavos": ledger,
            "diferencia_centavos": external - ledger,
            "nota": reason,
            "creado_en": now(),
        }
        db.add(ConciliacionProvisionSQL(**item))
        db.commit()
        return item
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def list_reconciliations_sql(cutoff):
    from app.database import Base, ConciliacionProvisionSQL, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        rows = (
            db.query(ConciliacionProvisionSQL)
            .filter(ConciliacionProvisionSQL.fecha <= cutoff.isoformat())
            .order_by(ConciliacionProvisionSQL.fecha.desc(), ConciliacionProvisionSQL.creado_en.desc())
            .all()
        )
        return [
            {
                "id": r.id,
                "local": r.local,
                "concepto": r.concepto,
                "fecha": r.fecha,
                "saldo_externo_centavos": r.saldo_externo_centavos,
                "saldo_sistema_centavos": r.saldo_sistema_centavos,
                "diferencia_centavos": r.diferencia_centavos,
                "nota": r.nota,
                "creado_en": r.creado_en,
            }
            for r in rows
        ]
    finally:
        db.close()


def vacation_schedule(employees, records, cutoff, rules):
    """Approved future periods with no payment confirmation; budget only."""
    from datetime import date, timedelta
    from decimal import Decimal, ROUND_HALF_UP
    from app.labor_costs import eligible
    from app.payroll_calendar import payroll_projection, positive
    from app.vacation_entitlement import is_vacation
    roster={e["id"]:e for e in employees if eligible(e)}
    result={}
    seen=set()
    intervals={}
    def branch(local):
        return result.setdefault(local,{"periodos":[],"vencidos_por_verificar":0,"sin_base":0,"conflictos":0})
    for record in sorted(records,key=lambda v:str(v.get("inicio") or "")):
        e=roster.get(record.get("employee_id"))
        if not e or record.get("estado")!="Aprobada" or not is_vacation(record.get("tipo")) or record.get("pago_confirmado") is True:
            continue
        try:
            start,end=date.fromisoformat(record["inicio"]),date.fromisoformat(record["fin"])
        except (ValueError,TypeError,KeyError):
            continue
        if end<start or start>cutoff+timedelta(days=365):
            continue
        group=branch(e.get("local"))
        key=(e["id"],start,end)
        if key in seen:
            continue
        seen.add(key)
        if start<cutoff:
            group["vencidos_por_verificar"]+=1
            continue
        if any(a<=end and b>=start for a,b in intervals.get(e["id"],[])):
            group["conflictos"]+=1
            continue
        intervals.setdefault(e["id"],[]).append((start,end))
        pay=payroll_projection(e,start.year,start.month,rules)
        weekly=pay["frecuencia"]=="semanal"
        base=positive(pay["semanal_ars"] if weekly else pay["mensual_ficha_ars"])
        days=(end-start).days+1
        estimated=int((base*days*100/(7 if weekly else 30)).quantize(Decimal(1),rounding=ROUND_HALF_UP)) if base is not None else None
        if estimated is None:
            group["sin_base"]+=1
        group["periodos"].append({"employee_id":e["id"],"nombre":e.get("nombre_oficial") or e.get("nombre"),
            "inicio":start.isoformat(),"fin":end.isoformat(),"dias":days,
            "fecha_objetivo":max(cutoff,start-timedelta(days=1)).isoformat(),"objetivo_centavos":estimated})
    return result


def vacation_schedule_review(group, cutoff, available):
    """Scenario using the whole recorded branch reserve, not an allocation."""
    from datetime import date
    group=group or {"periodos":[],"vencidos_por_verificar":0,"sin_base":0,"conflictos":0}
    cumulative=0
    daily=0
    rows=[]
    for period in group["periodos"]:
        target=period["objetivo_centavos"]
        if target is not None:
            cumulative+=target
            days=(date.fromisoformat(period["fecha_objetivo"])-cutoff).days+1
            need=max(0,cumulative-available)
            daily=max(daily,(need+days-1)//days)
        rows.append({**period,"acumulado_centavos":cumulative if target is not None else None})
    return {**group,"periodos":rows,"total_centavos":cumulative if any(r["objetivo_centavos"] is not None for r in rows) else None,
            "saldo_disponible_centavos":available,
            "faltante_centavos":max(0,cumulative-available) if any(r["objetivo_centavos"] is not None for r in rows) else None,
            "diario_referencia_centavos":daily if any(r["objetivo_centavos"] is not None for r in rows) else None}
