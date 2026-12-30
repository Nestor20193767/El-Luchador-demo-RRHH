"""New UI-oriented backend contracts; synthetic data, no real notifications."""
import unittest
from unittest.mock import patch
from fastapi import HTTPException
from app.routers import rrhh, productivity
from app import notifier

class CeciliaFeaturesTest(unittest.TestCase):
    def test_staff_multiple_branches_primary_once(self):
        people=[
            dict(id="T1",nombre="Persona Uno",local="Entrada",razon_social="Misión",unidad_negocio="Cajas",sucursales_adicionales=["Savio"]),
            dict(id="T2",nombre="Persona Dos",local="Savio",razon_social="Misión",unidad_negocio="Cajas"),
            dict(id="T3",nombre="Persona Tres",local="Ruta 26",razon_social="Il Comendatori",unidad_negocio="Cajas"),
            dict(id="T4",nombre="Persona Cuatro",local="Savio",razon_social="Misión",unidad_negocio="Cajas",estado_laboral="Desvinculado")
        ]
        with patch.object(rrhh,"get_all_employees",return_value=people):
            self.assertEqual(rrhh.staff_by_unit(locales="Entrada|Savio")["headcount"],2)
            self.assertEqual(rrhh.staff_by_unit(local="Savio")["headcount"],1)
            self.assertEqual(rrhh.staff_by_unit(razon_social="Misión",locales="Ruta 26")["headcount"],0)

    def test_certificate_deadline_from_return_not_absence(self):
        self.assertEqual(productivity.certificate_deadline("2027-01-31T08:30"),"2027-02-02T08:30")
        self.assertIsNone(productivity.certificate_deadline(None))
        with self.assertRaises(HTTPException):
            productivity.certificate_deadline("not a date")

    def test_block_no_provider_called(self):
        with patch.dict("os.environ",{"RRHH_BLOCK_NOTIFICATIONS":"1"}):
            self.assertFalse(notifier.send_email_acs(["test@example.com"],"test","test")["sent"])
            self.assertFalse(notifier.send_whatsapp_meta(["541100000000"],"test")["sent"])
            with self.assertRaises(HTTPException):
                rrhh.dispatch_mp_reminder_now({})

    def test_birthday_card_uses_blob_storage_pointer_not_inline_base64(self):
        import base64
        from app import storage
        tiny_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
        b64 = base64.b64encode(tiny_png).decode("ascii")
        stored = {}
        with patch.object(storage, "upload_document_bytes", side_effect=lambda p, c, content_type="": stored.update({p: c}) or f"azure_blob://legajos-digitales/{p}"), \
             patch.object(storage, "read_document_bytes", side_effect=lambda p: stored.get(p)), \
             patch.object(storage, "is_azure_blob_enabled", return_value=True), \
             patch.object(rrhh.store, "save"), \
             patch.object(rrhh.store, "log_audit"), \
             patch.dict(rrhh.store.data, {}, clear=False):
            res = rrhh.save_birthday_card({"mime": "image/png", "image": b64})
            self.assertEqual(res["storage"], "azure_blob")
            self.assertEqual(res["card"]["blob_path"], "branding/birthday_card.png")
            # estado_operativo solo guarda puntero liviano, NO la imagen en Base64
            self.assertNotIn("image", rrhh.store.data["birthday_card"])
            fetched = rrhh.get_birthday_card()
            self.assertEqual(fetched["card"]["image"], b64)
