import unittest
from app.labor_costs import DEFAULT_RATES, calculate, configured_rates, employee_cost, eligible, employer, provision_row, summarize, validate_rates

class TestLaborCosts(unittest.TestCase):
    def test_base_factor_24(self):
        c=calculate(1_000_000,24,None)
        self.assertEqual(c["provision_sac"],83_333.33)
        self.assertEqual(c["cargas_patronales"],240_000)
        self.assertEqual(c["cargas_sac"],20_000)
        self.assertEqual(c["costo_total_mensual"],1_343_333.33)
        self.assertAlmostEqual(c["factor_base"],1.343333,6)
        self.assertIsNone(c["art"])
        self.assertIsNone(c["provision_art"])
        self.assertIn("ART sin informar, no incluida",c["advertencias"])

    def test_base_factor_264_with_art(self):
        c=calculate(1_000_000,26.4,3)
        self.assertEqual(c["cargas_patronales"],264_000)
        self.assertEqual(c["art_sac"],2500)
        self.assertAlmostEqual(c["factor_base"],1.401833,6)
        self.assertEqual(c["costo_total_mensual"],1_401_833.33)

    def test_vacation_cash_not_double_counted(self):
        c=calculate(1_000_000,24,None,14)
        self.assertEqual(c["vacaciones_pago_completo_anual"],560_000.0)
        self.assertEqual(c["plus_vacacional_anual"],93_333.33)
        self.assertEqual(c["provision_vacaciones_liquidez"],46_666.67)
        self.assertEqual(c["provision_plus_vacacional"],7777.78)
        self.assertAlmostEqual(c["costo_total_mensual"],1_352_977.78,2)
        self.assertAlmostEqual(c["reserva_adicional_mensual"],352_977.78,2)

    def test_month_day_week_and_aggregation(self):
        e={"id":"E1","nombre":"Persona1","local":"Entrada","razon_social":"Misión","mensual_ars":1_000_000,"dias_vacaciones_lct":14}
        e["costo_laboral"]=employee_cost(e,DEFAULT_RATES)
        r=provision_row(e,2027,2)
        self.assertEqual(r["provisiones"]["sac"]["mensual"],83_333.33)
        self.assertEqual(r["provisiones"]["sac"]["diario"],2976.19)
        self.assertEqual(r["provisiones"]["sac"]["semanal"],20833.33)
        self.assertEqual(provision_row(e,2028,2)["provisiones"]["sac"]["diario"],2873.56)
        agg=summarize([r,r])
        self.assertEqual(agg["trabajadores"],2)
        self.assertEqual(agg["sin_art"],2)
        self.assertIsNone(agg["provisiones"]["art"]["mensual"])
        self.assertEqual(agg["costos"]["costo_total_mensual"],2*e["costo_laboral"]["costo_total_mensual"])

    def test_unknown_and_provisional(self):
        for salary in (None,0,-100,float("nan")):
            self.assertIsNone(calculate(salary)["costo_total_mensual"])
        rates=configured_rates()
        e={"mensual_ars":1_000_000,"razon_social":"Misión","clasificacion_registral_excel":"Negro"}
        self.assertEqual(employee_cost(e,rates)["cargas_patronales"],0.0)
        self.assertIsNone(employee_cost({"mensual_ars":1_000_000},rates)["costo_total_mensual"])
        self.assertTrue(eligible(e))
        self.assertFalse(eligible({"planner_provisional":True}))
        self.assertFalse(eligible({"estado_laboral":"Desvinculado"}))

    def test_receipt_split_and_total_scenario(self):
        # Synthetic fixture: cash salary, declared gross and declared remuneration
        # are deliberately distinct. No personal payroll information.
        e={"id":"DEMO","nombre":"Ejemplo","mensual_ars":2_000_000,
           "salario_bruto_recibo_ars":800_000,"salario_remunerativo_recibo_ars":720_000,
           "periodo_salario_recibo":"2026-11","razon_social":"Misión","dias_vacaciones_lct":21,
           "liquidaciones_sac":{"2026-S2":{"sac_no_remunerativo_ars":36_000}}}
        c=employee_cost(e,DEFAULT_RATES)
        self.assertEqual(c["bruto"],2_000_000)
        self.assertEqual(c["base_sac_ars"],720_000)
        self.assertEqual(c["base_patronal_ars"],720_000)
        self.assertEqual(c["provision_sac"],60_000)
        self.assertEqual(c["cargas_patronales"],172_800)
        self.assertEqual(c["cargas_sac"],14_400)
        self.assertEqual(c["cargas_plus"],2_016)
        self.assertEqual(c["provision_cargas_sociales"],189_216)
        self.assertEqual(c["provision_plus_vacacional"],23_333.33)
        self.assertEqual(c["provision_vacaciones_liquidez"],140_000)
        self.assertEqual(c["reserva_adicional_mensual"],272_549.33)
        self.assertEqual(c["costo_total_mensual"],2_272_549.33)
        self.assertEqual(c["sac_nr_historico_2026_s2_ars"],36_000)
        self.assertEqual(c["escenario_total"]["reserva_adicional_mensual"],715_600)
        self.assertEqual(c["escenario_total"]["costo_total_mensual"],2_715_600)
        self.assertEqual(c["fuente_base_sac"],"remunerativo_declarado")
        row=provision_row({**e,"costo_laboral":c},2026,12)
        summary=summarize([row])
        self.assertEqual(summary["con_base_remunerativa"],1)
        self.assertEqual(summary["escenario_total"]["reserva_adicional_mensual"],715_600)
        self.assertEqual(row["provisiones"]["sac"]["diario"],1935.48)

    def test_missing_receipt_split_is_provisional(self):
        e={"mensual_ars":2_000_000,"salario_bruto_recibo_ars":800_000,"razon_social":"Misión"}
        c=employee_cost(e,DEFAULT_RATES)
        self.assertEqual(c["fuente_base_sac"],"bruto_declarado_sin_desglose")
        self.assertEqual(c["base_patronal_ars"],800_000)
        self.assertEqual(c["provision_sac"],66_666.67)
        plain=employee_cost({"mensual_ars":2_000_000,"razon_social":"Misión"},DEFAULT_RATES)
        self.assertEqual(plain["fuente_base_sac"],"salario_total_provisional")
        self.assertEqual(plain["base_sac_ars"],2_000_000)
        self.assertEqual(plain["provision_cargas_sociales"],520_000)
        self.assertEqual(plain["reserva_adicional_mensual"],plain["escenario_total"]["reserva_adicional_mensual"])

    def test_receipt_coverage_and_provisional_patronal_breakdown(self):
        # Neither a registration label nor a SAC settlement counts as a monthly receipt.
        base={"nombre":"Demo","mensual_ars":2_000_000,"razon_social":"Misión","local":"Entrada"}
        emps=[
            {**base,"id":"A","salario_bruto_recibo_ars":800_000,
                "salario_remunerativo_recibo_ars":720_000,"periodo_salario_recibo":"2026-11"},
            {**base,"id":"B","salario_bruto_recibo_ars":800_000,"periodo_salario_recibo":"2026-11"},
            {**base,"id":"C","situacion_registral":"Formal (En blanco)"},
            {**base,"id":"D","liquidaciones_sac":{"2026-S2":{"sac_no_remunerativo_ars":36_000}}},
            {**base,"id":"E","salario_bruto_recibo_ars":800_000,"periodo_salario_recibo":"sin período"},
        ]
        rows=[provision_row({**e,"costo_laboral":employee_cost(e,DEFAULT_RATES)},2026,12) for e in emps]
        summary=summarize(rows)
        self.assertEqual(summary["trabajadores"],5)
        self.assertEqual(summary["con_recibo_registrado"],2)
        self.assertEqual(summary["con_patronal_documentada"],1)
        for period in ("diario","semanal","mensual"):
            total=summary["provisiones"]["cargas_sociales"][period]
            doc=summary["patronal_documentada"][period]
            provisional=summary["patronal_provisional"][period]
            self.assertIsNotNone(provisional)
            self.assertAlmostEqual(total,doc+provisional,2)
        self.assertIsNone(summarize([])["patronal_documentada"]["mensual"])

    def test_four_and_five_payments_and_daily_sac_are_distinct(self):
        employee={"id":"A","nombre":"Ejemplo","mensual_ars":2_000_000,"semanal_ars":500_000,
                  "razon_social":"Misión","local":"Entrada"}
        dec=employee_cost(employee,DEFAULT_RATES,2026,12,sac_history={})
        jan=employee_cost(employee,DEFAULT_RATES,2027,1,sac_history={})
        self.assertEqual(dec["calendario_pago"]["cantidad_pagos"],4)
        self.assertEqual(jan["calendario_pago"]["cantidad_pagos"],5)
        self.assertEqual(dec["bruto"],2_000_000)
        self.assertEqual(jan["bruto"],2_500_000)
        self.assertEqual(dec["base_sac_ars"],2_000_000)
        self.assertEqual(dec["provision_sac_semestral"],1_000_000)
        self.assertEqual(jan["provision_cargas_sociales"],dec["provision_cargas_sociales"])
        self.assertEqual(provision_row({**employee,"costo_laboral":dec},2026,12)["provisiones"]["sac"]["diario"],5376.34)

    def test_receipt_employer_takes_precedence(self):
        e={"empleador_legal_recibo":"Misión S.A.","razon_social":"Il Comendatori"}
        self.assertEqual(employer(e),("Misión","empleador_legal_recibo"))

    def test_legal_employer_and_validation(self):
        rates=validate_rates({"Misión":{"patronal_pct":24,"art_pct":None},"Il Comendatori":{"patronal_pct":26.4,"art_pct":3}})
        e={"razon_social":"Misión","empleador_legal_excel":"ILCOMENDATORI","mensual_ars":1_000_000}
        self.assertEqual(employer(e),("Il Comendatori","empleador_legal_excel"))
        self.assertEqual(employee_cost(e,rates)["patronal_pct"],26.4)
        with self.assertRaises(ValueError):validate_rates({"Misión":{"patronal_pct":35}})
        with self.assertRaises(ValueError):validate_rates({"Misión":{"patronal_pct":24,"art_pct":-1},"Il Comendatori":{"patronal_pct":24}})
        self.assertEqual(configured_rates(rates),rates)

if __name__=="__main__":unittest.main()
