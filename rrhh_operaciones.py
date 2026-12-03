# -*- coding: utf-8 -*-
"""Reglas operativas de la demo RR. HH. de El Luchador.

No calcula derechos laborales ni liquida sueldos. Distingue datos declarados,
planificados, simulados y sin registrar. Funciones puras, independientes de
Streamlit, para facilitar pruebas.
"""
from __future__ import annotations

import calendar
import html
from collections import defaultdict
from datetime import date, timedelta
from typing import Callable

import pandas as pd

COLORES = {"fondo": "#090A10", "azul": "#2F6BFF", "naranja": "#FF7A1A"}
TIPOS_AUSENCIA = (
    "Inasistencia",
    "Enfermedad / Certificado",
    "ART / Accidente laboral",
    "Otra licencia",
)
FRANJAS = ("General", "Apertura", "Intermedio", "Cierre")


def estado_turno(turno: str) -> str:
    """Clasifica una jornada; lo previsto NO implica asistencia efectivamente fichada."""
    t = str(turno or "").strip().lower()
    if not t or t in ("nan", "sin registro"):
        return "sin_datos"
    if any(x in t for x in ("vacacion", "enfermedad", "art /", "otra licencia", "inasistencia", "ausencia")):
        return "ausente"
    if "descanso" in t or "franco" in t:
        return "descanso"
    if "sim." in t or "simulado" in t:
        return "simulado"
    return "programado"


def franja_turno(turno: str) -> str | None:
    t = str(turno or "").lower()
    if "apertura" in t or "mañana" in t or "manana" in t:
        return "Apertura"
    if "intermedio" in t or "tarde" in t:
        return "Intermedio"
    if "cierre" in t:
        return "Cierre"
    return None


def incidencia_en_fecha(incidencias: list[dict], uid: str, dia: date) -> dict | None:
    """Devuelve una incidencia registrada para ese día, sin requerir diagnóstico médico."""
    for reg in reversed(incidencias):
        if (reg.get("ID") == uid and reg.get("Estado", "Registrada") != "Anulada"
                and reg.get("Inicio") <= dia <= reg.get("Fin")):
            return reg
    return None


def solapamientos_vacaciones(
    solicitudes: list[dict], uid: str, local: str, area: str,
    inicio: date, fin: date,
) -> list[dict]:
    """Solapamientos en la misma sucursal y área, sin tomar decisiones automáticas."""
    return [
        s for s in solicitudes
        if s.get("ID") != uid
        and s.get("Estado") in ("Aprobada", "Pendiente")
        and s.get("Tipo", "Vacaciones LCT") == "Vacaciones LCT"
        and s.get("Local") == local
        and s.get("Área") == area
        and s.get("Inicio") <= fin and s.get("Fin") >= inicio
    ]


def evaluar_dotacion_configurada(
    personal: pd.DataFrame, local: str, fecha: date,
    requisitos: dict[tuple[str, str, str], int],
    obtener_turno: Callable[[str, date], str],
) -> pd.DataFrame:
    """Evalúa solo mínimos guardados explícitamente por el usuario.

    Las jornadas simuladas y desconocidas nunca cuentan como dotación confirmada.
    Para una franja particular, jornadas sin etiqueta de franja tampoco se infieren.
    """
    columnas = ["Sucursal", "Área", "Franja", "Mínimo requerido", "Programados conocidos",
                "Turnos simulados", "Sin información suficiente", "Descansos o ausencias", "Estado"]
    filas = []
    for (suc, area, franja), minimo in sorted(requisitos.items()):
        if suc != local:
            continue
        group = personal.loc[(personal["Local"] == suc) & (personal["Unidad de Negocio"] == area)]
        conocidos = simulados = indeterminados = ausentes = 0
        for _, r in group.iterrows():
            turno = obtener_turno(str(r["ID"]), fecha)
            estado = estado_turno(turno)
            if estado in ("ausente", "descanso"):
                ausentes += 1
            elif estado == "sin_datos":
                indeterminados += 1
            elif estado == "simulado":
                if franja == "General" or franja_turno(turno) == franja:
                    simulados += 1
                elif franja_turno(turno) is None:
                    indeterminados += 1
            elif franja == "General" or franja_turno(turno) == franja:
                conocidos += 1
            elif franja_turno(turno) is None:
                indeterminados += 1
        if conocidos >= minimo:
            evaluacion = "Planificación suficiente*"
        elif conocidos + simulados + indeterminados < minimo:
            evaluacion = "Déficit de planificación"
        else:
            evaluacion = "No verificable"
        filas.append({
            "Sucursal": suc, "Área": area, "Franja": franja,
            "Mínimo requerido": minimo, "Programados conocidos": conocidos,
            "Turnos simulados": simulados, "Sin información suficiente": indeterminados,
            "Descansos o ausencias": ausentes, "Estado": evaluacion,
        })
    return pd.DataFrame(filas, columns=columnas)


def totales_ausencias(incidencias: list[dict], anio: int, locales: set[str] | None = None) -> pd.DataFrame:
    """Conteos de días distintos por persona/tipo/mes; no evalúa desempeño."""
    dias = set()
    for reg in incidencias:
        if reg.get("Estado", "Registrada") == "Anulada":
            continue
        if locales is not None and reg.get("Sucursal") not in locales:
            continue
        actual = reg["Inicio"]
        fin = reg["Fin"]
        while actual <= fin:
            if actual.year == anio:
                dias.add((reg["ID"], reg.get("Nombre", reg["ID"]), reg.get("Sucursal", ""),
                          reg.get("Tipo", "Sin clasificar"), actual.month, actual))
            actual += timedelta(days=1)
    totals = defaultdict(int)
    for uid, nombre, local, tipo, mes, _ in dias:
        totals[(uid, nombre, local, tipo, mes)] += 1
    return pd.DataFrame([{
        "ID": key[0], "Nombre": key[1], "Sucursal": key[2], "Tipo": key[3],
        "Mes": key[4], "Días registrados": qty,
    } for key, qty in sorted(totals.items())],
        columns=["ID", "Nombre", "Sucursal", "Tipo", "Mes", "Días registrados"])


