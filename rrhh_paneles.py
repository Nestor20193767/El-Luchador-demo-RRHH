# -*- coding: utf-8 -*-
"""Pantallas adicionales de conciliación, ausentismo y nóminas para la demo.

Las cifras provienen exclusivamente de los Excel; nada de lo aquí mostrado
constituye liquidación legal verificada ni prueba de empleo activo.
"""

from __future__ import annotations

import pandas as pd
import streamlit as st
from datetime import date, timedelta

from rrhh_integracion import vincular_novedades
from rrhh_operaciones import TIPOS_AUSENCIA, totales_ausencias, resumen_horas_extras
from rrhh_metricas import (resumen_ausentismo_cuantitativo, ranking_inasistencias,
                                   evaluar_vencimientos_libreta)
from rrhh_datos_demo import construir_demostracion_rrhh, serie_mensual_rrhh
from rrhh_graficos import vincular_empresa_ranking, grafico_ranking_inasistencias

AZUL = "#2F6BFF"
NARANJA = "#FF7A1A"


def _ars(v):
    if v is None or pd.isna(v):
        return "—"
    return "$ " + f"{float(v):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _numero(df, col):
    if df.empty or col not in df.columns:
        return 0
    return int(pd.to_numeric(df[col], errors="coerce").fillna(0).sum())


def _mostrar(df, columnas, titulo=None):
    if titulo:
        st.markdown(f"#### {titulo}")
    if df.empty:
        st.info("No hay registros en las fuentes recibidas para esta vista.")
        return
    campos = [c for c in columnas if c in df.columns]
    st.dataframe(df[campos], width="stretch", hide_index=True)


def mostrar_conciliacion(personal, conciliacion, fuentes):
    st.markdown("## Conciliación entre la planilla operativa y el contador")
    if conciliacion.empty:
        st.warning("No hay legajos del contador disponibles para conciliar. Comprueba los nombres de los archivos en data/.")
        return
    st.caption("Coincidencia estricta por DNI y razón social. No se agregan automáticamente trabajadores nuevos, no se presumen altas vigentes y no se unifican identidades por nombres parecidos.")

    a, b, c, d = st.columns(4)
    a.metric("Personal operativo", len(personal))
    b.metric("Legajos de origen", len(fuentes["legajos"]))
    c.metric("Coincidencias exactas", int(personal["Conciliación contador"].str.startswith("Coincidencia").sum()))
    d.metric("Registros por verificar", int((~personal["Conciliación contador"].str.startswith("Coincidencia")).sum()))

    with st.expander("Fuentes disponibles y advertencias", expanded=bool(fuentes["advertencias"])):
        for nombre in fuentes["archivos"]:
            st.write(f"• {nombre}")
        for advertencia in fuentes["advertencias"]:
            st.warning(advertencia)
        st.info("La equivalencia 'Central' → 'Entrada' es operativa y debe confirmarse. Las hojas ocultas y auxiliares históricas no se importan automáticamente.")

    filtro = st.selectbox("Estado de conciliación", ["Todos", "Coincidencias exactas", "Pendientes", "Solo contador"])
    tabla = conciliacion.copy()
    if filtro == "Coincidencias exactas":
        tabla = tabla.loc[tabla["Estado"].str.startswith("Coincidencia")]
    elif filtro == "Pendientes":
        tabla = tabla.loc[~tabla["Estado"].str.startswith("Coincidencia") & ~tabla["Estado"].str.startswith("Solo en")]
    elif filtro == "Solo contador":
        tabla = tabla.loc[tabla["Estado"].str.startswith("Solo en")]
    _mostrar(tabla, ["ID operativo", "Nombre operativo", "Sucursal operativa", "Razón social operativa", "Estado", "Observaciones", "Fuente"], "Resultado del cruce")

    st.markdown("#### Diferencias entre los legajos de origen y los borradores")
    _mostrar(fuentes.get("inconsistencias", pd.DataFrame()), ["Empresa", "DNI", "Tipo", "Detalle"])
    st.caption("Estas alertas requieren confirmación documental. Una discrepancia o falta de registro no implica por sí sola una irregularidad laboral.")

    st.markdown("#### Ficha contable de trabajadores conciliados")
    _mostrar(personal.loc[personal["Conciliación contador"].str.startswith("Coincidencia")],
             ["ID", "Nombre", "Local", "CUIL", "Legajo contador", "Fecha alta contador", "Fecha baja contador", "Categoría declarada", "Contrato declarado", "Obra Social", "Estado registral contador", "Archivo origen"])
    st.caption("Una fecha de alta sin baja en el archivo no verifica por sí sola la situación laboral actual. Para verificar novedades y bajas deben revisarse también los borradores y la documentación laboral.")


