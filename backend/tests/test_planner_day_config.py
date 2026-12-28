import copy
import unittest
from datetime import date,timedelta

from app.planner_day_config import (holiday_events, national_calendar, normalize_config, merge_configs,
                                    with_configs, day_config, configured_window, clip_ranges)
from app.planner_engine import build_plan, minimums_for_day, operating_window
from app.auto_planner import weekly_proposal

START=date(2026,12,28)
DAYS=[START+timedelta(days=i) for i in range(7)]
JAN1=date(2027,1,1)
RULES={b:{"razon_social":"R","apertura_lun_sab":"08:00","cierre_lun_sab":"17:00",
          "domingo_inicio":"08:00","domingo_fin":"13:00","minimos_area":{"Cajas":1}}
       for b in ("A","B")}
def employee(eid,branch):
    return {"id":eid,"nombre":eid,"local":branch,"razon_social":"R","unidad_negocio":"Cajas","rol":"Cajas",
            "estado_validacion":"Validado"}
EMPS=[employee("A1","A"),employee("B1","B")]
def state(confirmed=True):
    return {"planner_templates":{e["id"]:[{"turno":"Completo (08:00-16:00)","confirmado":confirmed}]*7 for e in EMPS}}
def base(emp,d):return ""
def matches(unit,role,area):return unit==area
def configure(st,branch,day,mode,desde="",hasta=""):
    return with_configs(st,branch,{day.isoformat():normalize_config({"mode":mode,"desde":desde,"hasta":hasta})})
def get(p,eid,d):
    return next(s for s in p["shifts"] if s["employee_id"]==eid and s["fecha"]==d.isoformat())

class OfficialCalendarTests(unittest.TestCase):
    def test_next_week_and_across_year(self):
        self.assertEqual(holiday_events(JAN1)[0]["nombre"],"Año Nuevo")
        self.assertEqual(holiday_events(date(2026,12,31)),[])
        self.assertEqual(holiday_events(date(2027,1,2)),[])
    def test_movable_and_easter(self):
        self.assertTrue(holiday_events(date(2027,2,8)))
        self.assertTrue(holiday_events(date(2027,2,9)))
        self.assertEqual(holiday_events(date(2027,3,25))[0]["tipo"],"no_laborable")
        self.assertEqual(holiday_events(date(2027,3,26))[0]["tipo"],"feriado")
        for day in (date(2027,6,21),date(2027,8,16),date(2027,10,11)):
            self.assertEqual(holiday_events(day)[0]["tipo"],"feriado")
        self.assertEqual(holiday_events(date(2027,6,17)),[])
    def test_special_dates_and_not_speculative(self):
        self.assertEqual(holiday_events(date(2026,12,7))[0]["tipo"],"turistico")
        self.assertEqual(holiday_events(date(2026,11,9))[0]["tipo"],"feriado")
        self.assertFalse(any(e["tipo"]=="turistico" for events in national_calendar(2027).values() for e in events))
        self.assertTrue(holiday_events(date(2027,11,20))[0]["traslado_pendiente"])
    def test_double_event(self):
        self.assertEqual({e["tipo"] for e in holiday_events(date(2026,4,2))},{"feriado","no_laborable"})

class ConfigTests(unittest.TestCase):
    def test_validate(self):
        for v in ({"mode":"bad"},{"mode":"medio_dia","desde":"08:00","hasta":"07:30"},{"mode":"medio_dia","desde":"99:00","hasta":"24:00"}):
            with self.assertRaises(ValueError):normalize_config(v)
        c=normalize_config({"mode":"medio_dia","desde":"08:15","hasta":"13:45","nota":"  nota "})
        self.assertEqual(c["nota"],"nota")
        self.assertEqual(configured_window(c,(480,1020)),(495,825))
        self.assertEqual(clip_ranges([[480,720],[780,960]],(495,825)),[[495,720],[780,825]])
    def test_persistence_scope_and_history(self):
        st=configure(state(),"B",JAN1,"alta_demanda")
        cfg=merge_configs(st,"A",DAYS,{JAN1.isoformat():{"mode":"cerrado"}},not_before=START)
        new=with_configs(st,"A",cfg)
        self.assertEqual(day_config(new,"A",JAN1)["mode"],"cerrado")
        self.assertEqual(day_config(new,"B",JAN1)["mode"],"alta_demanda")
        self.assertFalse(day_config(st,"A",JAN1)["configurado"])
        self.assertEqual(merge_configs(new,"A",DAYS,{},not_before=START),cfg)
        with self.assertRaises(ValueError):merge_configs(st,"A",DAYS,{"2027-01-04":{"mode":"cerrado"}})
        with self.assertRaises(ValueError):merge_configs(st,"A",DAYS,{START.isoformat():{"mode":"cerrado"}},not_before=JAN1)
    def test_independent_modes(self):
        st=configure(state(),"A",DAYS[1],"alta_demanda")
        st=configure(st,"A",DAYS[2],"medio_dia","09:00","13:00")
        st=configure(st,"A",JAN1,"cerrado")
        self.assertEqual([day_config(st,"A",d)["mode"] for d in DAYS],["normal","alta_demanda","medio_dia","normal","cerrado","normal","normal"])

