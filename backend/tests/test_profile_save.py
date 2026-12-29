"""Regression tests for saving a role from an incomplete legajo."""
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from app.routers import rrhh


class ProfileSaveTests(unittest.TestCase):
    employee = {"id": "TEST-1", "nombre": "Persona de prueba", "local": "Ruta 26",
                "razon_social": "Il Comendatori", "rol": "Operario",
                "mensual_ars": 100000, "modalidad_contratacion": "Sin registrar",
                "estado_validacion": "Pendiente"}

    def save(self, payload):
        with patch.object(rrhh, "get_all_employees", return_value=[self.employee]), \
             patch.object(rrhh.store, "update_employee_override") as writer:
            result = rrhh.update_employee_full_profile("TEST-1", payload)
            self.assertTrue(result["ok"])
            return writer.call_args.args[1]

    def test_role_change_without_contract_or_identity(self):
        self.assertEqual(self.save({"rol": "Cortador 4"}), {"rol": "Cortador 4"})

    def test_original_ui_payload_and_legacy_labels(self):
        for mode, identity in [("Sin registrar", "Pendiente"),
                               ("Sin Registrar", "Pendiente de datos")]:
            with self.subTest(mode=mode, identity=identity):
                changes = self.save({"rol": "Cortador 4", "modalidad_contratacion": mode,
                                     "estado_validacion": identity})
                self.assertEqual(changes["rol"], "Cortador 4")
                self.assertEqual(changes["modalidad_contratacion"], "Sin registrar")
                self.assertEqual(changes["estado_validacion"], "Pendiente")

    def test_all_dropdown_contract_types_accepted_without_reclassification(self):
        for mode in rrhh.CONTRACT_MODES:
            with self.subTest(mode=mode):
                self.assertEqual(self.save({"modalidad_contratacion": mode.upper()})["modalidad_contratacion"], mode)

    def test_invalid_option_does_not_write(self):
        with patch.object(rrhh, "get_all_employees", return_value=[self.employee]), \
             patch.object(rrhh.store, "update_employee_override") as writer:
            with self.assertRaises(HTTPException) as error:
                rrhh.update_employee_full_profile("TEST-1", {"rol": "Cortador 4",
                                                           "modalidad_contratacion": "Inválida"})
            self.assertEqual(error.exception.status_code, 400)
            writer.assert_not_called()