def mostrar_ausentismo(personal, fuentes, fecha_hoy=None, registrar_evento=None, anio=2026):
    st.markdown("## Ausentismo, novedades y certificados")
    st.caption("Los totales mensuales del contador no se asignan a días concretos sin respaldo. Los eventos manuales sí tienen fechas, pero son una carga de prueba guardada únicamente durante la sesión.")
    fecha_hoy = fecha_hoy or date.today()
    st.session_state.setdefault("rrhh_ausencias", [])
    st.session_state.setdefault("rrhh_evidencias", {})
    t_contador, t_registrar, t_tendencias, t_historial, t_ranking = st.tabs([
        "Novedades del contador", "Registrar ausencia", "Indicadores y tendencias",
        "Historial por persona", "Ranking y horas equivalentes",
    ])

    with t_contador:
        datos = vincular_novedades(fuentes, personal)
        if datos.empty:
            st.warning("No se encontró información utilizable en NOVEDADES.")
        else:
            periodos = sorted(datos["Período"].dropna().unique().tolist())
            periodo = st.selectbox("Período de novedades", periodos, index=len(periodos) - 1)
            local = st.selectbox("Sucursal informada", ["Todas"] + sorted(datos["Sucursal contador"].dropna().unique().tolist()))
            empleados = datos.loc[datos["Período"] == periodo]
            if local != "Todas":
                empleados = empleados.loc[empleados["Sucursal contador"] == local]
            cols = st.columns(4)
            for col, titulo, valor in zip(cols,
                  ("Registros", "Días enfermedad", "Días vacaciones", "Inasistencias"),
                  (len(empleados), _numero(empleados, "Días de enfermedad"), _numero(empleados, "Días de vacaciones"), _numero(empleados, "Inasistencias"))):
                col.metric(titulo, valor)
            _mostrar(empleados, ["Nombre contador", "Razón social contador", "Sucursal contador", "ID operativo", "Días trabajados", "Inasistencias", "Días de enfermedad", "Días de vacaciones", "Feriados trabajados", "Horas extras 50%", "Horas extras 100%", "Observaciones", "Período"], "Detalle de las novedades")
            sin_vincular = (empleados["ID operativo"] == "Sin vincular").sum()
            if sin_vincular:
                st.warning(f"{sin_vincular} registros todavía no tienen una coincidencia inequívoca con la nómina operativa.")
            st.info("No contamos con fechas exactas en estas novedades. No se marcan días en el calendario ni se crea un certificado automáticamente.")

    with t_registrar:
        st.markdown("#### Registrar incidencia con fechas")
        st.warning("DEMO local: el certificado se conserva temporalmente en memoria del servidor. No hay acceso autenticado ni almacenamiento clínico seguro. No usar con archivos médicos reales en un despliegue público.")
        with st.form("form_rrhh_ausentismo_v2"):
            local = st.selectbox("Sucursal", sorted(personal["Local"].unique().tolist()), key="aus_local_v2")
            opciones = personal.loc[personal["Local"] == local, "ID"].tolist()
            ident = st.selectbox("Trabajador", opciones, format_func=lambda x: f"{x} · {personal.loc[personal['ID'] == x, 'Nombre'].iloc[0]}")
            tipo = st.selectbox("Tipo de ausencia", list(TIPOS_AUSENCIA))
            c1, c2, c3 = st.columns(3)
            desde = c1.date_input("Fecha de inicio", fecha_hoy, key="aus_ini_v2")
            hasta = c2.date_input("Fecha final", fecha_hoy, key="aus_fin_v2")
            documento = c3.selectbox("Respaldo", ["Pendiente", "Presentado", "No corresponde"])
            certificado = st.file_uploader("Adjuntar certificado (PDF/JPG/PNG; máximo 6 MB)", type=["pdf", "jpg", "jpeg", "png"])
            notas = st.text_area("Observaciones administrativas (sin diagnósticos)", max_chars=400)
            guardar = st.form_submit_button("Registrar ausencia", type="primary")
        if guardar:
            if hasta < desde:
                st.error("La fecha final debe ser igual o posterior al inicio.")
            elif certificado is not None and certificado.size > 6 * 1024 * 1024:
                st.error("El certificado supera 6 MB.")
            elif any(r["ID"] == ident and r["Tipo"] == tipo and r["Inicio"] == desde and r["Fin"] == hasta and r.get("Estado") != "Anulada" for r in st.session_state.rrhh_ausencias):
                st.warning("Ya existe la misma incidencia para este trabajador y fechas.")
            else:
                empleado = personal.loc[personal["ID"] == ident].iloc[0]
                indice = 1 + max([r.get("N", 0) for r in st.session_state.rrhh_ausencias] or [0])
                file_ref = f"INC-{indice}" if certificado is not None else None
                if certificado is not None:
                    st.session_state.rrhh_evidencias[file_ref] = {
                        "nombre": certificado.name, "contenido": certificado.getvalue(), "tipo": certificado.type,
                    }
                    documento = "Presentado"
                reg = {"N": indice, "ID": ident, "Nombre": empleado["Nombre"], "Sucursal": empleado["Local"],
                       "Tipo": tipo, "Inicio": desde, "Fin": hasta, "Días corridos": (hasta - desde).days + 1,
                       "Documentación": documento, "Adjunto": certificado.name if certificado else "—",
                       "Referencia evidencia": file_ref, "Observaciones": notas, "Estado": "Registrada",
                       "Origen": "Carga manual en sesión"}
                st.session_state.rrhh_ausencias.append(reg)
                if registrar_evento:
                    registrar_evento("Usuario demo", "RRHH", "ALTA_INCIDENCIA", ident, f"{tipo}: {desde} a {hasta}")
                st.success("Registro guardado en la sesión y vinculado al historial y calendario de este trabajador.")

    with t_tendencias:
        st.markdown("#### Tendencia de ausencias registradas con fecha")
        st.caption("Se muestran días corridos de eventos en esta sesión, no días laborables perdidos ni índices de productividad. Enfermedad y ART deben analizarse por separado de inasistencias.")
        tabla = totales_ausencias(st.session_state.rrhh_ausencias, anio, set(personal["Local"].unique()))
        if tabla.empty:
            st.info("Registra una incidencia para ver indicadores por mes, tipo y sucursal.")
        else:
            por_mes = tabla.groupby(["Mes", "Tipo"], as_index=False)["Días registrados"].sum()
            pivot = por_mes.pivot_table(index="Mes", columns="Tipo", values="Días registrados", fill_value=0)
            st.line_chart(pivot, color=["#2F6BFF", "#FF7A1A", "#CBD5E1", "#94A3B8"][:len(pivot.columns)])
            st.markdown("##### Totales por tipo y sucursal")
            st.dataframe(tabla.groupby(["Sucursal", "Tipo"], as_index=False)["Días registrados"].sum(), hide_index=True, width="stretch")
            st.markdown("##### Consulta individual de días registrados")
            st.dataframe(tabla.groupby(["Nombre", "Sucursal", "Tipo"], as_index=False)["Días registrados"].sum().sort_values("Días registrados", ascending=False), hide_index=True, width="stretch")
            st.caption("Esta tabla describe registros, no ordena trabajadores por mérito ni infiere causas médicas o sanciones.")

    with t_historial:
        regs = [r for r in st.session_state.rrhh_ausencias if r["ID"] in set(personal["ID"])]
        if not regs:
            st.info("Todavía no hay incidencias manuales en esta sesión.")
        else:
            filtro = st.text_input("Buscar nombre, ID o tipo de incidencia", key="buscar_aus_v2")
            tabla = pd.DataFrame(regs).drop(columns=["Referencia evidencia"], errors="ignore")
            if filtro.strip():
                mask = tabla.apply(lambda r: filtro.casefold() in (str(r["ID"]) + " " + str(r["Nombre"]) + " " + str(r["Tipo"])).casefold(), axis=1)
                tabla = tabla.loc[mask]
            st.dataframe(tabla, width="stretch", hide_index=True)
            st.markdown("##### Gestión del registro")
            activos = [r for r in regs if r.get("Estado") != "Anulada"]
            if activos:
                seleccion = st.selectbox("Incidencia que desea anular", activos, format_func=lambda x: f"#{x['N']} · {x['Nombre']} · {x['Inicio']}–{x['Fin']}", key="anular_incidencia")
                if st.button("Anular incidencia de prueba", key="anular_incidencia_btn"):
                    seleccion["Estado"] = "Anulada"
                    if registrar_evento:
                        registrar_evento("Usuario demo", "RRHH", "ANULA_INCIDENCIA", seleccion["ID"], f"Incidencia #{seleccion['N']}")
                    st.rerun()


    with t_ranking:
        st.markdown("#### Ausentismo cuantitativo, inasistencias y equivalentes")
        st.caption("Ranking descriptivo SOLO de 'Inasistencia'. Enfermedad, ART y otras licencias se muestran aparte y nunca se usan como justificación automática de una sanción. No equivale a ausentismo confirmado por fichadas.")
        simular = st.session_state.get("rrhh_demo_analitica", False)
        if simular:
            personal_analisis, incidencias_analisis, _ = construir_demostracion_rrhh(
                anio, fecha_hoy, personal["Local"].unique().tolist(),
                plantilla_v4=st.session_state.get("rrhh_plantilla_demo_v4"),
                mostrar_nombres_reales=st.session_state.get("rrhh_demo_identidades_v4", True))
            st.warning("⚠️ DATOS HIPOTÉTICOS: los nombres pueden proceder de los listados Excel originales, pero las faltas, enfermedades y horas se generan solo para la demostración. No son registros reales.")
        else:
            personal_analisis, incidencias_analisis = personal, st.session_state.rrhh_ausencias
        if simular and "Razón social" in personal_analisis.columns:
            empresa_ranking = st.selectbox(
                "Razón social de los Excel de origen",
                ["Ambas empresas", "Misión", "Il Comendatori"],
                key="ran_empresa_v4")
            if empresa_ranking != "Ambas empresas":
                personal_analisis = personal_analisis.loc[
                    personal_analisis["Razón social"] == empresa_ranking].copy()
                ids_filtrados = set(personal_analisis["ID"].astype(str))
                incidencias_analisis = [
                    evento for evento in incidencias_analisis
                    if str(evento.get("ID")) in ids_filtrados]
        c1, c2 = st.columns(2)
        sucursal_ranking = c1.selectbox("Sucursal para el análisis", ["Todas"] + sorted(personal_analisis["Local"].unique().tolist()), key="ran_local")
        horas_semana = c2.number_input("Horas semanales de referencia para equivalencias (no legal)", min_value=1.0, max_value=80.0, value=48.0, step=1.0, key="ran_horas_sem")
        locales_analisis = {sucursal_ranking} if sucursal_ranking != "Todas" else set(personal_analisis["Local"].unique())
        tabla, resumen = resumen_ausentismo_cuantitativo(incidencias_analisis, personal_analisis, anio, locales_analisis, horas_semana)
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Días-persona registrados", resumen["registros_persona_dia"])
        k2.metric("Días de inasistencia", resumen["dias_inasistencia"])
        k3.metric("Horas estimadas conocidas", f'{resumen["horas_conocidas"]:.1f} h')
        k4.metric("Días sin horario verificable", resumen["dias_no_verificables"])
        a1, a2 = st.columns(2)
        a1.metric("Semanas-persona equivalentes", f'{resumen["semanas_persona"]:.2f}')
        a2.metric("Empleados equivalentes anuales (ETC)", f'{resumen["equivalentes_anuales"]:.3f}')
        st.caption(f'Equivalencia anual = horas estimadas / ({horas_semana:.0f} h/semana × 52 semanas). No representa una necesidad automática de contratación. Se computan horas solo cuando hay días laborables y horas diarias declarados; las fechas sin horario quedan pendientes.')
        if tabla.empty:
            st.info("Registra ausencias con fecha en esta sesión para ver el análisis. No se imputan fechas ficticias desde las novedades mensuales del contador.")
        else:
            st.markdown("##### Días y horas por tipo de incidencia")
            resumen_tipo = tabla.groupby("Tipo", as_index=False)[["Días calendario", "Horas de ausencia estimadas", "Días sin horario verificable"]].sum()
            st.dataframe(resumen_tipo, hide_index=True, width="stretch")
            st.markdown("##### Top 10 · Inasistencias hipotéticas (NO reales)" if simular else "##### Top 10 por días de inasistencia registrada")
            top = vincular_empresa_ranking(ranking_inasistencias(tabla, 10), personal_analisis)
            if top.empty:
                st.info("No hay inasistencias registradas con fechas para elaborar el ranking.")
            else:
                st.plotly_chart(grafico_ranking_inasistencias(top),
                                width="stretch", config={"displayModeBar": False})
                st.dataframe(top, hide_index=True, width="stretch")
                if simular:
                    st.caption("Los colores identifican la razón social del archivo de origen: "
                               "MISIÓN (azul) e IL COMENDATORI (naranja). Las faltas son hipotéticas.")
            st.caption("No confundir inasistencias con licencias justificadas. Las cifras son de la demo, pueden estar incompletas y no sustentan medidas laborales por sí mismas.")


