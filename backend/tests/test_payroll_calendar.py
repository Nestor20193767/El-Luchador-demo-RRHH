import unittest
from app.payroll_calendar import configured_payment_rules, validate_payment_rules, payment_dates, payroll_projection
from app.labor_costs import employee_cost, DEFAULT_RATES, provision_row, summarize
from app.provision_tracking import reference_for


class WeeklyCalendarTest(unittest.TestCase):
    def setUp(self):
        self.e={"id":"DEMO","nombre":"Ejemplo","local":"Entrada","razon_social":"Misión","mensual_ars":2_000_000,"dias_vacaciones_lct":21}
        self.rules=configured_payment_rules()

    def test_friday_counts_and_leap(self):
        self.assertEqual(len(payment_dates(2026,1,4)),5)
        self.assertEqual(len(payment_dates(2026,2,4)),4)
        self.assertEqual(payment_dates(2026,12,4),["2026-12-04","2026-12-11","2026-12-18","2026-12-25"])
        self.assertEqual(len(payment_dates(2028,2,1)),5)

    def test_salary_calendar_no_source_mutation(self):
        four=payroll_projection(self.e,2026,2,self.rules)
        five=payroll_projection(self.e,2026,1,self.rules)
        self.assertEqual((four["mensual_proyectado_ars"],five["mensual_proyectado_ars"]),(2_000_000,2_500_000))
        self.assertEqual(five["semanal_ars"],500_000)
        self.assertEqual(five["anual_proyectado_ars"],26_000_000)
        self.assertEqual(five["pagos_anio"],52)
        self.assertEqual(self.e["mensual_ars"],2_000_000)

    def test_53_paydays_annual_budget(self):
        p=payroll_projection(self.e,2027,1,self.rules)
        self.assertEqual(p["pagos_anio"],53)
        self.assertEqual(p["anual_proyectado_ars"],26_500_000)

    def test_explicit_weekly_and_monthly_exception(self):
        e={**self.e,"semanal_real_ars":1,"semanal_excel_ars":510_000,"semanal_ars":520_000}
        self.assertEqual(payroll_projection(e,2026,1,self.rules)["mensual_proyectado_ars"],2_600_000)
        del e["semanal_ars"]
        self.assertEqual(payroll_projection(e,2026,1,self.rules)["mensual_proyectado_ars"],2_550_000)
        del e["semanal_excel_ars"]
        self.assertEqual(payroll_projection(e,2026,1,self.rules)["semanal_ars"],500_000)
        e["frecuencia_pago"]="mensual"
        self.assertEqual(payroll_projection(e,2026,1,self.rules)["mensual_proyectado_ars"],2_000_000)

    def test_receipt_unchanged_and_cash_reserves_scaled(self):
        e={**self.e,"salario_bruto_recibo_ars":800_000,"salario_remunerativo_recibo_ars":720_000}
        four=employee_cost(e,DEFAULT_RATES,2026,2,self.rules)
        five=employee_cost(e,DEFAULT_RATES,2026,1,self.rules)
        self.assertEqual((four["bruto"],five["bruto"]),(2_000_000,2_500_000))
        self.assertEqual(four["provision_sac"],five["provision_sac"])
        self.assertEqual(four["provision_cargas_sociales"],five["provision_cargas_sociales"])
        self.assertEqual(four["provision_sac"],60_000)
        self.assertEqual(four["provision_plus_vacacional"],23_333.33)
        self.assertEqual(five["provision_plus_vacacional"],29_166.67)
        self.assertEqual(five["provision_vacaciones_liquidez"],175_000)
        self.assertEqual(five["vacaciones_pago_completo_anual"],1_820_000)
        self.assertEqual(four["vacaciones_pago_completo_anual"],five["vacaciones_pago_completo_anual"])
        self.assertEqual(five["escenario_total"]["provision_sac"],208_333.33)
        self.assertEqual(four["costo_total_anual"],five["costo_total_anual"])
        row=provision_row({**e,"costo_laboral":five},2026,1)
        self.assertEqual(reference_for([row],"sac",{})["centavos"],6_000_000)
        self.assertEqual(reference_for([row],"sac",{})["calendarios_pago"][0]["cantidad_pagos"],5)
        self.assertEqual(summarize([row])["costos"]["bruto"],2_500_000)

    def test_no_receipt_provisional_depends_on_calendar(self):
        four=employee_cost(self.e,DEFAULT_RATES,2026,2,self.rules)
        five=employee_cost(self.e,DEFAULT_RATES,2026,1,self.rules)
        self.assertEqual(four["provision_sac"],166_666.67)
        self.assertEqual(five["provision_sac"],208_333.33)
        self.assertEqual(four["provision_sac_semestral"],five["provision_sac_semestral"])
        self.assertNotEqual(five["costo_total_anual"],five["costo_total_mensual"]*12)
        self.assertEqual(five["fuente_base_sac"],"salario_total_provisional")

    def test_rule_validation_and_unknown_salary(self):
        rules=configured_payment_rules()
        rules["Entrada"]["dia_pago"]=True
        with self.assertRaises(ValueError):validate_payment_rules(rules)
        no_pay=payroll_projection({"local":"Entrada"},2026,1)
        self.assertIsNone(no_pay["mensual_proyectado_ars"])

if __name__=="__main__":
    unittest.main()
