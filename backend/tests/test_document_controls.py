import unittest
from datetime import date
from importlib.util import find_spec
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch

from app.document_controls import category, collect, driver_role, status, validate_dates

TODAY = date(2027, 1, 1)
EMP = {"id": "T-1", "nombre": "Prueba", "rol": "Chofer", "local": "Entrada",
       "razon_social": "Misión", "unidad_negocio": "Logística"}
OTHER = {**EMP, "id": "T-2", "rol": "Repositor", "experiencia_previa": "Chofer"}
LIB = {"employee_id": "T-2", "fecha_emision": "2026-01-01", "fecha_vencimiento": "2027-07-01", "es_simulacion": 1}


class TestDocumentControls(unittest.TestCase):
    def test_category_normalization(self):
        self.assertEqual(category("LICENCIA DE CONDUCIR")[0], "conducir")
        self.assertEqual(category("Habilitación:  Manipulación de alimentos")[0], "habilitacion:manipulacion de alimentos")
        self.assertIsNone(category("Licencia médica"))
        self.assertIsNone(category("DNI"))

    def test_driver_requirement_and_not_prior_experience(self):
        self.assertTrue(driver_role(EMP))
        self.assertFalse(driver_role(OTHER))
        rows = collect([EMP, OTHER], [], [], [], TODAY, 30)
        self.assertEqual([(r["employee_id"], r["estado"]) for r in rows], [("T-1", "Sin registrar")])

    def test_expiry_boundaries_and_date_validation(self):
        self.assertEqual(status(True, "2026-12-31", TODAY, 30, True), ("Vencida", -1))
        self.assertEqual(status(True, "2027-01-01", TODAY, 30, True), ("Próxima", 0))
        self.assertEqual(status(True, "2027-01-31", TODAY, 30, True), ("Próxima", 30))
        self.assertEqual(status(True, "2027-02-01", TODAY, 30, True), ("Vigente", 31))
        self.assertEqual(status(True, "incorrecta", TODAY, 30, True)[0], "Sin vencimiento informado")
        self.assertEqual(status(False, "2026-12-31", TODAY, 30, True)[0], "No requerido")
        for issued, expires in [("2026-02-30", None), ("2027-01-02", None), ("2026-01-01", "2025-01-01"), (None, "20270101")]:
            with self.assertRaises(ValueError):
                validate_dates(issued, expires, TODAY)
        validate_dates("2026-01-01", "2026-12-31", TODAY)

    def test_simulation_is_not_evidence_and_legajo_only_is_visible(self):
        doc = {"employee_id": "T-2", "id": "doc", "categoria": "Libreta Sanitaria",
               "nombre_archivo": "prueba.pdf", "fecha_vencimiento": "2027-01-10"}
        self.assertEqual(collect([OTHER], [], [LIB], [], TODAY, 30), [])
        rows = collect([OTHER], [], [LIB], [doc], TODAY, 30)
        self.assertEqual(rows[0]["estado"], "Próxima")
        self.assertEqual(rows[0]["archivos"], 1)

    def test_one_record_multiple_files_and_explicit_date(self):
        ctl = {"employee_id": "T-1", "categoria": "Licencia de conducir", "categoria_key": "conducir",
               "requerida": True, "registrado": True, "fecha_emision": "2026-04-01",
               "fecha_vencimiento": "2027-01-15", "clases": "B.1"}
        docs = [{"employee_id": "T-1", "id": str(i), "categoria": "Licencia de conducir",
                 "nombre_archivo": "prueba.jpg", "fecha_vencimiento": "2028-01-01"} for i in range(2)]
        result = collect([EMP], [ctl], [], docs, TODAY, 30, anonymize=True)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0]["estado"], "Próxima")
        self.assertEqual(result[0]["clases"], "B.1")
        self.assertEqual(result[0]["archivos"], 2)
        self.assertEqual(result[0]["adjuntos"], [])
        self.assertEqual(result[0]["nombre"], "Trabajador T-1")

    def test_no_required_override_and_two_different_habilitations(self):
        records = [
            {"employee_id": "T-1", "categoria_key": "conducir", "categoria": "Licencia de conducir", "requerida": False},
            {"employee_id": "T-1", "categoria_key": "habilitacion:a", "categoria": "Habilitación: A", "requerida": True},
            {"employee_id": "T-1", "categoria_key": "habilitacion:b", "categoria": "Habilitación: B", "requerida": True},
        ]
        result = collect([EMP], records, [], [], TODAY, 30)
        self.assertEqual(len(result), 3)
        self.assertEqual(next(r["estado"] for r in result if r["categoria_key"] == "conducir"), "No requerido")
        self.assertEqual(collect([{**EMP, "estado_laboral": "Desvinculado"}], records, [], [], TODAY, 30), [])

    def test_filter_uses_current_branch_not_old_sanitary_metadata(self):
        lib = {**LIB, "es_simulacion": 0, "local": "Savio"}
        result = collect([OTHER], [], [lib], [], TODAY, 30)
        self.assertEqual(result[0]["local"], "Entrada")


@unittest.skipUnless(find_spec("dotenv"), "python-dotenv no instalado")
class TestLocalFileStorage(unittest.TestCase):
    def test_local_marker_does_not_use_azure_even_if_configured(self):
        from app import storage
        with TemporaryDirectory() as tmp, patch.object(storage, "LOCAL_UPLOADS_DIR", Path(tmp)), patch.object(storage, "AZURE_STORAGE_CONNECTION_STRING", "dummy"):
            path = "local-only/T-1/test.pdf"
            storage.upload_document_bytes(path, b"local data")
            self.assertEqual(storage.read_document_bytes(path), b"local data")
            self.assertEqual(storage.generate_download_url(path, "DOC-1", "T-1"), "/api/v1/employees/T-1/documents/DOC-1/download")
            storage.delete_document_bytes(path)
            self.assertIsNone(storage.read_document_bytes(path))


@unittest.skipUnless(find_spec("sqlalchemy") and find_spec("holidays"), "Requiere dependencias del backend")
class TestSQLRegistry(unittest.TestCase):
    def test_roundtrip_renewal_preserves_one_record_and_existing_sanitary_table(self):
        from sqlalchemy import create_engine
        from sqlalchemy.orm import sessionmaker
        from app.database import Base, ControlDocumentoSQL, LegajoDocumentoSQL, LibretaSanitariaSQL
        from app import document_registry as registry
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        Session = sessionmaker(bind=engine)
        with patch.object(registry, "SessionLocal", Session):
            with Session() as db:
                registry.write_control(db, EMP, "conducir", "Licencia de conducir", True, "2026-01-01", "2027-01-01", "B.1")
                registry.write_control(db, EMP, "sanitaria", "Libreta Sanitaria", True, "2026-01-01", "2027-04-01", "")
                db.commit()
                db.add(LegajoDocumentoSQL(id="DOC-1", employee_id="T-1", categoria="Licencia de conducir", nombre_archivo="prueba.pdf", blob_path="local-only/T-1/prueba.pdf"))
                db.commit()
                registry.write_control(db, EMP, "conducir", "Licencia de conducir", True, "2027-01-01", "2028-01-01", "B.2")
                db.commit()
                self.assertEqual(db.query(ControlDocumentoSQL).count(), 2)
                self.assertEqual(db.query(LibretaSanitariaSQL).count(), 1)
            rows = registry.document_snapshot([EMP], TODAY, 30)
            driver = next(r for r in rows if r["categoria_key"] == "conducir")
            self.assertEqual((driver["estado"], driver["clases"], driver["archivos"]), ("Vigente", "B.2", 1))
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