def mostrar_vencimientos_sanitarios(personal, fecha_hoy=None, registrar_evento=None):
    """Libretas/carnets declarados, fechas y aviso dentro de 30 días; solo sesión."""
    st.markdown("## Libretas sanitarias y vencimientos")
    st.caption("La exigencia y denominación del documento deben confirmarse según puesto, municipio y normativa vigente. No se presume que todos los trabajadores estén obligados.")
    fecha_hoy = fecha_hoy or date.today()
    st.session_state.setdefault("rrhh_libretas", [])
    st.session_state.setdefault("rrhh_libretas_archivos", {})
    tab_reg, tab_alert, tab_hist = st.tabs(["Registrar documento", "Vencimientos y alertas", "Historial documental"])
    with tab_reg:
        with st.form("libreta_form_v3"):
            local = st.selectbox("Sucursal", sorted(personal["Local"].unique().tolist()), key="lib_local")
            ids = personal.loc[personal["Local"] == local, "ID"].tolist()
            uid = st.selectbox("Trabajador", ids, format_func=lambda x: f'{x} · {personal.loc[personal["ID"] == x, "Nombre"].iloc[0]}')
            codigo = st.text_input("Código / número de libreta o carnet", max_chars=80)
            organismo = st.text_input("Organismo emisor (opcional)", max_chars=100)
            i1,i2 = st.columns(2)
            desde = i1.date_input("Inicio de vigencia", value=fecha_hoy)
            hasta = i2.date_input("Fecha de vencimiento", value=fecha_hoy + timedelta(days=365))
            adj = st.file_uploader("Adjuntar copia (PDF/JPG/PNG, opcional; solo sesión)", type=["pdf", "jpg", "jpeg", "png"], key="lib_adjunto")
            boton = st.form_submit_button("Registrar libreta / renovación", type="primary")
        if boton:
            if not codigo.strip():
                st.error("Indica el código del documento.")
            elif hasta < desde:
                st.error("La fecha de vencimiento no puede ser anterior al inicio.")
            elif adj is not None and adj.size > 6 * 1024 * 1024:
                st.error("El archivo supera 6 MB.")
            else:
                emp = personal.loc[personal["ID"] == uid].iloc[0]
                for registro in st.session_state.rrhh_libretas:
                    if registro["ID"] == uid and registro.get("Registro activo", True):
                        registro["Registro activo"] = False
                n = 1 + max([r["N"] for r in st.session_state.rrhh_libretas] or [0])
                st.session_state.rrhh_libretas.append({"N": n, "ID": uid, "Nombre": emp["Nombre"],
                    "Sucursal": emp["Local"], "Razón social": emp["Razón social"], "Código": codigo.strip(),
                    "Organismo": organismo.strip(), "Inicio vigencia": desde, "Vencimiento": hasta,
                    "Respaldo": adj.name if adj is not None else "Pendiente", "Registro activo": True})
                if adj is not None:
                    st.session_state.rrhh_libretas_archivos[n] = {"nombre": adj.name, "contenido": adj.getvalue()}
                if registrar_evento:
                    registrar_evento("Usuario demo", "RRHH", "REGISTRA_LIBRETA", uid, f"Vencimiento: {hasta}")
                st.success("Registro incorporado a la sesión. Se alertará 30 días antes del vencimiento.")
    with tab_alert:
        if st.session_state.get("rrhh_demo_analitica", False):
            _, _, activos = construir_demostracion_rrhh(
                fecha_hoy.year, fecha_hoy, personal["Local"].unique().tolist(),
                plantilla_v4=st.session_state.get("rrhh_plantilla_demo_v4"),
                mostrar_nombres_reales=st.session_state.get("rrhh_demo_identidades_v4", True))
            st.info("MODO DEMOSTRACIÓN: libretas y fechas ficticias. Los registros reales no se modifican.")
        else:
            activos = [r for r in st.session_state.rrhh_libretas if r.get("Registro activo", True)]
        tabla = evaluar_vencimientos_libreta(activos, fecha_hoy, anticipacion=30)
        if tabla.empty:
            st.info("Todavía no se han registrado libretas. No se infiere que falte un documento obligatorio.")
        else:
            a,b,c = st.columns(3)
            a.metric("Vencidas", int((tabla["Estado"] == "Vencida").sum()))
            b.metric("Vencen en ≤30 días", int((tabla["Estado"] == "Vence en 30 días").sum()))
            c.metric("Vigentes", int((tabla["Estado"] == "Vigente").sum()))
            st.dataframe(tabla.sort_values("Días restantes", na_position="last"), hide_index=True, width="stretch")
            st.caption("Las alertas aparecen también en el Centro de Alertas; no se envían mensajes reales por WhatsApp.")
    with tab_hist:
        if st.session_state.rrhh_libretas:
            st.dataframe(pd.DataFrame(st.session_state.rrhh_libretas), hide_index=True, width="stretch")
        else:
            st.info("Aún no hay historial documental.")


