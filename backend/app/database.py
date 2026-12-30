import json
import os
from datetime import date, datetime, timedelta
from typing import Any
from sqlalchemy import Column, DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import BASE_DIR
from .lct import hoy_ar, semilla

Base = declarative_base()

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"sqlite:///{(BASE_DIR / 'data' / 'rrhh_local.db').as_posix()}",
).strip()


class EmpleadoSQL(Base):
    __tablename__ = "empleados"

    id = Column(String(40), primary_key=True)
    nombre = Column(String(160), nullable=False)
    dni = Column(String(30))
    razon_social = Column(String(80), index=True)
    sucursal = Column(String(80))
    local = Column(String(80), index=True)
    unidad_negocio = Column(String(100))
    rol = Column(String(120))
    fecha_ingreso = Column(String(20))
    jornada_horaria = Column(String(120))
    dias_laborables = Column(String(120))
    mensual_ars = Column(Float)
    estado_laboral = Column(String(40), default="Activo")
    actualizado_en = Column(DateTime, default=datetime.utcnow)


class AusentismoEventoSQL(Base):
    __tablename__ = "ausentismo_eventos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    employee_id = Column(String(40), index=True, nullable=False)
    nombre = Column(String(160), nullable=False)
    razon_social = Column(String(80), index=True)
    local = Column(String(80), index=True)
    unidad_negocio = Column(String(100))
    tipo = Column(String(40), nullable=False)  # Inasistencia | Enfermedad | ART
    mes = Column(String(20), nullable=False)   # YYYY-MM
    dias = Column(Integer, default=1)
    horas_estimadas = Column(Float, default=8.0)
    es_simulacion = Column(Integer, default=1)


class LibretaSanitariaSQL(Base):
    __tablename__ = "libretas_sanitarias"

    employee_id = Column(String(40), primary_key=True)
    nombre = Column(String(160), nullable=False)
    razon_social = Column(String(80))
    local = Column(String(80))
    unidad_negocio = Column(String(100))
    fecha_emision = Column(String(20))
    fecha_vencimiento = Column(String(20))
    es_simulacion = Column(Integer, default=1)


class EstadoOperativoSQL(Base):
    """Persiste el estado operativo JSON (solicitudes, vacaciones, anticipos, reemplazos, alertas, auditoría) en Azure SQL."""
    __tablename__ = "estado_operativo"

    clave = Column(String(64), primary_key=True)
    payload_json = Column(Text, nullable=False)
    actualizado_en = Column(DateTime, default=datetime.utcnow)


class ContribucionPatronalSQL(Base):
    """Perfil individual por vigencia; conserva el recibo histórico y sus bases."""
    __tablename__ = "rrhh_contribuciones_patronales"

    employee_id = Column(String(40), primary_key=True)
    periodo = Column(String(7), primary_key=True)
    fuente = Column(String(20), nullable=False)
    payload_json = Column(Text, nullable=False)
    actualizado_por = Column(String(120), nullable=False, default="Administrador")
    actualizado_en = Column(DateTime, default=datetime.utcnow, nullable=False)


class LegajoDocumentoSQL(Base):
    __tablename__ = "legajo_documentos"

    id = Column(String(40), primary_key=True)
    employee_id = Column(String(40), index=True, nullable=False)
    categoria = Column(String(80), nullable=False)
    nombre_archivo = Column(String(255), nullable=False)
    blob_path = Column(String(400), nullable=False)
    content_type = Column(String(120))
    tamano_bytes = Column(Integer, default=0)
    fecha_vencimiento = Column(String(20), nullable=True)
    subido_por = Column(String(120), default="Administrador")
    fecha_subida = Column(DateTime, default=datetime.utcnow)


