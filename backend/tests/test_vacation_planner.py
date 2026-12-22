import unittest
from copy import deepcopy
from datetime import date, timedelta
from importlib.util import find_spec
from unittest.mock import patch

from app.vacation_planner import plan_vacations, right_balance, active_records, validate_saved_vacation, coverage_index, build_pending_batch
from app.auto_planner import pending_leaves

TODAY=date(2026,12,1)
START=date(2027,1,4)
END=date(2027,3,7)
RULES={
 "A":{"razon_social":"R","apertura_lun_sab":"08:00","cierre_lun_sab":"12:00","domingo_inicio":"08:00","domingo_fin":"12:00","minimos_area":{"Carnicería":1}},
 "B":{"razon_social":"R","apertura_lun_sab":"08:00","cierre_lun_sab":"12:00","domingo_inicio":"08:00","domingo_fin":"12:00","minimos_area":{"Carnicería":1}},
}

def employee(eid,branch="A",role="Carnicería"):
    return {"id":eid,"nombre":eid,"nombre_oficial":eid,"local":branch,"razon_social":"R","unidad_negocio":role,
            "rol":role,"estado_validacion":"Validado","estado_laboral":"Activo","fecha_ingreso":"2023-01-01"}

def template(rest, confirmed=True):
    return [{"turno":"Descanso" if i==rest else "Mañana (08:00-12:00)", "confirmado":confirmed} for i in range(7)]

def fixture():
    emps=[employee("A1"),employee("A2"),employee("A3"),employee("B1","B"),employee("B2","B")]
    state={"planner_templates":{eid:template(rest) for eid,rest in [("A1",6),("A2",2),("A3",4),("B1",6),("B2",2)]},"vacations":[]}
    return emps, state

def plan(emps,state,rules=RULES,**kw):
    defaults=dict(year=2026,start=START,end=END,today=TODAY,local="A",razon_social="Todas",unidad="Todas",
                  coverage="confirmada",complete=True,allow_split=False,holidays={},base_shift=lambda e,d:"Turno (08:00-12:00)*",
                  area_matches=lambda u,r,a:u==a,template_lookup=lambda e:None)
    defaults.update(kw)
    return plan_vacations(emps,rules,state,**defaults)

def vacation(eid,lo,hi,period=None,status="Aprobada"):
    return {"id":eid+lo,"employee_id":eid,"tipo":"Vacaciones LCT","estado":status,"inicio":lo,"fin":hi,
            "periodo_vacacional":period}

