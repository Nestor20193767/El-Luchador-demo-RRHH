"""Regression cases for roster, availability and approved overtime in the shared planner."""
import copy
import sqlite3
import tempfile
import unittest
import uuid
from contextlib import closing
from datetime import date,timedelta
from pathlib import Path
from app.planner_roster import roster_snapshot,fingerprint,unique_name_match
from app.planner_engine import build_plan
from app.auto_planner import weekly_proposal
from app.vacation_planner import coverage_index
from app.overtime_planning import connect,entries,insert_request,decide


D=date(2027,1,4)
DATES=[D+timedelta(days=i) for i in range(7)]
RULE={"Entrada":{"razon_social":"Misión","apertura_lun_sab":"08:00","cierre_lun_sab":"20:30",
                 "domingo_inicio":"08:00","domingo_fin":"13:00","minimos_area":{"Cajas":1}},
      "Savio":{"razon_social":"Misión","minimos_area":{"Cajas":1}}}
def emp(eid="E1",**kw):
    return {"id":eid,"nombre":"Persona "+eid,"local":"Entrada","razon_social":"Misión","unidad_negocio":"Cajas",
            "rol":"Cajas","estado_validacion":"Validado","estado_laboral":"Activo","fecha_ingreso":"2022-01-01",**kw}

def state(emps,confirmed=True):
    return {"planner_templates":{e["id"]:[{"turno":"08:00-15:00" if i<5 else "Descanso","confirmado":confirmed} for i in range(7)] for e in emps}}
def extra(eid="E1",a=900,b=1215,status="Aprobada",id=1,**kw):
    return {"id":id,"employee_id":eid,"fecha":D.isoformat(),"estado":status,"inicio":a,"fin":b,
            "local":"Entrada","razon_social":"Misión","unidad_negocio":"Cajas",**kw}
def leave(eid="E1",status="Aprobada",start=None,end=None):
    return {"employee_id":eid,"inicio":start or D.isoformat(),"fin":end or D.isoformat(),"tipo":"Vacaciones LCT","estado":status}
def run(emps,st,dates=None,**kw):
    return build_plan(emps,dates or [D],RULE,st,lambda e,d:"08:00-15:00",lambda u,r,a:u==a,**kw)
def slot(p,m,day=D,branch="Entrada"):
    return next(c for c in p["coverage"] if c["fecha"]==day.isoformat() and c["local"]==branch and c["inicio"]<=m<c["fin"])
def proposal(emps,st,**kw):
    return weekly_proposal(emps,DATES,RULE,st,"Entrada",{"Cajas":[1]*7},lambda e,d:"08:00-15:00",lambda u,r,a:u==a,**kw)

class RosterIntegration(unittest.TestCase):
    def test_no_partial_names_or_ambiguous_seeds(self):
        records={"ana lopez":1,"ana ruiz":2,"maria lopez":3}
        self.assertIsNone(unique_name_match("",records))
        self.assertIsNone(unique_name_match("Lopez",records))
        self.assertIsNone(unique_name_match("Ana Lopezada",records))
        self.assertEqual(unique_name_match("Ana María López",records),1)
        self.assertIsNone(unique_name_match("Ana López Ruiz",records))
    def test_current_name_and_pending_identity(self):
        workers=[emp(nombre_oficial="Nombre de ficha desactualizada"),emp("E2",estado_validacion="Pendiente")]
        st=state(workers)
        p=run(workers,st)
        self.assertEqual(slot(p,480)["nombres"],["Persona E1"])
        self.assertFalse(next(s for s in p["shifts"] if s["employee_id"]=="E2")["identificado"])
        self.assertFalse(any(r["employee_id"]=="E2" for r in proposal(workers,st)["assignments"].values()))
    def test_duplicate_ids_documents_and_invalid_entity(self):
        workers=[emp("X"),emp("X",nombre="Otra persona"),emp("A",dni="12.345.678"),emp("B",cuil="20-12345678-3"),emp("C",razon_social="Otra")]
        p=run(workers,state(workers))
        self.assertEqual(p["shifts"],[])
        self.assertTrue(all(r["estado"]=="bloqueado" for r in p["roster"]))
        self.assertEqual(slot(p,480)["proyectados"],0)
    def test_confirm_exclude_and_stale_decision(self):
        e=emp(estado_validacion="Pendiente de datos")
        st=state([e])
        st["planner_roster_decisions"]={"E1":{"action":"confirmar","fingerprint":fingerprint(e)}}
        self.assertEqual(slot(run([e],st),480)["confirmados"],1)
        st["planner_roster_decisions"]["E1"]["action"]="excluir"
        self.assertEqual(run([e],st)["shifts"],[])
        changed={**e,"nombre":"Persona nueva","estado_validacion":"Validado"}
        self.assertEqual(roster_snapshot([changed],RULE,st)["E1"]["estado"],"pendiente")
    def test_provisional_and_absent_id_never_proposed(self):
        e=emp("X",planner_provisional=True)
        st=state([e],False)
        st["planner_assignments"]={D.isoformat()+"|DELETED":{"turno":"08:00-15:00","confirmado":True}}
        self.assertEqual(proposal([e],st)["assignments"],{})
        self.assertEqual(run([e],st)["shifts"],[])

