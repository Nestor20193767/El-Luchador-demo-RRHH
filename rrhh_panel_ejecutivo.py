# -*- coding: utf-8 -*-
"""Panel gerencial de ausentismo y libretas con simulación aislada."""
from datetime import date
import streamlit as st
from rrhh_graficos import (grafico_ranking_inasistencias, grafico_tendencia_ausentismo,
                         grafico_vencimientos, vincular_empresa_ranking)
from rrhh_metricas import (
    resumen_ausentismo_cuantitativo, ranking_inasistencias, evaluar_vencimientos_libreta
)
from rrhh_datos_demo import construir_demostracion_rrhh, serie_mensual_rrhh


def mostrar_monitor_gerencial(personal, anio=2026, fecha_hoy=None):
    """Monitor visual; la simulación nunca escribe en los registros operativos."""
    fecha_hoy = fecha_hoy or date.today()
    st.session_state.setdefault("rrhh_demo_analitica", False)
    st.markdown("### Monitoreo gerencial · Ausentismo y vencimientos")
    st.caption("Indicadores del año seleccionado. Las jornadas declaradas permiten estimar horas, "
               "pero no sustituyen fichadas ni justifican decisiones disciplinarias.")
    b1, b2, ayuda = st.columns([1.5, 1.3, 2.2])
    if b1.button("🧪 Cargar datos de demostración", key="cargar_demo_analitica", type="primary"):
        st.session_state.rrhh_demo_analitica = True
    if b2.button("↩️ Volver a datos reales", key="quitar_demo_analitica"):
        st.session_state.rrhh_demo_analitica = False
    ayuda.caption("V4 muestra por defecto nombres de los Excel locales. Todo el Top 10 y los gráficos de ausentismo en modo demo son HIPOTÉTICOS.")

    modo = st.session_state.rrhh_demo_analitica
    if modo:
        p_analisis, incidencias, libretas = construir_demostracion_rrhh(
            anio, fecha_hoy, personal["Local"].unique().tolist(),
            plantilla_v4=st.session_state.get("rrhh_plantilla_demo_v4"),
            mostrar_nombres_reales=st.session_state.get("rrhh_demo_identidades_v4", True))
        if st.session_state.get("rrhh_demo_identidades_v4", True):
            st.error("⚠️ NOMBRES REALES + ESCENARIO HIPOTÉTICO: los Excel aportan los nombres y puestos, "
                     "pero las inasistencias, enfermedades, horas y vencimientos NO son datos reales. "
                     "No utilizar para evaluar personas.")
        else:
            st.warning("🧪 ESCENARIO HIPOTÉTICO: los nombres de esta vista se han ocultado. "
                       "Los días de inasistencia y las enfermedades de prueba NO son sucesos reales.")
    else:
        p_analisis = personal
        ids = set(personal["ID"].astype(str))
        incidencias = [r for r in st.session_state.get("rrhh_ausencias", [])
                       if str(r.get("ID")) in ids]
        libretas = [r for r in st.session_state.get("rrhh_libretas", [])
                    if str(r.get("ID")) in ids and r.get("Registro activo", True)]
        st.caption("Fuente: registros manuales del período y documentos cargados durante la sesión. "
                   "Las NOVEDADES del contador no tienen fechas exactas y no se suman a estos gráficos.")

    if modo and not p_analisis.empty and "Razón social" in p_analisis.columns:
        st.markdown("#### Razón social de origen de los trabajadores")
        st.caption("MISION Listado de empleados.xlsx → MISIÓN | "
                   "IL COMENDATORI Listado de empleados.xlsx → IL COMENDATORI. "
                   "La empresa NO es la sucursal.")
        c_mision, c_il, c_sel = st.columns([1, 1, 1.8])
        c_mision.metric("MISIÓN · sin baja informada",
                        int((p_analisis["Razón social"] == "Misión").sum()))
        c_il.metric("IL COMENDATORI · sin baja informada",
                    int((p_analisis["Razón social"] == "Il Comendatori").sum()))
        empresa_seleccionada = c_sel.selectbox(
            "Empresa del archivo de origen",
            ["Ambas empresas", "Misión", "Il Comendatori"],
            key="empresa_demo_resumen_v4",
        )
        if empresa_seleccionada != "Ambas empresas":
            p_analisis = p_analisis.loc[p_analisis["Razón social"] == empresa_seleccionada].copy()
            ids_empresa = set(p_analisis["ID"].astype(str))
            incidencias = [evento for evento in incidencias
                           if str(evento.get("ID")) in ids_empresa]
            libretas = [doc for doc in libretas
                        if str(doc.get("ID")) in ids_empresa]

    tabla, resumen = resumen_ausentismo_cuantitativo(
        incidencias, p_analisis, anio, set(p_analisis["Local"].unique()))
    ranking = vincular_empresa_ranking(ranking_inasistencias(tabla, 10), p_analisis)
    documentos = vincular_empresa_ranking(
        evaluar_vencimientos_libreta(libretas, fecha_hoy, anticipacion=30),
        p_analisis,
    )
    vencidas = int((documentos["Estado"] == "Vencida").sum()) if not documentos.empty else 0
    proximas = int((documentos["Estado"] == "Vence en 30 días").sum()) if not documentos.empty else 0
    k1, k2, k3, k4, k5 = st.columns(5)
    k1.metric("Días hipotéticos de inasistencia" if modo else "Días reales registrados", resumen["dias_inasistencia"])
    k2.metric("Horas de ausencia estimadas", f'{resumen["horas_conocidas"]:.0f} h')
    k3.metric("Equivalente anual (ETC)", f'{resumen["equivalentes_anuales"]:.2f}')
    k4.metric("Libretas vencidas", vencidas)
    k5.metric("Vencen en 30 días", proximas)
    if resumen["dias_no_verificables"]:
        st.info(f'{resumen["dias_no_verificables"]} días-persona no tienen jornada suficiente para '
                "estimar horas. Se muestran como pendientes, no como cero horas de ausencia.")

    col_ranking, col_tendencia = st.columns(2)
    with col_ranking:
        st.markdown("##### Top 10 · Inasistencias HIPOTÉTICAS (NO reales)" if modo
                    else "##### Top 10 · Días de inasistencia registrada")
        if ranking.empty:
            st.info("Sin inasistencias con fechas en la sesión. Carga una incidencia o activa la demostración.")
        else:
            st.plotly_chart(grafico_ranking_inasistencias(ranking), width="stretch", config={"displayModeBar": False})
            columnas_ranking = ["Nombre", "Razón social", "Sucursal",
                               "Días calendario", "Horas de ausencia estimadas"]
            st.dataframe(ranking[[c for c in columnas_ranking if c in ranking.columns]],
                         hide_index=True, width="stretch")
        st.caption("No incluye licencias médicas, ART ni otras licencias. Es descriptivo, no una calificación laboral.")

    with col_tendencia:
        st.markdown("##### Tendencia HIPOTÉTICA · Días-persona" if modo
                    else "##### Tendencia mensual · Días-persona por tipo")
        serie = serie_mensual_rrhh(incidencias, anio, set(p_analisis["ID"].astype(str)))
        if serie.empty:
            st.info("Aún no hay incidencias diarias con las que calcular la tendencia.")
        else:
            st.plotly_chart(grafico_tendencia_ausentismo(serie), width="stretch", config={"displayModeBar": False})
        st.caption("Enfermedades, ART y otras licencias se muestran por separado; "
                   "no se presumen inasistencias injustificadas.")

    st.markdown("##### Semáforo de vencimientos documentales")
    col_barras, col_alertas = st.columns([1, 1.45])
    with col_barras:
        if not documentos.empty:
            st.plotly_chart(grafico_vencimientos(documentos), width="stretch", config={"displayModeBar": False})
        else:
            st.info("No hay libretas cargadas. No se presume incumplimiento de requisitos documentales.")
    with col_alertas:
        if not documentos.empty:
            pendientes = documentos.loc[documentos["Estado"].isin(["Vencida", "Vence en 30 días"])]
            if pendientes.empty:
                st.success("No hay vencimientos dentro de 30 días entre los documentos registrados.")
            else:
                cols_documentos = ["Nombre", "Razón social", "Sucursal", "Código",
                                   "Vencimiento", "Días restantes", "Estado"]
                st.dataframe(pendientes.sort_values("Días restantes")[
                    [c for c in cols_documentos if c in pendientes.columns]],
                    width="stretch", hide_index=True)
        else:
            st.caption("Carga la vigencia desde Vencimientos Sanitarios para comenzar a monitorear.")
        st.caption("Avisos solo dentro de Streamlit; el sistema todavía no envía recordatorios por WhatsApp.")

    if modo:
        st.caption("Para volver a visualizar solamente registros reales, pulsa «Volver a datos reales». "
                   "La demo no crea trabajadores, certificados ni documentos en otras pantallas.")
