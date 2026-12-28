import sqlite3
import tempfile
import unittest
import uuid
from datetime import date,timedelta
from pathlib import Path

from app.overtime_planning import connect, entries, evaluate, parse_interval, insert_request, decide, planned_id, has_metadata

DAY=date(2027,1,4)
EMP={"id":"test-worker","nombre":"Trabajador de prueba","local":"Entrada","razon_social":"Misión","unidad_negocio":"Cajas"}
def shifts(next_start=480):
    result=[]
    for offset in range(-1,8):
        d=DAY+timedelta(days=offset)
        work=0<=offset<=4
        result.append({"fecha":d.isoformat(),"tipo":"laboral" if work else "descanso","confirmado":True,"identificado":True,
                       "intervalos":[[next_start if offset==1 else 480,900]] if work else [],"turno":"Habitual","local":"Entrada"})
    return result
def check(a=900,b=1200,plan=None,records=(),emp=EMP,exclude_id=None):
    return evaluate(emp,DAY,a,b,plan or shifts(),records,exclude_id=exclude_id)
def codes(r):return {a["codigo"] for a in r["alertas"]}

class TestOvertimePlan(unittest.TestCase):
    def test_interval(self):
        self.assertEqual(parse_interval("15:00","20:00"),(900,1200))
        self.assertEqual(parse_interval("23:30","24:00"),(1410,1440))
        for a,b in [("15:60","20:00"),("20:00","15:00"),("24:00","24:01"),("8:00","09:00")]:
            with self.assertRaises(ValueError):parse_interval(a,b)

    def test_extension(self):
        r=check()
        self.assertEqual((r["horas_habituales"],r["horas_extra"],r["horas_totales_dia"]),(7,5,12))
        self.assertEqual(r["descanso_siguiente_min"],720)
        self.assertTrue(r["puede_aprobar"])
        self.assertIn("referencia_diaria",codes(r))

    def test_rest_block(self):
        r=check(plan=shifts(420))
        self.assertEqual(r["descanso_siguiente_min"],660)
        self.assertFalse(r["puede_aprobar"])
        self.assertTrue(r["puede_solicitar"])
        self.assertIn("descanso_siguiente",codes(r))

    def test_overlap(self):
        r=check(840,960)
        self.assertFalse(r["puede_solicitar"])
        self.assertIn("solapa_jornada",codes(r))
        r=check(records=[{"id":1,"fecha":DAY.isoformat(),"estado":"Pendiente","inicio":1000,"fin":1100,"horas":1.67}])
        self.assertIn("solapa_extra",codes(r))
        self.assertFalse(r["puede_solicitar"])

    def test_excludes_self_and_counts_adjacent(self):
        records=[{"id":1,"fecha":DAY.isoformat(),"estado":"Pendiente","inicio":900,"fin":1200,"horas":5},
                 {"id":2,"fecha":(DAY+timedelta(days=1)).isoformat(),"estado":"Aprobada","inicio":420,"fin":480,"horas":1}]
        r=check(records=records,exclude_id=1)
        self.assertNotIn("solapa_extra",codes(r))
        self.assertIn("descanso_siguiente",codes(r))

    def test_unconfirmed(self):
        plan=shifts();plan[1]["confirmado"]=False;plan[2]["confirmado"]=False
        r=check(plan=plan)
        self.assertFalse(r["puede_aprobar"])
        self.assertIn("jornada_no_confirmada",codes(r))
        self.assertIn("descanso_no_validado_1",codes(r))

    def test_vacation_and_unavailable(self):
        plan=shifts();plan[1].update(tipo="vacaciones",intervalos=[])
        self.assertFalse(check(plan=plan)["puede_solicitar"])
        self.assertFalse(check(emp={**EMP,"disponible_horas_extra":"No"})["puede_solicitar"])
        self.assertFalse(check(emp={**EMP,"planner_provisional":True})["puede_solicitar"])

    def test_legacy_and_accumulated(self):
        records=[{"id":1,"fecha":"2027-01-01","estado":"Aprobada","inicio":None,"fin":None,"horas":29},
                 {"id":2,"fecha":DAY.isoformat(),"estado":"Aprobada","inicio":None,"fin":None,"horas":2}]
        r=check(records=records)
        self.assertFalse(r["puede_solicitar"])
        self.assertIn("referencia_mensual",codes(r))

