# -*- coding: utf-8 -*-
"""Métricas prudentes de ausentismo y controles administrativos de la demo RR. HH.

Estos cálculos NO prueban asistencia efectivamente fichada, obligación legal,
justificación de sanciones ni derecho a despido. No calculan diagnósticos.
"""
from __future__ import annotations

import calendar
import re
import unicodedata
from collections import defaultdict
from datetime import date, timedelta

import pandas as pd

_DIAS = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
_ABREV = {"lun": 0, "mar": 1, "mie": 2, "jue": 3, "vie": 4, "sab": 5, "dom": 6}


def _normalizar(v: object) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", str(v or "").lower())
                   if unicodedata.category(c) != "Mn").strip()


def _positivo(v: object) -> float | None:
    try:
        n = float(v)
    except (TypeError, ValueError):
        return None
    return n if pd.notna(n) and 0 < n <= 24 else None


def dias_laborables_declarados(valor: object) -> set[int] | None:
    """Reconoce días declarados sin asumir automáticamente lunes a viernes."""
    s = _normalizar(valor)
    if not s or s in {"nan", "sin registro", "none", "no informado"}:
        return None
    s = s.replace("miercoles", "mie").replace("sabado", "sab")
    if re.search(r"\b(lun(?:es)?|l)\s*(?:a|-|hasta)\s*(vie(?:rnes)?|v)\b", s):
        return set(range(5))
    if re.search(r"\b(lun(?:es)?|l)\s*(?:a|-|hasta)\s*(sab|s)\b", s):
        return set(range(6))
    if re.search(r"\b(lun(?:es)?|l)\s*(?:a|-|hasta)\s*(dom(?:ingo)?|d)\b", s):
        return set(range(7))
    dias = set()
    for name, i in zip(_DIAS, range(7)):
        if re.search(rf"\b{re.escape(name)}\b", s):
            dias.add(i)
    for abrev, i in _ABREV.items():
        if re.search(rf"\b{abrev}\b", s):
            dias.add(i)
    # Formatos abreviados explícitos "L M X J V" y "L,M,Mie,J,V".
    for token, i in (("l", 0), ("x", 2), ("j", 3), ("v", 4), ("s", 5), ("d", 6)):
        if re.search(rf"(?<!\w){token}(?!\w)", s):
            dias.add(i)
    return dias or None


def resumen_ausentismo_cuantitativo(
    incidencias: list[dict], personal: pd.DataFrame, anio: int,
    locales: set[str] | None = None, horas_semanales_referencia: float = 48.0,
) -> tuple[pd.DataFrame, dict]:
    """Cuenta días calendario distintos por persona; estima horas SOLO con jornada declarada.

    Las horas se valoran únicamente si coinciden día laborable declarado y horas
    diarias válidas. Enfermedad y ART se presentan separadas de inasistencias.
    El equivalente anual = horas conocidas/(semanales de referencia * 52).
    """
    if horas_semanales_referencia <= 0:
        raise ValueError("La jornada semanal de referencia debe ser positiva")
    personal_by_id = {str(r["ID"]): r for _, r in personal.iterrows()}
    # Un solo evento activo por día/persona; los solapamientos se resuelven por
    # el último registro, sin contarlos doble.
    por_dia = {}
    for reg in incidencias:
        if reg.get("Estado", "Registrada") == "Anulada":
            continue
        uid = str(reg.get("ID", ""))
        if uid not in personal_by_id:
            continue
        p = personal_by_id[uid]
        local = str(p.get("Local", reg.get("Sucursal", "")))
        if locales is not None and local not in locales:
            continue
        inicio, fin = reg.get("Inicio"), reg.get("Fin")
        if not isinstance(inicio, date) or not isinstance(fin, date) or fin < inicio:
            continue
        actual = max(inicio, date(anio, 1, 1))
        corte = min(fin, date(anio, 12, 31))
        while actual <= corte:
            por_dia[(uid, actual)] = reg.get("Tipo", "Inasistencia")
            actual += timedelta(days=1)

    grupos = defaultdict(lambda: {"Días calendario": 0, "Días laborables conocidos": 0,
                                   "Horas de ausencia estimadas": 0.0, "Días sin horario verificable": 0})
    for (uid, dia), tipo in por_dia.items():
        p = personal_by_id[uid]
        key = (uid, str(p.get("Nombre", uid)), str(p.get("Local", "")),
               str(p.get("Razón social", "")), str(tipo))
        registro = grupos[key]
        registro["Días calendario"] += 1
        dias = dias_laborables_declarados(p.get("Días laborables"))
        horas = _positivo(p.get("Horas diarias"))
        if dias is None or horas is None:
            registro["Días sin horario verificable"] += 1
        elif dia.weekday() in dias:
            registro["Días laborables conocidos"] += 1
            registro["Horas de ausencia estimadas"] += horas

    rows = [{"ID": uid, "Nombre": nombre, "Sucursal": suc, "Razón social": social,
             "Tipo": tipo, **kpi}
            for (uid, nombre, suc, social, tipo), kpi in sorted(grupos.items())]
    cols = ["ID", "Nombre", "Sucursal", "Razón social", "Tipo", "Días calendario",
            "Días laborables conocidos", "Horas de ausencia estimadas", "Días sin horario verificable"]
    df = pd.DataFrame(rows, columns=cols)
    total_horas = float(df["Horas de ausencia estimadas"].sum()) if not df.empty else 0.0
    stats = {
        "registros_persona_dia": len(por_dia),
        "dias_inasistencia": int(df.loc[df["Tipo"] == "Inasistencia", "Días calendario"].sum()) if not df.empty else 0,
        "horas_conocidas": total_horas,
        "dias_no_verificables": int(df["Días sin horario verificable"].sum()) if not df.empty else 0,
        "semanas_persona": total_horas / horas_semanales_referencia,
        "equivalentes_anuales": total_horas / (horas_semanales_referencia * 52),
        "denominador_anual_horas": horas_semanales_referencia * 52,
    }
    return df, stats


