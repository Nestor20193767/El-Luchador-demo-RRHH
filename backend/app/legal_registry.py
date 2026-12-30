"""Private local legal-case records and cash-planning arithmetic.

All monetary amounts are integer ARS cents. Estimates are entered by staff
based on counsel's information; this module never decides legal liability.
"""
import json
from calendar import monthrange
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from sqlalchemy import BigInteger, Column, Integer, String, Text, ForeignKey
from sqlalchemy.orm import declarative_base

# Independent metadata: a regular RRHH startup or cloud deploy will not create
# the private legal tables. Only the protected local routes initialize them.
LegalBase = declarative_base()

STAGES = ("Negociación", "Conciliación", "Judicial", "Acuerdo", "Cerrado")
EVENT_TYPES = ("Carta documento recibida", "Carta documento enviada", "Comunicación con abogado",
               "Audiencia / reunión", "Notificación judicial", "Otro")
MOVEMENTS = ("ahorro", "pago_reserva", "pago_externo", "retiro")


class LegalCaseSQL(LegalBase):
    __tablename__ = "rrhh_legal_casos"
    id = Column(String(40), primary_key=True)
    version = Column(Integer, nullable=False, default=1)
    razon_social = Column(String(80), nullable=False, index=True)
    local = Column(String(80), nullable=True, index=True)
    fase = Column(String(40), nullable=False, index=True)
    payload_json = Column(Text, nullable=False)
    creado_en = Column(String(40), nullable=False)
    actualizado_en = Column(String(40), nullable=False)


class LegalEventSQL(LegalBase):
    __tablename__ = "rrhh_legal_eventos"
    id = Column(String(40), primary_key=True)
    caso_id = Column(String(40), ForeignKey("rrhh_legal_casos.id"), nullable=False, index=True)
    tipo = Column(String(80), nullable=False)
    fecha = Column(String(10), nullable=False)
    detalle = Column(Text, nullable=False)
    creado_en = Column(String(40), nullable=False)


class LegalAttachmentSQL(LegalBase):
    __tablename__ = "rrhh_legal_adjuntos"
    id = Column(String(40), primary_key=True)
    caso_id = Column(String(40), ForeignKey("rrhh_legal_casos.id"), nullable=False, index=True)
    evento_id = Column(String(40), ForeignKey("rrhh_legal_eventos.id"), nullable=False, index=True)
    nombre = Column(String(255), nullable=False)
    tipo = Column(String(60), nullable=False)
    bytes = Column(Integer, nullable=False)
    creado_en = Column(String(40), nullable=False)


class LegalTaskSQL(LegalBase):
    __tablename__ = "rrhh_legal_tareas"
    id = Column(String(40), primary_key=True)
    caso_id = Column(String(40), ForeignKey("rrhh_legal_casos.id"), nullable=False, index=True)
    tarea = Column(String(500), nullable=False)
    fecha_limite = Column(String(10), nullable=True)
    completada = Column(Integer, nullable=False, default=0)
    completada_en = Column(String(40), nullable=True)
    creado_en = Column(String(40), nullable=False)


class LegalMovementSQL(LegalBase):
    __tablename__ = "rrhh_legal_movimientos"
    id = Column(String(40), primary_key=True)
    caso_id = Column(String(40), ForeignKey("rrhh_legal_casos.id"), nullable=False, index=True)
    tipo = Column(String(40), nullable=False)
    fecha = Column(String(10), nullable=False)
    centavos = Column(BigInteger, nullable=False)
    nota = Column(String(500), nullable=False)
    creado_en = Column(String(40), nullable=False)
    # No usar unique=True sobre columna nullable porque Azure SQL solo admite un NULL en un índice UNIQUE estándar.
    # La unicidad de reversas se controla dentro del lock en reverse_movement().
    reversa_de = Column(String(40), nullable=True, index=True)


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def cents(value, *, required=False):
    if value in (None, "") and not required:
        return None
    if isinstance(value, bool):
        raise ValueError("Importe inválido.")
    try:
        number = Decimal(str(value))
        scaled = number * 100
        if not number.is_finite() or number < 0 or scaled != scaled.to_integral_value() or scaled > 10**15:
            raise ValueError("Importe inválido: positivo o cero, hasta dos decimales.")
        if required and scaled <= 0:
            raise ValueError("El movimiento debe ser mayor que cero.")
        return int(scaled)
    except (InvalidOperation, TypeError, OverflowError) as exc:
        raise ValueError("Importe inválido.") from exc


def ars(value):
    return format(Decimal(value)/100, ".2f") if value is not None else ""


def parse_iso(value, *, required=False):
    if not value and not required:
        return None
    try:
        if not isinstance(value, str) or len(value) != 10:
            raise ValueError()
        return date.fromisoformat(value).isoformat()
    except (ValueError, TypeError):
        raise ValueError("Fecha inválida. Usa AAAA-MM-DD.") from None


def reserve(payload, movements, today):
    """Remaining estimated obligation minus available reserved cash, never double-count payments."""
    reversed_ids = {m["reversa_de"] for m in movements if m["tipo"] == "reversion"}
    totals = {k: 0 for k in MOVEMENTS}
    for m in movements:
        if m["tipo"] in totals and m["id"] not in reversed_ids:
            totals[m["tipo"]] += m["centavos"]
    balance = totals["ahorro"] - totals["pago_reserva"] - totals["retiro"]
    paid = totals["pago_reserva"] + totals["pago_externo"]
    estimate = payload.get("estimado_centavos")
    outstanding = max(0, estimate-paid) if estimate is not None else None
    shortfall = max(0, outstanding-balance) if outstanding is not None else None
    deadline = date.fromisoformat(payload["fecha_objetivo"]) if payload.get("fecha_objetivo") else None
    available_days = (deadline-today).days+1 if deadline else None
    daily = weekly = monthly = None
    overdue = bool(deadline and deadline < today and shortfall is not None and shortfall>0)
    if shortfall is not None and available_days is not None:
        if shortfall == 0:
            daily = weekly = monthly = 0
        elif available_days > 0:
            # Amounts to reserve from today, calendar days including the target.
            daily = (shortfall+available_days-1)//available_days
            weekly = min(shortfall, daily*min(7,available_days))
            month_days = monthrange(today.year,today.month)[1]-today.day+1
            monthly = min(shortfall, daily*min(month_days,available_days))
    return {"estimado_centavos":estimate, "pagado_centavos":paid, "saldo_centavos":balance,
            "pendiente_centavos":outstanding, "faltante_centavos":shortfall,
            "diario_centavos":daily, "semanal_centavos":weekly, "mes_restante_centavos":monthly,
            "dias_restantes":max(0,available_days) if available_days is not None else None,
            "vencido":overdue, "fecha_objetivo":payload.get("fecha_objetivo"),
            "fecha_calculo":today.isoformat()}


def movement_dict(row):
    return {k:getattr(row,k) for k in ("id","tipo","fecha","centavos","nota","creado_en","reversa_de")}


def case_payload(row):
    return json.loads(row.payload_json)
