# -*- coding: utf-8 -*-
"""Listado laboral V4: importación local y conciliación estricta, sin subir datos privados.

Los archivos locales se leen bajo data/. No se fusionan personas por nombres
parecidos, no se infieren sucursales y un salario 0 no acredita remuneración.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date
from pathlib import Path

import pandas as pd

LISTADOS = {
    "MISION Listado de empleados.xlsx": "Misión",
    "IL COMENDATORI Listado de empleados.xlsx": "Il Comendatori",
}
CAMPOS_REQUERIDOS = {"Legajo", "Nombre", "Apellido", "CUIL", "Fecha de alta",
                      "Fecha de baja", "Categoría", "Puesto"}


def _texto(v) -> str:
    if v is None or (not isinstance(v, (list, dict)) and pd.isna(v)):
        return ""
    if isinstance(v, (float, int)) and not isinstance(v, bool):
        return str(int(v)) if float(v).is_integer() else str(v).strip()
    return str(v).strip()


def _normalizar(v) -> str:
    return unicodedata.normalize("NFKD", _texto(v)).encode("ascii", "ignore").decode().lower().strip()


def _fecha(v):
    if v is None or pd.isna(v) or _texto(v) == "":
        return None
    dt = pd.to_datetime(v, dayfirst=True, errors="coerce")
    return dt.date() if pd.notna(dt) else None


def _documento(v) -> str:
    return re.sub(r"\D", "", _texto(v))


def _dni_de_cuil(v) -> str:
    clave = _documento(v)
    return (clave[2:-1].lstrip("0") or "0") if len(clave) == 11 else ""


def _empresa(v) -> str:
    nom = _normalizar(v)
    if "mision" in nom:
        return "Misión"
    if "comendat" in nom or "commendat" in nom:
        return "Il Comendatori"
    return ""


def preparar_listado_v4(tabla: pd.DataFrame, empresa: str, fuente: str = "") -> pd.DataFrame:
    """Normaliza un listado del contador. No usa columnas salariales con ceros."""
    if fuente in LISTADOS and LISTADOS[fuente] != empresa:
        raise ValueError("La razón social no coincide con el nombre del archivo de origen")
    faltan = CAMPOS_REQUERIDOS - set(tabla.columns)
    if faltan:
        raise ValueError("Faltan columnas necesarias: " + ", ".join(sorted(faltan)))
    salida = []
    for _, fila in tabla.iterrows():
        cuil = _documento(fila.get("CUIL"))
        dni = _dni_de_cuil(cuil)
        if not dni:
            continue
        baja = _fecha(fila.get("Fecha de baja"))
        salida.append({
            "Legajo V4": _texto(fila.get("Legajo")),
            "Nombres V4": _texto(fila.get("Nombre")),
            "Apellido V4": _texto(fila.get("Apellido")),
            "CUIL V4": cuil,
            "DNI clave": dni,
            "Razón social V4": empresa,
            "Fecha alta V4": _fecha(fila.get("Fecha de alta")),
            "Fecha baja V4": baja,
            "Estado registral V4": "Baja informada" if baja else "Sin baja informada (no verifica actividad)",
            "Categoría V4": _texto(fila.get("Categoría")),
            "Puesto V4": _texto(fila.get("Puesto")),
            "Convenio V4": _texto(fila.get("Convenio Colectivo")),
            "Contratación V4": _texto(fila.get("Modalidad de contratación")),
            "Obra social V4": _texto(fila.get("Obra Social")),
            "Centro de costo V4": _texto(fila.get("Centro de Costo")),
            "Origen V4": fuente,
        })
    return pd.DataFrame(salida, columns=[
        "Legajo V4", "Nombres V4", "Apellido V4", "CUIL V4", "DNI clave",
        "Razón social V4", "Fecha alta V4", "Fecha baja V4", "Estado registral V4",
        "Categoría V4", "Puesto V4", "Convenio V4", "Contratación V4",
        "Obra social V4", "Centro de costo V4", "Origen V4",
    ])


def leer_listados_v4(carpeta) -> tuple[pd.DataFrame, list[str]]:
    """Busca exclusivamente los dos listados nuevos; cualquier falta queda advertida."""
    carpeta = Path(carpeta)
    tablas, avisos = [], []
    for nombre, empresa in LISTADOS.items():
        ruta = carpeta / nombre
        if not ruta.is_file():
            avisos.append(f"Archivo no encontrado: {nombre}")
            continue
        try:
            raw = pd.read_excel(ruta, sheet_name="Listado de empleados",
                                dtype=object, engine="openpyxl")
            tablas.append(preparar_listado_v4(raw, empresa, nombre))
        except (ValueError, KeyError, OSError) as ex:
            avisos.append(f"No se pudo leer {nombre}: {type(ex).__name__}")
    if not tablas:
        return preparar_listado_v4(pd.DataFrame(columns=list(CAMPOS_REQUERIDOS)),
                                   "Misión").iloc[0:0], avisos
    return pd.concat(tablas, ignore_index=True), avisos


def conciliar_listados_v4(operativo: pd.DataFrame, listados: pd.DataFrame):
    """Enriquece solo DNI+empresa únicos, dejando no conciliados como revisión.

    Respeta el ID, la sucursal y el rol del sistema anterior. Actualiza
    identidad, datos registrales y coberturas donde la coincidencia es única.
    Los trabajadores exclusivos del listado no se agregan automáticamente.
    """
    df = operativo.copy()
    nuevos = ["Legajo V4", "Puesto V4", "Categoría V4", "Convenio V4",
              "Contratación V4", "Fecha alta V4", "Fecha baja V4", "Estado registral V4",
              "Origen V4", "Estado conciliación V4", "Observación V4"]
    for col in nuevos:
        if col not in df.columns:
            df[col] = None
    df["Estado conciliación V4"] = "Sin listado nuevo"
    df["Observación V4"] = ""
    columnas = ["ID operativo", "Nombre", "Empresa", "Estado", "Observación", "Origen"]
    if listados.empty:
        return df, pd.DataFrame(columns=columnas)

    indice = {}
    for i, fila in listados.iterrows():
        key = (_empresa(fila["Razón social V4"]), fila["DNI clave"])
        indice.setdefault(key, []).append((i, fila))
    operativos_por_clave = {}
    for i, fila in df.iterrows():
        key = (_empresa(fila.get("Razón social")), _documento(fila.get("DNI")).lstrip("0"))
        if key[0] and key[1]:
            operativos_por_clave.setdefault(key, []).append(i)

    resumen = []
    for idx, empleado in df.iterrows():
        key = (_empresa(empleado.get("Razón social")),
               _documento(empleado.get("DNI")).lstrip("0"))
        filas = indice.get(key, []) if key[0] and key[1] else []
        observaciones = []
        if len(filas) == 1 and len(operativos_por_clave.get(key, [])) == 1:
            nuevo = filas[0][1]
            df.at[idx, "Estado conciliación V4"] = "Coincidencia exacta"
            for dest, src in [
                ("Legajo V4", "Legajo V4"), ("Puesto V4", "Puesto V4"),
                ("Categoría V4", "Categoría V4"), ("Convenio V4", "Convenio V4"),
                ("Contratación V4", "Contratación V4"), ("Fecha alta V4", "Fecha alta V4"),
                ("Fecha baja V4", "Fecha baja V4"), ("Estado registral V4", "Estado registral V4"),
                ("Origen V4", "Origen V4"),
            ]:
                df.at[idx, dest] = nuevo[src]
            if nuevo["CUIL V4"]:
                df.at[idx, "CUIL"] = nuevo["CUIL V4"]
            if nuevo["Categoría V4"]:
                df.at[idx, "Categoria Convenio"] = nuevo["Categoría V4"]
            if nuevo["Obra social V4"]:
                df.at[idx, "Obra Social"] = nuevo["Obra social V4"]
            if nuevo["Nombres V4"] and nuevo["Apellido V4"]:
                anterior = _normalizar(empleado.get("Nombre"))
                actualizado = (nuevo["Nombres V4"] + " " + nuevo["Apellido V4"]).strip()
                if anterior and anterior != _normalizar(actualizado):
                    observaciones.append("Nombre diferente: actualizado con listado V4")
                df.at[idx, "Nombre Excel"] = nuevo["Nombres V4"]
                df.at[idx, "Apellido"] = nuevo["Apellido V4"]
                df.at[idx, "Nombre"] = actualizado
                df.at[idx, "Identidad completa"] = True
            if nuevo["Fecha alta V4"]:
                previo = empleado.get("Fecha Ingreso")
                if previo is not None and not pd.isna(previo) and previo != nuevo["Fecha alta V4"]:
                    observaciones.append("Fecha de ingreso anterior diferente: conservar hasta validar")
                else:
                    df.at[idx, "Fecha Ingreso"] = nuevo["Fecha alta V4"]
            if nuevo["Fecha baja V4"]:
                df.at[idx, "Estado Laboral"] = "Baja informada en listado V4"
            else:
                df.at[idx, "Estado Laboral"] = "Sin baja informada (actividad no verificada)"
        elif len(filas) > 1 or len(operativos_por_clave.get(key, [])) > 1:
            df.at[idx, "Estado conciliación V4"] = "Identidad duplicada (revisar)"
        else:
            df.at[idx, "Estado conciliación V4"] = "Sin coincidencia exacta"
        df.at[idx, "Observación V4"] = "; ".join(observaciones)
        resumen.append({"ID operativo": empleado.get("ID"), "Nombre": df.at[idx, "Nombre"],
                        "Empresa": empleado.get("Razón social"),
                        "Estado": df.at[idx, "Estado conciliación V4"],
                        "Observación": df.at[idx, "Observación V4"],
                        "Origen": df.at[idx, "Origen V4"] or ""})
    for key, filas in indice.items():
        if key not in operativos_por_clave:
            for _, fila in filas:
                resumen.append({
                    "ID operativo": "—", "Nombre": fila["Nombres V4"] + " " + fila["Apellido V4"],
                    "Empresa": fila["Razón social V4"],
                    "Estado": "Solo en listado V4 (no se agregó a dotación)",
                    "Observación": fila["Estado registral V4"],
                    "Origen": fila["Origen V4"],
                })
    return df, pd.DataFrame(resumen, columns=columnas)


def plantilla_simulacion_v4(listados: pd.DataFrame, operativo: pd.DataFrame,
                           fecha_referencia: date | None = None) -> pd.DataFrame:
    """Construye la plantilla local de simulación: nombres opcionales bajo control privado.

    Los nombres se leen solo desde Excel locales, no se incorporan al repositorio.
    Los eventos de ausencia siguen siendo hipotéticos, nunca datos observados.
    """
    fecha_referencia = fecha_referencia or date.today()
    cols = ["Nombre trabajador (local)", "Razón social", "Archivo de origen", "Puesto", "Categoría", "Sucursal informada",
            "Horas diarias de referencia", "Días laborables de referencia"]
    if listados.empty:
        return pd.DataFrame(columns=cols)
    mapa = {}
    for _, fila in operativo.iterrows():
        key = (_empresa(fila.get("Razón social")),
               _documento(fila.get("DNI")).lstrip("0"))
        if key[0] and key[1]:
            mapa.setdefault(key, []).append(fila)
    datos = []
    for _, fila in listados.iterrows():
        baja = fila.get("Fecha baja V4")
        if isinstance(baja, date) and baja <= fecha_referencia:
            continue
        key = (_empresa(fila["Razón social V4"]), fila["DNI clave"])
        coincidencias = mapa.get(key, [])
        match = coincidencias[0] if len(coincidencias) == 1 else None
        local = _texto(match.get("Local")) if match is not None else ""
        horas = match.get("Horas diarias") if match is not None else None
        dias = _texto(match.get("Días laborables")) if match is not None else ""
        datos.append({
            "Nombre trabajador (local)": " ".join(part for part in (
                _texto(fila.get("Nombres V4")), _texto(fila.get("Apellido V4"))
            ) if part),
            "Razón social": fila["Razón social V4"],
            "Archivo de origen": fila["Origen V4"],
            "Puesto": fila["Puesto V4"],
            "Categoría": fila["Categoría V4"],
            "Sucursal informada": local or "Sucursal sin verificar",
            "Horas diarias de referencia": horas,
            "Días laborables de referencia": dias,
        })
    return pd.DataFrame(datos, columns=cols)
