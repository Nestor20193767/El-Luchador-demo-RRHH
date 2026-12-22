import unittest
from copy import deepcopy
from datetime import date,timedelta
from app.auto_planner import weekly_proposal, duration, workdays
from app.planner_engine import build_plan, coverage_area, minimums_for_day

START=date(2027,1,4)
DAYS=[START+timedelta(days=i) for i in range(7)]
ISO=[d.isoformat() for d in DAYS]
RULES={"A":{"razon_social":"R","apertura_lun_sab":"07:30","cierre_lun_sab":"20:30",
            "domingo_inicio":"07:30","domingo_fin":"13:30","minimos_area":{"Cajas / Facturación":1}},
       "B":{"razon_social":"S","apertura_lun_sab":"07:30","cierre_lun_sab":"20:30",
            "domingo_inicio":"07:30","domingo_fin":"13:30","minimos_area":{"Cajas / Facturación":1}}}
AREA="Cajas / Facturación"
MATCH=lambda u,r,a:u==a or r==a
def worker(eid,branch="A",**kw):
    return {"id":eid,"nombre":eid,"local":branch,"razon_social":RULES[branch]["razon_social"],
            "unidad_negocio":AREA,"rol":"Cajera","estado_validacion":"Validado",**kw}
def state_for(emps):
    return {"planner_templates":{e["id"]:[{"turno":"Mañana (07:30-15:30)","confirmado":False}]*7 for e in emps}}
def run(emps,state,minima=None,**kw):
    return weekly_proposal(emps,DAYS,RULES,state,"A",minima or {AREA:[1]*7},lambda e,d:"",MATCH,**kw)
class AutomaticPlannerTests(unittest.TestCase):
    def test_fill_morning_and_evening_and_caps(self):
        emps=[worker("A"+str(i)) for i in range(3)]
        state=state_for(emps);old=deepcopy(state)
        out=run(emps,state)
        self.assertEqual(state,old)
        self.assertLess(sum(r["deficit_minutos"] for r in out["despues"]),sum(r["deficit_minutos"] for r in out["antes"]))
        for e in emps:
            shifts=[s for s in out["plan"]["shifts"] if s["employee_id"]==e["id"] and s["tipo"]=="laboral"]
            self.assertLessEqual(len(shifts),6)
            self.assertLessEqual(sum(duration(s["intervalos"]) for s in shifts),2880)
            self.assertTrue(all(duration(s["intervalos"])<=480 for s in shifts))
            for a,b in zip(shifts,shifts[1:]):
                if (date.fromisoformat(b["fecha"])-date.fromisoformat(a["fecha"])).days==1:
                    self.assertGreaterEqual(1440+b["intervalos"][0][0]-a["intervalos"][-1][1],720)
        self.assertEqual(run(emps,state)["assignments"],out["assignments"])
    def test_unavailability_and_fixed_franco_and_manual(self):
        emps=[worker("A1",franco_fijo="Martes"),worker("A2"),worker("A3"),worker("B1","B"),worker("P",planner_provisional=True)]
        state=state_for(emps)
        state["vacations"]=[{"employee_id":"A1","inicio":ISO[0],"fin":ISO[0],"tipo":"Vacaciones LCT","estado":"Aprobada"},
                            {"employee_id":"A2","inicio":ISO[2],"fin":ISO[2],"tipo":"Vacaciones LCT","estado":"Pendiente"}]
        state["planner_absences"]={ISO[3]+"|A1":{"employee_id":"A1","fecha":ISO[3],"tipo":"ART","jornada_completa":True},
                                   ISO[4]+"|A2":{"employee_id":"A2","fecha":ISO[4],"tipo":"Enfermedad","jornada_completa":False}}
        state["planner_assignments"]={ISO[0]+"|A3":{"employee_id":"A3","fecha":ISO[0],"turno":"Tarde (12:30-20:30)","confirmado":True}}
        out=run(emps,state)
        proposals=out["assignments"]
        blocked=[ISO[0]+"|A1",ISO[2]+"|A2",ISO[3]+"|A1",ISO[4]+"|A2",ISO[0]+"|A3"]
        self.assertFalse(any(k in proposals for k in blocked))
        self.assertFalse(any(k.endswith("|P") or k.endswith("|B1") for k in proposals))
        self.assertEqual(proposals[ISO[1]+"|A1"]["turno"],"Descanso (franco fijo)")
        shifts={(s["employee_id"],s["fecha"]):s for s in out["plan"]["shifts"]}
        self.assertTrue(shifts["A2",ISO[2]]["solicitud_pendiente"])
        self.assertTrue(shifts["A3",ISO[0]]["confirmado"])
        self.assertEqual(shifts["A1",ISO[3]]["tipo"],"ausencia")
        self.assertFalse(any("A2" in c["simulados"] or "A2" in c["nombres"] for c in out["plan"]["coverage"] if c["fecha"]==ISO[4] and c["local"]=="A"))
        self.assertFalse(any(k.endswith("|B1") for k in proposals))
    def test_impossible_deficit_and_minimum_week(self):
        emps=[worker("A1")]
        st=state_for(emps)
        out=run(emps,st,{AREA:[4,4,4,4,4,4,0]})
        self.assertGreater(sum(r["deficit_minutos"] for r in out["despues"]),0)
        self.assertFalse(any(r["fecha"]==ISO[-1] for r in out["despues"]))
        saved={**st,"planner_week_requirements":{ISO[0]+"|A":{AREA:[4,4,4,4,4,4,0]}}}
        self.assertEqual(minimums_for_day(RULES,saved,"A",DAYS[-1])[AREA],0)
        self.assertEqual(minimums_for_day(RULES,saved,"A",DAYS[-1]+timedelta(days=1))[AREA],1)
    def test_role_not_counted_twice(self):
        req={"Carnicería":2,"Cortadores":1}
        self.assertEqual(coverage_area("Carnicería","Cortador",req,MATCH),"Cortadores")
        self.assertEqual(coverage_area("Carnicería","Cortador",{"Carnicería":2,"Cortadores":0},MATCH),"Carnicería")
        self.assertIsNone(coverage_area("","Cortador",req,MATCH))
    def test_past_and_adjacent_protected(self):
        emps=[worker("A1")]
        st=state_for(emps)
        prev=(START-timedelta(days=1)).isoformat()
        st["planner_assignments"]={prev+"|A1":{"employee_id":"A1","fecha":prev,"turno":"Tarde (12:30-20:30)","confirmado":True}}
        out=run(emps,st,not_before=DAYS[1])
        self.assertNotIn(ISO[0]+"|A1",out["assignments"])
        self.assertIn(0,workdays("Lunes a sábado"));self.assertIn(5,workdays("Lunes a sábado"));self.assertNotIn(6,workdays("Lunes a sábado"))

    def test_status_and_future_hire_not_available(self):
        emps=[worker("A1",estado_laboral="Licencia"),worker("A2",fecha_ingreso="2027-02-01"),worker("A3")]
        st=state_for(emps)
        out=run(emps,st)
        self.assertFalse(any(k.endswith("|A1") or k.endswith("|A2") for k in out["assignments"]))
        status={s["employee_id"]:s["tipo"] for s in out["plan"]["shifts"] if s["fecha"]==ISO[0]}
        self.assertEqual(status["A1"],"licencia");self.assertEqual(status["A2"],"pendiente")
