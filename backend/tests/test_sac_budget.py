import csv
import tempfile
import unittest
from datetime import date
from pathlib import Path

from app.labor_costs import employee_cost, DEFAULT_RATES, provision_row
from app.payroll_calendar import configured_payment_rules, payroll_projection
from app.provision_tracking import reference_for
from app.sac_budget import monthly_sac_budget, validate_month_record
from app.sac_reference_import import read_reference_csv, plan_import

class SacBudgetTest(unittest.TestCase):
    def setUp(self):
        self.e={"id":"S1-E01","nombre":"Ejemplo","nombre_excel":"Ejemplo","apellido":"Prueba",
                "local":"Entrada","razon_social":"Misión","mensual_ars":2_000_000,
                "semanal_excel_ars":500_000,"semanal_real_ars":461_538.46,
                "aguinaldo_junio":1_000_000,"aguinaldo_diciembre":900_000,
                "dias_vacaciones_lct":21,"salario_remunerativo_recibo_ars":720_000}
        self.rules=configured_payment_rules()

    def test_fixed_and_dynamic_2027(self):
        b=monthly_sac_budget(self.e,2027,1,self.rules)
        self.assertEqual(b["fijo_ars"],1_000_000)
        self.assertEqual(b["dinamico_ars"],1_250_000)
        self.assertEqual(b["fijo_diario_ars"],5376.34)
        self.assertEqual(b["dinamico_diario_ars"],6720.43)
        self.assertEqual(b["meses"][0]["cantidad_pagos"],5)
        self.assertEqual(b["meses"][0]["semanal_ars"],500_000)
        self.assertEqual(b["meses"][1]["proyectado_ordinario_ars"],2_000_000)
        self.assertEqual(b["meses_cerrados"],0)
        self.assertEqual(monthly_sac_budget(self.e,2027,7,self.rules)["fijo_ars"],900_000)

    def test_habitual_ignores_fifth_friday_and_uses_current_salary(self):
        for m in (1,2):
            b=monthly_sac_budget(self.e,2027,m,self.rules)
            self.assertEqual(b["ahorro_base_habitual_ars"],2_000_000)
            self.assertEqual(b["ahorro_ars"],1_000_000)
            self.assertEqual(b["ahorro_mensual_ars"],166666.67)
        higher={**self.e,"semanal_ars":550_000}
        hist={"2027-01":{"ordinario_ars":2_500_000,"extras_ars":100_000,"cerrado":True},
              "2027-02":{"ordinario_ars":2_000_000,"extras_ars":50_000,"cerrado":True}}
        revised=monthly_sac_budget(higher,2027,4,self.rules,hist)
        self.assertEqual(revised["ahorro_base_habitual_ars"],2_200_000)
        self.assertEqual(revised["ahorro_extra_max_ars"],100_000)
        self.assertEqual(revised["ahorro_ars"],1_300_000)
        self.assertEqual(revised["ahorro_mes_mayor"],"2027-01")
        self.assertEqual(revised["ahorro_estado_mayor"],"Cerrado")
        self.assertEqual(revised["ahorro_mensual_ars"],216666.67)
        self.assertEqual(monthly_sac_budget(higher,2027,7,self.rules,hist)["ahorro_ars"],1_100_000)

    def test_actual_extra_and_semester_boundary(self):
        data={"2027-01":{"ordinario_ars":2_500_000,"extras_ars":300_000,"cerrado":True},
              "2027-07":{"ordinario_ars":5_000_000,"extras_ars":0,"cerrado":True}}
        b=monthly_sac_budget(self.e,2027,2,self.rules,data)
        self.assertEqual(b["dinamico_ars"],1_400_000)
        self.assertEqual(b["fijo_ars"],1_000_000)
        self.assertEqual(b["mayor_registrado_ars"],2_800_000)
        self.assertEqual(b["meses_cerrados"],1)
        self.assertEqual(monthly_sac_budget(self.e,2027,7,self.rules,data)["dinamico_ars"],2_500_000)

    def test_partial_and_all_closed_no_forecast(self):
        partial={"2027-01":{"ordinario_ars":500_000,"extras_ars":300_000,"cerrado":False}}
        b=monthly_sac_budget(self.e,2027,1,self.rules,partial)
        self.assertEqual(b["meses"][0]["real_ars"],800_000)
        self.assertEqual(b["dinamico_ars"],1_400_000)
        closed={f"2027-{m:02d}":{"ordinario_ars":1_800_000,"extras_ars":0,"cerrado":True} for m in range(1,7)}
        b=monthly_sac_budget(self.e,2027,1,self.rules,closed)
        self.assertEqual(b["dinamico_ars"],900_000)
        self.assertEqual(b["meses_cerrados"],6)
        self.assertEqual(b["ahorro_ars"],900000)
        self.assertEqual(b["ahorro_meta_cerrada_ars"],900000)

    def test_no_weekly_real_and_missing(self):
        e={"local":"Entrada","mensual_ars":2_000_000,"semanal_real_ars":1}
        self.assertEqual(payroll_projection(e,2027,1,self.rules)["semanal_ars"],500_000)
        b=monthly_sac_budget(e,2027,1,self.rules)
        self.assertEqual(b["fijo_ars"],1_000_000)
        self.assertTrue(b["fuente_fijo"].startswith("Estimado"))
        b=monthly_sac_budget({"local":"Entrada"},2027,1,self.rules)
        self.assertIsNone(b["dinamico_ars"])
        self.assertIsNone(b["fijo_ars"])
        self.assertEqual(b["meses_sin_dato"],6)

    def test_csv_identity_and_nominal_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/"sueldos_sac.csv"
            header=[""]*33
            header[24:28]=["Semanal","Salario mensual Calculo","Aguinaldo junio","Aguinaldo diciembre"]
            row=[""]*33
            row[1:4]=["Sucursal 1","Entrada","Empleado 1"]
            row[6:8]=["Ejemplo","Prueba"];row[9]="12345678"
            row[24:28]=["$ 500.000,00","2.000.000","1.000.000","1.000.000"]
            row[30]="461.538,46"
            with p.open("w",newline="",encoding="utf-8-sig") as f:csv.writer(f).writerows([[""]*33,header,row])
            refs=read_reference_csv(p)
            self.assertEqual(float(refs["S1-E01"]["semanal_excel_ars"]),500_000)
            result, reviews, _=plan_import([{**self.e,"dni":"12345678"}],{},refs)
            self.assertEqual(result["S1-E01"]["semanal_ars"],500_000)
            self.assertFalse(reviews)
            bad, reviews, _=plan_import([{**self.e,"dni":"87654321"}],{},refs)
            self.assertFalse(bad)
            self.assertTrue(reviews)

    def test_history_validation(self):
        today=date(2027,1,29)
        r=validate_month_record("2027-01",{"ordinario_ars":2500000,"extras_ars":300000,"cerrado":True},today)
        self.assertEqual(r["total_ars"],2800000)
        for mes,p in [("2027-02",r),("2027-13",r),("2027-01",{**r,"extras_ars":-1}),("2027-01",{**r,"cerrado":"true"})]:
            with self.assertRaises(ValueError):validate_month_record(mes,p,today)

    def test_cost_tracking_matches_and_preserves_patronal(self):
        old=employee_cost(self.e,DEFAULT_RATES,2027,1,self.rules)
        new=employee_cost(self.e,DEFAULT_RATES,2027,1,self.rules,{})
        self.assertEqual(new["provision_sac"],166666.67)
        self.assertEqual(new["provision_cargas_sociales"],old["provision_cargas_sociales"])
        self.assertAlmostEqual(new["reserva_adicional_mensual"]-old["reserva_adicional_mensual"],new["provision_sac"]-old["provision_sac"],places=2)
        self.assertEqual(new["base_patronal_ars"],720000)
        self.assertEqual(new["provision_sac_semestral"],1000000)
        row=provision_row({**self.e,"costo_laboral":new},2027,1)
        self.assertEqual(reference_for([row],"sac",{})["centavos"],16666667)
        self.assertEqual(reference_for([row],"sac",{})["meta_ciclo_centavos"],100000000)

if __name__=="__main__":
    unittest.main()
