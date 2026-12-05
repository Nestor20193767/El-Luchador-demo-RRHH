from typing import Any, Optional
from pydantic import BaseModel, Field


class EmployeeUpdate(BaseModel):
    cuil: Optional[str] = None
    domicilio: Optional[str] = None
    celular: Optional[str] = None
    art_aseguradora: Optional[str] = None
    art_poliza: Optional[str] = None
    art_vencimiento: Optional[str] = None
    obra_social: Optional[str] = None
    prepaga: Optional[str] = None
    estado_laboral: Optional[str] = None
    contacto_emergencia: Optional[str] = None
    confirmar_domicilio: Optional[bool] = False
    usuario: str = "Administrador"
    rol: str = "Administrador General"


class VacationCreate(BaseModel):
    employee_id: str
    tipo: str = "Vacaciones LCT"
    inicio: str  # YYYY-MM-DD
    fin: str     # YYYY-MM-DD
    observacion: str = ""
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


class VacationAction(BaseModel):
    estado: str  # Aprobada | Rechazada
    observacion: str = ""
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


class AdvanceCreate(BaseModel):
    employee_id: str
    monto: float = Field(..., gt=0)
    fecha_pago_prevista: str
    motivo: str = ""
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


class AdvanceAction(BaseModel):
    estado: str  # Aprobado | Pagado | Descontado | Rechazado
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


class ReplacementCreate(BaseModel):
    fecha: str
    employee_id: str
    turno: str
    reemplazo_por: str = ""
    usuario: str = "Administrador"
    rol: str = "Responsable de Sucursal"


class AlertAction(BaseModel):
    estado: str  # Pendiente | En_Proceso | Resuelto
    enviar_whatsapp: bool = False
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


class AgentQueryRequest(BaseModel):
    prompt: str = Field(..., min_length=2)
    session_id: Optional[str] = None
    role: str = "Gerente de Recursos Humanos"
    filters: Optional[dict[str, Any]] = None


class AgentToolCallRequest(BaseModel):
    tool_name: str
    arguments: dict[str, Any] = Field(default_factory=dict)
    agent_id: str = "external-agent"
