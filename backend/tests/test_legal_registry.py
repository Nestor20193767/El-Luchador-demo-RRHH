import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect
from sqlalchemy.orm import sessionmaker
from app.routers import legal
from app.legal_registry import reserve, LegalBase


class LegalRegistryTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.engine=create_engine("sqlite:///"+str(Path(self.tmp.name)/"test.db"),connect_args={"check_same_thread":False})
        self.addCleanup(self.engine.dispose)
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        for key,value in {"engine":self.engine,"SessionLocal":sessionmaker(bind=self.engine),"PRIVATE_DIR":Path(self.tmp.name)/"docs",
                     "DATABASE_URL":"sqlite:///test", "hoy_ar":lambda:date(2027,1,1)}.items():
            self.stack.enter_context(patch.object(legal,key,value))
        self.app=FastAPI();self.app.include_router(legal.router)
        self.client=TestClient(self.app,base_url="http://127.0.0.1:8000",client=("127.0.0.1",12345))
        self.payload=dict(razon_social="Misión",local="Entrada",reclamante="Persona ficticia",asunto="Caso de prueba",
                      reclamo="Descripción de prueba",fecha_apertura="2026-12-30",estimado_ars="500000.00",
                      minimo_ars="100000",maximo_ars="1000000",fecha_estimacion="2027-01-01",fecha_objetivo="2027-01-31")
    def request(self,method,path,**kwargs):
        return self.client.request(method,"/api/v1/legal"+path,**kwargs)
    def create(self,**overrides):
        response=self.request("POST","/cases",json={**self.payload,**overrides})
        self.assertEqual(response.status_code,200,response.text)
        return response.json()
    def test_vite_proxy_accepts_same_origin_local_ui(self):
        ok=self.request("GET","/cases",headers={"origin":"http://localhost:5173","sec-fetch-site":"same-origin"})
        self.assertEqual(ok.status_code,200,ok.text)
        denied=self.request("GET","/cases",headers={"origin":"http://localhost:5173","sec-fetch-site":"cross-site"})
        self.assertEqual(denied.status_code,403)
    def test_case_crud_and_unknown_amount(self):
        c=self.create(estimado_ars=None)
        self.assertEqual(c["fase"],"Negociación")
        self.assertIsNone(c["reserva"]["faltante_centavos"])
        self.assertIsNone(c["reserva"]["diario_centavos"])
        self.assertEqual(len(inspect(self.engine).get_table_names()),5)
        r=self.request("PUT","/cases/"+c["id"],json={**self.payload,"version":c["version"],"fase":"Judicial",
                        "juzgado":"Juzgado de ejemplo","demandados":"Sociedad y persona ficticia"})
        self.assertEqual(r.status_code,200,r.text)
        updated=r.json()
        self.assertEqual(updated["reserva"]["estimado_centavos"],50_000_000)
        self.assertEqual(updated["reserva"]["dias_restantes"],31)
        self.assertEqual(updated["fase"],"Judicial")
        self.assertTrue(any(e["tipo"]=="Cambio de etapa" for e in updated["eventos"]))
        self.assertTrue(any(e["tipo"]=="Cambio de previsión" for e in updated["eventos"]))
        self.assertEqual(self.request("GET","/cases",params={"local":"Savio"}).json()["items"],[])
        self.assertEqual(self.request("PUT","/cases/"+c["id"],json={**self.payload,"version":c["version"]}).status_code,409)
        self.assertEqual(self.request("POST","/cases",json={**self.payload,"local":"Ruta 26"}).status_code,400)
        self.assertEqual(self.request("POST","/cases",json={**self.payload,"estimado_ars":"2"}).status_code,400)
    def test_correspondence_many_attachments_and_isolation(self):
        c=self.create()
        path="/cases/"+c["id"]
        event=self.request("POST",path+"/events",json={"tipo":"Carta documento recibida","fecha":"2026-12-31","detalle":"Primera carta"})
        self.assertEqual(event.status_code,200,event.text)
        event_id=event.json()["id"]
        upload=path+"/events/"+event_id+"/attachments"
        docs=[]
        for i in range(3):
            res=self.request("POST",upload,files={"file":(f"carta-{i}.pdf",b"%PDF-1.4\n synthetic","application/pdf")})
            self.assertEqual(res.status_code,200,res.text);docs.append(res.json()["id"])
        bad=self.request("POST",upload,files={"file":("falsa.pdf",b"not PDF","application/pdf")})
        self.assertEqual(bad.status_code,400)
        doc=self.request("GET",path+"/attachments/"+docs[0])
        self.assertEqual(doc.status_code,200);self.assertTrue(doc.content.startswith(b"%PDF"))
        self.assertIn("attachment",doc.headers["content-disposition"])
        other=self.create(reclamante="Otra persona")
        self.assertEqual(self.request("GET","/cases/"+other["id"]+"/attachments/"+docs[0]).status_code,404)
        self.assertEqual(self.request("POST","/cases/"+other["id"]+"/events/"+event_id+"/attachments",
                       files={"file":("otro.pdf",b"%PDF-1.4","application/pdf")}).status_code,404)
        detail=self.request("GET",path).json()
        self.assertEqual(len(next(ev for ev in detail["eventos"] if ev["id"]==event_id)["adjuntos"]),3)
    def test_tasks_without_deadline_and_completion(self):
        c=self.create();path="/cases/"+c["id"]
        for params in [{"tarea":"Solicitar presupuesto"},{"tarea":"Responder carta","fecha_limite":"2026-12-31"}]:
            self.assertEqual(self.request("POST",path+"/tasks",json=params).status_code,200)
        d=self.request("GET",path).json()
        self.assertEqual(d["tareas_pendientes"],2);self.assertEqual(d["tareas_vencidas"],1)
        task=next(t for t in d["tareas"] if t["fecha_limite"])
        self.assertEqual(self.request("PUT",path+"/tasks/"+task["id"],json={"completada":True}).status_code,200)
        self.assertEqual(self.request("GET",path).json()["tareas_vencidas"],0)
    def test_saving_payment_and_reversal(self):
        c=self.create();path="/cases/"+c["id"]
        def move(kind,amount):
            return self.request("POST",path+"/movements",json={"tipo":kind,"fecha":"2027-01-01","importe_ars":amount,"nota":"Prueba"})
        for kind,amount in [("ahorro","100000"),("pago_reserva","50000"),("pago_externo","100000")]:
            r=move(kind,amount);self.assertEqual(r.status_code,200,r.text)
        d=self.request("GET",path).json()
        r=d["reserva"]
        self.assertEqual(r["saldo_centavos"],5_000_000)
        self.assertEqual(r["pagado_centavos"],15_000_000)
        self.assertEqual(r["pendiente_centavos"],35_000_000)
        self.assertEqual(r["faltante_centavos"],30_000_000)
        self.assertEqual(move("retiro","50001").status_code,400)
        savings=next(m for m in d["movimientos"] if m["tipo"]=="ahorro")
        self.assertEqual(self.request("POST",path+"/movements/"+savings["id"]+"/reverse",json={"motivo":"Error"}).status_code,400)
        paid=next(m for m in d["movimientos"] if m["tipo"]=="pago_externo")
        self.assertEqual(self.request("POST",path+"/movements/"+paid["id"]+"/reverse",json={"motivo":"Error de carga"}).status_code,200)
        self.assertEqual(self.request("GET",path).json()["reserva"]["faltante_centavos"],40_000_000)
        self.assertEqual(self.request("POST",path+"/movements/"+paid["id"]+"/reverse",json={"motivo":"Error repetido"}).status_code,409)
    def test_remote_and_cross_origin_blocked_before_tables(self):
        external=TestClient(self.app,base_url="http://127.0.0.1:8000",client=("3.4.5.6",1234))
        self.assertEqual(external.get("/api/v1/legal/cases").status_code,403)
        self.assertEqual(self.request("GET","/cases",headers={"Origin":"https://example.com"}).status_code,403)
        with patch.object(legal,"DATABASE_URL","mssql://example"):
            self.assertEqual(self.request("GET","/cases").status_code,403)
        self.assertEqual(inspect(self.engine).get_table_names(),[])
        response=self.request("GET","/cases",headers={"Origin":"http://localhost:5173"})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(response.headers["cache-control"],"no-store")
    def test_overdue_and_rounding(self):
        r=reserve({"estimado_centavos":101,"fecha_objetivo":"2027-01-03"},[],date(2027,1,1))
        self.assertEqual(r["diario_centavos"],34);self.assertEqual(r["semanal_centavos"],101)
        r=reserve({"estimado_centavos":101,"fecha_objetivo":"2026-12-31"},[],date(2027,1,1))
        self.assertTrue(r["vencido"]);self.assertIsNone(r["diario_centavos"])

    def test_cloud_guard_access_key_and_blob_storage(self):
        from app import storage
        stored = {}
        with patch.object(legal, "DATABASE_URL", "mssql+pyodbc://prod"), \
             patch.dict("os.environ", {"RRHH_LEGAL_ACCESS_KEY": "Secreta-Luchador-2027"}), \
             patch.object(storage, "is_azure_blob_enabled", return_value=True), \
             patch.object(storage, "upload_document_bytes", side_effect=lambda p, c, content_type="": stored.update({p: c}) or p), \
             patch.object(storage, "read_document_bytes", side_effect=lambda p: stored.get(p)):
            # Sin clave o con origen desconocido: 403
            self.assertEqual(self.request("GET", "/cases").status_code, 403)
            self.assertEqual(self.request("GET", "/cases", headers={"X-Legal-Access-Key": "mala"}).status_code, 403)
            self.assertEqual(self.request("GET", "/cases", headers={"X-Legal-Access-Key": "Secreta-Luchador-2027", "Origin": "https://evil.example"}).status_code, 403)
            # Con clave correcta y origen SWA oficial: 200 y adjuntos en Blob Storage
            hdrs = {"X-Legal-Access-Key": "Secreta-Luchador-2027", "Origin": "https://witty-island-0859de90f.4.azurestaticapps.net"}
            created = self.request("POST", "/cases", json=self.payload, headers=hdrs)
            self.assertEqual(created.status_code, 200, created.text)
            cid = created.json()["id"]
            ev = self.request("POST", f"/cases/{cid}/events", json={"tipo": "Carta documento recibida", "fecha": "2026-12-31", "detalle": "Cloud"}, headers=hdrs)
            eid = ev.json()["id"]
            up = self.request("POST", f"/cases/{cid}/events/{eid}/attachments", files={"file": ("cd.pdf", b"%PDF-1.4\ncloud", "application/pdf")}, headers=hdrs)
            self.assertEqual(up.status_code, 200, up.text)
            did = up.json()["id"]
            self.assertIn(f"legal_cases/{cid}/{did}", stored)
            dl = self.request("GET", f"/cases/{cid}/attachments/{did}", headers=hdrs)
            self.assertEqual(dl.status_code, 200)
            self.assertTrue(dl.content.startswith(b"%PDF-1.4"))
