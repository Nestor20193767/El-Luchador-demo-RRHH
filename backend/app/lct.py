from datetime import date, datetime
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
    jornal_vacacional = sueldo_mensual / 25.0
    jornal_habitual = sueldo_mensual / 30.0
    monto_total_vacaciones = jornal_vacacional * dias_vacaciones
    plus_neto = (jornal_vacacional - jornal_habitual) * dias_vacaciones
    return round(jornal_vacacional, 2), round(monto_total_vacaciones, 2), round(plus_neto, 2)


def costo_laboral_total(sueldo_bruto: Optional[float]) -> dict:
    if sueldo_bruto is None:
        return {
            "bruto": None,
            "cargas_patronales": None,
            "art": None,
            "provision_sac": None,
            "cargas_sac": None,
            "costo_total_mensual": None,
            "costo_total_anual": None,
        }
    cargas_patronales = sueldo_bruto * 0.240
    art = sueldo_bruto * 0.030
    provision_sac = sueldo_bruto * (1.0 / 12.0)
    cargas_sac = provision_sac * 0.240
    costo_mensual = sueldo_bruto + cargas_patronales + art + provision_sac + cargas_sac
    return {
        "bruto": round(sueldo_bruto, 2),
        "cargas_patronales": round(cargas_patronales, 2),
        "art": round(art, 2),
        "provision_sac": round(provision_sac, 2),
        "cargas_sac": round(cargas_sac, 2),
        "costo_total_mensual": round(costo_mensual, 2),
        "costo_total_anual": round(costo_mensual * 12.0, 2),
    }


def feriados_argentina(anio: int) -> dict[str, str]:
    try:
        feriados_ar = holidays.Argentina(years=[anio])
        return {fecha.isoformat(): nombre for fecha, nombre in feriados_ar.items()}
    except Exception:
        return {}
