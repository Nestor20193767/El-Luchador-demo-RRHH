import copy
import unittest
from contextlib import ExitStack
from unittest.mock import patch
from fastapi import HTTPException
from app.routers import planner
from app.planner_roster import roster_snapshot, fingerprint

RULES = {"Entrada":{"razon_social":"Misión"}, "Savio":{"razon_social":"Misión"}, "Ruta 26":{"razon_social":"Il Comendatori"}}

def worker(eid, local="Entrada", **kwargs):
    return {"id":eid, "nombre":"Persona "+eid, "local":local,
            "razon_social":RULES[local]["razon_social"], "unidad_negocio":"Carnicería",
            "estado_laboral":"Activo", "estado_validacion":"Pendiente", **kwargs}

class BulkRosterEnableTest(unittest.TestCase):
    def setUp(self):
        self.employees=[worker("A"),worker("B","Savio"),worker("C","Ruta 26"),
            worker("D",planner_provisional=True),worker("E"),worker("F",estado_validacion="Validado"),
            worker("G",estado_laboral="Desvinculado")]
        self.state={"planner_assignments":{"2027-01-04|A":{"confirmado":True,"turno":"08:00-16:00"}},
            "planner_roster_decisions":{"E":{"action":"excluir","fingerprint":fingerprint(self.employees[4]),"motivo":"Revisión previa"}},
            "vacations":[{"employee_id":"B","estado":"Aprobada"}]}
        self.stack=ExitStack()
        self.stack.enter_context(patch.object(planner.rrhh,"get_all_employees",lambda:self.employees))
        self.stack.enter_context(patch.object(planner.rrhh,"get_branch_rules_settings",lambda:RULES))
        self.stack.enter_context(patch.object(planner.rrhh.store,"data",self.state))
        self.save=self.stack.enter_context(patch("app.database.save_sql_state"))
        self.audit=self.stack.enter_context(patch.object(planner.rrhh.store,"add_audit"))

    def tearDown(self):self.stack.close()

    def payload(self,locales=("Entrada","Savio")):
        roster=roster_snapshot(self.employees,RULES,self.state)
        return planner.BulkRosterEnable(locales=list(locales),fingerprints={eid:r["fingerprint"] for eid,r in roster.items()
             if r["local"] in locales and r["estado"]=="pendiente"})

    def test_multi_branch_only_pending_preserves_existing_data(self):
        before=copy.deepcopy(self.state)
        r=planner.enable_all_roster(self.payload())
        self.assertEqual(r["cantidad"],2)
        self.assertEqual(r["sucursales"]["Entrada"]["personal"],2)
        self.assertEqual(r["sucursales"]["Savio"]["personal"],1)
        roster=roster_snapshot(self.employees,RULES,self.state)
        self.assertEqual({eid:r["estado"] for eid,r in roster.items()},
            {"A":"habilitado","B":"habilitado","C":"pendiente","D":"bloqueado","E":"excluido","F":"habilitado"})
        self.assertEqual(self.state["planner_assignments"],before["planner_assignments"])
        self.assertEqual(self.state["vacations"],before["vacations"])
        self.assertEqual(self.state["planner_roster_decisions"]["E"],before["planner_roster_decisions"]["E"])
        self.save.assert_called_once()
        self.audit.assert_called_once()

    def test_outside_scope_and_blocked_cannot_be_forced(self):
        for i in (2,3,4):
            p=self.payload()
            e=self.employees[i]
            p.fingerprints[e["id"]]=fingerprint(e)
            with self.assertRaises(HTTPException) as ctx:planner.enable_all_roster(p)
            self.assertEqual(ctx.exception.status_code,409)
        self.save.assert_not_called()

    def test_stale_roster_rejects_entire_batch(self):
        p=self.payload()
        before=copy.deepcopy(self.state)
        self.employees[0]["nombre"]="Nombre actualizado"
        with self.assertRaises(HTTPException) as ctx:planner.enable_all_roster(p)
        self.assertEqual(ctx.exception.status_code,409)
        self.assertEqual(self.state,before)
        self.save.assert_not_called()

    def test_sql_failure_no_partial_update(self):
        before=copy.deepcopy(self.state)
        self.save.side_effect=RuntimeError("SQL")
        with self.assertRaises(HTTPException) as ctx:planner.enable_all_roster(self.payload())
        self.assertEqual(ctx.exception.status_code,503)
        self.assertEqual(self.state,before)
        self.audit.assert_not_called()

    def test_single_branch_and_no_pending(self):
        self.assertEqual(planner.enable_all_roster(self.payload(("Entrada",)))["cantidad"],1)
        self.assertEqual(planner.enable_all_roster(self.payload(("Entrada",)))["cantidad"],0)
        self.save.assert_called_once()
        self.assertEqual(roster_snapshot(self.employees,RULES,self.state)["B"]["estado"],"pendiente")

    def test_unknown_or_duplicate_branch_rejected(self):
        for locales in (["Inventada"],["Entrada","Entrada"]):
            with self.assertRaises(HTTPException) as ctx:
                planner.enable_all_roster(planner.BulkRosterEnable(locales=locales,fingerprints={}))
            self.assertEqual(ctx.exception.status_code,400)
        self.save.assert_not_called()