def ranking_inasistencias(tabla: pd.DataFrame, limite: int = 10) -> pd.DataFrame:
    """Lista descriptiva de inasistencias; excluye explícitamente enfermedad y ART."""
    columnas = ["ID", "Nombre", "Sucursal", "Días calendario", "Horas de ausencia estimadas", "Días sin horario verificable"]
    if tabla.empty:
        return pd.DataFrame(columns=columnas)
    solo = tabla.loc[tabla["Tipo"] == "Inasistencia"]
    if solo.empty:
        return pd.DataFrame(columns=columnas)
    return (solo.groupby(["ID", "Nombre", "Sucursal"], as_index=False)[columnas[3:]].sum()
            .sort_values(["Días calendario", "Nombre"], ascending=[False, True]).head(limite))


def candidatos_misma_razon_social(personal: pd.DataFrame, uid: str) -> pd.DataFrame:
    """Solo candidatos de la misma razón social y área, sin asumir disponibilidad."""
    original = personal.loc[personal["ID"].astype(str) == str(uid)]
    if original.empty:
        return personal.iloc[0:0].copy()
    emp = original.iloc[0]
    social = str(emp.get("Razón social", "")).strip()
    area = str(emp.get("Unidad de Negocio", "")).strip()
    if not social or social.lower() in {"nan", "none", "sin registrar"} or not area:
        return personal.iloc[0:0].copy()
    return personal.loc[(personal["ID"].astype(str) != str(uid)) &
                        (personal["Razón social"].astype(str).str.strip() == social) &
                        (personal["Unidad de Negocio"].astype(str).str.strip() == area)].copy()


def evaluar_vencimientos_libreta(registros: list[dict], hoy: date, anticipacion: int = 30) -> pd.DataFrame:
    """Semáforo por fechas declaradas. No presupone obligación universal."""
    cols = ["ID", "Nombre", "Sucursal", "Código", "Inicio vigencia", "Vencimiento",
            "Días restantes", "Estado", "Respaldo"]
    res = []
    for r in registros:
        fecha = r.get("Vencimiento")
        if isinstance(fecha, date):
            faltan = (fecha - hoy).days
            estado = "Vencida" if faltan < 0 else "Vence en 30 días" if faltan <= anticipacion else "Vigente"
        else:
            faltan, estado = None, "Sin fecha"
        res.append({k: r.get(k, "—") for k in cols if k not in ("Días restantes", "Estado")}
                   | {"Días restantes": faltan, "Estado": estado})
    return pd.DataFrame(res, columns=cols)
