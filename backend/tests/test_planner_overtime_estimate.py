import unittest
from datetime import date
from copy import deepcopy
from app.planner_overtime_estimate import estimate, hourly_reference, monthly_divisor
from app.routers.overtime_planning import rate_for

D="2027-01-04"
def worker(eid="A",**kw):
    return {"id":eid,"nombre":eid,"mensual_ars":1200000,"estado_laboral":"Activo",**kw}
def shift(eid="A",when=D,start=480,end=960,**kw):
    return {"employee_id":eid,"nombre":eid,"fecha":when,"tipo":"laboral","local":"Entrada","origen":"Entrada",
            "area_cobertura":"Cajas","intervalos":[[start,end]],"identificado":True,"confirmado":True,**kw}
def coverage(a,b,n=1,when=D):
    return {"local":"Entrada","area":"Cajas","fecha":when,"inicio":a,"fin":b,"deficit_proyectado":n}
def evaluate_case(cs,shifts=None,employees=None,history=(),today=D,divisor=200):
    return estimate({"coverage":cs},{"shifts":shifts if shifts is not None else [shift()]},
                    employees if employees is not None else [worker()],"Entrada",history,date.fromisoformat(today),rate_for,divisor=divisor)

class OvertimeEstimateTest(unittest.TestCase):
    def test_cost_and_no_mutations(self):
        cs=[coverage(960,990),coverage(990,1020)]
        before=deepcopy(cs)
        r=evaluate_case(cs)
        self.assertEqual(r["total_conocido_ars"],9000)
        self.assertEqual(r["minutos_cubiertos_estimados"],60)
        self.assertEqual(r["faltante_minutos_restante"],0)
        self.assertEqual(r["propuestas"][0]["inicio"],960)
        self.assertEqual(cs,before)
    def test_no_deficit_no_panel(self):
        self.assertIsNone(evaluate_case([coverage(960,990,0)]))
    def test_deficit_does_not_count_two_workers_twice(self):
        r=evaluate_case([coverage(960,990)], [shift(),shift("B")],[worker(),worker("B")])
        self.assertEqual(len(r["propuestas"]),1)
        self.assertEqual(r["minutos_cubiertos_estimados"],30)
    def test_pending_and_rest_block(self):
        h=[{"id":1,"employee_id":"A","fecha":D,"estado":"Pendiente","inicio":960,"fin":990,"horas":0.5}]
        self.assertFalse(evaluate_case([coverage(960,990)],history=h)["propuestas"])
        self.assertFalse(evaluate_case([coverage(960,990)],shifts=[shift(),shift(when="2027-01-05",start=150,end=630)])["propuestas"])
    def test_only_existing_eligible_worker_and_no_past(self):
        self.assertFalse(evaluate_case([coverage(960,990)],employees=[])["propuestas"])
        self.assertFalse(evaluate_case([coverage(960,990)],today="2027-01-05")["propuestas"])
        e=worker();e["disponible_horas_extra"]="No"
        self.assertFalse(evaluate_case([coverage(960,990)],employees=[e])["propuestas"])
    def test_unknown_cost_and_unreadable_history(self):
        e=worker();e["mensual_ars"]=None
        r=evaluate_case([coverage(960,990)],employees=[e])
        self.assertIsNone(r["propuestas"][0]["costo_ars"])
        self.assertEqual(r["costos_pendientes"],1)
        self.assertEqual(evaluate_case([coverage(960,990)],history=None)["estado"],"no_verificado")
    def test_monthly_reference_and_max_two_hours(self):
        cs=[coverage(n,n+30) for n in range(960,1140,30)]
        h=[{"id":1,"employee_id":"A","fecha":"2027-01-01","estado":"Aprobada","inicio":None,"fin":None,"horas":30}]
        self.assertFalse(evaluate_case(cs,history=h)["propuestas"])
        self.assertEqual(evaluate_case(cs)["minutos_cubiertos_estimados"],120)
    def test_hourly_divisor_and_saturday_boundary(self):
        self.assertEqual(monthly_divisor({"horas_mensuales_base":160}),160)
        self.assertEqual(hourly_reference(worker(),160),7500)
        r=evaluate_case([coverage(750,780,when="2027-01-09"),coverage(780,810,when="2027-01-09")],
            shifts=[shift(when="2027-01-09",start=300,end=750)],today="2027-01-09")
        self.assertEqual(r["minutos_cubiertos_estimados"],30)
        self.assertEqual(r["propuestas"][0]["recargo_pct"],50)
