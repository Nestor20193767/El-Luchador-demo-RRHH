import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")

DATA_DIR = BASE_DIR / "data"
DATA_SOURCE = os.getenv("DATA_SOURCE", "excel")
EXCEL_PATH = Path(os.getenv("EXCEL_PATH", str(DATA_DIR / "sueldos.xlsx")))
if not EXCEL_PATH.is_absolute():
    EXCEL_PATH = BASE_DIR / EXCEL_PATH
STATE_PATH = DATA_DIR / "runtime_state.json"
CORS_ORIGINS = [
    o.strip()
    for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
    if o.strip()
]

RAZONES_SOCIALES = ["Misión", "Il Comendatori"]

SUCURSALES_INFO = {
    "Entrada": {
        "numero": 1,
        "nombre_completo": "Sucursal 1 Entrada",
        "razon_social": "Misión",
        "localidad": "Pilar",
    },
    "Ruta 26": {
        "numero": 2,
        "nombre_completo": "Sucursal 2 Ruta 26",
        "razon_social": "Il Comendatori",
        "localidad": "Del Viso",
    },
    "Colectora": {
        "numero": 3,
        "nombre_completo": "Sucursal 3 Colectora",
        "razon_social": "Il Comendatori",
        "localidad": "Escobar",
    },
    "Savio": {
        "numero": 4,
        "nombre_completo": "Sucursal 4 Savio",
        "razon_social": "Misión",
        "localidad": "Maquinista Savio",
    },
}

ROLES_RBAC = [
    "Administrador General",
    "Gerente de Recursos Humanos",
    "Responsable de Sucursal",
    "Supervisor de Área",
    "Asesor Laboral / Auditor",
]

UNIDADES_NEGOCIO = [
    "Carnicería",
    "Verdulería",
    "Cajas / Facturación",
    "Fiambrería",
    "Producción / Avícola",
    "Almacén",
    "Administración y Dirección",
    "Mantenimiento",
    "Reparto / Logística",
]

DOTACION_MINIMA_DEFECTO = {
    "Carnicería": 2,
    "Verdulería": 2,
    "Cajas / Facturación": 1,
    "Fiambrería": 1,
    "Producción / Avícola": 1,
    "Almacén": 1,
    "Administración y Dirección": 1,
    "Mantenimiento": 1,
    "Reparto / Logística": 1,
}

UNIFORMES_CATALOGO_DEFECTO = [
    "Pantalón",
    "Remera",
    "Chomba",
    "Buzo / Campera",
    "Delantal",
    "Campera térmica",
    "Calzado de seguridad / Botas",
    "Guantes de corte / EPP",
    "Cofia / Gorra",
    "Otro (especificar)",
]

MESES = [
    "Enero", "Febrero", "Marzo", "Abril",
    "Mayo", "Junio", "Julio", "Agosto",
    "Septiembre", "Octubre", "Noviembre", "Diciembre",
]

DIAS_SEMANA = [
    "Lunes", "Martes", "Miércoles",
    "Jueves", "Viernes", "Sábado", "Domingo",
]