class VacationPlannerTests(unittest.TestCase):
    def test_balanced_continuous_no_new_deficit_and_readonly(self):
        emps,state=fixture()
        before=deepcopy(state)
        r=plan(emps,state)
        self.assertEqual(state,before)
        self.assertEqual(len(r["propuestas"]),3)
        self.assertEqual(r["dias_propuestos"],42)
        for p in r["propuestas"]:
            self.assertEqual(p["dias"],14)
            self.assertEqual(p["local"],"A")
            self.assertEqual(p["periodo_vacacional"],2026)
        for c in r["cobertura_areas"]:
            self.assertEqual(c["deficit_confirmado_despues"],0)
            self.assertEqual(c["deficit_proyectado_despues"],0)
        self.assertEqual(r["token"],plan(emps,state)["token"])

    def test_week_specific_minima_and_token_change(self):
        emps,state=fixture()
        baseline=plan(emps,state,end=date(2027,1,24))
        state["planner_week_requirements"]={"2027-01-04|A":{"Carnicería":[3]*7},"2027-01-11|A":{"Carnicería":[3]*7}}
        r=plan(emps,state,end=date(2027,1,24))
        self.assertFalse(r["propuestas"])
        self.assertTrue(r["sin_programar"])
        self.assertNotEqual(r["token"],baseline["token"])

    def test_existing_unassigned_right_is_not_reallocated(self):
        emps,state=fixture()
        state["vacations"]=[vacation("A1","2027-01-04","2027-01-17")]
        r=plan(emps,state)
        p=next(x for x in r["sin_programar"] if x["employee_id"]=="A1")
        self.assertIsNone(p["saldo"])
        self.assertIn("sin año",p["motivo"])
        self.assertNotIn("A1",[x["employee_id"] for x in r["propuestas"]])

    def test_attributed_pending_and_approved_reserve_balance(self):
        e=employee("A1")
        rec=[vacation("A1","2027-01-04","2027-01-10",2026),vacation("A1","2027-02-01","2027-02-07",2026,"Pendiente")]
        r=right_balance(e,rec,2026,False)
        self.assertEqual((r["aprobados"],r["pendientes"],r["saldo"]),(7,7,0))
        self.assertEqual(r["motivo"],"Sin saldo adicional por programar.")
        r=right_balance(e,rec[:1],2026,False)
        self.assertEqual(r["saldo"],7)
        self.assertIn("fraccionamiento",r["motivo"])
        self.assertIsNone(right_balance(e,rec[:1],2026,True)["motivo"])

    def test_portal_single_day_is_reserved_and_unassigned(self):
        emps,state=fixture()
        state["employee_requests"]=[{"id":"P1","employee_id":"A1","tipo":"Vacaciones LCT","estado":"Pendiente","fecha":"2027-02-02"}]
        self.assertEqual(pending_leaves(state)[0]["inicio"],"2027-02-02")
        rec=active_records(state)
        r=right_balance(emps[0],rec,2026,False)
        self.assertIn("sin año",r["motivo"])
        self.assertEqual(rec[0]["estado"],"Pendiente")

    def test_absence_and_transfer_block_candidate_dates(self):
        emps,state=fixture()
        state["planner_absences"]={"2027-01-11|A1":{"employee_id":"A1","fecha":"2027-01-11","jornada_completa":False,"tipo":"Enfermedad"}}
        state["planner_transfers"]={"2027-01-18|A1":{"fecha":"2027-01-18","employee_id":"A1","destino":"B"}}
        r=plan(emps,state)
        p=next(x for x in r["propuestas"] if x["employee_id"]=="A1")
        for d in ("2027-01-11","2027-01-18"):
            self.assertFalse(p["inicio"]<=d<=p["fin"])

    def test_unknown_and_provisional_workers_do_not_supply_coverage(self):
        emps,state=fixture()
        emps[2]["planner_provisional"]=True
        state["planner_templates"].pop("A2")
        r=plan(emps,state,coverage="proyectada")
        self.assertFalse(r["propuestas"])
        self.assertTrue(any("Identidad" in p["motivo"] for p in r["sin_programar"]))

    def test_projected_distinguished_from_confirmed_and_approval_recheck(self):
        emps,state=fixture()
        for k in state["planner_templates"]:
            for t in state["planner_templates"][k]:t["confirmado"]=False
        preview=plan(emps,state,coverage="proyectada")
        self.assertTrue(preview["propuestas"])
        self.assertFalse(plan(emps,state,coverage="confirmada")["propuestas"])
        row=preview["propuestas"][0]
        item={**row,"id":"AUTO1","estado":"Pendiente","tipo":"Vacaciones LCT","cobertura_completa":True}
        state["vacations"].append(item)
        with self.assertRaisesRegex(ValueError,"Déficit"):
            validate_saved_vacation(emps,RULES,state,item,TODAY,{},lambda e,d:"",lambda u,r,a:u==a,lambda e:None)

    def test_holiday_and_sunday_worker_start(self):
        emps,state=fixture()
        r=plan(emps,state,holidays={"2027-01-04":"Feriado"},end=date(2027,1,24))
        for p in r["propuestas"]:
            self.assertNotEqual(p["inicio"],"2027-01-04")
            d=date.fromisoformat(p["inicio"])
            if p["employee_id"]=="A1":self.assertTrue(d.weekday()==0 or d.isoformat()=="2027-01-05")
            elif p["employee_id"]=="A2":self.assertEqual(d.weekday(),3)
            elif p["employee_id"]=="A3":self.assertEqual(d.weekday(),5)

    def test_no_worsening_mode_keeps_preexisting_unrelated_gap(self):
        emps,state=fixture()
        rules=deepcopy(RULES)
        rules["A"]["minimos_area"]["Cajas"]=2
        self.assertFalse(plan(emps,state,rules)["propuestas"])
        r=plan(emps,state,rules,complete=False)
        self.assertTrue(r["propuestas"])
        for c in r["cobertura_areas"]:
            self.assertLessEqual(c["deficit_proyectado_despues"],c["deficit_proyectado_antes"])

    def test_split_only_when_agreed_and_all_days_fit(self):
        emps,state=fixture()
        # Force A1 to two 7-day windows separated by an entire week of unavailable days.
        # Restrict candidate scope via unique role area (coverage still from all carniceros).
        state["planner_absences"]={f"{(date(2027,1,11)+timedelta(days=i)).isoformat()}|A1":{"employee_id":"A1","fecha":(date(2027,1,11)+timedelta(days=i)).isoformat(),"tipo":"Licencia","jornada_completa":True} for i in range(7)}
        r=plan(emps,state,end=date(2027,1,24),allow_split=False)
        self.assertFalse(any(p["employee_id"]=="A1" for p in r["propuestas"]))
        r=plan(emps,state,end=date(2027,1,24),allow_split=True)
        own=[p for p in r["propuestas"] if p["employee_id"]=="A1"]
        self.assertEqual(sum(p["dias"] for p in own),14)
        self.assertEqual([p["dias"] for p in own],[7,7])
        self.assertTrue(all(p["fraccionado"] for p in own))

    def test_batch_records_are_pending_and_selected_as_worker(self):
        emps,state=fixture()
        result=plan(emps,state)
        source=deepcopy(state)
        rows=build_pending_batch(result,["A1"],"VP-TEST","2026-12-01",lambda:"VAC-TEST",
                                 split=False,outside=False,complete=True,coverage="confirmada")
        self.assertEqual(len(rows),1)
        self.assertEqual(rows[0]["estado"],"Pendiente")
        self.assertTrue(rows[0]["solo_local"])
        self.assertEqual(rows[0]["periodo_vacacional"],2026)
        self.assertFalse(rows[0]["pago_confirmado"] or rows[0]["disfrute_confirmado"])
        self.assertEqual(state,source)
        with self.assertRaises(ValueError):
            build_pending_batch(result,["UNKNOWN"],"T","now",lambda:"X",split=False,outside=False,complete=True,coverage="confirmada")

    def test_approval_confirmed_with_no_additional_deficit(self):
        emps,state=fixture()
        r=plan(emps,state)
        rows=build_pending_batch(r,[p["employee_id"] for p in r["propuestas"]],"VP-T","now",iter(["V1","V2","V3"]).__next__,
                                split=False,outside=False,complete=True,coverage="confirmada")
        state["vacations"].extend(rows)
        item=rows[0]
        validate_saved_vacation(emps,RULES,state,item,TODAY,{},lambda e,d:"",lambda u,r,a:u==a,lambda e:None)
        # A later absence affects the same worker; approval must stop.
        d=item["inicio"]
        state["planner_absences"]={d+"|"+item["employee_id"]:{"employee_id":item["employee_id"],"fecha":d,"jornada_completa":True,"tipo":"ART"}}
        with self.assertRaisesRegex(ValueError,"Cruce"):
            validate_saved_vacation(emps,RULES,state,item,TODAY,{},lambda e,d:"",lambda u,r,a:u==a,lambda e:None)

    def test_no_right_without_hire(self):
        r=right_balance({**employee("A1"),"fecha_ingreso":None},[],2026,False)
        self.assertIsNone(r["saldo"])
        self.assertIsNotNone(r["motivo"])


@unittest.skipUnless(find_spec("sqlalchemy") and find_spec("holidays"),"Requiere dependencias del backend")
class VacationPlanSQLTest(unittest.TestCase):
    def test_roundtrip_pending_batch_in_isolated_sqlite(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from app import database
        engine=create_engine("sqlite:///:memory:")
        database.Base.metadata.create_all(engine)
        Session=sessionmaker(bind=engine)
        emps,state=fixture()
        state["vacations"]=[vacation("B1","2027-02-01","2027-02-14",2026)]
        result=plan(emps,state)
        batch=build_pending_batch(result,["A1"],"VP-T","now",lambda:"VAC-AUTO",split=False,outside=False,complete=True,coverage="confirmada")
        original=deepcopy(state)
        candidate={**state,"vacations":batch+state["vacations"]}
        with patch.object(database,"SessionLocal",Session):
            database.save_sql_state(original,strict=True)
            database.save_sql_state(candidate,strict=True)
            actual=database.load_sql_state()
            self.assertEqual(actual["vacations"],candidate["vacations"])
            self.assertEqual(actual["vacations"][-1],original["vacations"][0])
            self.assertEqual(actual["vacations"][0]["estado"],"Pendiente")
        engine.dispose()


if __name__=="__main__":unittest.main()
