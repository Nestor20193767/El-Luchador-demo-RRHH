from calendar import monthrange
from datetime import date
from pathlib import Path
from contextlib import closing
import sqlite3
from tempfile import TemporaryDirectory
import unittest
import uuid

from app.labor_costs import calculate, provision_row
from app.provision_tracking import (
    CONCEPTS, accrued, cents, cycle_bounds, daily_target, reference_for, tracking_summary,
)
from app.provision_registry import Conflict, capture, read_tracking, register, reverse

TODAY = date(2026, 12, 22)
MONTH = date(2026, 12, 1)
BRANCHES = ("Entrada", "Ruta 26", "Colectora", "Savio")


def move(day, amount, kind="ahorro", id=None):
    return {"id": id or str(uuid.uuid4()), "fecha": day, "centavos": amount,
            "tipo": kind, "reversa_de": None}


def reference(amount):
    return {"centavos": amount, "trabajadores": 1, "con_base": 1, "sin_base": 0, "tasas": {}}


class TestProvisionMath(unittest.TestCase):
    def test_exact_cents_all_month_lengths(self):
        for year, month in ((2026, 2), (2028, 2), (2026, 4), (2026, 12)):
            days = monthrange(year, month)[1]
            for value in (0, 1, 7, 119, 100001):
                self.assertEqual(sum(daily_target(value, days, d) for d in range(1, days+1)), value)
                for d in range(days+1):
                    self.assertEqual(accrued(value, days, d), sum(daily_target(value, days, x) for x in range(1,d+1)))

    def test_carry_missing_and_excess(self):
        targets={"2026-12":{"centavos":12400}}
        result=tracking_summary("sac",MONTH,date(2026,12,3),targets,[])
        self.assertEqual(result["dias"][0]["meta"],400)
        self.assertEqual(result["dias"][1]["sugerido_inicio"],800)
        self.assertEqual(result["sugerido_restante"],1200)
        result=tracking_summary("sac",MONTH,date(2026,12,3),targets,[move("2026-12-02",1000)])
        self.assertEqual(result["dias"][1]["pendiente"],0)
        self.assertEqual(result["dias"][2]["sugerido_inicio"],200)
        self.assertEqual(result["sugerido_restante"],200)
        self.assertIsNone(result["dias"][3]["ahorro"])
        self.assertEqual(result["semanas"][0]["meta"],2400)

    def test_configured_deadline_funds_whole_month_before_month_end(self):
        target={"2026-12":{"centavos":18000,"fecha_limite":"2026-12-18"}}
        result=tracking_summary("sac",MONTH,date(2026,12,18),target,[])
        self.assertEqual(result["meta_mes_al_corte"],18000)
        self.assertEqual(result["sugerido_restante"],18000)
        self.assertEqual(result["dias"][17]["meta"],1000)
        self.assertEqual(result["dias"][18]["meta"],0)
        result=tracking_summary("sac",MONTH,date(2026,12,22),target,[])
        self.assertEqual(result["sugerido_restante"],18000)
        self.assertEqual(result["ciclo"]["meta_al_corte"],18000)

    def test_partial_funding_and_paid_not_double_counted(self):
        targets={"2026-12":{"centavos":12400}}
        moves=[move("2026-12-01",200),move("2026-12-02",600),move("2026-12-02",500,"pago")]
        result=tracking_summary("sac",MONTH,date(2026,12,2),targets,moves)
        self.assertEqual(result["meta_acumulada"],800)
        self.assertEqual(result["saldo_reserva"],300)
        self.assertEqual(result["pagos_acumulados"],500)
        self.assertEqual(result["pendiente"],0)
        result=tracking_summary("sac",MONTH,date(2026,12,2),targets,moves+[move("2026-12-02",100,"retiro")])
        self.assertEqual(result["saldo_reserva"],200)
        self.assertEqual(result["pendiente"],100)

    def test_cross_month_and_cycle_no_balance_reset(self):
        targets={"2026-12":{"centavos":12400},"2027-01":{"centavos":12400}}
        result=tracking_summary("sac",date(2027,1,1),date(2027,1,1),targets,[move("2026-12-01",12000)])
        self.assertEqual(result["sugerido_inicio"],800)
        self.assertEqual(result["ciclo"]["meta_al_corte"],400)
        self.assertEqual(result["meta_acumulada"],12800)
        self.assertEqual(result["saldo_reserva"],12000)

    def test_unknown_months_not_zero(self):
        old={"2026-10":{"centavos":3100}}
        result=tracking_summary("vacaciones_liquidez",MONTH,TODAY,old,[])
        self.assertEqual(result["meta_acumulada"],3100)
        self.assertIsNone(result["meta_mes"])
        self.assertIsNone(result["sugerido_restante"])
        self.assertEqual(result["meses_sin_objetivo"],["2026-11","2026-12"])
        self.assertEqual(result["ciclo"]["meses_sin_objetivo"],["2026-11","2026-12"])
        result=tracking_summary("sac",MONTH,TODAY,{},[move("2026-12-01",200)])
        self.assertIsNone(result["pendiente"])
        self.assertIsNone(result["meta_acumulada"])
        self.assertEqual(result["saldo_reserva"],200)

    def test_cycles_and_money(self):
        self.assertEqual(cycle_bounds("vacaciones_liquidez",date(2027,1,1)),(date(2026,10,1),date(2027,9,30)))
        self.assertEqual(cycle_bounds("sac",date(2026,6,30)),(date(2026,1,1),date(2026,6,30)))
        self.assertEqual(cycle_bounds("art",TODAY),(MONTH,date(2026,12,31)))
        self.assertEqual(cents("1.01",positive=True),101)
        for value in ("0","-2","1.001","NaN","Infinity","1000000000001",True,None):
            with self.subTest(value=value),self.assertRaises(ValueError):
                cents(value,positive=True)

    def test_projections_from_single_motor_no_double_count(self):
        cost=calculate(1200000,24,None,14)
        cost["empleador_calculo"]="Misión"
        row=provision_row({"id":"X","local":"Entrada","costo_laboral":cost},2026,12)
        self.assertEqual(reference_for([row],"sac",{})["centavos"],10000000)
        self.assertEqual(reference_for([row],"vacaciones_liquidez",{})["centavos"],5600000)
        self.assertIsNone(reference_for([row],"art",{})["centavos"])
        self.assertEqual(reference_for([row],"art",{})["sin_base"],1)
        self.assertIsNone(reference_for([],"sac",{})["centavos"])