class TestLocalStorage(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.path=Path(self.temp.name)/"test.db"
        db=sqlite3.connect(self.path)
        db.execute("""CREATE TABLE horas_extra(id INTEGER PRIMARY KEY AUTOINCREMENT,employee_id TEXT,nombre TEXT,razon_social TEXT,local TEXT,unidad_negocio TEXT,fecha TEXT,mes TEXT,horas REAL,recargo_pct INTEGER,valor_hora_base REAL,valor_hora_extra REAL,costo_total_ars REAL,justificacion TEXT,estado TEXT,creado_en TEXT)""")
        db.commit();db.close()
    def tearDown(self):self.temp.cleanup()
    def create(self,db,request_id=None):
        return insert_request(db,request_id or str(uuid.uuid4()),EMP,DAY,900,1200,"Refuerzo","Solicitante",check(),50,1000)
    def test_create_and_approve(self):
        with connect(self.path) as db:
            self.assertFalse(has_metadata(db));self.assertEqual(entries(db),[])
        with connect(self.path,write=True) as db:
            request_id=str(uuid.uuid4());i=self.create(db,request_id)
            self.assertEqual(self.create(db,request_id),i)
            self.assertTrue(planned_id(db,i))
            self.assertEqual(len(entries(db)),1)
            row=entries(db)[0]
            self.assertEqual(row["estado"],"Pendiente")
            self.assertEqual(row["costo_total_ars"],7500)
            with self.assertRaises(ValueError):decide(db,i,"Aprobada","Revisor","OK",False,check())
            decide(db,i,"Aprobada","Revisor","Validado",True,check())
        with connect(self.path) as db:
            row=entries(db)[0]
            self.assertEqual(row["estado"],"Aprobada")
            self.assertEqual(row["revisor"],"Revisor")
            self.assertEqual(row["horas"],5)
    def test_blocked_decision_and_rejection(self):
        with connect(self.path,write=True) as db:
            i=self.create(db)
            with self.assertRaises(ValueError):decide(db,i,"Aprobada","Revisor","No",True,check(plan=shifts(420)))
            decide(db,i,"Rechazada","Revisor","Descanso insuficiente",False)
            with self.assertRaises(ValueError):decide(db,i,"Aprobada","Revisor","No",True,check())
            self.assertEqual(entries(db)[0]["estado"],"Rechazada")
    def test_legacy(self):
        with connect(self.path,write=True) as db:
            db.execute("INSERT INTO horas_extra(employee_id,fecha,horas,estado,justificacion) VALUES(?,?,?,?,?)",("test-worker",DAY.isoformat(),2,"Pendiente","Anterior"))
            r=entries(db)[0]
            self.assertIsNone(r["inicio"])
            self.assertFalse(planned_id(db,r["id"]))
            with self.assertRaises(ValueError):decide(db,r["id"],"Aprobada","Revisor","OK",True,check())
            decide(db,r["id"],"Rechazada","Revisor","Falta intervalo",False)
            self.assertIn("Falta intervalo",entries(db)[0]["justificacion"])
    def test_rollback_and_no_database_created(self):
        with self.assertRaises(RuntimeError):
            with connect(self.path,write=True) as db:
                self.create(db);raise RuntimeError("rollback")
        with connect(self.path) as db:self.assertEqual(entries(db),[])
        with self.assertRaises(ValueError):
            with connect(self.path.with_name("absent.db"),write=True):pass
        self.assertFalse(self.path.with_name("absent.db").exists())

if __name__=="__main__":unittest.main()