class ControlDocumentoSQL(Base):
    """Requirements and dates of employee habilitations; attachments remain in legajo_documentos."""
    __tablename__ = "controles_documentales"

    employee_id = Column(String(40), primary_key=True)
    categoria_key = Column(String(100), primary_key=True)
    categoria = Column(String(80), nullable=False)
    requerida = Column(Integer, nullable=False, default=1)
    fecha_emision = Column(String(20), nullable=True)
    fecha_vencimiento = Column(String(20), nullable=True)
    clases = Column(String(100), nullable=True)
    numero_documento = Column(String(80), nullable=True)
    actualizado_en = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)


class LegajoUniformeSQL(Base):
    __tablename__ = "legajo_uniformes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    employee_id = Column(String(40), index=True, nullable=False)
    fecha = Column(String(20), nullable=False)
    tipo_epp = Column(String(120), nullable=False)
    cantidad = Column(Integer, default=1)
    registrado_por = Column(String(120), default="Administrador")
    creado_en = Column(DateTime, default=datetime.utcnow)


class LegajoEventoSQL(Base):
    __tablename__ = "legajo_eventos_historial"

    id = Column(Integer, primary_key=True, autoincrement=True)
    employee_id = Column(String(40), index=True, nullable=False)
    clase_evento = Column(String(80), nullable=False)
    fecha = Column(String(20), nullable=False)
    detalle = Column(Text, default="")
    es_sancion = Column(Integer, default=0)
    registrado_por = Column(String(120), default="Administrador")
    creado_en = Column(DateTime, default=datetime.utcnow)


class HoraExtraSQL(Base):
    __tablename__ = "horas_extra"

    id = Column(Integer, primary_key=True, autoincrement=True)
    employee_id = Column(String(40), index=True, nullable=False)
    nombre = Column(String(160), nullable=False)
    razon_social = Column(String(80), index=True)
    local = Column(String(80), index=True)
    unidad_negocio = Column(String(100))
    fecha = Column(String(20), nullable=False)  # YYYY-MM-DD
    mes = Column(String(20), index=True, nullable=False)  # YYYY-MM
    horas = Column(Float, nullable=False)
    recargo_pct = Column(Integer, default=50)  # 50 (hábil) o 100 (sáb >13h / dom / feriado)
    valor_hora_base = Column(Float, default=0.0)
    valor_hora_extra = Column(Float, default=0.0)
    costo_total_ars = Column(Float, default=0.0)
    justificacion = Column(Text, default="")
    estado = Column(String(30), default="Pendiente")  # Pendiente | Aprobada | Rechazada
    creado_en = Column(DateTime, default=datetime.utcnow)


class ActividadAuditoriaSQL(Base):
    """Registro persistente en Azure SQL de ingresos y acciones relevantes en lenguaje amigable."""
    __tablename__ = "actividad_auditoria"

    id = Column(Integer, primary_key=True, autoincrement=True)
    fecha_hora = Column(String(32), nullable=False)  # DD/MM/YYYY HH:MM:SS (hora AR)
    usuario = Column(String(160), nullable=False, index=True)
    seccion = Column(String(80), nullable=False)
    accion = Column(String(120), nullable=False)
    detalle = Column(Text, default="")
    creado_en = Column(DateTime, default=datetime.utcnow)


class ProvisionObjetivoSQL(Base):
    """Metas mensuales versionadas de provisión (compatible con SQLite y Azure SQL)."""
    __tablename__ = "rrhh_provision_objetivos"

    local = Column(String(80), primary_key=True)
    concepto = Column(String(40), primary_key=True)
    mes = Column(String(10), primary_key=True)
    version = Column(Integer, primary_key=True)
    centavos = Column(Integer, nullable=False)
    fecha_limite = Column(String(20), nullable=False)
    base_json = Column(Text, nullable=False)
    motivo = Column(Text, nullable=False)
    creado_en = Column(String(40), nullable=False)


