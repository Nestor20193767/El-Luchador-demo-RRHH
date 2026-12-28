import unittest
from datetime import date
from app.labor_costs import DEFAULT_RATES, employee_cost, provision_row, summarize
from app.provision_tracking import reference_for

class CashOverviewTests(unittest.TestCase):
    def employee(self, **extra):
        return {"id":"demo","nombre":"Demo","local":"Entrada","razon_social":"Misión",
                "semanal_ars":400000,"mensual_ars":1600000,"dias_vacaciones_lct":14,**extra}

    def row(self,e):
        return provision_row({**e,"costo_laboral":employee_cost(e,DEFAULT_RATES,2026,12,sac_history={})},2026,12)

    def cost(self, **extra):
        return self.row(self.employee(**extra))["costo"]

    def test_confirmed_informal_excludes_patronal_preserves_sac_and_vacations(self):
        c=self.cost(situacion_registral="Informal (En negro)")
        standard=self.cost()
        self.assertTrue(c["patronal_excluida_caja"])
        self.assertEqual(c["fuente_exclusion_patronal"],"registral_confirmada")
        for key in ("base_patronal_ars","patronal_pct","cargas_patronales","cargas_sac","cargas_plus","provision_cargas_sociales"):
            self.assertEqual(c[key],0)
        for key in ("bruto","provision_sac","provision_sac_semestral","provision_vacaciones_liquidez","vacation_cash_plan","provision_plus_vacacional"):
            self.assertEqual(c[key],standard[key])
        self.assertAlmostEqual(standard["costo_total_mensual"]-c["costo_total_mensual"],standard["provision_cargas_sociales"],delta=0.011)
        self.assertLess(c["costo_total_anual"],standard["costo_total_anual"])

    def test_excel_fallback_and_receipt_conflict(self):
        c=self.cost(situacion_registral="Pendiente de confirmar",clasificacion_registral_excel="Negro")
        self.assertEqual(c["fuente_exclusion_patronal"],"padron_excel_provisional")
        for status in ("Formal (En blanco)","Mixto (Recibo + Adicional)"):
            self.assertGreater(self.cost(situacion_registral=status,clasificacion_registral_excel="Negro")["provision_cargas_sociales"],0)
        self.assertGreater(self.cost()["provision_cargas_sociales"],0)
        conflicting=self.cost(situacion_registral="Informal (En negro)",salario_bruto_recibo_ars=800000)
        self.assertGreater(conflicting["provision_cargas_sociales"],0)
        self.assertTrue(any("conflicto" in w for w in conflicting["advertencias"]))

    def test_art_independent_of_patronal(self):
        rates={**DEFAULT_RATES,"Misión":{"patronal_pct":24,"art_pct":3}}
        e=self.employee(situacion_registral="Informal (En negro)",art_poliza="Sin registrar")
        c=employee_cost(e,rates,2026,12,sac_history={})
        self.assertIsNone(c["provision_art"])
        c=employee_cost({**e,"art_poliza":"DEMO"},rates,2026,12,sac_history={})
        self.assertGreater(c["provision_art"],0)
        self.assertEqual(c["provision_cargas_sociales"],0)

    def test_overview_known_salary_and_consistent_breakdown(self):
        rows=[self.row(self.employee(situacion_registral="Informal (En negro)")),
              self.row(self.employee(id="B",semanal_ars=500000,mensual_ars=2000000)),
              self.row(self.employee(id="C",semanal_ars=None,mensual_ars=None))]
        summary=summarize(rows)
        self.assertEqual(summary["sin_desembolso_patronal_previsto"],1)
        self.assertEqual(summary["con_base_total_provisional"],2)
        self.assertEqual(summary["sueldos_con_base"],2)
        self.assertEqual(summary["salario_promedio_mensual"],1800000)
        b=summary["desglose_costo_mensual"]
        self.assertEqual(b["trabajadores_sin_total"],1)
        self.assertEqual(b["total"],summary["costos"]["costo_total_mensual"])
        self.assertAlmostEqual(sum(b[k] or 0 for k in ("bruto","provision_sac","provision_cargas_sociales","provision_art","provision_plus_vacacional","ajuste_redondeo")),b["total"],2)
        self.assertEqual(reference_for(rows[:1],"cargas_sociales",DEFAULT_RATES)["centavos"],0)
        self.assertIsNone(summarize([])["salario_promedio_mensual"])

if __name__=="__main__":unittest.main()
