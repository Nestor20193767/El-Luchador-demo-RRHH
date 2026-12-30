import unittest
from datetime import date
from decimal import Decimal
from unittest.mock import patch
from app.routers import rrhh
from app.provision_tracking import reference_for
from app.labor_costs import (employee_cost, DEFAULT_RATES, provision_row, summarize,
                             vacation_october_cycle)
from app.vacation_entitlement import entitlement


class OctoberVacationCashTest(unittest.TestCase):
    def setUp(self):
        self.e = {"id":"test","nombre":"Ejemplo","local":"Entrada","razon_social":"Misión",
                  "semanal_ars":350000,"mensual_ars":1400000,"fecha_ingreso":"2025-03-01",
                  "dias_vacaciones_lct":14}

    def row(self, e=None, year=2027, month=1, records=()):
        e = self.e if e is None else e
        e = {**e, "dias_vacaciones_lct":entitlement(e,year)["dias_lct"]}
        cost = employee_cost(e,DEFAULT_RATES,year,month,None,{},
            vacation_cycle=vacation_october_cycle(year,month),vacation_records=records,
            vacation_today=date(2026,12,30))
        return provision_row({**e,"costo_laboral":cost},year,month)

    def test_nine_months_cent_exact_and_next_cycle(self):
        rows = [self.row(month=m) for m in range(1,10)]
        plans = [r["costo"]["vacation_cash_plan"] for r in rows]
        self.assertEqual(plans[0]["objetivo_ars"],700000)
        self.assertEqual(plans[0]["meses_ahorro"],9)
        self.assertEqual(sum(Decimal(str(p["mensual_ars"])) for p in plans),Decimal("700000"))
        self.assertEqual(plans[0]["fecha_objetivo"],"2027-10-01")
        self.assertEqual(self.row(month=10)["costo"]["vacation_cash_plan"]["fecha_objetivo"],"2028-10-01")
        self.assertEqual(self.row(month=10)["costo"]["vacation_cash_plan"]["meses_ahorro"],12)
        self.assertEqual(self.row(year=2026,month=12)["costo"]["vacation_cash_plan"]["meses_ahorro"],12)

    def test_inclusion_after_date_entered_and_recalculates_branch(self):
        missing = {**self.e,"id":"pending","fecha_ingreso":""}
        first = summarize([self.row(),self.row(missing)])
        self.assertEqual(first["vacation_cash_summary"]["con_meta"],1)
        self.assertEqual(first["vacation_cash_summary"]["pendientes"],1)
        self.assertEqual(first["vacation_cash_summary"]["objetivo_ars"],700000)
        self.assertIsNone(self.row(missing)["provisiones"]["vacaciones_liquidez"]["mensual"])
        # Simulates the persisted employee override after filling in the legajo.
        updated = {**missing,"fecha_ingreso":"2019-02-01"}
        next_summary = summarize([self.row(),self.row(updated)])
        self.assertEqual(next_summary["vacation_cash_summary"]["con_meta"],2)
        self.assertEqual(next_summary["vacation_cash_summary"]["pendientes"],0)
        self.assertEqual(next_summary["vacation_cash_summary"]["objetivo_ars"],1750000)
        self.assertIsNone(summarize([self.row(missing)])["vacation_cash_summary"]["objetivo_ars"])

    def test_fixed_salary_seniority_and_max_months(self):
        r = self.row({**self.e,"frecuencia_pago":"mensual","mensual_ars":1500000,
                      "fecha_antiguedad_reconocida":"2015-02-01","meses_ahorro_vacaciones":3},month=7)
        p = r["costo"]["vacation_cash_plan"]
        self.assertEqual(p["dias_vacaciones"],28)
        self.assertEqual(p["divisor_base"],30)
        self.assertEqual(p["objetivo_ars"],1400000)
        self.assertEqual(p["meses_ahorro"],3)
        self.assertEqual(p["inicio_ahorro"],"2027-07-01")

    def test_new_hire_needs_services_no_invented_days(self):
        e = {**self.e,"fecha_ingreso":"2027-07-01","fecha_antiguedad_reconocida":"2020-01-01"}
        self.assertIsNone(self.row(e)["costo"]["vacation_cash_plan"]["objetivo_ars"])
        e["vacation_eligibility"] = {"2027":{"dias_computables":80,"dias_habiles":250}}
        p = self.row(e,month=7)["costo"]["vacation_cash_plan"]
        self.assertEqual(p["dias_vacaciones"],4)
        self.assertEqual(p["meses_ahorro"],3)
        self.assertEqual(p["objetivo_ars"],200000)

    def test_paid_not_approved_or_previous_period(self):
        r = {"employee_id":"test","tipo":"Vacaciones","estado":"Aprobada",
             "inicio":"2027-02-01","fin":"2027-02-07","periodo_vacacional":2027}
        p = self.row(records=[r])["costo"]["vacation_cash_plan"]
        self.assertEqual(p["objetivo_ars"],700000)
        p = self.row(records=[{**r,"pago_confirmado":True,"periodo_vacacional":2026}])["costo"]["vacation_cash_plan"]
        self.assertEqual(p["objetivo_ars"],700000)
        row = self.row(records=[{**r,"pago_confirmado":True}])
        p = row["costo"]["vacation_cash_plan"]
        self.assertEqual(p["dias_a_financiar"],7)
        self.assertEqual(p["objetivo_ars"],350000)
        self.assertEqual(p["total_ars"],700000)
        original=self.row()
        self.assertEqual(row["costo"]["provision_plus_vacacional"],original["costo"]["provision_plus_vacacional"])
        self.assertEqual(row["costo"]["costo_total_mensual"],original["costo"]["costo_total_mensual"])

    def test_route_recalculates_after_profile_save(self):
        raw = {**self.e,"fecha_ingreso":None}
        with patch.object(rrhh.repo,"load_employees",return_value=[raw]), \
             patch("app.patronal_registry.load_profiles",return_value={}), \
             patch.object(rrhh.store,"data",{"employee_overrides":{},"vacations":[]}), \
             patch.object(rrhh.store,"add_audit"):
            before=rrhh.labor_provisions(mes="2027-01")
            self.assertEqual(before["por_sucursal"][0]["vacation_cash_summary"]["pendientes"],1)
            self.assertIsNone(before["resumen"]["vacation_cash_summary"]["objetivo_ars"])
            rrhh.update_employee_full_profile("test",{"fecha_ingreso":"2021-09-01"})
            after=rrhh.labor_provisions(mes="2027-01")
            self.assertEqual(after["por_sucursal"][0]["vacation_cash_summary"]["objetivo_ars"],1050000)
            self.assertEqual(after["resumen"]["vacation_cash_summary"]["pendientes"],0)
            self.assertEqual(after["por_empleador"][0]["vacation_cash_summary"]["con_meta"],1)
            self.assertEqual(reference_for(after["items"],"vacaciones_liquidez",{})["vacation_cash_summary"]["objetivo_ars"],1050000)
