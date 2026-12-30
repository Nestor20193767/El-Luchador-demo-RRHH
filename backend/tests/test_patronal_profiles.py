import unittest
from unittest.mock import patch
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.database import ContribucionPatronalSQL
from app.patronal import validate_profile, contribution_detail, select_profile
from app import patronal_registry
from app.labor_costs import employee_cost, DEFAULT_RATES, provision_row, summarize
from jobs.import_patronal_receipts import match_roster

def sample():
    return validate_profile({
        "periodo":"2026-11","empleador":"Misión",
        "conceptos":[
            {"codigo":"jubilacion","tasa_pct":10.77,"base_ars":100000,"importe_ars":10770},
            {"codigo":"pami","tasa_pct":1.59,"base_ars":100000,"importe_ars":1590},
            {"codigo":"fne","tasa_pct":.94,"base_ars":100000,"importe_ars":940},
            {"codigo":"aaff","tasa_pct":4.70,"base_ars":100000,"importe_ars":4700},
            {"codigo":"obra_social","tasa_pct":6,"base_ars":110000,"importe_ars":6600},
            {"codigo":"art_variable","tasa_pct":7.51,"base_ars":100000,"importe_ars":7512},
            {"codigo":"art_fija","importe_ars":2010},
            {"codigo":"osecac","importe_ars":28000},
            {"codigo":"seguro_vida","importe_ars":424.62}
        ],
        "recibo":{"periodo":"2026-11","remunerativo_ars":100000,"bruto_ars":110000,
                  "subtotal_contribuciones_ars":62546.62}
    }, "recibo")

class PatronalTests(unittest.TestCase):
    def test_detail_distinguishes_bases_and_fixed(self):
        p=sample()
        d=contribution_detail(p,14,2026,11)
        self.assertEqual(d["estado_base"],"recibo_confirmado")
        self.assertEqual(d["subtotal_ordinario_ars"],24600)
        self.assertEqual(d["subtotal_ordinario_pct"],24)
        self.assertEqual(d["total_base_ars"],62546.62)
        self.assertEqual(d["art_base_ars"],9522)
        r=next(r for r in d["conceptos"] if r["codigo"]=="art_variable")
        self.assertEqual(r["ajuste_formula_ars"],2)
        for r in d["conceptos"]:
            if r["tipo"]=="fijo":
                self.assertEqual(r["reserva_mensual_ars"],r["importe_ars"])
                self.assertEqual(r["sobre_sac_ars"],0)
        self.assertIn("diferencial_os",d["no_informados"])
        self.assertEqual(round(d["no_art_reserva_ars"]+d["art_reserva_ars"],2),d["total_reserva_ars"])

    def test_receipt_must_reconcile(self):
        p=sample()
        p["recibo"]["subtotal_contribuciones_ars"]=1
        with self.assertRaises(ValueError):validate_profile(p,"recibo")

    def test_versioned_sql(self):
        engine=create_engine("sqlite:///:memory:")
        Session=sessionmaker(bind=engine)
        with patch.object(patronal_registry,"engine",engine),patch.object(patronal_registry,"SessionLocal",Session):
            patronal_registry.ensure_table()
            import json
            p=sample()
            with Session() as s:
                s.add(ContribucionPatronalSQL(employee_id="E1",periodo=p["periodo"],fuente="recibo",payload_json=json.dumps(p),actualizado_por="test"))
                s.commit()
            with self.assertRaises(ValueError):patronal_registry.save_manual("E1",p,"test")
            change={**p,"periodo":"2027-01","conceptos":[{**r,"importe_ars":2200 if r["codigo"]=="art_fija" else r["importe_ars"]} for r in p["conceptos"]]}
            saved=patronal_registry.save_manual("E1",change,"test")
            self.assertEqual(saved["total_base_ars"],62736.62)
            history=patronal_registry.load_profiles()["E1"]
            self.assertEqual(select_profile(history,2026,12)["total_base_ars"],62546.62)
            self.assertEqual(select_profile(history,2027,1)["total_base_ars"],62736.62)
            self.assertEqual(saved["recibo"]["subtotal_contribuciones_ars"],62546.62)
            self.assertEqual(contribution_detail(saved,14,2027,1)["estado_base"],"proyeccion_referencia")

    def test_motor_no_art_double_count(self):
        e={"id":"ONE","nombre":"Ejemplo","local":"Entrada","razon_social":"Misión","mensual_ars":100000,"dias_vacaciones_lct":14,"patronal_perfiles":[sample()]}
        c=employee_cost(e,DEFAULT_RATES,2027,1)
        self.assertEqual(c["patronal_detalle"]["total_base_ars"],62546.62)
        self.assertEqual(c["art"],9522)
        self.assertEqual(round(c["provision_cargas_sociales"]+c["provision_art"],2),c["patronal_detalle"]["total_reserva_ars"])
        self.assertEqual(round(c["provision_sac"]+c["provision_cargas_sociales"]+c["provision_art"]+c["provision_plus_vacacional"],2),c["reserva_adicional_mensual"])
        self.assertEqual(summarize([provision_row({**e,"costo_laboral":c},2027,1)])["con_perfil_patronal"],1)

    def test_import_matches_only_identifiers(self):
        records=[{"cuil":"20-12345678-1","dni":"12345678"}]
        good={"id":"A","dni":12345678.0,"cuil":""}
        wrong={"id":"B","dni":"12345678","cuil":"20-12345678-2"}
        m,u=match_roster(records,[good,wrong])
        self.assertEqual(len(m),1);self.assertEqual(m[0][1]["id"],"A");self.assertFalse(u)
        m,u=match_roster(records,[good,{**good,"id":"C"}])
        self.assertFalse(m);self.assertEqual(len(u),1)
