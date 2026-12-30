import unittest
from datetime import date
from app.labor_costs import employee_cost, DEFAULT_RATES, provision_row
from app.sac_budget import monthly_sac_budget
from app.vacation_entitlement import reserve_status

class Stage2ReservesTest(unittest.TestCase):
    def setUp(self):
        self.e={"id":"T1","nombre":"Ejemplo","local":"Entrada","razon_social":"Misión","mensual_ars":1500000,"semanal_ars":375000,"dias_vacaciones_lct":14,"fecha_ingreso":"2022-04-30"}

    def test_max_of_one_month_not_mixed(self):
        h={"2027-01":{"ordinario_ars":2000000,"extras_ars":100000,"cerrado":True},
           "2027-02":{"ordinario_ars":1200000,"extras_ars":400000,"cerrado":True}}
        b=monthly_sac_budget(self.e,2027,3,None,h)
        self.assertEqual(b["ahorro_base_ars"],2100000)
        self.assertEqual(b["ahorro_ars"],1050000)
        self.assertEqual(b["ahorro_mensual_ars"],175000)
        self.assertEqual(b["ahorro_mes_mayor"],"2027-01")
        self.assertEqual(b["ahorro_estado_mayor"],"Cerrado")
        self.assertIsNone(b["ahorro_meta_cerrada_ars"])

    def test_forecast_partial_and_boundary(self):
        h={"2027-01":{"ordinario_ars":500000,"extras_ars":300000,"cerrado":False},
           "2027-07":{"ordinario_ars":3000000,"extras_ars":0,"cerrado":True}}
        b=monthly_sac_budget(self.e,2027,2,None,h)
        self.assertEqual(b["ahorro_base_ars"],1800000)
        self.assertEqual(b["ahorro_estado_mayor"],"Parcial")
        self.assertEqual(monthly_sac_budget(self.e,2027,7,None,h)["ahorro_ars"],1500000)

    def test_exact_vacation_premium_and_reserve(self):
        c=employee_cost(self.e,DEFAULT_RATES,2027,1,None,{})
        v=c["plus_vacacional_plan"]
        self.assertEqual(v["base_mensual_ars"],1500000)
        self.assertEqual(v["dias"],14)
        self.assertEqual(v["dia_vacacional_ars"],60000)
        self.assertEqual(v["dia_habitual_ars"],50000)
        self.assertEqual(v["importe_vacacional_ars"],840000)
        self.assertEqual(v["importe_habitual_ars"],700000)
        self.assertEqual(v["plus_total_ars"],140000)
        self.assertEqual(v["reserva_mensual_ars"],11666.67)
        self.assertEqual(c["provision_plus_vacacional"],11666.67)
        self.assertEqual(employee_cost(self.e,DEFAULT_RATES,2027,2,None,{})["provision_plus_vacacional"],11666.67)
        row=provision_row({**self.e,"costo_laboral":c},2027,1)
        self.assertEqual(row["provisiones"]["plus_vacacional"]["diario"],376.34)

    def test_unknown_days_not_zero(self):
        c=employee_cost({**self.e,"dias_vacaciones_lct":None},DEFAULT_RATES,2027,1,None,{})
        self.assertIsNone(c["plus_vacacional_plan"]["plus_total_ars"])
        self.assertIsNone(c["provision_plus_vacacional"])

    def test_vacation_balance_different_from_payment(self):
        r=[{"employee_id":"T1","tipo":"Vacaciones","estado":"Aprobada","inicio":"2028-01-03","fin":"2028-01-09","periodo_vacacional":2027},
           {"employee_id":"T1","tipo":"Vacaciones","estado":"Aprobada","inicio":"2027-03-01","fin":"2027-03-07","periodo_vacacional":2027,"pago_confirmado":True,"disfrute_confirmado":True},
           {"employee_id":"T1","tipo":"Vacaciones","estado":"Aprobada","inicio":"2027-05-01","fin":"2027-05-03"}]
        v=reserve_status(self.e,r,2027,date(2027,12,31))
        self.assertEqual(v["dias_derecho"],21)
        self.assertEqual(v["dias_imputados"],14)
        self.assertEqual(v["saldo_periodo"],7)
        self.assertEqual(v["dias_tomados_confirmados"],7)
        self.assertEqual(v["dias_pagados_confirmados"],7)
        self.assertEqual(v["dias_calendario_sin_periodo"],3)