class ProvisionMovimientoSQL(Base):
    """Movimientos efectivos de ahorro/pago/retiro/reversión (compatible con SQLite y Azure SQL)."""
    __tablename__ = "rrhh_provision_movimientos"

    id = Column(String(64), primary_key=True)
    local = Column(String(80), nullable=False, index=True)
    concepto = Column(String(40), nullable=False, index=True)
    fecha = Column(String(20), nullable=False, index=True)
    tipo = Column(String(20), nullable=False)  # ahorro | pago | retiro | reversion
    centavos = Column(Integer, nullable=False)
    nota = Column(Text, nullable=False)
    creado_en = Column(String(40), nullable=False)
    reversa_de = Column(String(64), nullable=True, unique=True)


class ConciliacionProvisionSQL(Base):
    """Conciliaciones manuales con saldo externo (Mercado Pago), compatible con SQLite y Azure SQL."""
    __tablename__ = "rrhh_provision_conciliaciones"

    id = Column(String(64), primary_key=True)
    local = Column(String(80), nullable=False, index=True)
    concepto = Column(String(40), nullable=False, index=True)
    fecha = Column(String(20), nullable=False, index=True)
    saldo_externo_centavos = Column(Integer, nullable=False)
    saldo_sistema_centavos = Column(Integer, nullable=False)
    diferencia_centavos = Column(Integer, nullable=False)
    nota = Column(Text, nullable=False)
    creado_en = Column(String(40), nullable=False)


class HoraExtraPlanSQL(Base):
    """Planificación de intervalos y decisiones de horas extra (compatible con SQLite y Azure SQL)."""
    __tablename__ = "rrhh_horas_extra_plan"

    overtime_id = Column(Integer, primary_key=True)
    request_id = Column(String(64), nullable=False, unique=True, index=True)
    inicio = Column(Integer, nullable=False)
    fin = Column(Integer, nullable=False)
    solicitante = Column(String(120), nullable=False)
    revisor = Column(String(120), nullable=True)
    decision_en = Column(String(40), nullable=True)
    motivo_decision = Column(Text, nullable=True)


connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, pool_pre_ping=True, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def db_backend_name() -> str:
    if DATABASE_URL.startswith("mssql"):
        return "azure_sql_db_luchador_rrhh"
    return "local_sqlite"