class AvailabilityIntegration(unittest.TestCase):
    def test_approved_cross_year_dates_inclusive(self):
        e=emp()
        st=state([e]);st["vacations"]=[leave(start="2026-12-30",end="2027-01-04")]
        ds=[date(2026,12,30),D,D+timedelta(days=1)]
        p=run([e],st,ds)
        self.assertEqual([s["tipo"] for s in p["shifts"]],["vacaciones","vacaciones","laboral"])
        self.assertEqual(slot(p,480)["confirmados"],0)
        self.assertEqual(slot(p,480,D+timedelta(days=1))["confirmados"],1)
    def test_pending_from_both_sources_and_rejection(self):
        workers=[emp(),emp("E2")]
        st=state(workers)
        st["vacations"]=[leave(status="Pendiente")]
        st["employee_requests"]=[{"employee_id":"E2","fecha":D.isoformat(),"estado":"Pendiente","tipo":"Vacaciones LCT"}]
        old=copy.deepcopy(st);p=run(workers,st)
        self.assertEqual(slot(p,480)["confirmados"],0)
        self.assertTrue(all(s["solicitud_pendiente"] for s in p["shifts"]))
        self.assertEqual(st,old)
        self.assertEqual(slot(run(workers,st,include_pending=False),480)["confirmados"],2)
        st["vacations"][0]["estado"]="Rechazada"
        st["employee_requests"][0]["estado"]="Rechazada"
        self.assertEqual(slot(run(workers,st),480)["confirmados"],2)
    def test_approved_priority_over_pending_and_saved_assignment(self):
        e=emp();st=state([e])
        st["vacations"]=[leave(status="Pendiente"),leave()]
        st["planner_assignments"]={D.isoformat()+"|E1":{"turno":"08:00-15:00","confirmado":True}}
        p=run([e],st)
        self.assertFalse(p["shifts"][0]["solicitud_pendiente"])
        self.assertFalse(p["shifts"][0]["confirmado"])
        self.assertEqual(p["shifts"][0]["intervalos"],[])
        self.assertEqual(slot(p,480)["proyectados"],0)
    def test_approved_holiday_request_beats_stale_assignment(self):
        e=emp();st=state([e]);st["employee_requests"]=[{"employee_id":"E1","fecha":D.isoformat(),"estado":"Aprobada","tipo":"Solicitud de Feriado"}]
        st["planner_assignments"]={D.isoformat()+"|E1":{"turno":"08:00-15:00","confirmado":True}}
        self.assertEqual(slot(run([e],st),480)["confirmados"],0)
    def test_automatic_proposal_respects_pending(self):
        e=emp();st=state([e],False);st["vacations"]=[leave(status="Pendiente")]
        result=proposal([e],st)
        self.assertNotIn(D.isoformat()+"|E1",result["assignments"])
        self.assertEqual(slot(result["plan"],480)["proyectados"],0)

