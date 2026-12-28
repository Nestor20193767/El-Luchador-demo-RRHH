import unittest
from datetime import date,timedelta
from app.cleaning import cleaning_week
from app.planner_engine import build_plan

def worker(id,area,confirmed=True,branch="Savio",**kw):
    return {"id":id,"nombre":id,"local":branch,"razon_social":"Misión",
            "unidad_negocio":area,"rol":area,"estado_validacion":"Validado",**kw}

R={"Savio":{"razon_social":"Misión","apertura_lun_sab":"08:00","cierre_lun_sab":"17:00",
            "domingo_inicio":"08:00","domingo_fin":"13:00","minimos_area":{"Carnicería":1,"Cajas / Facturación":1}},
   "Entrada":{"razon_social":"Misión","minimos_area":{"Verdulería":1,"Carnicería":1}}}
D=date(2027,1,4)
DATES=[D+timedelta(days=i) for i in range(7)]

def make_plan(emps,sim=(),state=None):
    s={"planner_templates":{e["id"]:[{"turno":"08:00-17:00","confirmado":e["id"] not in sim}]*7 for e in emps},**(state or {})}
    return build_plan(emps,DATES,R,s,lambda e,d:"",lambda area,role,rule:area==rule)

def sheets(plan,allow=True):
    return {(s["local"],s["key"]):s for s in cleaning_week(plan,allow_simulated=allow)}

class CleaningRosterTests(unittest.TestCase):
    def test_savio_proposed_workers_instead_of_false_blank(self):
        p=make_plan([worker("M","Carnicería"),worker("C","Cajas / Facturación")],sim=("M","C"))
        strict=sheets(p,False); expanded=sheets(p)
        self.assertEqual(strict["Savio","bano"]["rows"][0]["manana"]["estado"],"Pendiente")
        self.assertIn("sin confirmar",strict["Savio","bano"]["rows"][0]["manana"]["motivo"])
        self.assertEqual(expanded["Savio","bano"]["rows"][0]["manana"]["estado"],"Propuesto")
        self.assertEqual(expanded["Savio","camara_carne"]["rows"][0]["manana"]["employee_id"],"M")
        self.assertEqual(expanded["Savio","bano"]["rows"][0]["manana"]["employee_id"],"C")
        self.assertTrue(expanded["Savio","bano"]["rows"][0]["manana"]["simulado"])

    def test_no_vegetable_area_differs_from_unstaffed_configured_area(self):
        p=make_plan([worker("M","Carnicería")])
        s=sheets(p)
        self.assertFalse(s["Savio","camara_verdura"]["aplica"])
        self.assertIn("no cuenta con verdulería",s["Savio","camara_verdura"]["mensaje"])
        self.assertEqual(s["Savio","camara_verdura"]["rows"][0]["manana"]["estado"],"No aplica")
        self.assertTrue(s["Entrada","camara_verdura"]["aplica"])
        self.assertEqual(s["Entrada","camara_verdura"]["rows"][0]["manana"]["estado"],"Pendiente")
        q=sheets(make_plan([worker("V","Verdulería")]))
        self.assertTrue(q["Savio","camara_verdura"]["aplica"])

    def test_rotate_and_never_double_assign(self):
        p=make_plan([worker("M","Carnicería"),worker("C","Cajas / Facturación"),worker("X","Fiambrería"),worker("Y","Administración")])
        s=sheets(p)
        hygiene={r["manana"]["employee_id"] for r in s["Savio","bano"]["rows"]}
        self.assertGreaterEqual(len(hygiene),2)
        for i in range(7):
            for slot in ("manana","tarde"):
                ids=[sheet["rows"][i][slot]["employee_id"] for (local,key),sheet in s.items() if local=="Savio" and sheet["rows"][i][slot]["employee_id"]]
                self.assertEqual(len(ids),len(set(ids)))
        self.assertEqual(s["Savio","camara_carne"]["rows"][0]["manana"]["employee_id"],"M")

    def test_vacation_absence_and_provisional_are_excluded(self):
        emps=[worker("M","Carnicería"),worker("C","Cajas / Facturación"),worker("X","Carnicería",planner_provisional=True)]
        key=D.isoformat()+"|C"
        p=make_plan(emps,state={"vacations":[{"employee_id":"M","inicio":D.isoformat(),"fin":D.isoformat(),"estado":"Aprobada","tipo":"Vacaciones LCT"}],
                                  "planner_absences":{key:{"tipo":"Ausencia","jornada_completa":False}}})
        s=sheets(p)
        self.assertFalse(any(sheet["rows"][0][slot]["employee_id"] for (local,k),sheet in s.items() if local=="Savio" for slot in ("manana","tarde")))

    def test_holiday_and_sunday_closed(self):
        from unittest.mock import patch
        p=make_plan([worker("M","Carnicería"),worker("C","Cajas / Facturación")])
        with patch("app.cleaning.feriados_argentina",return_value={D.isoformat():"Feriado de prueba"}):
            s=sheets(p)
            self.assertEqual(s["Savio","bano"]["rows"][0]["manana"]["estado"],"Feriado")
            self.assertEqual(s["Savio","bano"]["rows"][6]["tarde"]["estado"],"Cerrado")
            opened=cleaning_week(p,allow_simulated=True,close_holidays=False)
            self.assertEqual(next(x for x in opened if x["local"]=="Savio" and x["key"]=="bano")["rows"][0]["manana"]["estado"],"Asignado")

    def test_confirmed_preferred(self):
        p=make_plan([worker("C","Cajas / Facturación"),worker("X","Fiambrería")],sim=("X",))
        s=sheets(p)
        self.assertEqual(s["Savio","bano"]["rows"][0]["manana"]["employee_id"],"C")
        self.assertEqual(s["Savio","bano"]["rows"][0]["manana"]["estado"],"Asignado")

if __name__=="__main__":unittest.main()