class TestSQLiteRegistry(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path=Path(self.tmp.name)/"rrhh_local.db"
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TABLE empleados(id TEXT)")
            db.execute("INSERT INTO empleados VALUES ('existing')")

    def view(self, local="Entrada", concept="sac"):
        references={b:{c:reference(50000) for c in CONCEPTS} for b in BRANCHES}
        result=read_tracking(self.path,MONTH,TODAY,BRANCHES,references)
        return next(r for r in result["items"] if r["local"]==local and r["concepto"]==concept)

    def target(self, amount=12400, expected_version=0, expected_cents=None, local="Entrada", concept="sac"):
        return capture(self.path,local,concept,"2026-12",reference(amount),expected_version,
                       amount if expected_cents is None else expected_cents,"revisión" if expected_version else "",TODAY, "2026-12-31")

    def register(self, amount="4.00", day="2026-12-01", kind="ahorro", local="Entrada", concept="sac", id=None):
        return register(self.path,local,concept,{"id":id or str(uuid.uuid4()),"importe":amount,"fecha":day,
                                                "tipo":kind,"nota":"prueba"},TODAY)

    def test_database_not_recreated_and_no_fake_transactions(self):
        self.assertIsNone(self.view()["objetivo"])
        self.assertEqual(self.view()["saldo_reserva"],0)
        self.target()
        self.assertEqual(self.view()["objetivo"]["centavos"],12400)
        self.assertEqual(self.view()["referencia"]["centavos"],50000)
        self.assertEqual(self.view()["movimientos"],[])
        self.assertEqual(self.view()["sugerido_restante"],8800)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute("SELECT * FROM empleados").fetchall(),[("existing",)])
        with self.assertRaises(ValueError):
            read_tracking(self.path.parent/"no.db",MONTH,TODAY,BRANCHES,{})
        self.assertFalse((self.path.parent/"no.db").exists())

    def test_optimistic_versions_and_reference_change(self):
        self.target()
        with self.assertRaises(Conflict):
            self.target(50000,expected_version=0)
        with self.assertRaises(Conflict):
            self.target(50000,expected_version=1,expected_cents=12400)
        with self.assertRaises(Conflict):
            self.target(expected_version=1)
        self.target(50000,expected_version=1)
        self.assertEqual([r["centavos"] for r in self.view()["versiones"]],[12400,50000])
        self.assertEqual(self.view()["objetivo"]["version"],2)

    def test_isolation_retry_and_balance(self):
        self.target()
        self.target(local="Ruta 26")
        id=str(uuid.uuid4())
        self.register("4.00",id=id)
        self.assertTrue(self.register("4.00",id=id)["duplicado"])
        with self.assertRaises(Conflict):
            self.register("5.00",id=id)
        self.assertEqual(self.view()["saldo_reserva"],400)
        self.assertEqual(self.view("Ruta 26")["saldo_reserva"],0)
        self.assertEqual(self.view("Entrada","art")["saldo_reserva"],0)
        with self.assertRaises(ValueError):
            self.register("1","2026-12-01","pago",local="Ruta 26")
        with self.assertRaises(ValueError):
            self.register("1","2026-12-23")
        with self.assertRaises(ValueError):
            self.register("5","2026-12-01","pago")

    def test_reversal_preserves_history_and_checks_backdated_balance(self):
        deposit=self.register("10","2026-12-01")["id"]
        payment=self.register("8","2026-12-02","pago")["id"]
        reversal=str(uuid.uuid4())
        with self.assertRaises(ValueError):
            reverse(self.path,"Entrada","sac",deposit,{"id":reversal,"nota":"error"})
        self.assertEqual(self.view()["saldo_reserva"],200)
        reverse(self.path,"Entrada","sac",payment,{"id":str(uuid.uuid4()),"nota":"pago incorrecto"})
        self.assertEqual(self.view()["saldo_reserva"],1000)
        with self.assertRaises(ValueError):
            reverse(self.path,"Savio","sac",deposit,{"id":reversal,"nota":"error"})
        reverse(self.path,"Entrada","sac",deposit,{"id":reversal,"nota":"error"})
        self.assertEqual(self.view()["saldo_reserva"],0)
        self.assertEqual(len(self.view()["movimientos"]),4)
        self.assertTrue(reverse(self.path,"Entrada","sac",deposit,{"id":reversal,"nota":"error"})["duplicado"])
        with self.assertRaises(Conflict):
            reverse(self.path,"Entrada","sac",deposit,{"id":str(uuid.uuid4()),"nota":"otro"})

    def test_deadline_is_snapshotted_and_validated(self):
        capture(self.path,"Entrada","sac","2026-12",reference(18000),0,18000,"",TODAY)
        self.assertEqual(self.view()["objetivo"]["fecha_limite"],"2026-12-18")
        self.assertEqual(self.view()["meta_mes_al_corte"],18000)
        with self.assertRaises(ValueError):
            capture(self.path,"Entrada","sac","2026-12",reference(18000),1,18000,"error",TODAY,"2027-01-01")
        capture(self.path,"Entrada","sac","2026-12",reference(18000),1,18000,"fecha nueva",TODAY,"2026-12-24")
        self.assertEqual(self.view()["objetivo"]["fecha_limite"],"2026-12-24")
        self.assertEqual(self.view()["meta_mes_al_corte"],16500)

    def test_zero_target_valid_unknown_not_capturable(self):
        self.target(0)
        self.assertEqual(self.view()["meta_mes"],0)
        self.assertEqual(self.view()["pendiente"],0)
        with self.assertRaises(ValueError):
            self.target(None,local="Savio")


if __name__ == "__main__":
    unittest.main()
