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
        self.assertEqual(employee_cost(e,rates)["cargas_patronales"],240_000)
        self.assertIsNone(employee_cost({"mensual_ars":1_000_000},rates)["costo_total_mensual"])
        self.assertTrue(eligible(e))
        self.assertFalse(eligible({"planner_provisional":True}))
        self.assertFalse(eligible({"estado_laboral":"Desvinculado"}))

    def test_legal_employer_and_validation(self):
        rates=validate_rates({"Misión":{"patronal_pct":24,"art_pct":None},"Il Comendatori":{"patronal_pct":26.4,"art_pct":3}})
        e={"razon_social":"Misión","empleador_legal_excel":"ILCOMENDATORI","mensual_ars":1_000_000}
        self.assertEqual(employer(e),("Il Comendatori","empleador_legal_excel"))
        self.assertEqual(employee_cost(e,rates)["patronal_pct"],26.4)
        with self.assertRaises(ValueError):validate_rates({"Misión":{"patronal_pct":35}})
        with self.assertRaises(ValueError):validate_rates({"Misión":{"patronal_pct":24,"art_pct":-1},"Il Comendatori":{"patronal_pct":24}})
        self.assertEqual(configured_rates(rates),rates)

if __name__=="__main__":unittest.main()
