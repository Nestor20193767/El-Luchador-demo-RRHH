# -*- coding: utf-8 -*-
"""Vistas V4: diagnóstico documental y simulación anónima desde listados locales."""
from __future__ import annotations

from datetime import date

import pandas as pd
import streamlit as st
import plotly.express as px

from rrhh_metricas import resumen_ausentismo_cuantitativo, ranking_inasistencias, evaluar_vencimientos_libreta
from rrhh_graficos import (grafico_ranking_inasistencias, grafico_tendencia_ausentismo,
                          grafico_vencimientos, vincular_empresa_ranking)
from rrhh_datos_demo import serie_mensual_rrhh
from rrhh_simulacion_v4 import generar_demo_v4


def mostrar_listados_v4(listados: pd.DataFrame, conciliacion: pd.DataFrame, advertencias: list[str],
                        plantilla_demo: pd.DataFrame, anio: int, hoy: date):
    st.markdown("## Actualización de personal · Listados V4")
    st.caption("Los listados se cargan exclusivamente desde archivos locales. Las coincidencias son "
               "por DNI derivado de CUIL y razón social. La ausencia de fecha de baja NO confirma "
               "que el trabajador esté activo ni que pertenezca a una sucursal concreta.")
    if listados.empty:
        st.warning("No se encontraron los dos listados en data/. Copia los nuevos Excel manteniendo sus nombres originales.")
        for aviso in advertencias:
            st.info(aviso)
        return
    if advertencias:
        for aviso in advertencias:
            st.warning(aviso)

    total = len(listados)
    bajas = int(listados["Fecha baja V4"].notna().sum())
    exactas = int((conciliacion["Estado"] == "Coincidencia exacta").sum()) if not conciliacion.empty else 0
    sin_match = int((conciliacion["Estado"] == "Solo en listado V4 (no se agregó a dotación)").sum()) if not conciliacion.empty else 0
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Legajos recibidos", total)
    c2.metric("Sin baja informada", total-bajas)
    c3.metric("Con baja informada", bajas)
    c4.metric("Coincidencias exactas", exactas)
    st.info(f"{sin_match} registros aparecen solo en los listados nuevos y requieren revisión antes de integrarlos "
            "a la plantilla operativa. La sucursal no está informada de forma confiable en estos Excel.")
    st.markdown("#### Razones sociales identificadas por archivo")
    st.caption("Cada trabajador de `MISION Listado de empleados.xlsx` pertenece a **MISIÓN** "
               "y cada trabajador de `IL COMENDATORI Listado de empleados.xlsx` pertenece a "
               "**IL COMENDATORI**. La sucursal es un campo distinto y puede estar pendiente de verificar.")
    asignacion = (listados.groupby(["Origen V4", "Razón social V4"], as_index=False)
                  .size().rename(columns={"size": "Legajos recibidos",
                                          "Origen V4": "Archivo de origen",
                                          "Razón social V4": "Empresa"}))
    st.dataframe(asignacion, hide_index=True, width="stretch")

    tb_lista, tb_cruce, tb_demo = st.tabs([
        "Revisión de los listados", "Conciliación operativa", "Simulaciones basadas en V4",
    ])

    with tb_lista:
        st.markdown("#### Distribución declarada por empresa y puesto")
        c1, c2 = st.columns(2)
        with c1:
            resumen_soc = (listados.groupby("Razón social V4", as_index=False).size()
                           .rename(columns={"size": "Legajos"}))
            fig = px.bar(resumen_soc, x="Razón social V4", y="Legajos",
                         color="Razón social V4",
                         color_discrete_sequence=["#2F6BFF", "#FF7A1A"], text="Legajos")
            fig.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                              font_color="#E7EFFD", showlegend=False)
            st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
        with c2:
            sector = plantilla_demo["Puesto"].value_counts().rename_axis("Puesto").reset_index(name="Registros sin baja")
            st.dataframe(sector, width="stretch", hide_index=True)

        ver_detalle = st.checkbox("Mostrar datos identificables (solo en una sesión privada)", value=False)
        if ver_detalle:
            st.warning("No grabes esta tabla ni publiques capturas con nombres, CUIL o fechas identificables.")
            display = listados.copy()
            display["Trabajador"] = (display["Nombres V4"] + " " + display["Apellido V4"]).str.strip()
            st.dataframe(display[["Trabajador", "Legajo V4", "Razón social V4",
                                  "Categoría V4", "Puesto V4", "Fecha alta V4", "Fecha baja V4",
                                  "Contratación V4", "Origen V4"]], hide_index=True, width="stretch")
        else:
            tabla = listados[["Razón social V4", "Categoría V4", "Puesto V4",
                              "Estado registral V4"]].value_counts(dropna=False).reset_index(name="Cantidad")
            st.dataframe(tabla, width="stretch", hide_index=True)
            st.caption("El modo de presentación no muestra nombres ni documentos personales.")

    with tb_cruce:
        st.markdown("#### Estado del cruce de trabajadores")
        st.caption("Las coincidencias actualizan los campos acreditados en la ficha operativa, "
                   "sin modificar salarios, jornadas, sucursal ni el identificador interno.")
        if not conciliacion.empty:
            lista = conciliacion.copy()
            if not st.checkbox("Mostrar nombres reales en conciliación (uso interno)", value=False):
                lista = lista.drop(columns=["Nombre"], errors="ignore")
            st.dataframe(lista, hide_index=True, width="stretch")
        st.markdown("#### Reglas de importación")
        st.info("Los campos sin información quedan sin completar. Los importes 0 del listado NO se "
                "interpretan como remuneración. Se conservan discrepancias de fecha para revisión.")

    with tb_demo:
        if plantilla_demo.empty:
            st.warning("No hay registros sin baja informada que permitan construir escenarios.")
            return
        st.warning("🧪 ESCENARIOS HIPOTÉTICOS: se utilizan los nombres, puestos y razones sociales de los Excel locales. "
                   "TODAS las faltas, enfermedades, turnos, vacaciones, horas extras y fechas de vencimiento de esta pestaña "
                   "son inventadas para la demo, no sucesos laborales reales.")
        if st.session_state.get("rrhh_demo_identidades_v4", True):
            st.error("NOMBRES REALES + VALORES HIPOTÉTICOS: no atribuir las faltas simuladas a trabajadores.")
        p, incidencias, documentos, vacaciones, extras = generar_demo_v4(
            plantilla_demo, anio, hoy,
            mostrar_nombres_reales=st.session_state.get("rrhh_demo_identidades_v4", True))
        tab_aus, tab_turnos, tab_vac, tab_doc = st.tabs([
            "Ausentismo", "Dotación y turnos", "Vacaciones y horas extras", "Vencimientos",
        ])
        with tab_aus:
            tabla, resumen = resumen_ausentismo_cuantitativo(incidencias, p, anio)
            ranking = vincular_empresa_ranking(ranking_inasistencias(tabla, 10), p)
            x1, x2, x3 = st.columns(3)
            x1.metric("Inasistencias ficticias (días)", resumen["dias_inasistencia"])
            x2.metric("Horas estimadas simuladas", f'{resumen["horas_conocidas"]:.0f} h')
            x3.metric("Semanas-persona simuladas", f'{resumen["semanas_persona"]:.1f}')
            col1, col2 = st.columns(2)
            with col1:
                if not ranking.empty:
                    st.plotly_chart(grafico_ranking_inasistencias(ranking), width="stretch", config={"displayModeBar": False})
                    st.dataframe(ranking[["Nombre", "Razón social", "Sucursal", "Días calendario"]],
                                 hide_index=True, width="stretch")
            with col2:
                serie = serie_mensual_rrhh(incidencias, anio)
                if not serie.empty:
                    st.plotly_chart(grafico_tendencia_ausentismo(serie), width="stretch", config={"displayModeBar": False})
        with tab_turnos:
            st.caption("Se aprovecha puesto/empresa; la semana y las horas se modelan como supuestos. "
                       "No hay fichadas, horarios reales ni mínimos aprobados por Cristian.")
            st.markdown("#### Distribución por empresa y área")
            st.dataframe(p.groupby(["Razón social", "Unidad de Negocio"], as_index=False).size()
                         .rename(columns={"size": "Dotación en escenario"}),
                         hide_index=True, width="stretch")
            st.markdown("#### Cuadrante orientativo, no asignación real")
            dias_semana = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
            filas = []
            for _, r in p.iterrows():
                fila = {"Trabajador (escenario hipotético)": r["Nombre"], "Empresa": r["Razón social"],
                        "Área": r["Unidad de Negocio"]}
                fila.update({d: "8 h (sim.)" if i < 5 else "Descanso (sim.)"
                             for i, d in enumerate(dias_semana)})
                filas.append(fila)
            st.dataframe(pd.DataFrame(filas), width="stretch", hide_index=True)
            st.caption("La simulación no usa a trabajadores de una empresa como reemplazos "
                       "de otra razón social y no confirma dotación por sucursal.")
        with tab_vac:
            st.markdown("#### Solicitudes de vacaciones ficticias")
            st.dataframe(pd.DataFrame(vacaciones), hide_index=True, width="stretch")
            st.markdown("#### Horas extras ficticias")
            st.dataframe(pd.DataFrame(extras), hide_index=True, width="stretch")
            st.caption("No se calculan costos salariales a partir de las remuneraciones cero del listado.")
        with tab_doc:
            st.markdown("#### Estado de libretas ficticias")
            estados = evaluar_vencimientos_libreta(documentos, hoy, anticipacion=30)
            col1, col2 = st.columns(2)
            with col1:
                if not estados.empty:
                    st.plotly_chart(grafico_vencimientos(estados), width="stretch", config={"displayModeBar": False})
            with col2:
                st.dataframe(estados[["Nombre", "Vencimiento", "Días restantes", "Estado"]],
                             hide_index=True, width="stretch")
            st.caption("Las fechas de vencimiento son inventadas exclusivamente para probar las alertas.")
