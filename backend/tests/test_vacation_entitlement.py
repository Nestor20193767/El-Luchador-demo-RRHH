import unittest
from datetime import date

from app.vacation_entitlement import entitlement, calendar_balance, legal_balance
from app.labor_costs import calculate


def vacation(start, end, status="Aprobada", **extra):
    return {"tipo":"Vacaciones LCT", "inicio":start, "fin":end, "estado":status, **extra}


class VacationTests(unittest.TestCase):
    def test_exact_antiquity_thresholds(self):
        for hire, expected in [
            ("2022-12-31", 14), ("2022-12-30", 21), ("2017-12-31", 21),
            ("2017-12-30", 28), ("2007-12-31", 28), ("2007-12-30", 35),
        ]:
            with self.subTest(hire=hire):
                self.assertEqual(entitlement({"fecha_ingreso":hire}, 2027)["dias_lct"], expected)

    def test_unknown_partial_and_reentry(self):
        self.assertIsNone(entitlement({},2027)["dias_lct"])
        self.assertIsNone(entitlement({"fecha_ingreso":"2027-11-01"},2027)["dias_lct"])
        self.assertIsNone(entitlement({"fecha_ingreso":"2000-01-01","fecha_reingreso_1":"2020-01-01"},2027)["dias_lct"])
        self.assertEqual(entitlement({"fecha_ingreso":"2028-01-01"},2027)["dias_lct"],0)

    def test_documented_seniority_separate_from_hire(self):
        e={"fecha_ingreso":"2024-11-01","fecha_ingreso_recibo":"2024-11-01",
           "fecha_antiguedad_recibo":"2021-11-01","fecha_ingreso_planilla_sac":"2021-11-01"}
        right=entitlement(e,2026)
        self.assertEqual(right["dias_lct"],21)
        self.assertEqual(right["fecha_ingreso"],"2024-11-01")
        self.assertEqual(right["fecha_base_antiguedad"],"2021-11-01")
        self.assertEqual(right["fuente_antiguedad"],"fecha_antiguedad_recibo")
        self.assertEqual(e["fecha_ingreso"],"2024-11-01")
        e["fecha_reingreso_1"]="2025-01-01"
        self.assertIsNone(entitlement(e,2026)["dias_lct"])

    def test_validated_days(self):
        e={"fecha_ingreso":"2027-07-01","vacation_eligibility":{"2027":{"dias_computables":100,"dias_habiles":260}}}
        self.assertEqual(entitlement(e,2027)["dias_lct"],5)
        e["vacation_eligibility"]["2027"]["dias_computables"]=130
        self.assertEqual(entitlement(e,2027)["dias_lct"],14)

    def test_calendar_clip_and_union(self):
        rows=[vacation("2026-12-29","2027-01-04"),vacation("2027-01-03","2027-01-07"),
              vacation("2027-01-06","2027-01-12","Pendiente"),
              vacation("2027-01-20","2027-01-22","Rechazada"),
              {**vacation("2027-01-08","2027-01-14"),"tipo":"Licencia"},
              vacation("2028-01-01","2028-01-07")]
        cal=calendar_balance(rows,2027,date(2027,1,5))
        self.assertEqual(cal["dias_aprobados"],7)
        self.assertEqual(cal["dias_programados"],3)
        self.assertEqual(cal["dias_transcurridos_sin_confirmar"],4)
        self.assertEqual(cal["dias_tomados"],0)
        self.assertEqual(cal["dias_pendientes_solicitud"],5)
        self.assertEqual(cal["dias_sin_periodo_asignado"],7)

    def test_explicit_attribution_and_confirmation(self):
        rows=[vacation("2027-01-04","2027-01-17",periodo_vacacional=2026,disfrute_confirmado=True,pago_confirmado=True),
              vacation("2027-09-01","2027-09-07")]
        self.assertEqual(legal_balance(rows,2026),(14,0))
        self.assertEqual(legal_balance(rows,2027),(0,0))
        cal=calendar_balance(rows,2027,date(2027,2,1))
        self.assertEqual(cal["dias_tomados"],14)
        self.assertEqual(cal["dias_pagados"],14)
        self.assertEqual(cal["dias_programados"],7)
        self.assertEqual(cal["dias_sin_periodo_asignado"],7)

    def test_cost_consistency(self):
        days=entitlement({"fecha_ingreso":"2017-01-01"},2027)["dias_lct"]
        self.assertEqual(days,28)
        cost=calculate(750000,24,0,days)
        self.assertEqual(cost["vacaciones_pago_completo_anual"],840000)
        self.assertEqual(cost["plus_vacacional_anual"],140000)
        self.assertEqual(calculate(750000,24,0,0)["plus_vacacional_anual"],0)

    def test_joint_coverage(self):
        from app.planner_engine import build_plan
        when = date(2027, 1, 4)
        iso = when.isoformat()
        rules = {"A": {"razon_social":"R","apertura_lun_sab":"08:00","cierre_lun_sab":"17:00",
                      "domingo_inicio":"08:00","domingo_fin":"13:00","minimos_area":{"Carnicería":2}}}
        employees = [{"id":eid,"nombre":eid,"local":"A","razon_social":"R","unidad_negocio":"Carnicería",
                      "rol":"Carnicería","estado_validacion":"Validado"} for eid in ("A1","A2","A3")]
        templates = {e["id"]:[{"turno":"08:00-17:00","confirmado":True}]*7 for e in employees}
        state = {"planner_templates":templates, "vacations":[{**vacation(iso,iso),"employee_id":"A1"}],
                 "planner_absences":{iso+"|A2":{"employee_id":"A2","fecha":iso,"tipo":"Enfermedad","jornada_completa":True}}}
        out = build_plan(employees,[when],rules,state,lambda e,d:"",lambda area,role,rule:area==rule)
        self.assertEqual({s["employee_id"]:s["tipo"] for s in out["shifts"]},{"A1":"vacaciones","A2":"ausencia","A3":"laboral"})
        slot = next(c for c in out["coverage"] if c["inicio"]==480)
        self.assertEqual(slot["confirmados"],1)
        self.assertEqual(slot["deficit_confirmado"],1)
