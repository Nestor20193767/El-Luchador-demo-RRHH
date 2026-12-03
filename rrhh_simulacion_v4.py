# -*- coding: utf-8 -*-
"""Escenarios hipotéticos basados en puestos de los listados V4.

La distribución de puestos/empresas proviene de fuentes locales. TODAS las
ausencias, horas, licencias, turnos y vencimientos generados son FICTICIOS.
De forma opcional se muestran los NOMBRES REALES de los Excel locales,
pero las faltas, licencias, horas y vencimientos NO son hechos reales.
No se escriben archivos ni se publican los datos personales.
"""
from __future__ import annotations

from datetime import date, timedelta

import pandas as pd


def _area(puesto: str) -> str:
    t = str(puesto or "").lower()
    if "carnic" in t or "pescad" in t:
        return "Carnicería"
    if "cajer" in t:
        return "Cajas / Facturación"
    if "fruta" in t or "verdura" in t or "legumbre" in t:
        return "Verdulería"
    if "producci" in t or "conservaci" in t:
        return "Producción"
    if "gerent" in t:
        return "Administración"
    if "oficin" in t:
        return "Administración"
    return "Ventas / Otros"


def _horas(v):
    try:
        n = float(v)
        return n if pd.notna(n) and 0 < n <= 12 else None
    except (ValueError, TypeError):
        return None


def generar_demo_v4(plantilla: pd.DataFrame, anio: int, fecha_hoy: date,
                    mostrar_nombres_reales: bool = False):
    """Retorna eventos ficticios con etiquetas de identidad opcionalmente reales.

    Este modo debe mostrar un aviso explícito de que las cantidades son
    completamente hipotéticas, aunque el nombre provenga de un listado real.
    """
    if plantilla is None or plantilla.empty:
        return (pd.DataFrame(columns=["ID", "Nombre", "Local", "Razón social",
                                      "Unidad de Negocio", "Horas diarias", "Días laborables"]),
                [], [], [], [])

    personas, incidencias, documentos, vacaciones, extras = [], [], [], [], []
    orden = plantilla.sort_values(["Razón social", "Puesto", "Categoría", "Sucursal informada"],
                                  kind="stable").reset_index(drop=True)
    for i, fila in orden.iterrows():
        numero = i + 1
        uid = f"SIM-V4-{numero:03d}"
        etiqueta = fila.get("Nombre trabajador (local)", "")
        nombre = str(etiqueta).strip() if (mostrar_nombres_reales and pd.notna(etiqueta) and str(etiqueta).strip()) else f"Empleado ficticio V4-{numero:02d}"
        sociedad = str(fila["Razón social"])
        origen_empresa = str(fila.get("Archivo de origen", "") or "")
        lugar = str(fila["Sucursal informada"]) or "Sucursal sin verificar"
        puesto = str(fila["Puesto"])
        horas_declaradas = _horas(fila.get("Horas diarias de referencia"))
        # La jornada de prueba NUNCA se presenta como dato real, aun si
        # algún registro del Excel tiene una cantidad de horas conocida.
        horas_demo = horas_declaradas or 8.0
        if str(fila.get("Días laborables de referencia") or "").strip():
            dias_demo = str(fila["Días laborables de referencia"])
        else:
            dias_demo = "Lunes a viernes (simulado)"
        personas.append({
            "ID": uid, "Nombre": nombre, "Local": lugar,
            "Datos de identidad": "Nombre de listado V4" if mostrar_nombres_reales else "Alias ficticio",
            "Razón social": sociedad, "Archivo origen empresa": origen_empresa,
            "Unidad de Negocio": _area(puesto),
            "Puesto simulado desde lista": puesto,
            "Categoría de referencia": str(fila["Categoría"]),
            "Horas diarias": horas_demo, "Días laborables": dias_demo,
            "Horario de referencia": "Declarado" if horas_declaradas and "simulado" not in dias_demo else "Simulado",
        })
        # La cantidad varía sin depender del nombre o documento del trabajador real.
        cantidad = max(0, 9 - (i % 11))
        for j in range(cantidad):
            mes = (j + 2 * i) % 12 + 1
            inicio = date(anio, mes, 4 + (i % 15))
            incidencias.append({
                "ID": uid, "Nombre": nombre, "Sucursal": lugar,
                "Razón social": sociedad, "Tipo": "Inasistencia", "Inicio": inicio, "Fin": inicio,
                "Estado": "Registrada", "Origen": "SIMULACIÓN (no ocurrido)",
            })
        if i % 5 == 0:
            desde = date(anio, 3 + (i % 7), 21)
            incidencias.append({
                "ID": uid, "Nombre": nombre, "Sucursal": lugar,
                "Razón social": sociedad, "Tipo": "Enfermedad / Certificado", "Inicio": desde,
                "Fin": desde + timedelta(days=2), "Estado": "Registrada",
                "Origen": "SIMULACIÓN (no ocurrido)",
            })
        if i % 11 == 3:
            desde = date(anio, 8, 16)
            incidencias.append({
                "ID": uid, "Nombre": nombre, "Sucursal": lugar,
                "Razón social": sociedad, "Tipo": "ART / Accidente laboral", "Inicio": desde,
                "Fin": desde + timedelta(days=3), "Estado": "Registrada",
                "Origen": "SIMULACIÓN (no ocurrido)",
            })
        if i < 8:
            dif = [-14, -3, 8, 18, 29, 42, 100, 160][i]
            fecha = fecha_hoy + timedelta(days=dif)
            documentos.append({
                "N": i + 1, "ID": uid, "Nombre": nombre, "Sucursal": lugar,
                "Razón social": sociedad, "Código": f"LIB-SIM-V4-{numero:03d}",
                "Inicio vigencia": fecha - timedelta(days=300), "Vencimiento": fecha,
                "Respaldo": "Ficticio", "Registro activo": True,
            })
        if i % 3 != 2:
            desde = date(anio, 11, 2 + (i % 3) * 2)
            vacaciones.append({
                "Nombre": nombre, "Empresa": sociedad, "Área": _area(puesto),
                "Sucursal": lugar, "Inicio": desde,
                "Fin": desde + timedelta(days=6), "Días": 7,
                "Estado": "Pendiente (simulado)" if i % 2 else "Aprobada (simulado)",
            })
        if i % 2 == 0:
            extras.append({
                "Nombre": nombre, "Empresa": sociedad, "Área": _area(puesto),
                "Horas solicitadas": 2 + (i % 4), "Fecha": date(anio, 10, 5 + i % 10),
                "Estado": "Pendiente (simulado)" if i % 4 else "Aprobada (simulado)",
                "Costo (ARS)": None, "Origen": "SIMULACIÓN (no ocurrido)",
            })
    return pd.DataFrame(personas), incidencias, documentos, vacaciones, extras