def init_sql_database(employees: list[dict[str, Any]]) -> dict[str, Any]:
    """Crea las tablas en Azure SQL (o SQLite local) y siembra empleados, ausentismo y libretas si están vacías."""
    try:
        from sqlalchemy import text

        Base.metadata.create_all(bind=engine)
        # Migración idempotente: agregar columna numero_documento si la tabla ya existía sin ella
        try:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE controles_documentales ADD numero_documento VARCHAR(80)"))
        except Exception:
            pass
        db = SessionLocal()
        try:
            # 1. Seed empleados
            emp_count = db.query(EmpleadoSQL).count()
            if emp_count == 0 and employees:
                for e in employees:
                    db.add(
                        EmpleadoSQL(
                            id=e["id"],
                            nombre=e["nombre"],
                            dni=e.get("dni", ""),
                            razon_social=e.get("razon_social", ""),
                            sucursal=e.get("sucursal", ""),
                            local=e.get("local", ""),
                            unidad_negocio=e.get("unidad_negocio", ""),
                            rol=e.get("rol", ""),
                            fecha_ingreso=e.get("fecha_ingreso"),
                            jornada_horaria=e.get("jornada_horaria", ""),
                            dias_laborables=e.get("dias_laborables", ""),
                            mensual_ars=e.get("mensual_ars"),
                            estado_laboral=e.get("estado_laboral", "Activo"),
                        )
                    )
                db.commit()
                emp_count = len(employees)

            # 2. Seed ausentismo demo (inspirado en Monitor Gerencial V3/V4: Inasistencia vs Enfermedad vs ART)
            aus_count = db.query(AusentismoEventoSQL).count()
            if aus_count == 0 and employees:
                hoy = hoy_ar()
                meses = [
                    (hoy.replace(day=1) - timedelta(days=30 * i)).strftime("%Y-%m")
                    for i in range(5, -1, -1)
                ]
                for e in employees:
                    s = semilla("aus-" + e["id"])
                    horas_dia = float(e.get("horas_diarias") or 8.0)
                    for idx_m, mes in enumerate(meses):
                        h = (s + idx_m * 17) % 100
                        if h < 34:
                            dias = 1 + (h % 3)
                            db.add(
                                AusentismoEventoSQL(
                                    employee_id=e["id"],
                                    nombre=e["nombre"],
                                    razon_social=e["razon_social"],
                                    local=e["local"],
                                    unidad_negocio=e["unidad_negocio"],
                                    tipo="Inasistencia",
                                    mes=mes,
                                    dias=dias,
                                    horas_estimadas=round(dias * horas_dia, 1),
                                    es_simulacion=1,
                                )
                            )
                        elif h < 48:
                            dias = 1 + (h % 4)
                            db.add(
                                AusentismoEventoSQL(
                                    employee_id=e["id"],
                                    nombre=e["nombre"],
                                    razon_social=e["razon_social"],
                                    local=e["local"],
                                    unidad_negocio=e["unidad_negocio"],
                                    tipo="Enfermedad",
                                    mes=mes,
                                    dias=dias,
                                    horas_estimadas=round(dias * horas_dia, 1),
                                    es_simulacion=1,
                                )
                            )
                        elif h < 54:
                            dias = 2 + (h % 5)
                            db.add(
                                AusentismoEventoSQL(
                                    employee_id=e["id"],
                                    nombre=e["nombre"],
                                    razon_social=e["razon_social"],
                                    local=e["local"],
                                    unidad_negocio=e["unidad_negocio"],
                                    tipo="ART",
                                    mes=mes,
                                    dias=dias,
                                    horas_estimadas=round(dias * horas_dia, 1),
                                    es_simulacion=1,
                                )
                            )
                db.commit()

            # 3. Seed libretas sanitarias (vencidas, próximas 30d y vigentes)
            lib_count = db.query(LibretaSanitariaSQL).count()
            if lib_count == 0 and employees:
                hoy = hoy_ar()
                for e in employees:
                    s = semilla("lib-" + e["id"]) % 10
                    if s < 2:
                        delta = -(10 + (s * 15))  # Vencida
                    elif s < 4:
                        delta = 8 + (s * 5)       # Próxima a vencer (<= 30 días)
                    else:
                        delta = 90 + (s * 30)     # Vigente
                    venc = hoy + timedelta(days=delta)
                    emis = venc - timedelta(days=365)
                    db.add(
                        LibretaSanitariaSQL(
                            employee_id=e["id"],
                            nombre=e["nombre"],
                            razon_social=e["razon_social"],
                            local=e["local"],
                            unidad_negocio=e["unidad_negocio"],
                            fecha_emision=emis.isoformat(),
                            fecha_vencimiento=venc.isoformat(),
                            es_simulacion=1,
                        )
                    )
                db.commit()

            return {"ok": True, "backend": db_backend_name(), "empleados_sql": emp_count}
        finally:
            db.close()
    except Exception as exc:
        return {"ok": False, "backend": db_backend_name(), "error": str(exc)}


def load_sql_state(clave: str = "rrhh_runtime") -> dict[str, Any] | None:
    try:
        db = SessionLocal()
        try:
            row = db.query(EstadoOperativoSQL).filter_by(clave=clave).first()
            if row and row.payload_json:
                return json.loads(row.payload_json)
            return None
        finally:
            db.close()
    except Exception:
        return None


def save_sql_state(data: dict[str, Any], clave: str = "rrhh_runtime", *, strict: bool = False) -> None:
    try:
        db = SessionLocal()
        try:
            payload = json.dumps(data, ensure_ascii=False)
            row = db.query(EstadoOperativoSQL).filter_by(clave=clave).first()
            if row:
                row.payload_json = payload
                row.actualizado_en = datetime.utcnow()
            else:
                db.add(EstadoOperativoSQL(clave=clave, payload_json=payload))
            db.commit()
        finally:
            db.close()
    except Exception:
        if strict:
            raise
