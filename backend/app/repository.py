from abc import ABC, abstractmethod
from datetime import date
from pathlib import Path
from typing import Any, Optional
import pandas as pd

from .config import EXCEL_PATH, SUCURSALES_INFO
from .lct import (
    area_de_rol,
    calcular_antiguedad_exacta,
    calcular_edad,
    costo_laboral_total,
    escala_vacaciones_lct,
    norm,
)


def _clean_text(v: Any) -> str:
    if pd.isna(v):
        return ""
    if isinstance(v, (int, float)) and float(v).is_integer():
        return str(int(v))
    return str(v).strip()


def _to_float(v: Any) -> Optional[float]:
    if pd.isna(v):
        return None
    try:
        val = float(v)
        return round(val, 2)
    except Exception:
        return None


def _to_date_iso(v: Any) -> Optional[str]:
    if pd.isna(v) or v is None:
        return None
    dt = pd.to_datetime(v, errors="coerce", dayfirst=True)
    if pd.isna(dt):
        return None
    return dt.date().isoformat()


class EmployeeRepository(ABC):
    """Abstracción de persistencia: hoy Excel local, mañana tabla en Microsoft Fabric."""

    source_name: str = "unknown"

    @abstractmethod
    def load_employees(self) -> list[dict[str, Any]]:
        raise NotImplementedError


