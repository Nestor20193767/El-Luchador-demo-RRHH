import json
import unittest
from datetime import date
from app.legajo_quality import build_quality

TODAY = date(2026, 12, 27)

def employee(eid="E1", dni="12345678", **changes):
    base = {"id": eid, "nombre": "Persona Prueba "+eid, "primer_nombre": "Persona", "primer_apellido": "Prueba",
            "dni": dni, "cuil": "20"+dni+"1", "fecha_nacimiento": "1990-01-01",
            "domicilio": "Dirección privada", "ultima_confirmacion_domicilio": "2026-01-01",
            "celular": "123456789", "fecha_ingreso": "2020-01-01", "local": "A",
            "razon_social": "R", "unidad_negocio": "Caja", "rol": "Cajero",
            "situacion_registral": "Informal (En negro)", "estado_laboral": "Activo"}
    return {**base, **changes}

def files(*ids):
    return [{"employee_id": eid, "categoria": cat} for eid in ids for cat in ("DNI", "Constancia CUIL")]

class LegajoQualityTests(unittest.TestCase):
    def snapshot(self, emps=None, selected=None, controls=(), attachments=None):
        emps=emps if emps is not None else [employee()]
        return build_quality(emps, emps if selected is None else selected, TODAY, controls,
                             files(*(e["id"] for e in emps)) if attachments is None else attachments)

    def test_complete_informal_administrative_not_art_inference(self):
        r=self.snapshot()
        self.assertEqual((r["total"],r["completos"],r["pendientes"]), (1,1,0))
        self.assertEqual(r["items"][0]["pendientes"], [])
        self.assertNotIn("12345678",json.dumps(r))
        self.assertNotIn("Dirección privada",json.dumps(r,ensure_ascii=False))

    def test_missing_data_and_evidence_counted_once_per_person(self):
        e=employee(dni="", cuil="", domicilio="Sin registrar", ultima_confirmacion_domicilio=None)
        r=self.snapshot([e],attachments=[])
        self.assertEqual(r["pendientes"],1)
        counts={c["key"]:(c["items"],c["trabajadores"]) for c in r["categorias"]}
        self.assertEqual(counts["dni"],(2,1))
        self.assertEqual(counts["cuil"],(2,1))
        self.assertEqual(counts["domicilio"],(1,1))
        self.assertEqual(r["observaciones"],sum(c["items"] for c in r["categorias"]))

    def test_unavailable_sources_do_not_mark_complete(self):
        e=employee()
        r=build_quality([e],[e],TODAY,None,None)
        self.assertFalse(r["documentos_disponibles"])
        self.assertEqual((r["completos"],r["sin_verificar"]), (0,1))
        e["domicilio"]=""
        r=build_quality([e],[e],TODAY,None,None)
        self.assertEqual((r["pendientes"],r["sin_verificar"]), (1,0))
        self.assertTrue(r["items"][0]["sin_verificar_documentos"])

    def test_scope_duplicates_detected_across_branches(self):
        e=employee()
        b=employee("E2",local="B")
        r=self.snapshot([e,b],selected=[e])
        self.assertEqual((r["total"],r["registros_excluidos"]),(0,1))

    def test_exclude_provisional_and_inactive(self):
        emps=[employee(), employee("P",dni="12345679",planner_provisional=True),
              employee("X",dni="12345680",estado_laboral="Desvinculado")]
        r=self.snapshot(emps)
        self.assertEqual((r["total"],r["registros_excluidos"]),(1,1))
        self.assertEqual(r["excluidos_ids"],["P"])

    def test_duplicate_ids_not_counted(self):
        r=self.snapshot([employee(),employee(dni="45678912")])
        self.assertEqual((r["total"],r["registros_excluidos"]),(0,2))

    def test_regulated_docs_respect_requirements_and_validity(self):
        controls=[
            {"employee_id":"E1","categoria_key":"conducir","categoria":"Licencia","requerida":False,"estado":"Vencida","archivos":0},
            {"employee_id":"E1","categoria_key":"sanitaria","categoria":"Libreta sanitaria","requerida":True,"estado":"Próxima","archivos":1},
            {"employee_id":"E1","categoria_key":"habilitacion:curso","categoria":"Habilitación: Curso","requerida":True,"estado":"Vencida","archivos":0},
        ]
        r=self.snapshot(controls=controls)
        self.assertEqual((r["pendientes"],r["por_vencer"],r["documentos_vencidos"]),(1,1,1))
        self.assertEqual([x["key"] for x in r["categorias"]],["habilitaciones"])
        self.assertEqual(r["observaciones"],2)

    def test_upcoming_valid_with_evidence_is_warning(self):
        controls=[{"employee_id":"E1","categoria_key":"conducir","categoria":"Licencia","requerida":True,"estado":"Próxima","archivos":1}]
        r=self.snapshot(controls=controls)
        self.assertEqual((r["completos"],r["por_vencer"]),(1,1))

    def test_art_information_and_pending_registral(self):
        emps=[employee(situacion_registral="Mixto (Recibo + Adicional)"),
              employee("E2",dni="34567891",situacion_registral="Pendiente de confirmar")]
        r=self.snapshot(emps)
        counts={c["key"]:c["trabajadores"] for c in r["categorias"]}
        self.assertEqual(counts,{"art":1,"registracion":1})
        self.assertEqual(r["pendientes"],2)

    def test_primary_branch_counts_and_empty_scope(self):
        emps=[employee(),employee("E2",dni="34567891",local="B"),employee("E3",dni="45678912",local="B",domicilio="")]
        r=self.snapshot(emps)
        self.assertEqual(sum(b["total"] for b in r["por_sucursal"]),3)
        self.assertEqual(sum(b["pendientes"] for b in r["por_sucursal"]),1)
        empty=self.snapshot(emps,selected=[])
        self.assertEqual(empty["total"],0)
        self.assertEqual(empty["categorias"],[])

    def test_invalid_dates_and_document_formats(self):
        e=employee(dni="123ABC45678",cuil="00000000000",fecha_ingreso="2027-01-01",
                   fecha_nacimiento="2027-01-01",domicilio="Calle",ultima_confirmacion_domicilio="2027-01-02")
        r=self.snapshot([e])
        self.assertEqual({c["key"] for c in r["categorias"]},{"dni","cuil","ingreso","nacimiento","domicilio"})
