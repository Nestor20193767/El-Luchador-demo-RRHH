import json
import uuid
from datetime import date
from pathlib import Path
from typing import Any

from .config import STATE_PATH
from .database import load_sql_state, save_sql_state
from .lct import ahora_ar_str, hoy_ar


class RuntimeStateStore:
    """Almacenamiento operativo local en JSON (vacaciones, anticipos, reemplazos, alertas, auditoría)."""

    def __init__(self, path: Path = STATE_PATH):
        self.path = path
        self.data: dict[str, Any] = {
            "employee_overrides": {},
            "vacations": [],
            "advances": [],
            "replacements": {},
            "alerts_state": {},
            "audit_log": [],
        }
        self._load()

    def _load(self) -> None:
        sql_loaded = load_sql_state()
        if isinstance(sql_loaded, dict):
            self.data.update(sql_loaded)
        elif self.path.exists():
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self.data.update(loaded)
            except Exception:
                pass
        if not self.data["audit_log"]:
            self.add_audit(
                usuario="Sistema",
                rol="Administrador General",
                accion="INICIALIZACION",
                entidad="Plataforma RRHH",
                detalle="Backend FastAPI inicializado con persistencia SQL (Azure SQL / SQLite).",
            )

    def save(self) -> None:
        save_sql_state(self.data)
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            self.path.write_text(
                json.dumps(self.data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        except Exception:
            pass

    def add_audit(self, usuario: str, rol: str, accion: str, entidad: str, detalle: str) -> dict[str, Any]:
        friendly_actions = {
            "ACTUALIZAR_LEGAJO": "Actualizó legajo de trabajador",
            "ALTA_TRABAJADOR": "Confirmó contratación (Alta)",
            "BAJA_TRABAJADOR": "Confirmó desvinculación (Baja)",
            "REINGRESO_TRABAJADOR": "Confirmó reingreso de trabajador",
            "CREAR_VACACION": "Registró solicitud de vacaciones",
            "RESOLVER_VACACION": "Confirmó resolución de vacaciones",
            "CREAR_ANTICIPO": "Registró anticipo de sueldo",
            "RESOLVER_ANTICIPO": "Confirmó resolución de anticipo",
            "CAMBIO_TURNO": "Confirmó asignación/cambio de turno",
            "RESOLVER_ALERTA": "Gestionó alerta operativa",
        }
        accion_amigable = friendly_actions.get(accion, accion.replace("_", " ").capitalize() if "_" in accion else accion)
        ts = ahora_ar_str()
        entry = {
            "id": str(uuid.uuid4())[:8],
            "timestamp": ts,
            "usuario": usuario,
            "rol": rol,
            "accion": accion_amigable,
            "entidad": entidad,
            "detalle": detalle,
        }
        self.data["audit_log"].insert(0, entry)
        self.data["audit_log"] = self.data["audit_log"][:500]
        # Persistir también en la tabla SQL dedicada actividad_auditoria
        try:
            from app.database import ActividadAuditoriaSQL, Base, SessionLocal, engine

            Base.metadata.create_all(bind=engine)
            db = SessionLocal()
            try:
                db.add(
                    ActividadAuditoriaSQL(
                        fecha_hora=ts,
                        usuario=usuario,
                        seccion=entidad or "Plataforma RRHH",
                        accion=accion_amigable,
                        detalle=detalle,
                    )
                )
                db.commit()
            finally:
                db.close()
        except Exception:
            pass
        self.save()
        return entry

    def log_audit(
        self,
        usuario: str = "Administrador",
        rol: str = "Gerente de Recursos Humanos",
        modulo: str = "RRHH",
        accion: str = "",
        detalle: str = "",
    ) -> dict[str, Any]:
        return self.add_audit(
            usuario=usuario,
            rol=rol,
            accion=accion,
            entidad=modulo,
            detalle=detalle,
        )

    def update_employee_override(
        self,
        emp_id: str,
        updates: dict[str, Any],
        usuario: str = "Administrador",
        rol: str = "Gerente de Recursos Humanos",
    ) -> dict[str, Any]:
        return self.update_employee(emp_id=emp_id, updates=updates, usuario=usuario, rol=rol)

    def apply_employee_overrides(self, employees: list[dict[str, Any]]) -> list[dict[str, Any]]:
        overrides = self.data.get("employee_overrides", {})
        result = []
        for emp in employees:
            merged = dict(emp)
            ov = overrides.get(emp["id"])
            if ov:
                merged.update(ov)
            result.append(merged)
        return result

    def update_employee(self, emp_id: str, updates: dict[str, Any], usuario: str, rol: str) -> dict[str, Any]:
        overrides = self.data.setdefault("employee_overrides", {})
        current = overrides.get(emp_id, {})
        clean = {k: v for k, v in updates.items() if v is not None}
        if clean.pop("confirmar_domicilio", False):
            clean["ultima_confirmacion_domicilio"] = hoy_ar().isoformat()
        current.update(clean)
        overrides[emp_id] = current
        self.add_audit(
            usuario=usuario,
            rol=rol,
            accion="ACTUALIZAR_LEGAJO",
            entidad=f"Empleado {emp_id}",
            detalle=f"Campos actualizados: {', '.join(clean.keys()) or 'sin cambios'}",
        )
        return current

    def create_vacation(
        self,
        employee: dict[str, Any],
        tipo: str,
        inicio: str,
        fin: str,
        observacion: str,
        usuario: str,
        rol: str,
    ) -> dict[str, Any]:
        d_ini = date.fromisoformat(inicio)
        d_fin = date.fromisoformat(fin)
        dias = max(1, (d_fin - d_ini).days + 1)
        item = {
            "id": f"VAC-{str(uuid.uuid4())[:6].upper()}",
            "employee_id": employee["id"],
            "nombre": employee["nombre"],
            "local": employee["local"],
            "unidad_negocio": employee["unidad_negocio"],
            "tipo": tipo,
            "inicio": inicio,
            "fin": fin,
            "dias": dias,
            "estado": "Pendiente",
            "observacion": observacion,
            "creado_en": ahora_ar_str(),
            "resuelto_por": None,
        }
        self.data["vacations"].insert(0, item)
        self.add_audit(
            usuario=usuario,
            rol=rol,
            accion="SOLICITUD_VACACIONES",
            entidad=employee["id"],
            detalle=f"{tipo} del {inicio} al {fin} ({dias} días corridos).",
        )
        return item

    def update_vacation_status(
        self, vac_id: str, estado: str, observacion: str, usuario: str, rol: str
    ) -> dict[str, Any] | None:
        for item in self.data["vacations"]:
            if item["id"] == vac_id:
                item["estado"] = estado
                if observacion:
                    item["observacion"] = observacion
                item["resuelto_por"] = usuario
                item["resuelto_en"] = ahora_ar_str()
                self.add_audit(
                    usuario=usuario,
                    rol=rol,
                    accion=f"VACACIONES_{estado.upper()}",
                    entidad=item["employee_id"],
                    detalle=f"Solicitud {vac_id} marcada como {estado}.",
                )
                return item
        return None

    def create_advance(
        self,
        employee: dict[str, Any],
        monto: float,
        fecha_pago_prevista: str,
        motivo: str,
        usuario: str,
        rol: str,
    ) -> dict[str, Any]:
        mensual = employee.get("mensual_ars") or 0
        porcentaje = round((monto / mensual) * 100, 1) if mensual > 0 else None
        supera_tope = bool(porcentaje is not None and porcentaje > 30.0)
        item = {
            "id": f"ANT-{str(uuid.uuid4())[:6].upper()}",
            "employee_id": employee["id"],
            "nombre": employee["nombre"],
            "local": employee["local"],
            "monto": round(monto, 2),
            "porcentaje_sueldo": porcentaje,
            "supera_tope_30": supera_tope,
            "fecha_solicitud": hoy_ar().isoformat(),
            "fecha_pago_prevista": fecha_pago_prevista,
            "motivo": motivo,
            "estado": "Solicitado",
            "saldo_pendiente": round(monto, 2),
            "creado_en": ahora_ar_str(),
        }
        self.data["advances"].insert(0, item)
        self.add_audit(
            usuario=usuario,
            rol=rol,
            accion="SOLICITUD_ANTICIPO",
            entidad=employee["id"],
            detalle=f"Anticipo por ARS {monto:,.2f} (pago previsto {fecha_pago_prevista}).",
        )
        return item

    def update_advance_status(
        self, adv_id: str, estado: str, usuario: str, rol: str
    ) -> dict[str, Any] | None:
        for item in self.data["advances"]:
            if item["id"] == adv_id:
                item["estado"] = estado
                if estado in ("Descontado", "Rechazado"):
                    item["saldo_pendiente"] = 0.0
                self.add_audit(
                    usuario=usuario,
                    rol=rol,
                    accion=f"ANTICIPO_{estado.upper()}",
                    entidad=item["employee_id"],
                    detalle=f"Anticipo {adv_id} actualizado a {estado}.",
                )
                return item
        return None

    def set_replacement(
        self, fecha: str, employee_id: str, turno: str, reemplazo_por: str, usuario: str, rol: str
    ) -> dict[str, Any]:
        key = f"{fecha}|{employee_id}"
        rec = {
            "fecha": fecha,
            "employee_id": employee_id,
            "turno": turno,
            "reemplazo_por": reemplazo_por,
            "actualizado_en": ahora_ar_str(),
        }
        self.data["replacements"][key] = rec
        self.add_audit(
            usuario=usuario,
            rol=rol,
            accion="ASIGNAR_REEMPLAZO",
            entidad=employee_id,
            detalle=f"Fecha {fecha}: turno '{turno}' (reemplazo: {reemplazo_por or 'N/A'}).",
        )
        return rec

    def update_alert_state(
        self, alert_id: str, estado: str, enviar_whatsapp: bool, usuario: str, rol: str
    ) -> dict[str, Any]:
        rec = self.data["alerts_state"].get(alert_id, {})
        rec["estado"] = estado
        if enviar_whatsapp:
            rec["enviada_whatsapp"] = True
            rec["whatsapp_enviado_en"] = ahora_ar_str()
        self.data["alerts_state"][alert_id] = rec
        self.add_audit(
            usuario=usuario,
            rol=rol,
            accion="GESTION_ALERTA",
            entidad=alert_id,
            detalle=f"Estado: {estado}" + (" | Notificación WhatsApp enviada" if enviar_whatsapp else ""),
        )
        return rec