class ExcelEmployeeRepository(EmployeeRepository):
    source_name = "local_excel_sueldos_xlsx"

    def __init__(self, excel_path: Path = EXCEL_PATH):
        self.excel_path = excel_path
        self._cache_mtime: Optional[float] = None
        self._cache_rows: list[dict[str, Any]] = []

    def load_employees(self) -> list[dict[str, Any]]:
        if not self.excel_path.exists():
            return []
        mtime = self.excel_path.stat().st_mtime
        if self._cache_mtime == mtime and self._cache_rows:
            return [dict(r) for r in self._cache_rows]

        raw = pd.read_excel(
            self.excel_path,
            sheet_name="Hoja1",
            header=None,
            engine="openpyxl",
            dtype=object,
        )
        encabezados = [
            "Razon social", "Sucursal", "Local", "Empleados", "Atiende al publico?", "Rol",
            "Nombre Excel", "Apellido", "Fecha de nacimiento", "DNI", "Fecha de ingreso",
            "Fecha de Reingreso 1", "Fecha de Reingreso 2", "Calle", "Nro", "Depto", "Localidad",
            "Celular", "Telefono fijo", "Horas diarias", "Horas semanales", "Jornada horaria",
            "Días laborables", "Salario en recibo de sueldo", "Semanal", "Salario mensual Calculo",
            "Aguinaldo junio", "Aguinaldo diciembre", "Semanas 2026", "Total (sin aguinaldo)",
            "semanal real", "Total real (sin aguinaldo)", "Diferencia",
        ]
        if raw.shape[1] < len(encabezados):
            raise ValueError("Formato de sueldos.xlsx inválido: columnas insuficientes.")

        df = raw.iloc[2:, : len(encabezados)].copy()
        df.columns = encabezados
        df["Fila Excel"] = df.index + 1
        df = df.loc[
            df["Empleados"].notna() & df["Sucursal"].notna() & df["Local"].notna()
        ].copy()
        df = df.loc[
            ~df["Empleados"].map(norm).isin(
                ["compras verduleria", "compras", "verduleria", "encargado", "natalia"]
            )
        ].copy()

        rows: list[dict[str, Any]] = []
        seen_ids: set[str] = set()

        for _, r in df.iterrows():
            nombre_excel = _clean_text(r["Nombre Excel"])
            apellido = _clean_text(r["Apellido"])
            rol = _clean_text(r["Rol"])
            empleados_col = _clean_text(r["Empleados"])
            sucursal_raw = _clean_text(r["Sucursal"])
            local_raw = _clean_text(r["Local"])
            razon_raw = _clean_text(r["Razon social"])

            nombre_visible = " ".join(x for x in (nombre_excel, apellido) if x) or (
                f"{rol or empleados_col} (sin nombre registrado)"
            )
            razon_social = (
                "Misión"
                if "mision" in norm(razon_raw)
                else ("Il Comendatori" if "comendatori" in norm(razon_raw) else razon_raw)
            )
            local = next((k for k in SUCURSALES_INFO if norm(k) == norm(local_raw)), local_raw)

            import re
            m_suc = re.search(r"(\d+)", sucursal_raw)
            num_suc = m_suc.group(1) if m_suc else "X"
            m_emp = re.match(r"(?i)^empleado\s+(\d+)$", empleados_col)
            if m_emp:
                emp_id = f"S{num_suc}-E{int(m_emp.group(1)):02d}"
            else:
                emp_id = f"S{num_suc}-{norm(rol).replace(' ', '-')}"
            if emp_id in seen_ids:
                emp_id = f"{emp_id}-{int(r['Fila Excel'])}"
            seen_ids.add(emp_id)

            unidad = area_de_rol(rol)
            fecha_nac_iso = _to_date_iso(r["Fecha de nacimiento"])
            fecha_ing_iso = _to_date_iso(r["Fecha de ingreso"])
            fecha_nac = date.fromisoformat(fecha_nac_iso) if fecha_nac_iso else None
            fecha_ing = date.fromisoformat(fecha_ing_iso) if fecha_ing_iso else None

            edad = calcular_edad(fecha_nac)
            ant_anios, ant_meses, ant_dias, ant_texto = calcular_antiguedad_exacta(fecha_ing)
            dias_vac_lct = escala_vacaciones_lct(ant_anios)

            mensual = _to_float(r["Salario mensual Calculo"])
            if mensual is not None and mensual < 0:
                mensual = None
            semanal_real = _to_float(r["semanal real"])
            mensual_real = (
                round(semanal_real * 52.0 / 12.0, 2)
                if semanal_real is not None and semanal_real >= 0
                else None
            )
            salario_recibo = _to_float(r["Salario en recibo de sueldo"])
            aguinaldo_jun = _to_float(r["Aguinaldo junio"])
            aguinaldo_dic = _to_float(r["Aguinaldo diciembre"])
            costo = costo_laboral_total(mensual)

            calle = _clean_text(r["Calle"])
            nro = _clean_text(r["Nro"])
            depto = _clean_text(r["Depto"])
            localidad = _clean_text(r["Localidad"])
            domicilio = ", ".join(
                x for x in (" ".join(p for p in [calle, nro] if p), depto, localidad) if x
            )

            rows.append(
                {
                    "id": emp_id,
                    "fila_excel": int(r["Fila Excel"]),
                    "nombre": nombre_visible,
                    "nombre_excel": nombre_excel,
                    "apellido": apellido,
                    "identidad_completa": bool(nombre_excel and apellido),
                    "dni": _clean_text(r["DNI"]),
                    "cuil": "Sin registrar",
                    "razon_social": razon_social,
                    "sucursal": sucursal_raw,
                    "local": local,
                    "unidad_negocio": unidad,
                    "rol": rol,
                    "atiende_publico": _clean_text(r["Atiende al publico?"]) or "Sin registrar",
                    "fecha_nacimiento": fecha_nac_iso,
                    "edad": edad,
                    "fecha_ingreso": fecha_ing_iso,
                    "fecha_reingreso_1": _to_date_iso(r["Fecha de Reingreso 1"]),
                    "fecha_reingreso_2": _to_date_iso(r["Fecha de Reingreso 2"]),
                    "antiguedad_anios": ant_anios,
                    "antiguedad_meses": ant_meses,
                    "antiguedad_dias": ant_dias,
                    "antiguedad_texto": ant_texto,
                    "dias_vacaciones_lct": dias_vac_lct,
                    "domicilio": domicilio or "Sin registrar",
                    "localidad": localidad,
                    "celular": _clean_text(r["Celular"]),
                    "telefono_fijo": _clean_text(r["Telefono fijo"]),
                    "horas_diarias": _to_float(r["Horas diarias"]),
                    "horas_semanales": _to_float(r["Horas semanales"]),
                    "jornada_horaria": _clean_text(r["Jornada horaria"]),
                    "dias_laborables": _clean_text(r["Días laborables"]),
                    "salario_recibo": salario_recibo,
                    "mensual_ars": mensual,
                    "mensual_real_ars": mensual_real,
                    "semanal_real_ars": semanal_real,
                    "semanal_excel_ars": _to_float(r["Semanal"]),
                    "aguinaldo_junio": aguinaldo_jun,
                    "aguinaldo_diciembre": aguinaldo_dic,
                    "costo_laboral": costo,
                    "art_aseguradora": "Sin registrar",
                    "art_poliza": "Sin registrar",
                    "art_vencimiento": None,
                    "obra_social": "Sin registrar",
                    "prepaga": "Sin registrar",
                    "contacto_emergencia": "Sin registrar",
                    "estado_laboral": "Activo",
                    "ultima_confirmacion_domicilio": None,
                }
            )

        self._cache_mtime = mtime
        self._cache_rows = rows
        return [dict(r) for r in rows]


class FabricTableRepository(EmployeeRepository):
    """
    Adaptador futuro para Microsoft Fabric (Lakehouse / Warehouse SQL Endpoint).
    Cuando se aprovisionen los recursos de Azure/Fabric, activar via DATA_SOURCE=fabric.
    """

    source_name = "microsoft_fabric_sql"

    def __init__(self, connection_string: str, table_name: str = "dbo.rrhh_empleados"):
        self.connection_string = connection_string
        self.table_name = table_name

    def load_employees(self) -> list[dict[str, Any]]:
        raise NotImplementedError(
            "FabricTableRepository está preparado para conectarse a Microsoft Fabric "
            f"({self.table_name}) una vez aprovisionados los recursos en Azure."
        )