def tendencia_vacaciones(solicitudes: list[dict], anio: int, locales: set[str] | None = None) -> pd.DataFrame:
    dias = set()
    for sol in solicitudes:
        if sol.get("Tipo", "Vacaciones LCT") != "Vacaciones LCT" or sol.get("Estado") != "Aprobada":
            continue
        if locales is not None and sol.get("Local") not in locales:
            continue
        d = sol["Inicio"]
        while d <= sol["Fin"]:
            if d.year == anio:
                dias.add((sol["ID"], d))
            d += timedelta(days=1)
    total = defaultdict(int)
    for _, d in dias:
        total[d.month] += 1
    return pd.DataFrame([{"Mes": calendar.month_abbr[m], "Días aprobados": total[m]} for m in range(1, 13)])


def matriz_anual_vacaciones(
    personal: pd.DataFrame, solicitudes: list[dict], anio: int,
    ancho_dia: int = 22,
) -> str:
    """Vista anual tipo planilla: primera columna personas y resto los 365/366 días."""
    ancho_dia = max(18, min(35, int(ancho_dia)))
    inicio = date(anio, 1, 1)
    fin = date(anio, 12, 31)
    fechas = [inicio + timedelta(days=n) for n in range((fin - inicio).days + 1)]
    by_id = defaultdict(list)
    for sol in solicitudes:
        if sol.get("Estado") in ("Aprobada", "Pendiente") and sol.get("Tipo", "Vacaciones LCT") == "Vacaciones LCT":
            by_id[sol.get("ID")].append(sol)
    estilos = f'''<style>
    .rr-vac-container {{overflow:auto; max-height:640px; border:1px solid #2B354C; border-radius:14px; margin-top:12px;}}
    .rr-vac {{border-collapse:separate; border-spacing:0; font-size:11px; background:#090A10; color:#fff;}}
    .rr-vac th,.rr-vac td {{border-right:1px solid #263049;border-bottom:1px solid #263049; text-align:center; height:27px;min-width:{ancho_dia}px;padding:1px;}}
    .rr-vac th {{position:sticky;top:0;background:#162547;color:white;z-index:2;}}
    .rr-vac tr.head2 th {{top:29px;background:#111827;}}
    .rr-vac th:first-child,.rr-vac td:first-child {{position:sticky;left:0;min-width:215px;max-width:215px; text-align:left;padding:4px 9px; background:#141825;color:#fff;z-index:3;}}
    .rr-vac tr:first-child th:first-child {{z-index:5;}}
    .rr-vac .aprobada {{background:#FF7A1A;color:#090A10;font-weight:800;}}
    .rr-vac .pendiente {{background:#2F6BFF;color:#fff;font-weight:800;}}
    .rr-vac .finsemana {{background:#111827;}}
    .rr-vac .vacia {{background:#090A10;}}
    .rr-vac .person-id {{color:#CBD5E1;font-size:10px;}}
    </style>'''
    partes = [estilos, '<div class="rr-vac-container"><table class="rr-vac"><thead><tr><th>Trabajador</th>']
    for m in range(1, 13):
        partes.append(f'<th colspan="{calendar.monthrange(anio, m)[1]}">{html.escape(calendar.month_name[m])}</th>')
    partes.append('</tr><tr class="head2"><th>Nombre · área</th>')
    for dia in fechas:
        partes.append(f'<th title="{dia:%d/%m/%Y}">{dia.day}</th>')
    partes.append('</tr></thead><tbody>')
    for _, r in personal.sort_values(["Local", "Unidad de Negocio", "Nombre"]).iterrows():
        uid = r["ID"]
        nombre = html.escape(str(r["Nombre"]))
        area = html.escape(str(r["Unidad de Negocio"]))
        local = html.escape(str(r["Local"]))
        partes.append(f'<tr><td><strong>{nombre}</strong><div class="person-id">{area} · {local}</div></td>')
        solicitudes_uid = by_id.get(uid, [])
        for dia in fechas:
            matches = [s for s in solicitudes_uid if s["Inicio"] <= dia <= s["Fin"]]
            aprobada = any(s["Estado"] == "Aprobada" for s in matches)
            pendiente = bool(matches) and not aprobada
            cls = "aprobada" if aprobada else "pendiente" if pendiente else "finsemana" if dia.weekday() >= 5 else "vacia"
            texto = "V" if aprobada else "P" if pendiente else ""
            title = f'{dia:%d/%m/%Y} · {"Aprobada" if aprobada else "Pendiente" if pendiente else "Sin solicitud"}'
            partes.append(f'<td class="{cls}" title="{title}">{texto}</td>')
        partes.append('</tr>')
    partes.append('</tbody></table></div>')
    return ''.join(partes)


def resumen_horas_extras(registros: list[dict], anio: int, semanales_referencia: float = 48.0) -> dict:
    aprobadas = [r for r in registros if r.get("Estado") == "Aprobada" and r["Fecha"].year == anio]
    horas = sum(float(r["Horas"]) for r in aprobadas)
    costos = [float(r["Costo estimado ARS"]) for r in aprobadas if r.get("Costo estimado ARS") is not None]
    return {"horas": horas, "solicitudes": len(aprobadas), "costo_conocido": sum(costos),
            "costos_pendientes": len(aprobadas) - len(costos),
            "semanas_persona_equivalentes": horas / semanales_referencia if semanales_referencia > 0 else None}