def mostrar_horas_extras(personal, rol, anio=2026, fecha_hoy=None, registrar_evento=None):
    st.markdown("## Autorización y costo de horas extras")
    st.caption("Cristian y responsables pueden solicitar horas adicionales; responsables autorizados evalúan su impacto. Las tarifas son valores introducidos para estimación, no se calculan recargos legales automáticamente.")
    fecha_hoy = fecha_hoy or date.today()
    st.session_state.setdefault("rrhh_horas_extras", [])
    t_solicitud, t_bandeja, t_analisis = st.tabs(["Nueva solicitud", "Aprobar / rechazar", "Costos e indicadores"])
    with t_solicitud:
        with st.form("form_horas_extras"):
            local = st.selectbox("Sucursal", sorted(personal["Local"].unique()), key="he_local")
            ids = personal.loc[personal["Local"] == local, "ID"].tolist()
            uid = st.selectbox("Trabajador", ids, format_func=lambda x: f"{x} · {personal.loc[personal['ID'] == x, 'Nombre'].iloc[0]}")
            c1, c2, c3 = st.columns(3)
            fecha = c1.date_input("Fecha de trabajo", value=fecha_hoy)
            horas = c2.number_input("Horas solicitadas", min_value=0.5, max_value=16.0, value=2.0, step=0.5)
            costo_hora = c3.number_input("Costo por hora estimado (ARS; 0 = no informado)", min_value=0.0, value=0.0, step=500.0)
            motivo = st.text_area("Justificación operativa", max_chars=400, placeholder="Ej.: pedido extraordinario de producción")
            agregar = st.form_submit_button("Enviar solicitud", type="primary")
        if agregar:
            nuevo_id = 1 + max([r["N"] for r in st.session_state.rrhh_horas_extras] or [0])
            emp = personal.loc[personal["ID"] == uid].iloc[0]
            solicitud = {"N": nuevo_id, "ID": uid, "Nombre": emp["Nombre"], "Sucursal": emp["Local"],
                         "Área": emp["Unidad de Negocio"], "Fecha": fecha, "Horas": float(horas),
                         "Tarifa estimada ARS/h": float(costo_hora) if costo_hora > 0 else None,
                         "Costo estimado ARS": float(horas * costo_hora) if costo_hora > 0 else None,
                         "Motivo": motivo, "Estado": "Pendiente", "Autorizado por": "—"}
            st.session_state.rrhh_horas_extras.append(solicitud)
            if registrar_evento:
                registrar_evento(rol, rol, "SOLICITA_HORAS_EXTRAS", uid, f"#{nuevo_id} · {horas} h, {fecha}")
            st.success("Solicitud registrada para aprobación. Aún no se considera una hora trabajada.")
    with t_bandeja:
        datos = st.session_state.rrhh_horas_extras
        st.dataframe(pd.DataFrame(datos).drop(columns=["Motivo"], errors="ignore") if datos else pd.DataFrame(), width="stretch", hide_index=True)
        pendientes = [r for r in datos if r["Estado"] == "Pendiente" and r["ID"] in set(personal["ID"])]
        if pendientes:
            seleccion = st.selectbox("Solicitud pendiente", pendientes, format_func=lambda r: f"#{r['N']} · {r['Nombre']} · {r['Horas']} h · {r['Fecha']}")
            st.caption(f"Motivo registrado: {seleccion['Motivo'] or 'Sin especificar'}. Costo estimado: {_ars(seleccion['Costo estimado ARS'])}.")
            if "Auditor" in rol:
                st.warning("Perfil auditor: consulta solamente. La selección de roles es simulada, no es autenticación real.")
            else:
                a, b = st.columns(2)
                if a.button("Aprobar horas extras", type="primary"):
                    seleccion["Estado"] = "Aprobada"
                    seleccion["Autorizado por"] = rol
                    if registrar_evento:
                        registrar_evento(rol, rol, "APRUEBA_HORAS_EXTRAS", seleccion["ID"], f"#{seleccion['N']}")
                    st.rerun()
                if b.button("Rechazar solicitud"):
                    seleccion["Estado"] = "Rechazada"
                    seleccion["Autorizado por"] = rol
                    if registrar_evento:
                        registrar_evento(rol, rol, "RECHAZA_HORAS_EXTRAS", seleccion["ID"], f"#{seleccion['N']}")
                    st.rerun()
        else:
            st.info("No hay solicitudes pendientes para esta selección.")
    with t_analisis:
        referencia = st.number_input("Horas semanales de referencia para equivalencia operativa (no legal)", min_value=1.0, max_value=80.0, value=48.0, step=1.0)
        resumen = resumen_horas_extras(st.session_state.rrhh_horas_extras, anio, referencia)
        cols = st.columns(4)
        cols[0].metric("Horas aprobadas", f"{resumen['horas']:,.1f} h")
        cols[1].metric("Solicitudes aprobadas", resumen["solicitudes"])
        cols[2].metric("Costos conocidos (ARS)", _ars(resumen["costo_conocido"]))
        cols[3].metric("Semanas-persona equivalentes", f"{resumen['semanas_persona_equivalentes']:.2f}")
        if resumen["costos_pendientes"]:
            st.warning(f"{resumen['costos_pendientes']} solicitudes aprobadas no tienen tarifa informada; el costo total todavía es incompleto.")
        st.caption("Equivalencia = horas aprobadas / horas semanales de referencia. No representa puestos permanentes ni remuneración calculada legalmente.")
        aprobadas = [r for r in st.session_state.rrhh_horas_extras if r["Estado"] == "Aprobada" and r["Fecha"].year == anio]
        if aprobadas:
            por_local = pd.DataFrame(aprobadas).groupby("Sucursal", as_index=False)["Horas"].sum()
            st.bar_chart(por_local.set_index("Sucursal"), color="#2F6BFF")



