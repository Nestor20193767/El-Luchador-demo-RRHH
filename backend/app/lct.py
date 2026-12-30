from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import unicodedata
from typing import Optional
from zoneinfo import ZoneInfo
import holidays


def hoy_ar() -> date:
    try:
        return datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).date()
    except Exception:
        return date.today()


def ahora_ar_str() -> str:
    try:
        return datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).strftime("%Y-%m-%d %H:%M:%S")
    except Exception:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def norm(txt: object) -> str:
    if txt is None:
        return ""
    s = str(txt).strip().lower()
    return unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("utf-8")


def semilla(valor: object) -> int:
    return int(hashlib.md5(str(valor).encode("utf-8")).hexdigest()[:8], 16)


def area_de_rol(rol: str) -> str:
    r = norm(rol)
    if any(k in r for k in ["cortador", "carnic"]):
        return "Carnicería"
    if any(k in r for k in ["verdulero", "verdul"]):
        return "Verdulería"
    if any(k in r for k in ["cajer", "factur"]):
        return "Cajas / Facturación"
    if any(k in r for k in ["fiambr"]):
        return "Fiambrería"
    if any(k in r for k in ["produccion", "avicol"]):
        return "Producción / Avícola"
    if any(k in r for k in ["almacen"]):
        return "Almacén"
    if any(k in r for k in ["gerente", "admin", "direccion"]):
        return "Administración y Dirección"
    return "Operaciones Generales"


def calcular_edad(fecha_nac: Optional[date], fecha_ref: Optional[date] = None) -> Optional[int]:
    if not fecha_nac:
        return None
    ref = fecha_ref or hoy_ar()
    return ref.year - fecha_nac.year - ((ref.month, ref.day) < (fecha_nac.month, fecha_nac.day))


def calcular_antiguedad_exacta(fecha_ingreso: Optional[date], fecha_ref: Optional[date] = None):
    if not fecha_ingreso:
        return None, None, None, "Sin registrar"
    ref = fecha_ref or hoy_ar()
    anios = ref.year - fecha_ingreso.year
    meses = ref.month - fecha_ingreso.month
    dias = ref.day - fecha_ingreso.day
    if dias < 0:
        meses -= 1
        dias += 30
    if meses < 0:
        anios -= 1
        meses += 12
    anios = max(0, anios)
    meses = max(0, meses)
    dias = max(0, dias)
    return anios, meses, dias, f"{anios}a {meses}m {dias}d"


def escala_vacaciones_lct(antiguedad_anios: Optional[int]) -> Optional[int]:
    if antiguedad_anios is None:
        return None
    if antiguedad_anios <= 5:
        return 14
    if antiguedad_anios <= 10:
        return 21
    if antiguedad_anios <= 20:
        return 28
    return 35


def calcular_plus_vacacional(sueldo_mensual: Optional[float], dias_vacaciones: int):
    if sueldo_mensual is None:
        return None, None, None
    if sueldo_mensual <= 0 or dias_vacaciones <= 0:
        return 0.0, 0.0, 0.0
    sueldo = Decimal(str(sueldo_mensual))
    jornal_vacacional = sueldo / 25
    jornal_habitual = sueldo / 30
    monto_total_vacaciones = jornal_vacacional * dias_vacaciones
    plus_neto = (jornal_vacacional - jornal_habitual) * dias_vacaciones
    return tuple(float(x.quantize(Decimal("0.01"),rounding=ROUND_HALF_UP)) for x in (jornal_vacacional,monto_total_vacaciones,plus_neto))


def costo_laboral_total(sueldo_bruto: Optional[float]) -> dict:
    # Compatibility for repository/importers. RRHH recalculates with the effective employer rates.
    from .labor_costs import calculate
    return calculate(sueldo_bruto)


def feriados_argentina(anio: int) -> dict[str, str]:
    try:
        feriados_ar = holidays.Argentina(years=[anio])
        return {fecha.isoformat(): nombre for fecha, nombre in feriados_ar.items()}
    except Exception:
        return {}