class ExtraIntegration(unittest.TestCase):
    def test_exact_slot_approved_only_regular_unchanged(self):
        e=emp();st=state([e]);st["_planner_approved_overtime"]=[extra(a=915,b=1007),extra(a=1007,b=1110,status="Pendiente",id=2),extra(a=1110,b=1200,status="Rechazada",id=3)]
        original=copy.deepcopy(st);p=run([e],st)
        self.assertEqual(p["shifts"][0]["intervalos"],[[480,900]])
        self.assertEqual(p["shifts"][0]["intervalos_extra_aprobados"],[[915,1007]])
        self.assertEqual(slot(p,900)["confirmados"],0)
        self.assertEqual(slot(p,915)["nombres_extra"],["Persona E1"])
        self.assertEqual(slot(p,1006)["confirmados"],1)
        self.assertEqual(slot(p,1007)["confirmados"],0)
        self.assertEqual(st,original)
    def test_overlapping_and_legacy_extra_never_double_count(self):
        e=emp();st=state([e]);st["_planner_approved_overtime"]=[extra(),extra(a=1000,b=1100,id=2),extra(a=800,b=920,id=3),extra(a=None,b=None,id=4),extra(eid="DELETED",id=5)]
        p=run([e],st)
        self.assertEqual(slot(p,1000)["confirmados"],1)
        self.assertEqual({r["id"] for r in p["extras_conflictos"]},{2,3,4,5})
    def test_conflict_with_approved_or_pending_leave_or_absence(self):
        e=emp()
        for additions in ({"vacations":[leave()]},{"vacations":[leave(status="Pendiente")]},{"planner_absences":{D.isoformat()+"|E1":{"jornada_completa":True,"tipo":"Ausencia"}}}):
            st={**state([e]),**additions,"_planner_approved_overtime":[extra()]}
            p=run([e],st)
            self.assertEqual(slot(p,930)["confirmados"],0)
            self.assertEqual(p["extras_conflictos"][0]["id"],1)
    def test_unconfirmed_base_and_wrong_branch_excluded(self):
        e=emp();st=state([e],False);st["_planner_approved_overtime"]=[extra()]
        self.assertEqual(slot(run([e],st),930)["confirmados"],0)
        st=state([e]);st["_planner_approved_overtime"]=[extra(local="Savio")]
        self.assertEqual(slot(run([e],st),930)["confirmados"],0)
    def test_extra_counts_in_proposal_and_vacation_impact(self):
        e=emp();st=state([e]);st["_planner_approved_overtime"]=[extra(a=900,b=1007)]
        self.assertEqual(slot(proposal([e],st)["plan"],950)["confirmados"],1)
        groups,contributions,_,blocked,_,_=coverage_index([e],[D],RULE,st,lambda e,d:"08:00-15:00",lambda u,r,a:u==a,lambda e:None)
        self.assertIn(("E1",D),blocked)
        self.assertTrue(any(s["inicio"]==990 and s["fin"]==1007 and s["confirmados"]==1 for s in groups[("Entrada",D)]))
        self.assertTrue(any(s["inicio"]==990 for s,_ in contributions[("E1",D)]))
    def test_closed_day_excludes_extra(self):
        e=emp();st=state([e]);st["_planner_approved_overtime"]=[extra()]
        st["planner_day_configs"]={D.isoformat()+"|Entrada":{"mode":"cerrado"}}
        p=run([e],st)
        self.assertFalse(any(c["local"]=="Entrada" for c in p["coverage"]))
        self.assertEqual(len(p["extras_conflictos"]),1)
    def test_sqlite_end_to_end_pending_then_approved(self):
        # Use the production side table and real ledger transitions with a temporary DB.
        e=emp();st=state([e])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"test.db"
            with closing(sqlite3.connect(path)) as db, db:
                db.execute("""CREATE TABLE horas_extra(id INTEGER PRIMARY KEY,employee_id TEXT,nombre TEXT,razon_social TEXT,local TEXT,unidad_negocio TEXT,fecha TEXT,mes TEXT,horas REAL,recargo_pct INTEGER,valor_hora_base REAL,valor_hora_extra REAL,costo_total_ars REAL,justificacion TEXT,estado TEXT,creado_en TEXT)""")
            review={"puede_solicitar":True,"puede_aprobar":True,"local":"Entrada","alertas":[]}
            with connect(path,write=True) as db:
                oid=insert_request(db,str(uuid.uuid4()),e,D,900,1200,"Refuerzo","Solicitante",review,50,100)
            with connect(path) as db:st["_planner_approved_overtime"]=entries(db)
            self.assertEqual(slot(run([e],st),930)["confirmados"],0)
            with connect(path,write=True) as db:decide(db,oid,"Aprobada","Revisor","OK",True,review)
            with connect(path) as db:st["_planner_approved_overtime"]=entries(db)
            self.assertEqual(slot(run([e],st),930)["confirmados"],1)
            st["vacations"]=[leave()]
            self.assertEqual(slot(run([e],st),930)["confirmados"],0)
            with connect(path) as db:self.assertEqual(entries(db)[0]["estado"],"Aprobada")

if __name__=="__main__": unittest.main()
