import copy
import unittest
from contextlib import ExitStack
from datetime import date
from unittest.mock import patch
from fastapi import HTTPException
from app.routers import planner

START="2027-01-04"
RULES={
    "Entrada":{"razon_social":"Misión","apertura_lun_sab":"08:00","cierre_lun_sab":"16:00","domingo_inicio":"08:00","domingo_fin":"13:00","minimos_area":{"Cajas":1}},
    "Colectora":{"razon_social":"Il Comendatori","apertura_lun_sab":"08:00","cierre_lun_sab":"16:00","domingo_inicio":"08:00","domingo_fin":"13:00","minimos_area":{"Producción":1}},
}
def employee(id,local,area,entity,**kw):
    return {"id":id,"nombre":"Persona "+id,"local":local,"razon_social":entity,"unidad_negocio":area,"rol":area,"fecha_ingreso":"2021-01-01","estado_laboral":"Activo","estado_validacion":"Validado",**kw}
class MultiBranchPlannerTest(unittest.TestCase):
    def setUp(self):
        self.emps=[employee("E1","Entrada","Cajas","Misión"),employee("C1","Colectora","Producción","Il Comendatori"),employee("C2","Colectora","Sin asignar","Il Comendatori",planner_provisional=True)]
        self.state={"planner_assignments":{START+"|E1":{"employee_id":"E1","fecha":START,"turno":"08:00-16:00","confirmado":True}},
                    "planner_week_requirements":{START+"|Entrada":{"Producción":[0]*7}}}
        self.stack=ExitStack()
        for name,value in (("get_all_employees",lambda:self.emps),("get_branch_rules_settings",lambda:RULES),("get_labor_params_settings",lambda:{"horas_semanales_ref":48}),("_turno_base",lambda e,d:"08:00-16:00"),("_match_area_rule",lambda u,r,a:u==a)):
            self.stack.enter_context(patch.object(planner.rrhh,name,value))
        self.stack.enter_context(patch.object(planner.rrhh.store,"data",self.state))
        self.stack.enter_context(patch.object(planner,"hoy_ar",lambda:date.fromisoformat(START)))
        self.stack.enter_context(patch.object(planner,"with_approved_overtime",lambda state,dates:{**state,"_planner_approved_overtime":[],"_planner_overtime_error":None}))
        self.stack.enter_context(patch.object(planner,"_overtime_history",lambda dates:[]))
        self.audit=self.stack.enter_context(patch.object(planner.rrhh.store,"log_audit"))
        self.stack.enter_context(patch.object(planner.rrhh.store,"save"))
        self.save=self.stack.enter_context(patch("app.database.save_sql_state"))
        self.items=[planner.AutoRequest(start=START,local=b,minimos={a:[1]*7}) for b,a in (("Entrada","Cajas"),("Colectora","Producción"))]
    def tearDown(self):self.stack.close()
    def test_local_areas_only(self):
        c=planner._auto_config(START,"Entrada")
        self.assertEqual(c["areas"],["Cajas"])
        self.assertEqual(planner._auto_config(START,"Colectora")["areas"],["Producción"])
    def test_preview_is_read_only_and_respects_roster(self):
        before=copy.deepcopy(self.state)
        p=planner._batch_preview(planner.AutoBatchRequest(items=self.items))
        self.assertEqual(before,self.state)
        self.assertEqual(len(p["results"]),2)
        self.assertNotIn(START+"|E1",p["assignments"])
        self.assertTrue(p["assignments"])
        self.assertEqual({r["employee_id"] for r in p["assignments"].values()},{"E1","C1"})
        self.assertEqual(p["token"],planner._batch_preview(planner.AutoBatchRequest(items=self.items))["token"])
        self.assertTrue(all(s["employee_id"]!="C2" for r in p["results"] for s in r["plan"]["shifts"]))
    def test_atomic_apply_and_stale_rejected(self):
        p=planner.preview_auto_batch(planner.AutoBatchRequest(items=self.items))
        before=copy.deepcopy(self.state)
        with self.assertRaises(HTTPException):planner.apply_auto_batch(planner.AutoBatchApply(items=self.items,token="stale",revisar_riesgos=True))
        self.assertEqual(before,self.state)
        self.save.side_effect=RuntimeError("SQL")
        with self.assertRaises(HTTPException):planner.apply_auto_batch(planner.AutoBatchApply(items=self.items,token=p["token"],revisar_riesgos=True))
        self.assertEqual(before,self.state)
        self.save.side_effect=None;self.save.reset_mock()
        result=planner.apply_auto_batch(planner.AutoBatchApply(items=self.items,token=p["token"],revisar_riesgos=True))
        self.assertEqual(result["sucursales"],2)
        self.save.assert_called_once()
        self.assertEqual(self.state["planner_assignments"][START+"|E1"],before["planner_assignments"][START+"|E1"])
        self.assertIn(START+"|Colectora",self.state["planner_week_requirements"])
        self.assertNotIn("_planner_approved_overtime",self.state)
    def test_duplicate_branch_and_unknown_area_rejected(self):
        with self.assertRaises(HTTPException):planner.preview_auto_batch(planner.AutoBatchRequest(items=self.items+self.items[:1]))
        bad=planner.AutoRequest(start=START,local="Entrada",minimos={"Producción":[1]*7})
        with self.assertRaises(HTTPException):planner.preview_auto_batch(planner.AutoBatchRequest(items=[bad]))

    def test_aliases_consolidate_and_local_only(self):
        self.emps.append({**employee("E2","Entrada","Carnicería","Misión"),"rol":"Cortador 4"})
        self.emps.append({**employee("E3","Entrada","Cajeros","Misión"),"rol":"Cajera"})
        self.state["planner_week_requirements"][START+"|Entrada"]={
            "Carnicería":[3]*7, "Cortadores":[0]*7, "Cajeros":[0]*7, "Producción":[2]*7}
        c=planner._auto_config(START,"Entrada")
        self.assertEqual(c["areas"],["Cajas","Carnicería"])
        self.assertEqual(c["minimos"]["Cajas"],[1]*7)
        self.assertEqual(c["minimos"]["Carnicería"],[3]*7)
        self.assertEqual(planner._auto_config(START,"Colectora")["areas"],["Producción"])
        p=planner.AutoRequest(start=START,local="Entrada",minimos={"Carnicería":[3]*7,"Cortadores":[2]*7,"Cajeros":[1]*7})
        self.assertEqual(planner._validated_minima(p,c)["Carnicería"],[3]*7)

    def test_common_closed_day_keeps_independent_minima_and_confirmed_turn(self):
        day=START
        config={day:{"mode":"cerrado","desde":"","hasta":"","nota":""}}
        items=[planner.AutoRequest(start=START,local=b,minimos={a:[n]*7},day_configs=config)
               for b,a,n in (("Entrada","Cajas",2),("Colectora","Producción",3))]
        p=planner.preview_auto_batch(planner.AutoBatchRequest(items=items))
        for r in p["sucursales"]:
            self.assertEqual(r["day_configs"][day]["mode"],"cerrado")
            self.assertTrue(all(v[0]==0 for v in r["minimos"].values()))
        self.assertEqual(p["sucursales"][0]["minimos"]["Producción"][1],3)
        self.assertEqual(p["sucursales"][1]["minimos"]["Cajas"][1],2)
        planner.apply_auto_batch(planner.AutoBatchApply(items=items,token=p["token"],revisar_riesgos=True,solo_configuracion=True))
        self.assertEqual(self.state["planner_day_configs"][day+"|Entrada"]["mode"],"cerrado")
        self.assertEqual(self.state["planner_day_configs"][day+"|Colectora"]["mode"],"cerrado")
        self.assertTrue(self.state["planner_assignments"][day+"|E1"]["confirmado"])