def mostrar_liquidaciones(fuentes):
    st.markdown("## Liquidaciones recibidas del contador")
    st.warning("BORRADORES DE OCTUBRE DE 2026. Los importes y fórmulas no han sido auditados; esta vista es documental, no una liquidación nueva ni un cálculo de obligaciones fiscales.")
    datos = fuentes["liquidaciones"].copy()
    if datos.empty:
        st.info("No se encontraron registros de Liq_Mes.")
        return
    empresas = ["Todas"] + sorted(datos["Razón social contador"].unique().tolist())
    empresa = st.selectbox("Razón social de liquidación", empresas)
    periodos = sorted(datos["Período"].unique().tolist())
    periodo = st.selectbox("Período de liquidación", periodos)
    datos = datos.loc[datos["Período"] == periodo]
    if empresa != "Todas":
        datos = datos.loc[datos["Razón social contador"] == empresa]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Registros de liquidación", len(datos))
    c2.metric("Total remunerativo informado", _ars(datos["Total remunerativo"].sum(min_count=1)))
    c3.metric("Total no remunerativo informado", _ars(datos["Total no remunerativo"].sum(min_count=1)))
    c4.metric("Neto informado", _ars(datos["Neto liquidado"].sum(min_count=1)))

    st.markdown("#### Detalle por trabajador")
    cols = ["Razón social contador", "Legajo contador", "Apellido contador", "Nombre contador", "Categoría liquidada", "Básico categoría", "Básico proporcional", "Antigüedad liquidación", "Presentismo liquidación", "Total remunerativo", "Total no remunerativo", "Jubilación", "Obra social descuento", "Neto liquidado", "Diferencia control", "Período"]
    _mostrar(datos, cols)
    st.caption("Las cifras reproducen los valores almacenados en Liq_Mes. Algunos son resultados cacheados de fórmulas; el archivo original puede contener referencias incompletas en hojas auxiliares. No utilizar para pagos, aportes o declaraciones hasta conciliación contable.")