class PlannerCalendarTests(unittest.TestCase):
    def test_holiday_open_default(self):
        p=build_plan(EMPS,DAYS,RULES,state(),base,matches)
        s=get(p,"A1",JAN1)
        self.assertEqual(s["tipo"],"laboral")
        self.assertTrue(s["confirmado"])
        self.assertEqual(s["feriados"][0]["nombre"],"Año Nuevo")
        self.assertFalse(s["dia_configurado"])
    def test_closure_different_branch_and_no_coverage(self):
        old=state();st=configure(old,"A",JAN1,"cerrado")
        before=copy.deepcopy(st)
        p=build_plan(EMPS,DAYS,RULES,st,base,matches)
        self.assertEqual(st,before)
        s=get(p,"A1",JAN1)
        self.assertEqual((s["tipo"],s["intervalos"],s["turno"]),("descanso",[],"Sucursal cerrada"))
        self.assertEqual(get(p,"B1",JAN1)["tipo"],"laboral")
        self.assertEqual(get(p,"A1",DAYS[3])["intervalos"],[[480,960]])
        self.assertFalse(any(c["local"]=="A" and c["fecha"]==JAN1.isoformat() for c in p["coverage"]))
        self.assertEqual(minimums_for_day(RULES,st,"A",JAN1)["Cajas"],0)
        self.assertEqual(p["calendario_dias"][JAN1.isoformat()]["sucursales"]["A"]["mode"],"cerrado")
        self.assertEqual(old["planner_templates"]["A1"][4]["turno"],"Completo (08:00-16:00)")
    def test_reduced_hours(self):
        st=configure(state(),"A",JAN1,"medio_dia","09:15","12:15")
        p=build_plan(EMPS,DAYS,RULES,st,base,matches)
        s=get(p,"A1",JAN1)
        self.assertEqual(s["intervalos"],[[555,735]])
        self.assertFalse(s["confirmado"])
        self.assertTrue(s["ajuste_operativo"])
        self.assertEqual(operating_window(RULES,st,"A",JAN1,"Cajas"),(555,735))
        rows=[c for c in p["coverage"] if c["local"]=="A" and c["fecha"]==JAN1.isoformat()]
        self.assertEqual(sum(c["fin"]-c["inicio"] for c in rows),180)
        self.assertTrue(all(555<=c["inicio"]<c["fin"]<=735 and c["confirmados"]==0 for c in rows))
    def test_closed_keeps_vacation(self):
        st=configure(state(),"A",JAN1,"cerrado")
        st["vacations"]=[{"employee_id":"A1","inicio":JAN1.isoformat(),"fin":JAN1.isoformat(),"estado":"Aprobada","tipo":"Vacaciones LCT"}]
        s=get(build_plan(EMPS,DAYS,RULES,st,base,matches),"A1",JAN1)
        self.assertEqual(s["tipo"],"vacaciones")
        self.assertEqual(s["dia_modo"],"cerrado")
    def test_conflicting_dated_schedule_not_rewritten(self):
        st=configure(state(),"A",JAN1,"cerrado")
        key=JAN1.isoformat()+"|A1"
        st["planner_assignments"]={key:{"turno":"08:00-16:00","confirmado":True}}
        p=build_plan(EMPS,DAYS,RULES,st,base,matches)
        s=get(p,"A1",JAN1)
        self.assertEqual(s["tipo"],"pendiente")
        self.assertIsNotNone(s["conflicto_operativo"])
        self.assertEqual(s["turno_original"],"08:00-16:00")
        self.assertEqual(st["planner_assignments"][key]["turno"],"08:00-16:00")
    def test_special_confirmed_manual_inside_outside(self):
        st=configure(state(),"A",JAN1,"medio_dia","09:00","13:00")
        key=JAN1.isoformat()+"|A1"
        st["planner_assignments"]={key:{"turno":"09:00-12:00","confirmado":True}}
        s=get(build_plan(EMPS,DAYS,RULES,st,base,matches),"A1",JAN1)
        self.assertTrue(s["confirmado"]);self.assertEqual(s["intervalos"],[[540,720]])
        st["planner_assignments"][key]["turno"]="08:00-16:00"
        s=get(build_plan(EMPS,DAYS,RULES,st,base,matches),"A1",JAN1)
        self.assertEqual(s["tipo"],"pendiente");self.assertEqual(s["intervalos"],[])
    def test_auto_proposal_never_assigns_closed_day(self):
        st=configure(state(False),"A",JAN1,"cerrado")
        st=configure(st,"A",DAYS[1],"medio_dia","09:00","13:00")
        prior=copy.deepcopy(st)
        p=weekly_proposal(EMPS,DAYS,RULES,st,"A",{"Cajas":[1]*7},base,matches,include_pending=False,not_before=START)
        self.assertEqual(st,prior)
        self.assertNotIn(JAN1.isoformat()+"|A1",p["assignments"])
        self.assertEqual(get(p["plan"],"A1",JAN1)["intervalos"],[])
        special=get(p["plan"],"A1",DAYS[1])
        self.assertTrue(all(540<=a<b<=780 for a,b in special["intervalos"]))
        self.assertFalse(any(r["fecha"]==JAN1.isoformat() for r in p["despues"]))

if __name__=="__main__":unittest.main()
