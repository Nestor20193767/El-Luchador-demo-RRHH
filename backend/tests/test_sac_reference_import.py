import csv
import json
import sqlite3
import tempfile
import unittest
from contextlib import closing, redirect_stdout
from io import StringIO
from pathlib import Path
from app.sac_reference_import import plan_import, read_reference_csv
from app.sac_budget import monthly_sac_budget
from app.payroll_calendar import configured_payment_rules
from jobs.import_sac_reference import run


class ReferenceSQLTest(unittest.TestCase):
    def test_preview_apply_persist_reopen_without_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            path=root/"rrhh_local.db"
            csv_path=root/"reference.csv"
            state={"employee_overrides":{"S1-E01":{"mensual_ars":2_000_000,"nombre_oficial":"Ejemplo Prueba","salario_bruto_recibo_ars":800_000}},
                   "vacations":[{"id":"VAC-1","estado":"Aprobada"}],
                   "sac_monthly_history":{"S1-E01":{"2026-12":{"ordinario_ars":1,"extras_ars":0,"cerrado":True}}},
                   "advances":[{"id":"ADV-1"}]}
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("CREATE TABLE empleados (id TEXT PRIMARY KEY,nombre TEXT,dni TEXT,local TEXT,estado_laboral TEXT)")
                db.execute("INSERT INTO empleados VALUES (?,?,?,?,?)",("S1-E01","Ejemplo Prueba","12345678","Entrada","Activo"))
                db.execute("CREATE TABLE estado_operativo (clave TEXT PRIMARY KEY,payload_json TEXT,actualizado_en TEXT)")
                db.execute("INSERT INTO estado_operativo VALUES (?,?,?)",("rrhh_runtime",json.dumps(state),""))
            (root/"runtime_state.json").write_text(json.dumps(state),encoding="utf-8")
            header=[""]*33
            header[24:28]=["Semanal","Salario mensual Calculo","Aguinaldo junio","Aguinaldo diciembre"]
            row=[""]*33;row[1:4]=["Sucursal 1","Entrada","Empleado 1"]
            row[6:8]=["Ejemplo","Prueba"];row[9]="12345678"
            row[24:28]=["$ 500.000,00","2.000.000","1.000.000","950.000"]
            row[30]="461.538,46"
            with csv_path.open("w",newline="",encoding="utf-8-sig") as f:csv.writer(f).writerows([[""]*33,header,row])
            def load():
                with closing(sqlite3.connect(path)) as db, db:return json.loads(db.execute("SELECT payload_json FROM estado_operativo WHERE clave='rrhh_runtime'").fetchone()[0])
            with redirect_stdout(StringIO()):
                run(path,csv_path,False)
            self.assertEqual(load(),state)
            with redirect_stdout(StringIO()):
                run(path,csv_path,True)
                saved=load()
                repeat,_=run(path,csv_path,True)
            self.assertFalse(repeat)
            self.assertEqual(saved,load())
            self.assertEqual(saved,json.loads((root/"runtime_state.json").read_text(encoding="utf-8")))
            self.assertTrue(list(root.glob("private_sac_referencia_backup_*.db")))
            csv_path.unlink()
            ov=saved["employee_overrides"]["S1-E01"]
            self.assertEqual(ov["semanal_ars"],500_000)
            self.assertEqual(ov["mensual_ars"],2_000_000)
            self.assertEqual(ov["salario_bruto_recibo_ars"],800_000)
            self.assertEqual(ov["aguinaldo_diciembre"],950_000)
            self.assertEqual(saved["vacations"],state["vacations"])
            self.assertEqual(saved["sac_monthly_history"],state["sac_monthly_history"])
            self.assertEqual(saved["advances"],state["advances"])
            b=monthly_sac_budget({**ov,"local":"Entrada"},2027,1,configured_payment_rules())
            self.assertEqual(b["fijo_ars"],1_000_000)
            self.assertEqual(b["dinamico_ars"],1_250_000)
            self.assertTrue(b["fuente_fijo"].startswith("SQL"))

    def test_conflict_manual_edit_preserved(self):
        from decimal import Decimal
        rows=[{"id":"S1-E01","nombre":"Ejemplo Prueba","dni":"12345678","local":"Entrada"}]
        refs={"S1-E01":{"local":"entrada","nombre":"ejemplo prueba","dni":"12345678",
                        "semanal_excel_ars":Decimal("500000"),"aguinaldo_junio":Decimal("1000000"),"aguinaldo_diciembre":None}}
        state={"employee_overrides":{"S1-E01":{"semanal_ars":520000}}}
        changes,reviews,_=plan_import(rows,state,refs)
        self.assertNotIn("semanal_ars",changes["S1-E01"])
        self.assertEqual(changes["S1-E01"]["aguinaldo_junio"],1000000)
        self.assertTrue(reviews)
        self.assertEqual(state["employee_overrides"]["S1-E01"]["semanal_ars"],520000)
