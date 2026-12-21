import unittest
from datetime import date
from app.planner_engine import intervals, build_plan, transfer_impact
from app.cleaning import cleaning_week

RULE={
 "A":{"razon_social":"R","apertura_lun_sab":"08:00","cierre_lun_sab":"17:00","domingo_inicio":"08:00","domingo_fin":"13:00","minimos_area":{"Carnicería":2}},
 "B":{"razon_social":"R","apertura_lun_sab":"08:00","cierre_lun_sab":"17:00","domingo_inicio":"08:00","domingo_fin":"13:00","minimos_area":{"Carnicería":1}},
 "C":{"razon_social":"S","minimos_area":{"Verdulería":1}},
}
D=date(2027,1,4)
def emp(eid,branch,area="Carnicería",provisional=False):
 return dict(id=eid,nombre=eid,nombre_oficial=eid,local=branch,razon_social=RULE[branch]["razon_social"],unidad_negocio=area,rol=area,estado_validacion="Validado",planner_provisional=provisional)
def fixture(transfer=None,leave=False):
 employees=[emp("A1","A"),emp("A2","A"),emp("A3","A",provisional=True),emp("B1","B"),emp("V1","A","Verdulería")]
 templates={e["id"]:[{"turno":"Cortado (08:00-12:00 / 14:00-17:00)","confirmado":True}]*7 for e in employees}
 templates["B1"]=[{"turno":"Completo (08:00-17:00)","confirmado":False}]*7
 state={"planner_templates":templates,"vacations":[{"employee_id":"A1","inicio":D.isoformat(),"fin":D.isoformat(),"estado":"Aprobada","tipo":"Vacaciones LCT"}] if leave else []}
 return build_plan(employees,[D],RULE,state,lambda e,d:"",lambda area,role,rule:area==rule,extra_transfer=transfer)

class PlannerTests(unittest.TestCase):
 def test_intervals_and_break(self):
  self.assertEqual(intervals("Cortado (08:00–12:00 / 14:00-17:00)*"),[[480,720],[840,1020]])
  p=fixture()
  c=next(x for x in p["coverage"] if x["local"]=="A" and x["inicio"]==480)
  self.assertEqual(c["confirmados"],2)
  break_slot=next(x for x in p["coverage"] if x["local"]=="A" and x["inicio"]==750)
  self.assertEqual(break_slot["confirmados"],0)
 def test_transfer(self):
  base=fixture()
  new=fixture({"employee_id":"A1","fecha":D.isoformat(),"destino":"B"})
  impact=transfer_impact(base,new,"A1",D.isoformat(),"A","B")
  self.assertTrue(any(c["local"]=="A" and c["empeora"] for c in impact))
  self.assertTrue(any(c["local"]=="B" and c["confirmados"]>c["antes_confirmados"] for c in impact))
 def test_simulated_and_vacation(self):
  p=fixture(leave=True)
  c=next(x for x in p["coverage"] if x["local"]=="A" and x["inicio"]==480)
  self.assertEqual(c["confirmados"],1)
  self.assertIn("A1",c["ausentes"])
  c=next(x for x in p["coverage"] if x["local"]=="B" and x["inicio"]==480)
  self.assertEqual((c["confirmados"],c["proyectados"]),(0,1))
 def test_cleaning(self):
  sheets=cleaning_week(fixture())
  self.assertEqual(len(sheets),12)
  assigned=[]
  for s in sheets:
   for shift in ("manana","tarde"):
    c=s["rows"][0][shift]
    if c["employee_id"]:
     if s["area"]:self.assertEqual(c["area"],s["area"])
     self.assertNotIn((s["local"],shift,c["employee_id"]),assigned)
     assigned.append((s["local"],shift,c["employee_id"]))
  self.assertEqual(next(x for x in sheets if x["local"]=="B" and x["key"]=="camara_carne")["rows"][0]["manana"]["estado"],"Pendiente")

if __name__=="__main__": unittest.main()