def mostrar_escalas(fuentes):
    st.markdown("## Categorías y escalas salariales")
    st.info("Las escalas son datos de referencia del archivo del contador. Deben validarse con el convenio y acuerdo vigentes antes de emitir liquidaciones reales.")
    t1, t2 = st.tabs(["Comercio - Categoría", "FAECYS de los borradores"])
    with t1:
        datos = fuentes["escalas"].copy()
        if not datos.empty:
            periodos = ["Todos"] + sorted(datos["Desde"].dropna().astype(str).unique().tolist())
            periodo = st.selectbox("Período desde (archivo Comercio)", periodos)
            if periodo != "Todos":
                datos = datos.loc[datos["Desde"].astype(str) == periodo]
        _mostrar(datos, ["Categoría", "Básico de referencia", "Desde", "Hasta", "Archivo origen"])
    with t2:
        datos = fuentes["faecys"].copy()
        if not datos.empty:
            empresa = st.selectbox("Razón social (FAECYS)", ["Todas"] + sorted(datos["Razón social contador"].unique().tolist()))
            periodo = st.selectbox("Mes (FAECYS)", ["Todos"] + sorted(datos["Período"].unique().tolist()))
            if empresa != "Todas":
                datos = datos.loc[datos["Razón social contador"] == empresa]
            if periodo != "Todos":
                datos = datos.loc[datos["Período"] == periodo]
        _mostrar(datos, ["Categoría", "Básico de referencia", "No remunerativo", "Suma adicional", "Período", "Razón social contador"])
    st.caption("El PDF 'info de sueldos en argentina.pdf' es un documento de consulta, no un recibo. No se incorporan automáticamente sus valores como parámetros legales de cálculo.")
