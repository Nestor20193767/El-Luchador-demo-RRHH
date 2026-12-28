import sqlite3
import tempfile
import unittest
import uuid
from contextlib import closing
from pathlib import Path
from datetime import date
from app.provision_tracking import current_funding_plan, tracking_summary
from app.financial_reconciliation import save_reconciliation, list_reconciliations, vacation_schedule, vacation_schedule_review
from app.provision_registry import register, Conflict


def entry(concept, cutoff, target, savings=0, withdrawals=0, payments=0, opening=0):
    movements=[]
    def add(day,kind,cents):
        if cents:
            movements.append({"id":str(uuid.uuid4()),"fecha":day,"tipo":kind,"centavos":cents,"reversa_de":None})
    add("2026-12-25","ahorro",opening)
    first="2027-01-01" if concept=="sac" else cutoff.replace(day=1).isoformat()
    add(first,"ahorro",savings)
    add(cutoff.isoformat(),"retiro",withdrawals)
    add(cutoff.isoformat(),"pago",payments)
    summary=tracking_summary(concept,cutoff.replace(day=1),cutoff,{},movements)
    return {**summary,"concepto":concept,"referencia":{"meta_ciclo_centavos":target,"sin_base":0}}


class FundingTests(unittest.TestCase):
    def test_raise_and_recovery(self):
        cutoff=date(2027,4,1)
        # 3 × $83,333.33 deposited before raise; new 6-month target $550,000.
        p=current_funding_plan(entry("sac",cutoff,55_000_000,24_999_999),cutoff)
        self.assertEqual(p["faltante_centavos"],30_000_001)
        self.assertEqual(p["meses_restantes"],3)
        self.assertEqual(p["cuota_mes_centavos"],10_000_001)
        self.assertEqual(p["dias_restantes_mes"],30)
        self.assertEqual(p["cuota_diaria_centavos"],333_334)

    def test_payments_and_withdrawals_no_double_count(self):
        cutoff=date(2027,4,1)
        p=current_funding_plan(entry("sac",cutoff,100000,50000,10000,15000,25000),cutoff)
        self.assertEqual(p["faltante_centavos"],60000)
        self.assertEqual(p["saldo_anterior_no_asignado_centavos"],25000)

    def test_legacy_summary_recovers_opening_balance(self):
        cutoff=date(2027,4,1)
        item=entry("sac",cutoff,100000,50000,10000,15000,25000)
        item["ciclo"].pop("saldo_inicial",None)
        p=current_funding_plan(item,cutoff)
        self.assertEqual(p["saldo_anterior_no_asignado_centavos"],25000)
        self.assertEqual(p["faltante_centavos"],60000)

    def test_monthly_days_and_dec_deadline(self):
        for y,m,d,n in ((2027,2,1,28),(2028,2,1,29),(2027,4,10,21),(2027,5,1,31)):
            cut=date(y,m,d)
            # no prior savings, equal cents for remaining days
            item=entry("cargas_sociales",cut,n*100)
            p=current_funding_plan(item,cut)
            self.assertEqual(p["dias_restantes_mes"],n)
            self.assertEqual(p["cuota_diaria_centavos"],100)
        cut=date(2027,12,19)
        p=current_funding_plan(entry("sac",cut,10000),cut)
        self.assertTrue(p["vencido"])
        self.assertIsNone(p["cuota_diaria_centavos"])
        self.assertEqual(p["faltante_centavos"],10000)

    def test_configured_sac_deadline(self):
        cut=date(2027,6,10)
        p=current_funding_plan(entry("sac",cut,9000),cut,{"junio":"2027-06-18"})
        self.assertEqual(p["fecha_limite"],"2027-06-18")
        self.assertEqual(p["dias_restantes_mes"],9)
        self.assertEqual(p["cuota_diaria_centavos"],1000)

    def test_unknown_and_partial(self):
        cut=date(2027,4,1)
        self.assertIsNone(current_funding_plan(entry("sac",cut,None),cut))
        item=entry("sac",cut,10000)
        item["referencia"]["sin_base"]=2
        self.assertTrue(current_funding_plan(item,cut)["parcial"])


class VacationAgendaTests(unittest.TestCase):
    def test_approved_upcoming_budget_and_no_automatic_allocation(self):
        cut=date(2027,1,1)
        workers=[{"id":"A","nombre":"Ejemplo","local":"Entrada","semanal_ars":500000}]
        def vac(a,b,**kwargs):
            return {"employee_id":"A","tipo":"Vacaciones","estado":"Aprobada","inicio":a,"fin":b,**kwargs}
        records=[vac("2027-01-04","2027-01-10"),vac("2027-01-04","2027-01-10"),
                 vac("2027-02-01","2027-02-07"),vac("2027-01-20","2027-01-21",pago_confirmado=True),
                 vac("2026-12-20","2026-12-24")]
        group=vacation_schedule(workers,records,cut,None)["Entrada"]
        self.assertEqual(len(group["periodos"]),2)
        self.assertEqual(group["vencidos_por_verificar"],1)
        plan=vacation_schedule_review(group,cut,20_000_000)
        self.assertEqual(plan["total_centavos"],100_000_000)
        self.assertEqual(plan["periodos"][0]["fecha_objetivo"],"2027-01-03")
        self.assertEqual(plan["faltante_centavos"],80_000_000)
        self.assertEqual(plan["diario_referencia_centavos"],10_000_000)

class LocalReconciliationTests(unittest.TestCase):
    def test_snapshot_does_not_create_movements_and_stale_balance_is_rejected(self):
        today=date(2027,1,31)
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"local.db"
            with closing(sqlite3.connect(path)):pass
            register(path,"Entrada","sac",{"id":str(uuid.uuid4()),"fecha":"2027-01-20",
                "tipo":"ahorro","importe":"1000","nota":"Aporte real"},today)
            self.assertFalse(list_reconciliations(path,today))
            payload={"id":str(uuid.uuid4()),"fecha":"2027-01-31","saldo_externo_ars":"900",
                     "saldo_sistema_centavos":100000,"nota":"Extracto mensual"}
            result=save_reconciliation(path,"Entrada","sac",payload,today)
            self.assertEqual(result["diferencia_centavos"],-10000)
            self.assertEqual(save_reconciliation(path,"Entrada","sac",payload,today),result)
            self.assertEqual(len(list_reconciliations(path,today)),1)
            self.assertFalse(list_reconciliations(path,date(2027,1,30)))
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM rrhh_provision_movimientos").fetchone()[0],1)
            with self.assertRaises(Conflict):
                save_reconciliation(path,"Entrada","sac",{**payload,"id":str(uuid.uuid4()),"saldo_sistema_centavos":90000},today)

if __name__=="__main__":unittest.main()
