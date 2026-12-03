# -*- coding: utf-8 -*-
"""Escenario 100% ficticio para grabar el dashboard de RR. HH.

Este módulo NUNCA escribe en los legajos, Excel, incidencias, documentos ni
sesiones de producción. Los nombres 'Empleado ficticio' no identifican personas.
"""
from __future__ import annotations

from collections import defaultdict
from datetime import date, timedelta

import pandas as pd


def construir_demostracion_rrhh(anio: int, hoy: date, sucursales: list[str] | None = None,
                                plantilla_v4: pd.DataFrame | None = None,
                                mostrar_nombres_reales: bool = False):
    """Los eventos son siempre ficticios; las etiquetas pueden ser locales/reales."""
    if plantilla_v4 is not None and not plantilla_v4.empty:
        from rrhh_simulacion_v4 import generar_demo_v4
        personas, incidencias_v4, documentos_v4, _, _ = generar_demo_v4(
            plantilla_v4, anio, hoy, mostrar_nombres_reales=mostrar_nombres_reales)
        return personas, incidencias_v4, documentos_v4
    locales = sorted(set(sucursales or [])) or ["Sucursal de ejemplo"]
    recuentos = [12, 10, 9, 7, 6, 5, 4, 3, 2, 1, 0, 0]
    personal = []
    incidencias = []
    for i, cantidad in enumerate(recuentos):
        uid = f"FICT-{i + 1:02d}"
        nombre = f"Empleado ficticio {i + 1:02d}"
        local = locales[i % len(locales)]
        personal.append({
            "ID": uid, "Nombre": nombre, "Local": local,
            "Razón social": "Empresa ficticia (demo)",
            "Unidad de Negocio": "Área de muestra", "Horas diarias": 8.0,
            "Días laborables": "Lunes a viernes",
        })
        for j in range(cantidad):
            # Cada inasistencia se registra en un mes distinto para cada persona.
            mes = 1 + ((j + i * 2) % 12)
            dia = 5 + (i % 12)
            fecha = date(anio, mes, dia)
            incidencias.append({
                "ID": uid, "Nombre": nombre, "Sucursal": local,
                "Tipo": "Inasistencia", "Inicio": fecha, "Fin": fecha,
                "Estado": "Registrada", "Origen": "SIMULACIÓN FICTICIA",
            })
    for i, tipo, mes, dias in [
        (1, "Enfermedad / Certificado", 2, 4),
        (3, "Enfermedad / Certificado", 7, 3),
        (5, "ART / Accidente laboral", 5, 6),
        (7, "Otra licencia", 9, 2),
    ]:
        p = personal[i]
        inicio = date(anio, mes, 20)
        incidencias.append({
            "ID": p["ID"], "Nombre": p["Nombre"], "Sucursal": p["Local"],
            "Tipo": tipo, "Inicio": inicio,
            "Fin": inicio + timedelta(days=dias - 1), "Estado": "Registrada",
            "Origen": "SIMULACIÓN FICTICIA",
        })
    documentos = []
    for i, diferencia in enumerate((-16, -2, 7, 21, 45, 122)):
        p = personal[i]
        vencimiento = hoy + timedelta(days=diferencia)
        documentos.append({
            "N": i + 1, "ID": p["ID"], "Nombre": p["Nombre"],
            "Sucursal": p["Local"], "Razón social": p["Razón social"],
            "Código": f"LIB-DEMO-{i + 1:03d}",
            "Organismo": "Organismo ficticio", "Inicio vigencia": vencimiento - timedelta(days=300),
            "Vencimiento": vencimiento, "Respaldo": "Documento ficticio (no adjunto)",
            "Registro activo": True,
        })
    return pd.DataFrame(personal), incidencias, documentos


def serie_mensual_rrhh(incidencias: list[dict], anio: int, ids_validos: set[str] | None = None) -> pd.DataFrame:
    """Serie mensual de días-persona únicos y tipo, sin duplicar eventos solapados."""
    dias = {}
    for reg in incidencias:
        if reg.get("Estado", "Registrada") == "Anulada":
            continue
        uid = str(reg.get("ID", ""))
        if ids_validos is not None and uid not in ids_validos:
            continue
        inicio, fin = reg.get("Inicio"), reg.get("Fin")
        if not isinstance(inicio, date) or not isinstance(fin, date) or inicio > fin:
            continue
        dia = max(inicio, date(anio, 1, 1))
        limite = min(fin, date(anio, 12, 31))
        while dia <= limite:
            dias[(uid, dia)] = str(reg.get("Tipo", "Otra licencia"))
            dia += timedelta(days=1)
    conteos = defaultdict(int)
    for (_, dia), tipo in dias.items():
        conteos[(dia.month, tipo)] += 1
    return pd.DataFrame([{"Mes": mes, "Tipo": tipo, "Días-persona": total}
                         for (mes, tipo), total in sorted(conteos.items())],
                        columns=["Mes", "Tipo", "Días-persona"])
