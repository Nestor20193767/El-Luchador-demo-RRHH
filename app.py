# -*- coding: utf-8 -*-
"""
PLATAFORMA DE GESTIÓN E INTELIGENCIA EMPRESARIAL — EL LUCHADOR
MÓDULO DE RECURSOS HUMANOS (ETAPA 1)
Desarrollado bajo Streamlit conforme a ESPECIFICACION_TECNICA_ARQUITECTURA_RRHH.md
"""

import calendar
import hashlib
import html
import io
import re
import random
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import holidays
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from rrhh_integracion import leer_fuentes_contador, conciliar_personal
from rrhh_listados_v4 import leer_listados_v4, conciliar_listados_v4, plantilla_simulacion_v4
from rrhh_vistas_v4 import mostrar_listados_v4
from rrhh_paneles import (
    mostrar_conciliacion,
    mostrar_ausentismo,
    mostrar_liquidaciones,
    mostrar_escalas,
    mostrar_horas_extras,
    mostrar_vencimientos_sanitarios,
)
from rrhh_panel_ejecutivo import mostrar_monitor_gerencial
from rrhh_operaciones import (
    FRANJAS, incidencia_en_fecha, evaluar_dotacion_configurada,
    solapamientos_vacaciones, tendencia_vacaciones, matriz_anual_vacaciones,
)
from rrhh_metricas import (
    resumen_ausentismo_cuantitativo, evaluar_vencimientos_libreta,
    candidatos_misma_razon_social,
)

# ============================================================
# 1. CONFIGURACIÓN GENERAL Y CONSTANTES
# ============================================================

st.set_page_config(
    page_title="El Luchador | Gestión Integral de Recursos Humanos",
    page_icon="👥",
    layout="wide",
    initial_sidebar_state="expanded",
)

BASE = Path(__file__).resolve().parent
RUTA_EXCEL = BASE / "data" / "sueldos.xlsx"

# Paleta corporativa El Luchador
NEGRO = "#090A10"
AZUL_PRIMARIO = "#2F6BFF"
AZUL_OSCURO = "#1D346F"
NARANJA = "#FF7A1A"
BLANCO = "#F5F7FF"
GRIS_TEXTO = "#CBD5E1"
GRIS_BORDE = "#2B354C"
SUPERFICIE = "#141825"
SUPERFICIE_CARD = "#191E2E"
VERDE_EXITO = "#22C55E"
ROJO_PELIGRO = "#EF4444"
AMARILLO_ALERTA = "#F59E0B"

MESES = [
    "Enero", "Febrero", "Marzo", "Abril",
    "Mayo", "Junio", "Julio", "Agosto",
    "Septiembre", "Octubre", "Noviembre", "Diciembre",
]

DIAS_SEMANA = [
    "Lunes", "Martes", "Miércoles",
    "Jueves", "Viernes", "Sábado", "Domingo",
]

# Estructura Multiempresa y Multisucursal
RAZONES_SOCIALES = ["Misión", "Il Comendatori"]

SUCURSALES_INFO = {
    "Entrada": {
        "numero": 1,
        "nombre_completo": "Sucursal 1 Entrada",
        "razon_social": "Misión",
        "localidad": "Pilar",
    },
    "Ruta 26": {
        "numero": 2,
        "nombre_completo": "Sucursal 2 Ruta 26",
        "razon_social": "Il Comendatori",
        "localidad": "Del Viso",
    },
    "Colectora": {
        "numero": 3,
        "nombre_completo": "Sucursal 3 Colectora",
        "razon_social": "Il Comendatori",
        "localidad": "Escobar",
    },
    "Savio": {
        "numero": 4,
        "nombre_completo": "Sucursal 4 Savio",
        "razon_social": "Misión",
        "localidad": "Maquinista Savio",
    },
}

ROLES_RBAC = [
    "Administrador General",
    "Gerente de Recursos Humanos",
    "Responsable de Sucursal",
    "Supervisor de Área",
    "Asesor Laboral / Auditor",
]

UNIDADES_NEGOCIO = [
    "Carnicería",
    "Verdulería",
    "Cajas / Facturación",
    "Fiambrería",
    "Producción / Avícola",
    "Almacén",
    "Administración y Dirección",
]

DOTACION_MINIMA_DEFECTO = {
    "Carnicería": 2,
    "Verdulería": 2,
    "Cajas / Facturación": 1,
    "Fiambrería": 1,
    "Producción / Avícola": 1,
    "Almacén": 1,
    "Administración y Dirección": 1,
}

# ============================================================
# 2. ESTILOS VISUALES Y CORRECCIÓN DE CONTRASTE (CSS)
# ============================================================

st.markdown(
    f"""
<style>
/* 1. ESTRUCTURA GLOBAL Y FONDOS */
.stApp {{
    background: {NEGRO} !important;
    color: {BLANCO} !important;
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
}}

/* ELIMINACIÓN TOTAL DE LA BARRA BLANCA SUPERIOR */
header, [data-testid="stHeader"], .stAppHeader {{
    background-color: {NEGRO} !important;
    background: {NEGRO} !important;
    color: {BLANCO} !important;
    border-bottom: 1px solid #1C2436 !important;
}}

[data-testid="stDecoration"] {{
    display: none !important;
}}

[data-testid="stToolbar"] {{
    background-color: transparent !important;
    background: transparent !important;
    color: {BLANCO} !important;
}}

[data-testid="stToolbar"] button, [data-testid="stToolbar"] svg {{
    color: {BLANCO} !important;
    fill: {BLANCO} !important;
}}

/* 2. SIDEBAR CON CONTRASTE ÓPTIMO */
[data-testid="stSidebar"] {{
    background: #0E121D !important;
    border-right: 1px solid #232A3B !important;
}}

[data-testid="stSidebar"] label,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
[data-testid="stSidebar"] [data-testid="stWidgetLabel"] span {{
    color: #E2E8F0 !important;
    font-size: 13.5px !important;
    font-weight: 600 !important;
}}

[data-testid="stSidebar"] p, [data-testid="stSidebar"] span {{
    color: #CBD5E1 !important;
}}

[data-testid="stSidebar"] h1, [data-testid="stSidebar"] h2, [data-testid="stSidebar"] h3, [data-testid="stSidebar"] h4 {{
    color: #FFFFFF !important;
    font-weight: 700 !important;
}}

/* NAVEGACIÓN RADIO BUTTONS */
[data-testid="stSidebar"] [data-testid="stRadio"] label {{
    padding: 8px 12px !important;
    border-radius: 9px !important;
    margin-bottom: 3px !important;
    color: #CBD5E1 !important;
    font-size: 13.5px !important;
    font-weight: 500 !important;
    transition: background 0.15s ease, color 0.15s ease !important;
}}

[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {{
    background: #1A2338 !important;
    color: #FFFFFF !important;
}}

/* 3. CONTENEDOR PRINCIPAL Y ENCABEZADOS */
.block-container {{
    padding-top: 1.5rem !important;
    padding-bottom: 2.5rem !important;
    max-width: 1580px !important;
}}

h1, h2, h3, h4 {{
    color: #FFFFFF !important;
    font-weight: 700 !important;
}}

/* 4. TARJETAS DE MÉTRICAS */
[data-testid="stMetric"] {{
    border-radius: 14px !important;
    background: {SUPERFICIE} !important;
    border: 1px solid {GRIS_BORDE} !important;
    padding: 14px 18px !important;
    box-shadow: 0 4px 14px rgba(0,0,0,0.3) !important;
    transition: transform 0.15s ease, border-color 0.15s ease !important;
}}
[data-testid="stMetric"]:hover {{
    border-color: {AZUL_PRIMARIO} !important;
    transform: translateY(-2px) !important;
}}

[data-testid="stMetricLabel"] p {{
    color: #94A3B8 !important;
    font-size: 12px !important;
    font-weight: 700 !important;
    text-transform: uppercase !important;
    letter-spacing: 0.6px !important;
    white-space: normal !important;
    word-break: break-word !important;
}}

[data-testid="stMetricValue"] {{
    color: #FFFFFF !important;
    font-size: 25px !important;
    font-weight: 800 !important;
}}

/* 5. SELECTBOXES, INPUTS Y CONTROLES BASEWEB */
[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,
div[data-baseweb="input"] > div,
div[data-baseweb="base-input"] > div,
div[data-baseweb="select"] > div {{
    background: {NARANJA} !important;
    border: 2px solid {NARANJA} !important;
    color: {NEGRO} !important;
    border-radius: 12px !important;
    font-weight: 700 !important;
    min-height: 44px !important;
    box-shadow: none !important;
}}

[data-testid="stTextInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder,
[data-testid="stNumberInput"] input::placeholder,
[data-testid="stDateInput"] input::placeholder {{
    color: rgba(9, 10, 16, 0.75) !important;
}}

[data-testid="stTextInput"] input,
[data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input,
[data-testid="stDateInput"] input,
div[data-baseweb="select"] span,
div[data-baseweb="input"] input {{
    color: {NEGRO} !important;
    font-weight: 700 !important;
    -webkit-text-fill-color: {NEGRO} !important;
}}

[data-testid="stTextInput"] svg,
[data-testid="stNumberInput"] svg,
[data-testid="stDateInput"] svg,
div[data-baseweb="select"] svg {{
    fill: {NEGRO} !important;
    color: {NEGRO} !important;
}}

[data-testid="stTextInput"] input:focus,
[data-testid="stTextArea"] textarea:focus,
[data-testid="stNumberInput"] input:focus,
[data-testid="stDateInput"] input:focus,
div[data-baseweb="input"] > div:focus-within,
div[data-baseweb="select"] > div:focus-within {{
    border: 2px solid {AZUL_PRIMARIO} !important;
    box-shadow: 0 0 0 3px rgba(47,107,255,0.18) !important;
}}

/* Menús desplegables */
div[data-baseweb="popover"], div[data-baseweb="menu"], ul[role="listbox"] {{
    background-color: #111827 !important;
    border: 1px solid #334155 !important;
    border-radius: 12px !important;
}}

li[role="option"] {{
    color: #E2E8F0 !important;
    font-size: 13.5px !important;
    font-weight: 600 !important;
}}

li[role="option"]:hover, li[aria-selected="true"] {{
    background-color: {AZUL_PRIMARIO} !important;
    color: #FFFFFF !important;
}}

label, [data-testid="stWidgetLabel"] p, [data-testid="stWidgetLabel"] span {{
    color: #E2E8F0 !important;
    font-size: 13.5px !important;
    font-weight: 700 !important;
}}

/* 6. BOTONES */
.stButton > button[kind="primary"] {{
    background: {NARANJA} !important;
    color: {NEGRO} !important;
    border: 0 !important;
    border-radius: 12px !important;
    font-weight: 800 !important;
    padding: 8px 18px !important;
    transition: all 0.2s ease !important;
}}
.stButton > button[kind="primary"]:hover {{
    background: #FF8F3C !important;
    box-shadow: 0 4px 16px rgba(255, 122, 26, 0.35) !important;
}}

.stButton > button {{
    border-radius: 12px !important;
    border: 1px solid {AZUL_PRIMARIO} !important;
    background: {AZUL_PRIMARIO} !important;
    color: {BLANCO} !important;
    font-weight: 700 !important;
}}
.stButton > button:hover {{
    background: #1F57E6 !important;
    border-color: #1F57E6 !important;
    box-shadow: 0 4px 16px rgba(47, 107, 255, 0.35) !important;
}}

/* 7. HERO BANNER Y TARJETAS */
.hero {{
    border: 1px solid #344C8C;
    border-radius: 18px;
    padding: 24px 30px;
    background: linear-gradient(115deg, #162447 0%, #111524 100%);
    margin-bottom: 20px;
    box-shadow: 0 8px 24px rgba(0,0,0,0.35);
}}
.hero .eyebrow {{
    font-size: 11px;
    font-weight: 800;
    letter-spacing: 2px;
    color: #9BB8FF;
    text-transform: uppercase;
}}
.hero h1 {{
    font-size: 28px !important;
    margin: 8px 0;
}}
.hero p {{
    margin: 0;
    color: #CBD5EF;
    font-size: 14.5px;
}}

.panel-card {{
    background: {SUPERFICIE};
    border: 1px solid {GRIS_BORDE};
    border-radius: 16px;
    padding: 20px;
    margin-bottom: 18px;
}}

/* 8. PESTAÑAS (TABS) */
[data-baseweb="tab-list"] {{
    background: #101420 !important;
    border-radius: 10px !important;
    padding: 4px !important;
    border: 1px solid #283147 !important;
    gap: 4px !important;
}}

[data-baseweb="tab"] {{
    color: #94A3B8 !important;
    font-weight: 600 !important;
    font-size: 13.5px !important;
    border-radius: 8px !important;
    padding: 8px 16px !important;
    border: none !important;
}}

[aria-selected="true"][data-baseweb="tab"] {{
    background-color: #1F2B47 !important;
    color: #60A5FA !important;
    border: 1px solid #3B82F6 !important;
}}

/* 9. DATAFRAMES Y TABLAS */
[data-testid="stDataFrame"] {{
    border: 1px solid {GRIS_BORDE} !important;
    border-radius: 10px !important;
    background: {SUPERFICIE} !important;
    overflow: hidden !important;
}}

/* BADGES */
.badge {{
    display: inline-block;
    padding: 3px 10px;
    border-radius: 12px;
    font-size: 11.5px;
    font-weight: 700;
    letter-spacing: 0.3px;
}}
.badge-blue {{ background: #1F3668; color: #94BAFF; border: 1px solid #355BA8; }}
.badge-green {{ background: #133924; color: #72EAA5; border: 1px solid #236E46; }}
.badge-orange {{ background: #3E2413; color: #FFAF75; border: 1px solid #824921; }}
.badge-red {{ background: #3C1618; color: #FFA3A6; border: 1px solid #78272C; }}

/* CALENDARIO */
.calbox {{
    border: 1px solid #2D3349;
    background: {SUPERFICIE};
    border-radius: 10px;
    padding: 8px;
    min-height: 165px;
    margin: 3px 0;
    overflow: hidden;
}}
.calbox.holiday {{ border-color: {NARANJA}; background: #221B1A; }}
.calbox.today {{ border: 2px solid {AZUL_PRIMARIO}; }}
.calbox.other {{ opacity: 0.4; }}
.caldate {{ font-size: 14px; font-weight: 700; margin-bottom: 4px; }}
.calbadge-feriado {{
    font-size: 10.5px;
    font-weight: 700;
    color: {NARANJA};
    margin-bottom: 5px;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.calshift {{
    font-size: 10.5px;
    background: #1B2135;
    color: #CCD8F5;
    padding: 2px 5px;
    border-radius: 4px;
    margin-bottom: 3px;
    border-left: 3px solid {AZUL_PRIMARIO};
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}}
.calshift-warning {{
    font-size: 10.5px;
    background: #362214;
    color: #FFB380;
    padding: 2px 5px;
    border-radius: 4px;
    margin-bottom: 3px;
    border-left: 3px solid {NARANJA};
}}

/* MATRIZ DE TURNOS */
.schedule-wrap {{
    margin: 12px 0 24px;
    border: 1px solid #24314C;
    border-radius: 16px;
    overflow: hidden;
    background: #0D1321;
}}
.schedule-header {{
    display:flex;
    justify-content:space-between;
    align-items:center;
    gap:12px;
    padding: 14px 18px;
    background: linear-gradient(90deg, #111A2D 0%, #17284F 100%);
    border-bottom: 1px solid #24314C;
}}
.schedule-header-title {{
    color:#FFFFFF;
    font-size:15px;
    font-weight:800;
}}
.schedule-header-subtitle {{
    color:#AFC4FF;
    font-size:12px;
}}
.schedule-legend {{
    display:flex;
    gap:8px;
    flex-wrap:wrap;
}}
.legend-chip {{
    display:inline-flex;
    align-items:center;
    gap:6px;
    padding:4px 10px;
    border-radius:999px;
    font-size:11px;
    font-weight:700;
    border:1px solid #2D3D5C;
    background:#111827;
    color:#E2E8F0;
}}
.schedule-scroll {{
    overflow-x:auto;
}}
.table-schedule {{
    width:100%;
    min-width: 1080px;
    border-collapse: collapse;
    background:#0D1321;
}}
.table-schedule th, .table-schedule td {{
    border: 1px solid #24314C;
    vertical-align: top;
}}
.table-schedule th {{
    background: #111C34;
    color:#FFFFFF;
    padding:10px 8px;
    text-align:center;
}}
.table-schedule th:first-child {{
    min-width:250px;
    text-align:left;
    position: sticky;
    left: 0;
    z-index: 3;
    background:#111C34;
}}
.table-schedule td:first-child {{
    position: sticky;
    left: 0;
    z-index: 2;
    background:#0F182B;
    min-width:250px;
}}
.schedule-name {{
    padding:10px 12px;
}}
.schedule-name strong {{
    display:block;
    color:#FFFFFF;
    font-size:13.5px;
}}
.schedule-name span {{
    display:block;
    color:#94A3B8;
    font-size:11.5px;
    margin-top:3px;
}}
.schedule-day-title {{
    font-size:12px;
    font-weight:800;
    color:#FFFFFF;
}}
.schedule-day-date {{
    font-size:11px;
    color:#AFC4FF;
    margin-top:2px;
}}
.schedule-day-cell {{
    padding:8px;
    min-width:120px;
    background:#0D1321;
}}
.schedule-day-cell.out-month {{
    background:#0A0F1B;
    opacity:0.55;
}}
.schedule-day-cell.today {{
    box-shadow: inset 0 0 0 2px {AZUL_PRIMARIO};
}}
.schedule-feriado {{
    display:inline-block;
    margin-bottom:6px;
    padding:3px 8px;
    border-radius:999px;
    font-size:10px;
    font-weight:800;
    background:rgba(255,122,26,0.16);
    border:1px solid rgba(255,122,26,0.45);
    color:#FFD1B0;
}}
.schedule-badge {{
    display:inline-block;
    padding:4px 8px;
    border-radius:10px;
    font-size:11px;
    font-weight:800;
    line-height:1.2;
}}
.schedule-detail {{
    display:block;
    margin-top:5px;
    color:#D6E0FF;
    font-size:10.5px;
    line-height:1.35;
}}
.status-real {{ background: rgba(34,197,94,0.18); border:1px solid rgba(34,197,94,0.45); color:#9EF3BA; }}
.status-sim {{ background: rgba(47,107,255,0.18); border:1px solid rgba(47,107,255,0.45); color:#AFC4FF; }}
.status-descanso {{ background: rgba(148,163,184,0.18); border:1px solid rgba(148,163,184,0.42); color:#E2E8F0; }}
.status-vacaciones {{ background: rgba(255,122,26,0.18); border:1px solid rgba(255,122,26,0.45); color:#FFD1B0; }}
.status-fuera {{ background: rgba(71,85,105,0.16); border:1px dashed rgba(148,163,184,0.35); color:#94A3B8; }}
.status-sinregistro {{ background: rgba(239,68,68,0.16); border:1px solid rgba(239,68,68,0.35); color:#FFB3B3; }}

/* MATRIZ APROBADOR VACACIONES */
.vac-wrap {{
    margin: 12px 0 24px;
    border: 1px solid #24314C;
    border-radius: 16px;
    overflow: hidden;
    background: #0D1321;
}}
.vac-table {{
    width:100%;
    min-width:1400px;
    border-collapse: collapse;
    background:#0D1321;
}}
.vac-table th, .vac-table td {{
    border: 1px solid #24314C;
}}
.vac-table th:first-child, .vac-table td:first-child {{
    position: sticky;
    left: 0;
    z-index: 2;
    background:#0F182B;
    min-width:260px;
}}
.vac-table th:first-child {{
    z-index: 3;
    background:#111C34;
}}
.vac-table th {{
    background:#111C34;
    color:#FFFFFF;
    padding:6px 4px;
    text-align:center;
}}
.vac-day-num {{ font-size:12px; font-weight:800; color:#FFFFFF; }}
.vac-day-dow {{ font-size:9px; color:#AFC4FF; margin-top:2px; }}
.vac-cell {{
    min-width:32px;
    height:30px;
    text-align:center;
    font-size:10px;
    font-weight:800;
    color:#FFFFFF;
    background:#0D1321;
}}
.vac-empty {{ background:#0D1321; color:#0D1321; }}
.vac-aprobada {{ background:rgba(255,122,26,0.80); color:#090A10; }}
.vac-pendiente {{ background:rgba(255,122,26,0.18); color:#FFD1B0; box-shadow: inset 0 0 0 1px rgba(255,122,26,0.45); }}
.vac-art {{ background:rgba(47,107,255,0.80); color:#FFFFFF; }}
.vac-art-pendiente {{ background:rgba(47,107,255,0.18); color:#AFC4FF; box-shadow: inset 0 0 0 1px rgba(47,107,255,0.45); }}
.vac-otro {{ background:rgba(255,255,255,0.12); color:#FFFFFF; }}
.vac-otro-pendiente {{ background:rgba(148,163,184,0.18); color:#E2E8F0; }}
.vac-rechazada {{ background:rgba(71,85,105,0.22); color:#94A3B8; text-decoration:line-through; }}

/* MOCKUP WHATSAPP */
.wa-container {{
    max-width: 540px;
    margin: 0 auto;
    background: #111B21;
    border: 1px solid #2A3942;
    border-radius: 20px;
    overflow: hidden;
    box-shadow: 0 10px 30px rgba(0,0,0,0.6);
}}
.wa-header {{
    background: #202C33;
    padding: 12px 18px;
    display: flex;
    align-items: center;
    border-bottom: 1px solid #2A3942;
}}
.wa-header-avatar {{
    width: 38px;
    height: 38px;
    border-radius: 50%;
    background: #00A884;
    display: flex;
    align-items: center;
    justify-content: center;
    font-weight: 800;
    color: #FFF;
    margin-right: 12px;
}}
.wa-body {{
    background: #0B141A;
    background-image: radial-gradient(#182229 1px, transparent 1px);
    background-size: 16px 16px;
    padding: 18px;
    min-height: 280px;
}}
.wa-bubble {{
    background: #202C33;
    color: #E9EDEF;
    border-radius: 12px;
    border-top-left-radius: 2px;
    padding: 12px 14px;
    max-width: 90%;
    margin-bottom: 14px;
    box-shadow: 0 2px 6px rgba(0,0,0,0.3);
    font-size: 13.5px;
    line-height: 1.45;
}}
.wa-bubble-title {{
    font-weight: 700;
    color: #53BDEB;
    margin-bottom: 6px;
}}
.wa-bubble-time {{
    text-align: right;
    font-size: 10.5px;
    color: #8696A0;
    margin-top: 4px;
}}

/* SISTEMA DE DISEÑO — CONTROLES LEGIBLES / CTA RESERVADO */
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input, [data-testid="stDateInput"] input,
div[data-baseweb="input"] > div, div[data-baseweb="base-input"] > div,
div[data-baseweb="select"] > div {{
    background:#141825 !important; color:#FFFFFF !important;
    -webkit-text-fill-color:#FFFFFF !important;
    border:1px solid #48618F !important;
}}
[data-testid="stTextInput"] input, [data-testid="stTextArea"] textarea,
[data-testid="stNumberInput"] input, [data-testid="stDateInput"] input,
div[data-baseweb="select"] span, div[data-baseweb="input"] input {{
    color:#FFFFFF !important; -webkit-text-fill-color:#FFFFFF !important;
}}
[data-testid="stTextInput"] input::placeholder,
[data-testid="stTextArea"] textarea::placeholder {{color:#CBD5E1 !important;}}
div[data-baseweb="select"] svg, [data-testid="stDateInput"] svg,
[data-testid="stNumberInput"] svg {{color:#FFFFFF !important;fill:#FFFFFF !important;}}
.stButton > button[kind="primary"] {{background:#FF7A1A !important;color:#090A10 !important;border:1px solid #FF7A1A !important;}}
.stButton > button[kind="primary"] p {{color:#090A10 !important;}}
.stButton > button:not([kind="primary"]) {{background:#141825 !important;color:#FFFFFF !important;border:1px solid #2F6BFF !important;}}
.stButton > button:not([kind="primary"]):hover {{background:#1D346F !important;}}
[data-baseweb="tab-list"] [role="tab"] {{color:#E5E7EB !important;}}
[data-baseweb="tab-list"] [aria-selected="true"] {{color:#FFFFFF !important;border-bottom:2px solid #2F6BFF !important;}}
[data-testid="stWidgetLabel"] label, [data-testid="stWidgetLabel"] p {{color:#FFFFFF !important;}}
[data-testid="stSelectbox"] label p, [data-testid="stTextInput"] label p {{color:#FFFFFF !important;}}

</style>
    """,
    unsafe_allow_html=True,
)

# ============================================================
# 3. UTILIDADES GENERALES Y REGLAS LABORALES ARGENTINAS (LCT)
# ============================================================

try:
    HOY_AR = datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).date()
except Exception:
    HOY_AR = date(2026, 11, 12)


def norm(txt):
    if txt is None:
        return ""
    s = str(txt).strip().lower()
    return unicodedata.normalize("NFKD", s).encode("ASCII", "ignore").decode("utf-8")


def entera(val):
    try:
        return f"{int(round(val)):,}".replace(",", ".")
    except Exception:
        return "0"


def ars(val):
    if val is None or pd.isna(val):
        return "—"
    try:
        return f"$ {float(val):,.2f}".replace(",", "@").replace(".", ",").replace("@", ".")
    except Exception:
        return str(val)


def millones(val):
    if val is None or pd.isna(val):
        return "—"
    try:
        return f"$ {float(val) / 1_000_000:.2f} M".replace(".", ",")
    except Exception:
        return str(val)


def semilla(valor):
    return int(hashlib.md5(str(valor).encode("utf-8")).hexdigest()[:8], 16)


def cabecera(titulo, descripcion, etiqueta_modulo="Módulo de Recursos Humanos"):
    st.markdown(
        f"""
        <div class="hero">
            <div class="eyebrow">{etiqueta_modulo} · El Luchador</div>
            <h1>{html.escape(titulo)}</h1>
            <p>{html.escape(descripcion)}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def generar_cuil(dni, sexo=0):
    prefijo = 20 if sexo == 0 else 27
    dni_str = str(dni).zfill(8)
    base_str = f"{prefijo}{dni_str}"
    factores = [5, 4, 3, 2, 7, 6, 5, 4, 3, 2]
    suma = sum(int(base_str[i]) * factores[i] for i in range(10))
    resto = suma % 11
    if resto == 0:
        verif = 0
    elif resto == 1:
        prefijo = 23
        verif = 9 if sexo == 0 else 4
    else:
        verif = 11 - resto
    return f"{prefijo}-{dni_str}-{verif}"


def calcular_edad(fecha_nac, fecha_ref=None):
    if pd.isna(fecha_nac):
        return None
    ref = fecha_ref or HOY_AR
    return ref.year - fecha_nac.year - ((ref.month, ref.day) < (fecha_nac.month, fecha_nac.day))


def calcular_antiguedad_exacta(fecha_ingreso, fecha_ref=None):
    if pd.isna(fecha_ingreso):
        return None, None, None, "Sin registrar"
    ref = fecha_ref or HOY_AR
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


def escala_vacaciones_lct(antiguedad_anios):
    if pd.isna(antiguedad_anios):
        return None
    if antiguedad_anios <= 5:
        return 14
    elif antiguedad_anios <= 10:
        return 21
    elif antiguedad_anios <= 20:
        return 28
    else:
        return 35


def calcular_plus_vacacional(sueldo_mensual, dias_vacaciones):
    if pd.isna(sueldo_mensual):
        return None, None, None
    if sueldo_mensual <= 0 or dias_vacaciones <= 0:
        return 0.0, 0.0, 0.0
    jornal_vacacional = sueldo_mensual / 25.0
    jornal_habitual = sueldo_mensual / 30.0
    monto_total_vacaciones = jornal_vacacional * dias_vacaciones
    plus_neto = (jornal_vacacional - jornal_habitual) * dias_vacaciones
    return jornal_vacacional, monto_total_vacaciones, plus_neto


def costo_laboral_total(sueldo_bruto):
    if pd.isna(sueldo_bruto):
        sueldo_bruto = float("nan")
    cargas_patronales = sueldo_bruto * 0.240
    art = sueldo_bruto * 0.030
    provision_sac = sueldo_bruto * (1.0 / 12.0)
    cargas_sac = provision_sac * 0.240
    costo_mensual = sueldo_bruto + cargas_patronales + art + provision_sac + cargas_sac
    return {
        "bruto": sueldo_bruto,
        "cargas_patronales": cargas_patronales,
        "art": art,
        "provision_sac": provision_sac,
        "cargas_sac": cargas_sac,
        "costo_total_mensual": costo_mensual,
        "costo_total_anual": costo_mensual * 12.0,
    }


def calcular_pago_art(sueldo_mensual, dias_licencia):
    if pd.isna(sueldo_mensual) or sueldo_mensual <= 0 or dias_licencia <= 0:
        return 0.0, 0, 0, 0.0, 0.0
    jornal = sueldo_mensual / 30.0
    dias_empleador = min(int(dias_licencia), 10)
    dias_art = max(0, int(dias_licencia) - 10)
    costo_empleador = jornal * dias_empleador
    costo_art = jornal * dias_art
    return jornal, dias_empleador, dias_art, costo_empleador, costo_art


def aplicar_estilo_plotly(fig):
    fig.update_layout(
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        font=dict(color=BLANCO),
        title_font=dict(color=BLANCO, size=18),
        legend=dict(font=dict(color=BLANCO), title=dict(font=dict(color=BLANCO))),
        margin=dict(t=48, b=24, l=24, r=24),
        hoverlabel=dict(bgcolor="#111827", font_color=BLANCO, bordercolor=AZUL_PRIMARIO),
    )
    fig.update_xaxes(title_font=dict(color=BLANCO), tickfont=dict(color="#D7E3FF"), gridcolor="rgba(255,255,255,0.10)", zerolinecolor="rgba(255,255,255,0.10)")
    fig.update_yaxes(title_font=dict(color=BLANCO), tickfont=dict(color="#D7E3FF"), gridcolor="rgba(255,255,255,0.10)", zerolinecolor="rgba(255,255,255,0.10)")
    return fig


def area_de_rol(rol):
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


def registrar_auditoria(usuario, rol, accion, entidad, detalle):
    if "rrhh_audit_log" not in st.session_state:
        st.session_state.rrhh_audit_log = []
    st.session_state.rrhh_audit_log.append({
        "timestamp": datetime.now(ZoneInfo("America/Argentina/Buenos_Aires")).strftime("%Y-%m-%d %H:%M:%S"),
        "usuario": usuario,
        "rol": rol,
        "accion": accion,
        "entidad": entidad,
        "detalle": detalle,
    })


# ============================================================
# 4. CARGA Y ENRIQUECIMIENTO DE DATOS
# ============================================================

@st.cache_data(show_spinner="Procesando registros de personal...")
def cargar_personal(contenido):
    # Leer las dos filas de encabezado del nuevo Excel sin convertirlas en empleados.
    raw = pd.read_excel(io.BytesIO(contenido), sheet_name="Hoja1", header=None, engine="openpyxl", dtype=object)
    encabezados = ["Razon social", "Sucursal", "Local", "Empleados", "Atiende al publico?", "Rol",
                   "Nombre Excel", "Apellido", "Fecha de nacimiento", "DNI", "Fecha de ingreso",
                   "Fecha de Reingreso 1", "Fecha de Reingreso 2", "Calle", "Nro", "Depto", "Localidad",
                   "Celular", "Telefono fijo", "Horas diarias", "Horas semanales", "Jornada horaria",
                   "Días laborables", "Salario en recibo de sueldo", "Semanal", "Salario mensual Calculo",
                   "Aguinaldo junio", "Aguinaldo diciembre", "Semanas 2026", "Total (sin aguinaldo)",
                   "semanal real", "Total real (sin aguinaldo)", "Diferencia"]
    if raw.shape[1] < len(encabezados) or norm(raw.iloc[0, 0]) != "razon social" or norm(raw.iloc[1, 25]) != "salario mensual calculo":
        raise ValueError("El formato esperado es Hoja1, con dos encabezados y Salario mensual Calculo en Z2.")
    df = raw.iloc[2:, :len(encabezados)].copy()
    df.columns = encabezados
    df["Fila Excel"] = df.index + 1
    df = df.loc[df["Empleados"].notna() & df["Sucursal"].notna() & df["Local"].notna()].copy()
    # Mantener el alcance del piloto: las partidas compartidas y Natalia no integran esta nómina.
    df = df.loc[~df["Empleados"].map(norm).isin(["compras verduleria", "compras", "verduleria", "encargado", "natalia"])].copy()
    def texto(v):
        if pd.isna(v):
            return ""
        if isinstance(v, (int, float)) and float(v).is_integer():
            return str(int(v))
        return str(v).strip()
    for col in ["Nombre Excel", "Apellido", "Rol", "Sucursal", "Empleados", "DNI", "Calle", "Nro", "Depto", "Localidad", "Celular", "Telefono fijo", "Jornada horaria", "Días laborables", "Atiende al publico?"]:
        df[col] = df[col].map(texto)
    def nombre_visible(r):
        partes = " ".join(x for x in (r["Nombre Excel"], r["Apellido"]) if x)
        return partes or f'{r["Rol"] or r["Empleados"]} (sin nombre registrado)'
    df["Nombre"] = df.apply(nombre_visible, axis=1)
    df["Identidad completa"] = df["Nombre Excel"].ne("") & df["Apellido"].ne("")
    df["Razón social"] = df["Razon social"].map(lambda v: "Misión" if "mision" in norm(v) else ("Il Comendatori" if "comendatori" in norm(v) else texto(v)))
    df["Local"] = df["Local"].map(lambda v: next((k for k in SUCURSALES_INFO if norm(k) == norm(v)), texto(v)))
    num = df["Sucursal"].str.extract(r"(\d+)")[0].fillna("X")
    numero_empleado = df["Empleados"].str.extract(r"(?i)^empleado\s+(\d+)$")[0]
    df["ID"] = [f"S{n}-E{int(e):02d}" if pd.notna(e) else f"S{n}-{norm(rol).replace(' ', '-')}" for n, e, rol in zip(num, numero_empleado, df["Rol"])]
    if df["ID"].duplicated().any():
        raise ValueError("Se detectaron IDs de personal duplicados; revise los códigos de empleado por sucursal.")
    df["Unidad de Negocio"] = df["Rol"].map(area_de_rol)
    df["Área"] = df["Unidad de Negocio"]
    for col in ["Salario en recibo de sueldo", "Semanal", "Salario mensual Calculo", "semanal real", "Aguinaldo junio", "Aguinaldo diciembre", "Semanas 2026", "Total (sin aguinaldo)", "Total real (sin aguinaldo)", "Diferencia", "Horas diarias", "Horas semanales"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")
    df["Mensual ARS"] = df["Salario mensual Calculo"].where(df["Salario mensual Calculo"].ge(0))
    df["Mensual real ARS"] = (df["semanal real"] * 52 / 12).where(df["semanal real"].ge(0))
    df["Semanal equivalente ARS"] = df["Mensual ARS"] * 12 / 52
    df["Anual base ARS"] = df["Mensual ARS"] * 12
    for origen, destino in [("Fecha de nacimiento", "Fecha Nacimiento"), ("Fecha de ingreso", "Fecha Ingreso"), ("Fecha de Reingreso 1", "Fecha Reingreso 1"), ("Fecha de Reingreso 2", "Fecha Reingreso 2")]:
        df[destino] = df[origen].map(lambda v: pd.to_datetime(v, errors="coerce", dayfirst=True)).map(lambda v: v.date() if pd.notna(v) else None)
    df["Domicilio"] = df.apply(lambda r: ", ".join(x for x in (" ".join(x for x in [r["Calle"], r["Nro"]] if x), r["Depto"], r["Localidad"]) if x), axis=1)
    # El Excel no contiene estos antecedentes: no generar datos personales ficticios.
    for col in [
        "CUIL", "ART Aseguradora", "ART Poliza", "ART Estado Caso", "ART Fecha Denuncia",
        "ART Días a cargo empleador", "ART Días a cargo aseguradora", "Obra Social",
        "Prepaga", "Nro Afiliado Salud", "Examen preocupacional", "Categoria Convenio",
        "Familiares", "Contacto Emergencia", "Estado Laboral"
    ]:
        df[col] = "Sin registrar"
    df["Ultima Confirmacion Domicilio"] = None
    df["ART Vencimiento"] = None
    return df.reset_index(drop=True)


def mostrar_dato(v):
    return "Sin registrar" if pd.isna(v) or str(v).strip() == "" else str(v)


def mostrar_fecha(v):
    return v.strftime("%d/%m/%Y") if pd.notna(v) else "Sin registrar"


def promedio_conocidos(valores):
    validos = [v for v in valores if pd.notna(v)]
    return sum(validos) / len(validos) if validos else None

# ============================================================
# 5. CALENDARIO OFICIAL ARGENTINO
# ============================================================

@st.cache_data
def feriados_argentina(anio):
    try:
        feriados_ar = holidays.Argentina(years=[anio])
        return {fecha: nombre for fecha, nombre in feriados_ar.items()}
    except Exception:
        return {}


# ============================================================
# 6. GESTIÓN DE TURNOS, COBERTURA Y REEMPLAZOS
# ============================================================

def turno_base(uid, dia):
    # Las jornadas explícitas tienen prioridad. El resto se identifica como simulación.
    coincidencias = personal.loc[personal["ID"] == uid]
    if coincidencias.empty:
        return "Sin registro"
    r = coincidencias.iloc[0]
    dias = norm(r["Días laborables"])
    if dias:
        if norm(DIAS_SEMANA[dia.weekday()]) not in dias:
            return "Descanso"
        return r["Jornada horaria"] or "Laborable (horario sin registrar)"
    if not st.session_state.get("rrhh_simular_turnos", False):
        return "Sin registro"
    descanso = semilla("descanso-" + uid) % 7
    if dia.weekday() == descanso:
        return "Descanso simulado"
    semana = dia.isocalendar().week
    tipo = (semilla("turno-" + uid) + semana) % 3
    return ["Sim. Apertura (07:00-15:00)", "Sim. Cierre (14:00-22:00)", "Sim. Cortado (08:30-12:30 / 16:30-20:30)"][tipo]

def licencia_activa(uid, dia):
    for s in st.session_state.rrhh_vacaciones:
        if s["ID"] == uid and s["Estado"] == "Aprobada" and s["Inicio"] <= dia <= s["Fin"]:
            return s.get("Tipo", "Vacaciones LCT")
    return None


def esta_en_vacaciones(uid, dia):
    tipo = licencia_activa(uid, dia)
    return tipo == "Vacaciones LCT"


def turno_efectivo(uid, dia):
    # La ausencia manual registrada no se presenta como asistencia.
    incidencia = incidencia_en_fecha(st.session_state.get("rrhh_ausencias", []), uid, dia)
    if incidencia:
        return incidencia["Tipo"]
    tipo = licencia_activa(uid, dia)
    if tipo:
        return "Vacaciones" if tipo == "Vacaciones LCT" else tipo
    clave_reemplazo = (dia, uid)
    if clave_reemplazo in st.session_state.rrhh_reemplazos:
        return st.session_state.rrhh_reemplazos[clave_reemplazo]["turno"]
    return turno_base(uid, dia)


def evaluar_cobertura_sucursal(plantilla, local, fecha):
    """Cobertura por requisitos explícitamente configurados por Cristian.

    Nunca se afirma presencialidad: son turnos programados, no fichadas reales.
    """
    config = st.session_state.get("rrhh_dotacion_configurada", {})
    resultado = evaluar_dotacion_configurada(plantilla, local, fecha, config, turno_efectivo)
    if resultado.empty:
        return pd.DataFrame(columns=["Área", "Franja", "Mínimo Requerido", "Presentes", "Sin datos de turno", "Déficit", "Estado"])
    resultado = resultado.rename(columns={"Programados conocidos": "Presentes", "Sin información suficiente": "Sin datos de turno"})
    resultado["Déficit"] = resultado.apply(
        lambda r: max(0, r["Mínimo requerido"] - r["Presentes"] - r["Turnos simulados"] - r["Sin datos de turno"])
        if r["Estado"] == "Déficit de planificación" else 0, axis=1,
    )
    resultado["Mínimo Requerido"] = resultado["Mínimo requerido"]
    return resultado


def etiqueta_turno_resumida(turno):
    t = norm(turno)
    if not t or t == "nan":
        return "Sin registro"
    if "art" in t:
        return "ART"
    if "inasistencia" in t:
        return "Inasistencia"
    if "enfermedad" in t or "certificado" in t:
        return "Enfermedad"
    if "otra licencia" in t:
        return "Licencia"
    if "vacacion" in t:
        return "Vacaciones"
    if "descanso" in t:
        return "Descanso"
    if "apertura" in t:
        return "Apertura"
    if "cierre" in t:
        return "Cierre"
    if "cortado" in t:
        return "Cortado"
    if "laborable" in t:
        return "Laborable"
    if "sin registro" in t:
        return "Sin registro"
    return str(turno)


def clase_turno(turno, es_mes=True):
    t = norm(turno)
    if not es_mes:
        return "status-fuera"
    if "art" in t:
        return "status-sim"
    if "enfermedad" in t or "otra licencia" in t or "inasistencia" in t:
        return "status-vacaciones"
    if "vacacion" in t:
        return "status-vacaciones"
    if "descanso" in t:
        return "status-descanso"
    if "sin registro" in t or not t:
        return "status-sinregistro"
    if t.startswith("sim."):
        return "status-sim"
    return "status-real"


def detalle_turno(turno, es_mes=True):
    if not es_mes:
        return "Fuera del mes"
    return html.escape(str(turno), quote=True)


def render_matriz_turnos(sub_personal, fechas, feriados_anio, titulo, subtitulo=""):
    if sub_personal.empty:
        return f'<div class="panel-card"><b>No hay trabajadores para mostrar.</b><br><span style="color:{GRIS_TEXTO};">Ajuste los filtros para visualizar la matriz.</span></div>'

    df = sub_personal.sort_values(["Unidad de Negocio", "Rol", "Nombre", "ID"]).copy()
    legend = (
        '<div class="schedule-legend">'
        '<span class="legend-chip">🟢 Jornada registrada</span>'
        '<span class="legend-chip">🔵 Turno simulado</span>'
        '<span class="legend-chip">🟠 Vacaciones / feriado</span>'
        '<span class="legend-chip">⚪ Descanso</span>'
        '<span class="legend-chip">⏱ HE aprobadas</span>'
        '</div>'
    )

    html_out = [
        '<div class="schedule-wrap">',
        '<div class="schedule-header">',
        f'<div><div class="schedule-header-title">{html.escape(titulo)}</div><div class="schedule-header-subtitle">{html.escape(subtitulo)}</div></div>',
        legend,
        '</div>',
        '<div class="schedule-scroll">',
        '<table class="table-schedule">',
        '<thead><tr><th>Trabajador</th>'
    ]

    for d in fechas:
        html_out.append(
            f'<th><div class="schedule-day-title">{html.escape(DIAS_SEMANA[d.weekday()])}</div><div class="schedule-day-date">{d.strftime("%d/%m")}</div></th>'
        )
    html_out.append('</tr></thead><tbody>')

    mes_referencia = fechas[3].month if len(fechas) >= 4 else fechas[0].month
    for _, emp in df.iterrows():
        html_out.append('<tr>')
        nombre = html.escape(str(emp["Nombre"]))
        rol = html.escape(str(emp["Rol"]))
        local = html.escape(str(emp["Local"]))
        html_out.append(
            f'<td><div class="schedule-name"><strong>{nombre}</strong><span>{rol} · {local}</span></div></td>'
        )

        for d in fechas:
            es_mes = d.month == mes_referencia
            turno = turno_efectivo(emp["ID"], d)
            clase_td = 'schedule-day-cell'
            if not es_mes:
                clase_td += ' out-month'
            if d == HOY_AR:
                clase_td += ' today'
            badge_class = clase_turno(turno, es_mes=es_mes)
            badge_text = html.escape(etiqueta_turno_resumida(turno))
            detalle = detalle_turno(turno, es_mes=es_mes)
            feriado_html = ''
            if d in feriados_anio:
                feriado_html = f'<div class="schedule-feriado">🇦🇷 {html.escape(str(feriados_anio[d]))}</div>'
            extra_aprobadas = sum(
                float(he["Horas"]) for he in st.session_state.get("rrhh_horas_extras", [])
                if he["ID"] == emp["ID"] and he["Fecha"] == d and he["Estado"] == "Aprobada"
            )
            he_html = f'<span class="schedule-detail" style="color:#FFD1B0;font-weight:700;">⏱ HE +{extra_aprobadas:g} h</span>' if extra_aprobadas else ''
            html_out.append(
                f'<td class="{clase_td}">{feriado_html}<span class="schedule-badge {badge_class}" title="{detalle}">{badge_text}</span><span class="schedule-detail">{detalle}</span>{he_html}</td>'
            )

        html_out.append('</tr>')

    html_out.append('</tbody></table></div></div>')
    return ''.join(html_out)


def licencia_en_fecha(uid, dia):
    activos = []
    for s in st.session_state.rrhh_vacaciones:
        if s["ID"] == uid and s["Inicio"] <= dia <= s["Fin"]:
            activos.append(s)
    if not activos:
        return None
    prioridad = {"Aprobada": 0, "Pendiente": 1, "Rechazada": 2}
    activos.sort(key=lambda s: prioridad.get(s.get("Estado", "Pendiente"), 9))
    return activos[0]


def clase_licencia_celda(sol):
    if sol is None:
        return "vac-empty"
    tipo = sol.get("Tipo", "Vacaciones LCT")
    estado = sol.get("Estado", "Pendiente")
    if estado == "Rechazada":
        return "vac-rechazada"
    if tipo == "ART / Accidente laboral":
        return "vac-art" if estado == "Aprobada" else "vac-art-pendiente"
    if tipo == "Vacaciones LCT":
        return "vac-aprobada" if estado == "Aprobada" else "vac-pendiente"
    return "vac-otro" if estado == "Aprobada" else "vac-otro-pendiente"


def texto_licencia_celda(sol):
    if sol is None:
        return ""
    tipo = sol.get("Tipo", "Vacaciones LCT")
    if tipo == "Vacaciones LCT":
        return "V"
    if tipo == "ART / Accidente laboral":
        return "ART"
    if tipo == "Enfermedad / Certificado":
        return "E"
    return "L"


def render_matriz_aprobador_vacaciones(sub_personal, anio, mes):
    if sub_personal.empty:
        return '<div class="panel-card">No hay personal para la vista de aprobador.</div>'
    dias_mes = calendar.monthrange(anio, mes)[1]
    fechas = [date(anio, mes, d) for d in range(1, dias_mes + 1)]
    leyenda = ('<div class="schedule-legend">'
               '<span class="legend-chip">🟧 Vacación aprobada</span>'
               '<span class="legend-chip">🟠 Vacación pendiente</span>'
               '<span class="legend-chip">🟦 ART / accidente</span>'
               '<span class="legend-chip">⬜ Otras licencias</span>'
               '</div>')
    out = ['<div class="vac-wrap">',
           f'<div class="schedule-header"><div><div class="schedule-header-title">Vista aprobador · {MESES[mes-1]} {anio}</div><div class="schedule-header-subtitle">Matriz diaria para detectar solapes, backups y cobertura por persona.</div></div>{leyenda}</div>',
           '<div class="schedule-scroll"><table class="vac-table"><thead><tr><th>Trabajador</th>']
    for d in fechas:
        out.append(f'<th><div class="vac-day-num">{d.day}</div><div class="vac-day-dow">{DIAS_SEMANA[d.weekday()][:3]}</div></th>')
    out.append('</tr></thead><tbody>')
    df = sub_personal.sort_values(["Local", "Unidad de Negocio", "Nombre"]).copy()
    for _, emp in df.iterrows():
        out.append('<tr>')
        out.append(f'<td><div class="schedule-name"><strong>{html.escape(str(emp["Nombre"]))}</strong><span>{html.escape(str(emp["Rol"]))} · {html.escape(str(emp["Local"]))}</span></div></td>')
        for d in fechas:
            sol = licencia_en_fecha(emp["ID"], d)
            cls = clase_licencia_celda(sol)
            txt = texto_licencia_celda(sol)
            title = ''
            if sol is not None:
                title = html.escape(f'{sol.get("Tipo", "Vacaciones LCT")} · {sol.get("Estado", "Pendiente")} · {sol["Inicio"].strftime("%d/%m/%Y")} a {sol["Fin"].strftime("%d/%m/%Y")}', quote=True)
            out.append(f'<td class="vac-cell {cls}" title="{title}">{txt}</td>')
        out.append('</tr>')
    out.append('</tbody></table></div></div>')
    return ''.join(out)


# ============================================================
# 7. ESTADO DE SESIÓN (SESSION STATE)
# ============================================================

def inicializar_session_state(personal, version_fuente):
    if st.session_state.get("rrhh_version_fuente") != version_fuente:
        for clave in list(st.session_state.keys()):
            if clave.startswith("rrhh_"):
                del st.session_state[clave]
        st.session_state.rrhh_version_fuente = version_fuente
    defaults = {"rrhh_vacaciones": [], "rrhh_anticipos": [], "rrhh_reemplazos": {},
                "rrhh_audit_log": [], "rrhh_alertas_vistas": set(), "rrhh_docs_modificados": {},
                "rrhh_domicilios_ratificados": set(), "rrhh_whatsapp_mensajes": [], "rrhh_ausencias": [],
                "rrhh_evidencias": {}, "rrhh_horas_extras": [], "rrhh_dotacion_configurada": {},
                "rrhh_uniformes": [], "rrhh_historia_laboral": [], "rrhh_libretas": [],
                "rrhh_libretas_archivos": {}, "rrhh_sanciones": [], "rrhh_sanciones_archivos": {}}
    for clave, valor in defaults.items():
        if clave not in st.session_state:
            st.session_state[clave] = valor

def antiguedad_a_cierre(ingreso, anio):
    if pd.isna(ingreso):
        return None
    corte = date(anio, 12, 31)
    return max(0, corte.year - ingreso.year - ((corte.month, corte.day) < (ingreso.month, ingreso.day)))


def dias_aprobados_empleado(uid, anio):
    return sum(
        s["Dias"]
        for s in st.session_state.rrhh_vacaciones
        if s["ID"] == uid
        and s["Estado"] == "Aprobada"
        and s["Inicio"].year == anio
        and s.get("Tipo", "Vacaciones LCT") == "Vacaciones LCT"
    )


# ============================================================
# 8. CARGA DE ARCHIVO Y PREPARACIÓN DE DATOS
# ============================================================

@st.cache_data(show_spinner="Leyendo los Excel del contador...")
def cargar_contador_cache(carpeta, sellos):
    # sellos sirve como clave de invalidación al sustituir un Excel.
    return leer_fuentes_contador(Path(carpeta))

@st.cache_data(show_spinner="Leyendo listados laborales V4...")
def cargar_listados_v4_cache(carpeta, sellos):
    # Fuente adicional, no se publica en GitHub.
    return leer_listados_v4(Path(carpeta))

with st.sidebar:
    st.markdown(
        """
        <div style="background:linear-gradient(135deg, #162447, #0E1322); padding:18px; border:1px solid #355BA8; border-radius:14px; margin-bottom:15px;">
            <div style="font-size:11px; font-weight:800; letter-spacing:1.5px; color:#8EB2FF;">GRUPO EMPRESARIAL</div>
            <h2 style="margin:4px 0 2px; font-size:20px; color:#FFF;">EL LUCHADOR</h2>
            <div style="font-size:12px; color:#A7BEE8;">Módulo de Recursos Humanos · Etapa 1</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    if RUTA_EXCEL.exists():
        fuente = RUTA_EXCEL
    else:
        fuente = st.file_uploader("Cargar archivo sueldos.xlsx", type=["xlsx"])
        if fuente is None:
            st.warning("Coloque sueldos.xlsx en la carpeta data/ o cárguelo para iniciar.")
            st.stop()

try:
    contenido = fuente.read_bytes() if isinstance(fuente, Path) else fuente.getvalue()
    personal = cargar_personal(contenido)
except Exception as ex:
    st.error(f"Error procesando sueldos.xlsx: {ex}")
    st.stop()

if personal.empty:
    st.error("No se encontraron registros válidos de trabajadores.")
    st.stop()

# Integramos el contador como fuente de consulta sin añadir empleados a la
# nómina operativa, y sin inventar coincidencias por similitud de nombres.
rutas_contador = sorted((BASE / "data").glob("*.xlsx"))
sellos_contador = tuple((p.name, p.stat().st_size, p.stat().st_mtime_ns) for p in rutas_contador)
fuentes_contador = cargar_contador_cache(str(BASE / "data"), sellos_contador)
personal, conciliacion_contador = conciliar_personal(personal, fuentes_contador)

# V4: nuevas fuentes locales. Solo se actualizan legajos con coincidencia
# inequívoca por DNI derivado de CUIL + razón social; nunca por nombre.
archivos_v4 = [BASE / "data" / n for n in (
    "MISION Listado de empleados.xlsx",
    "IL COMENDATORI Listado de empleados.xlsx",
)]
sellos_v4 = tuple((p.name, p.stat().st_size, p.stat().st_mtime_ns)
                 for p in archivos_v4 if p.exists())
listados_v4, avisos_listados_v4 = cargar_listados_v4_cache(str(BASE / "data"), sellos_v4)
personal, conciliacion_v4 = conciliar_listados_v4(personal, listados_v4)
plantilla_demo_v4 = plantilla_simulacion_v4(listados_v4, personal, HOY_AR)

version_datos = hashlib.sha256((hashlib.sha256(contenido).hexdigest() + repr(sellos_contador)).encode()).hexdigest()
inicializar_session_state(personal, version_datos)
# La plantilla V4 puede contener NOMBRES reales en memoria local para una
# presentación autorizada. Nunca se publica ni exporta desde esta función.
# Los eventos simulados no representan sucesos reales de estas personas.
st.session_state["rrhh_plantilla_demo_v4"] = plantilla_demo_v4

# ============================================================
# 9. BARRA LATERAL, PERFIL RBAC Y FILTROS GLOBALES
# ============================================================

with st.sidebar:
    st.caption("Datos operativos: sueldos.xlsx. Legajos, novedades y liquidaciones del contador son fuentes separadas. Operaciones guardadas solo durante la sesión. El perfil no autentica usuarios.")
    if not plantilla_demo_v4.empty:
        st.markdown("### Presentación V4")
        st.checkbox(
            "Usar nombres originales de los Excel en las simulaciones",
            value=True,
            key="rrhh_demo_identidades_v4",
            help="Activado por defecto en V4. Los nombres proceden de Excel locales, pero los días de inasistencia, vacaciones, sanciones y vencimientos del escenario son hipotéticos. Desactívalo si vas a compartir una captura.",
        )
        if st.session_state.get("rrhh_demo_identidades_v4", True):
            st.warning("⚠️ NOMBRES REALES · EVENTOS SIMULADOS. Los valores de faltas, enfermedades, vacaciones y vencimientos NO describen acontecimientos de estas personas.")
    st.markdown("### Perfil de Acceso (RBAC)")
    rol_activo = st.selectbox(
        "Rol Activo",
        ROLES_RBAC,
        index=0,
        help="Simula permisos y vistas según el rol de seguridad asignado (Sección 2.2).",
    )

    badge_color = "badge-blue" if "Administrador" in rol_activo else ("badge-green" if "Gerente" in rol_activo else "badge-orange")
    st.markdown(f'<span class="badge {badge_color}">PERFIL: {rol_activo.upper()}</span>', unsafe_allow_html=True)

    st.divider()

    st.markdown("### Navegación")
    pagina = st.radio(
        "Sección del Módulo",
        [
            "📊 Resumen Ejecutivo (KPIs)",
            "🗂️ Legajos Digitales",
            "🔗 Conciliación con Contador",
            "🗃️ Actualización V4 (Listados)",
            "🩺 Ausentismo y Novedades",
            "🪪 Vencimientos Sanitarios",
            "⏱️ Horas Extras",
            "📑 Liquidaciones del Contador",
            "📚 Escalas Salariales",
            "📅 Calendario & Turnos",
            "🏖️ Vacaciones & Régimen LCT",
            "💰 Remuneraciones & Anticipos",
            "📈 Productividad Operativa (POS)",
            "🔔 Centro de Alertas & WhatsApp",
            "🛡️ Registro de Auditoría",
        ],
        label_visibility="collapsed",
    )

    st.divider()

    st.markdown("### Filtros Globales")
    rs_filtro = st.multiselect(
        "Razón Social",
        RAZONES_SOCIALES,
        default=RAZONES_SOCIALES,
    )

    sucursales_disponibles = sorted(personal["Local"].unique().tolist())
    sucursales_filtro = st.multiselect(
        "Sucursales",
        sucursales_disponibles,
        default=sucursales_disponibles,
    )

    anio_filtro = st.selectbox("Año de Gestión", [2026, 2027, 2028], index=0)

base = personal.loc[
    (personal["Razón social"].isin(rs_filtro)) &
    (personal["Local"].isin(sucursales_filtro))
].copy()

if base.empty:
    st.warning("No hay empleados que coincidan con los filtros seleccionados.")
    st.stop()


# ============================================================
# 10. MÓDULO 1: RESUMEN EJECUTIVO (DASHBOARD DE KPIS)
# ============================================================

if pagina == "📊 Resumen Ejecutivo (KPIs)":
    cabecera(
        "Dashboard Ejecutivo de Recursos Humanos",
        "Indicadores de personal operativo, calidad de datos y cobertura simulada. Liquidaciones del contador disponibles en secciones separadas.",
        "Etapa 1 · Panel Gerencial",
    )

    total_empleados = len(base)
    salario_mensual_total = base["Mensual ARS"].sum(min_count=1)
    costos_totales = [costo_laboral_total(s) for s in base["Mensual ARS"]]
    costo_mensual_empresa = sum(c["costo_total_mensual"] for c in costos_totales)
    
    edades = [calcular_edad(nac) for nac in base["Fecha Nacimiento"]]
    edad_promedio = promedio_conocidos(edades)
    
    antiguedades = [antiguedad_a_cierre(ing, anio_filtro) for ing in base["Fecha Ingreso"]]
    antig_promedio = promedio_conocidos(antiguedades)

    anticipos_activos = sum(a["Saldo Pendiente"] for a in st.session_state.rrhh_anticipos if a["Estado"] == "Aprobado" and a["ID"] in set(base["ID"]))

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Registros de Personal", f"{total_empleados} pers.")
    c2.metric("Masa Salarial Base", millones(salario_mensual_total))
    c3.metric("Costo total estimado", millones(costo_mensual_empresa), help="Incluye Salarios + Cargas Patronales (~24%) + ART (~3%) + Provisiones SAC.")
    c4.metric("Anticipos Activos", ars(anticipos_activos))

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Edad Promedio", f"{edad_promedio:.1f} años" if edad_promedio is not None else "Sin datos", help=f"Fechas registradas: {sum(pd.notna(v) for v in edades)}/{len(base)}")
    c6.metric("Antigüedad Media", f"{antig_promedio:.1f} años" if antig_promedio is not None else "Sin datos")
    
    coberturas_locales = [evaluar_cobertura_sucursal(personal, loc, HOY_AR) for loc in base["Local"].unique()]
    coberturas_validas = [df for df in coberturas_locales if not df.empty]
    if not coberturas_validas:
        c7.metric("Cobertura por local", "Sin configurar", help="Cristian debe definir mínimos por sucursal, área y franja.")
    else:
        df_cob_global = pd.concat(coberturas_validas, ignore_index=True)
        sin_verificar = (df_cob_global["Estado"] == "No verificable").sum()
        deficit = (df_cob_global["Estado"] == "Déficit de planificación").sum()
        if sin_verificar:
            c7.metric("Cobertura por local", "No verificable", help=f"{sin_verificar} requisitos tienen jornadas desconocidas o simuladas.")
        elif deficit:
            c7.metric("Cobertura por local", f"{deficit} alertas", help="Déficit detectado en la planificación, no asistencia real.")
        else:
            c7.metric("Cobertura planificada", "Sin déficit", help="Turnos planificados disponibles; no certifica asistencia efectiva.")

    solic_pendientes = sum(1 for s in st.session_state.rrhh_vacaciones if s["Estado"] == "Pendiente" and s["ID"] in set(base["ID"]))
    c8.metric("Vacaciones x Resolver", f"{solic_pendientes} sol.", delta=f"{solic_pendientes} pendientes", delta_color="inverse")

    a, b, c = st.columns(3)
    incidencias_activas = [r for r in st.session_state.rrhh_ausencias if r.get("Estado") != "Anulada" and r["ID"] in set(base["ID"])]
    a.metric("Incidencias con fechas", len(incidencias_activas))
    b.metric("Horas extras por aprobar", sum(r["Estado"] == "Pendiente" and r["ID"] in set(base["ID"]) for r in st.session_state.rrhh_horas_extras))
    c.metric("Mínimos de dotación definidos", len(st.session_state.rrhh_dotacion_configurada))
    mostrar_monitor_gerencial(base, anio_filtro, HOY_AR)
    st.divider()

    st.markdown("### Calidad de los datos del personal")
    st.caption("Se excluyen partidas compartidas de Compras Verdulería y Encargado, y Natalia, según el alcance original de la demo. Producción se conserva por puesto aunque falte identificación.")
    campos = {"Nombre y apellido": base["Identidad completa"], "DNI": base["DNI"].ne(""),
              "Nacimiento": base["Fecha Nacimiento"].notna(), "Ingreso": base["Fecha Ingreso"].notna(),
              "Domicilio": base["Domicilio"].ne(""), "Celular": base["Celular"].ne(""),
              "Jornada": base["Jornada horaria"].ne(""), "Días laborables": base["Días laborables"].ne(""),
              "Salario mensual": base["Mensual ARS"].notna(), "Salario en recibo": base["Salario en recibo de sueldo"].notna()}
    calidad = pd.DataFrame([{"Campo": k, "Registrados": int(v.sum()), "Pendientes": int((~v).sum())} for k,v in campos.items()])
    st.dataframe(calidad, hide_index=True, width="stretch")
    st.caption("La ART y el cumplimiento documental siguen pendientes de verificación. Algunos ingresos están conciliados con el contador; los costos patronales son estimaciones de la demo.")

    if not listados_v4.empty:
        st.markdown("### Actualización laboral · Listados V4")
        va, vb, vc, vd = st.columns(4)
        va.metric("Legajos recibidos V4", len(listados_v4))
        vb.metric("Sin baja informada", int(listados_v4["Fecha baja V4"].isna().sum()))
        vc.metric("Bajas informadas V4", int(listados_v4["Fecha baja V4"].notna().sum()))
        vd.metric("Coincidencias exactas V4", int((conciliacion_v4["Estado"] == "Coincidencia exacta").sum())
                  if not conciliacion_v4.empty else 0)
        st.caption("No se presume que todos los trabajadores sin baja informada estén activos. "
                   "Los listados nuevos no acreditan sucursal, horarios ni remuneraciones.")
        st.divider()

    st.markdown("### Integración con el contador")
    k1, k2, k3 = st.columns(3)
    k1.metric("Legajos de origen", len(fuentes_contador["legajos"]))
    k2.metric("Coincidencias verificadas por clave", int(base["Conciliación contador"].str.startswith("Coincidencia").sum()))
    k3.metric("Alertas entre archivos", len(fuentes_contador["inconsistencias"]))
    st.caption("La dotación sigue siendo operativa: los legajos del contador no se suman hasta conciliar. Abre 'Conciliación con Contador' para revisar las diferencias.")

    st.markdown("### Desglose y Distribución Operativa")
    g1, g2 = st.columns(2)

    with g1:
        fig_suc = px.bar(
            base.groupby(["Local", "Razón social"]).size().reset_index(name="Dotación"),
            x="Local",
            y="Dotación",
            color="Razón social",
            barmode="group",
            title="Registros de Personal por Sucursal y Razón Social",
            color_discrete_map={"Misión": AZUL_PRIMARIO, "Il Comendatori": NARANJA},
        )
        aplicar_estilo_plotly(fig_suc)
        st.plotly_chart(fig_suc, width="stretch")

    with g2:
        cargas_tot = sum(c["cargas_patronales"] for c in costos_totales)
        art_tot = sum(c["art"] for c in costos_totales)
        sac_tot = sum(c["provision_sac"] + c["cargas_sac"] for c in costos_totales)
        fig_costos = px.pie(
            names=["Salario Mensual Base", "Cargas Patronales (24%)", "ART (3%)", "Provisión SAC + Cargas"],
            values=[salario_mensual_total, cargas_tot, art_tot, sac_tot],
            title="Composición estimada del costo laboral",
            color_discrete_sequence=[AZUL_PRIMARIO, "#4B7DFF", NARANJA, "#FCD34D"],
            hole=0.45,
        )
        aplicar_estilo_plotly(fig_costos)
        st.plotly_chart(fig_costos, width="stretch")


# ============================================================
# 11. NUEVAS PANTALLAS INTEGRADAS CON EL CONTADOR
# ============================================================

elif pagina == "🔗 Conciliación con Contador":
    cabecera("Conciliación de Legajos", "Cruce por DNI y razón social, con trazabilidad por archivo y hoja.", "Fuentes del contador")
    mostrar_conciliacion(base, conciliacion_contador, fuentes_contador)

elif pagina == "🗃️ Actualización V4 (Listados)":
    cabecera("Actualización de Listados Laborales V4",
             "Identidades verificadas, nuevos registros y simulaciones anónimas por puesto y empresa.",
             "Gestión documental V4")
    mostrar_listados_v4(listados_v4, conciliacion_v4, avisos_listados_v4,
                        plantilla_demo_v4, anio_filtro, HOY_AR)

elif pagina == "🩺 Ausentismo y Novedades":
    cabecera("Ausentismo, Licencias y Novedades", "Resumen mensual registrado por el contador; no se generan fechas ausentes.", "Gestión de Ausentismo")
    mostrar_ausentismo(base, fuentes_contador, fecha_hoy=HOY_AR, registrar_evento=registrar_auditoria, anio=anio_filtro)

elif pagina == "🪪 Vencimientos Sanitarios":
    cabecera("Documentación sanitaria y alertas de vencimiento", "Registro por empleado, vigencia y avisos con 30 días de anticipación.", "Control documental")
    mostrar_vencimientos_sanitarios(base, fecha_hoy=HOY_AR, registrar_evento=registrar_auditoria)

elif pagina == "⏱️ Horas Extras":
    cabecera("Solicitud y Aprobación de Horas Extras", "Horas solicitadas, autorización, costo conocido y equivalencias de carga de trabajo.", "Control operativo · Horas extras")
    mostrar_horas_extras(base, rol_activo, anio=anio_filtro, fecha_hoy=HOY_AR, registrar_evento=registrar_auditoria)

elif pagina == "📑 Liquidaciones del Contador":
    cabecera("Liquidaciones del Contador", "Lectura documental de los borradores recibidos, sin recalcular ni validar importes.", "Control de Nómina")
    mostrar_liquidaciones(fuentes_contador)

elif pagina == "📚 Escalas Salariales":
    cabecera("Escalas y Categorías de Comercio", "Consulta por categoría y mes; referencia informativa sujeta a validación.", "Convenios y escalas")
    mostrar_escalas(fuentes_contador)

# ============================================================
# 12. MÓDULO: LEGAJOS DIGITALES Y FICHA DEL TRABAJADOR
# ============================================================

elif pagina == "🗂️ Legajos Digitales":
    cabecera("Legajos Digitales y Ficha Integral del Trabajador", "Datos del Excel, información pendiente y documentos de la sesión.", "Sección 4.1 a 4.3 · Legajo Digital")
    busqueda = st.text_input("Buscar trabajador por nombre, puesto, ID o DNI")
    listado = base.loc[base.apply(lambda r: norm(busqueda) in norm(" ".join(str(r[c]) for c in ["Nombre", "Rol", "ID", "DNI"])), axis=1)]
    st.dataframe(listado[["ID", "Nombre", "Local", "Rol", "Identidad completa"]], hide_index=True, width="stretch")
    if listado.empty:
        st.info("No se encontraron coincidencias.")
        st.stop()
    seleccion_id = st.selectbox("Seleccionar trabajador", listado["ID"].tolist(), format_func=lambda x: f"{x} — {listado.loc[listado['ID']==x, 'Nombre'].iloc[0]}")
    emp = listado.loc[listado["ID"] == seleccion_id].iloc[0]
    st.subheader(emp["Nombre"])
    a,b,c,d = st.columns(4)
    a.metric("Sucursal", emp["Local"])
    b.metric("Salario mensual calculado (ARS)", ars(emp["Mensual ARS"]))
    c.metric("Semanal registrado (ARS)", ars(emp["Semanal"]))
    d.metric("Semanal real (ARS)", ars(emp["semanal real"]))
    if not emp["Identidad completa"]:
        st.warning("Nombre o apellido pendiente de completar.")

    t_pers,t_lab,t_sal,t_salud,t_art,t_docs,t_hist = st.tabs(["Datos personales", "Datos laborales", "Remuneración", "Cobertura médica", "ART / riesgo laboral", "Documentos", "Historial"])
    def ficha(pares):
        st.dataframe(pd.DataFrame(pares, columns=["Campo", "Información"]).assign(Información=lambda x: x["Información"].map(mostrar_dato)), hide_index=True, width="stretch")

    with t_pers:
        edad = calcular_edad(emp["Fecha Nacimiento"])
        ficha([("Nombre",emp["Nombre Excel"]),("Apellido",emp["Apellido"]),("DNI",emp["DNI"]),("CUIL",emp["CUIL"]),("Nacimiento",mostrar_fecha(emp["Fecha Nacimiento"])),("Edad",edad),("Calle",emp["Calle"]),("Número",emp["Nro"]),("Departamento",emp["Depto"]),("Localidad",emp["Localidad"]),("Celular",emp["Celular"]),("Teléfono fijo",emp["Telefono fijo"]),("Familiares",emp["Familiares"]),("Contacto emergencia",emp["Contacto Emergencia"])])

    with t_lab:
        _,_,_,ant = calcular_antiguedad_exacta(emp["Fecha Ingreso"])
        ficha([("Código original",emp["Empleados"]),("Razón social",emp["Razón social"]),("Sucursal",emp["Sucursal"]),("Local",emp["Local"]),("Rol",emp["Rol"]),("Unidad de negocio",emp["Unidad de Negocio"]),("Atiende al público",emp["Atiende al publico?"]),("Fecha ingreso",mostrar_fecha(emp["Fecha Ingreso"])),("Reingreso 1",mostrar_fecha(emp["Fecha Reingreso 1"])),("Reingreso 2",mostrar_fecha(emp["Fecha Reingreso 2"])),("Antigüedad",ant),("Horas diarias",emp["Horas diarias"]),("Horas semanales",emp["Horas semanales"]),("Jornada horaria",emp["Jornada horaria"]),("Días laborables",emp["Días laborables"]),("Categoría convenio",emp["Categoria Convenio"]),("Estado laboral",emp["Estado Laboral"]),
              ("Conciliación con contador", emp["Conciliación contador"]),
              ("Estado registral contador", emp["Estado registral contador"]),
              ("Legajo contador", emp["Legajo contador"]),
              ("Fecha alta contador", mostrar_fecha(emp["Fecha alta contador"])),
              ("Fecha baja contador", mostrar_fecha(emp["Fecha baja contador"])),
              ("Función declarada contador", emp["Función declarada"]),
              ("Categoría declarada contador", emp["Categoría declarada"]),
              ("Contrato declarado contador", emp["Contrato declarado"]),
              ("Sucursal contador", emp["Sucursal contador"]),
              ("Fuente de legajo", emp["Archivo origen"])])

    with t_sal:
        cols = ["Salario en recibo de sueldo", "Semanal", "Salario mensual Calculo", "Aguinaldo junio", "Aguinaldo diciembre", "Total (sin aguinaldo)", "semanal real", "Mensual real ARS", "Total real (sin aguinaldo)", "Diferencia"]
        ficha([(col,ars(emp[col]) if pd.notna(emp[col]) else "Sin registrar") for col in cols]+[("Semanas 2026",emp["Semanas 2026"]),("Semanal equivalente calculado",ars(emp["Semanal equivalente ARS"])),("Anual base calculada",ars(emp["Anual base ARS"]))])
        st.caption("Cecilia indicó que el salario liquidado puede diferir del realmente percibido. Por eso se exponen por separado salario base, semanal registrado y semanal real.")

    with t_salud:
        st.info("La cobertura médica no es lo mismo que la ART. Aquí se concentra obra social / prepaga y datos de afiliación del trabajador.")
        ficha([("Obra social", emp["Obra Social"]), ("Prepaga", emp["Prepaga"]), ("N° de afiliado", emp["Nro Afiliado Salud"]), ("Examen preocupacional", emp["Examen preocupacional"])])

    with t_art:
        st.info("La ART se trata como bloque separado, tal como pidió Cecilia. Sirve para accidentes laborales o in itinere, con seguimiento diferenciado respecto de la cobertura médica.")
        ficha([
            ("ART aseguradora", emp["ART Aseguradora"]),
            ("Póliza ART", emp["ART Poliza"]),
            ("Vencimiento póliza", mostrar_fecha(emp["ART Vencimiento"])),
            ("Estado de caso ART", emp["ART Estado Caso"]),
            ("Fecha de denuncia", emp["ART Fecha Denuncia"]),
            ("Días a cargo empleador", emp["ART Días a cargo empleador"]),
            ("Días a cargo aseguradora", emp["ART Días a cargo aseguradora"]),
        ])
        st.caption("Escenario de capacitación: el reparto de días y la recuperabilidad ART deben confirmarse con el contador, la aseguradora y la regulación aplicable. No constituye una determinación de cobertura.")

    with t_docs:
        documentos = ["Contrato de trabajo", "DNI frente y dorso", "Constancia CUIL", "Alta laboral", "Certificado médico", "Constancia de EPP", "Recibo de haberes"]
        repo = st.session_state.rrhh_docs_modificados

        st.markdown("#### Semáforo de control legal y vencimientos")
        controles = [
            {"Control": "Identidad completa", "Estado": "Cumple" if emp["Identidad completa"] else "Pendiente", "Comentario": "Nombre y apellido completos" if emp["Identidad completa"] else "Falta completar nombre o apellido"},
            {"Control": "Fecha de ingreso", "Estado": "Cumple" if pd.notna(emp["Fecha Ingreso"]) else "Pendiente", "Comentario": mostrar_fecha(emp["Fecha Ingreso"])},
            {"Control": "CUIL", "Estado": "Pendiente" if mostrar_dato(emp["CUIL"]) == "Sin registrar" else "Cumple", "Comentario": mostrar_dato(emp["CUIL"])},
            {"Control": "Cobertura médica", "Estado": "Pendiente" if mostrar_dato(emp["Obra Social"]) == "Sin registrar" and mostrar_dato(emp["Prepaga"]) == "Sin registrar" else "Cumple", "Comentario": f"OS: {mostrar_dato(emp['Obra Social'])} · Prepaga: {mostrar_dato(emp['Prepaga'])}"},
            {"Control": "ART", "Estado": "Pendiente" if mostrar_dato(emp["ART Aseguradora"]) == "Sin registrar" else "Cumple", "Comentario": f"Aseguradora: {mostrar_dato(emp['ART Aseguradora'])}"},
            {"Control": "Documentación esencial adjunta", "Estado": "Cumple" if all((seleccion_id, d) in repo for d in ["Contrato de trabajo", "DNI frente y dorso", "Constancia CUIL"]) else "Parcial", "Comentario": f"Adjuntos en sesión: {sum((seleccion_id, d) in repo for d in documentos)}/{len(documentos)}"},
        ]
        st.dataframe(pd.DataFrame(controles), hide_index=True, width="stretch")

        st.dataframe(pd.DataFrame([{"Documento":d,"Estado":"Adjunto en sesión" if (seleccion_id,d) in repo else "No aportado","Archivo":repo.get((seleccion_id,d),{}).get("nombre", "—")} for d in documentos]), hide_index=True, width="stretch")
        tipo_doc = st.selectbox("Tipo de documento", documentos)
        archivo = st.file_uploader("Adjuntar documento (solo sesión)",type=["pdf","png","jpg"],key=f"doc_{seleccion_id}")
        if st.button("Guardar documento en sesión", disabled=archivo is None):
            repo[(seleccion_id,tipo_doc)] = {"nombre":archivo.name,"datos":archivo.getvalue()}
            registrar_auditoria(rol_activo,rol_activo,"CARGA_DOCUMENTO",seleccion_id,tipo_doc)
            st.rerun()

        st.markdown("#### Libretas sanitarias registradas")
        docs_lib = [r for r in st.session_state.rrhh_libretas if r["ID"] == seleccion_id]
        if docs_lib:
            st.dataframe(pd.DataFrame(docs_lib), hide_index=True, width="stretch")
        else:
            st.caption("Sin documentos sanitarios cargados en la sesión. Gestionarlos en 'Vencimientos Sanitarios'.")

        st.markdown("#### Constancia de entrega de uniformes / EPP")
        with st.form(f"form_uniforme_{seleccion_id}"):
            c1, c2, c3 = st.columns(3)
            tipo_entrega = c1.selectbox("Tipo de prenda / EPP", ["Pantalón", "Chaqueta", "Delantal", "Calzado", "Guantes", "Otro"])
            cantidad_entrega = c2.number_input("Cantidad entregada", min_value=1, max_value=50, value=1)
            fecha_entrega = c3.date_input("Fecha de entrega", value=HOY_AR)
            registrar_entrega = st.form_submit_button("Registrar entrega", type="primary")
        if registrar_entrega:
            st.session_state.rrhh_uniformes.append({"ID": seleccion_id, "Trabajador": emp["Nombre"], "Fecha": fecha_entrega, "Tipo": tipo_entrega, "Cantidad": int(cantidad_entrega)})
            registrar_auditoria(rol_activo, rol_activo, "ENTREGA_UNIFORME", seleccion_id, f"{cantidad_entrega} × {tipo_entrega}")
            st.success("Entrega guardada temporalmente en el historial del legajo.")
        entregas_emp = [r for r in st.session_state.rrhh_uniformes if r["ID"] == seleccion_id]
        if entregas_emp:
            st.dataframe(pd.DataFrame(entregas_emp), hide_index=True, width="stretch")

    with t_hist:
        ficha([(k,mostrar_fecha(emp[k])) for k in ["Fecha Ingreso", "Fecha Reingreso 1", "Fecha Reingreso 2"]])
        incidencias_emp = [r for r in st.session_state.rrhh_ausencias if r["ID"] == seleccion_id]
        if incidencias_emp:
            st.markdown("#### Incidencias del trabajador registradas en la sesión")
            st.dataframe(pd.DataFrame(incidencias_emp), width="stretch", hide_index=True)
        else:
            st.caption("Todavía no existen incidencias diarias registradas para este trabajador en esta sesión.")
        he_emp = [r for r in st.session_state.rrhh_horas_extras if r["ID"] == seleccion_id]
        if he_emp:
            st.markdown("#### Horas extras solicitadas y aprobadas")
            st.dataframe(pd.DataFrame(he_emp), hide_index=True, width="stretch")
        st.markdown("#### Antecedentes administrativos del trabajador")
        with st.form(f"form_historial_{seleccion_id}"):
            c1, c2 = st.columns(2)
            clase_evento = c1.selectbox("Evento", ["Traslado", "Reingreso", "Baja", "Comunicación formal", "Seguimiento legal (referencia)", "Otro"])
            fecha_evento = c2.date_input("Fecha del evento", value=HOY_AR)
            ref_evento = st.text_input("Referencia administrativa sin detalles sensibles", max_chars=120)
            anotar = st.form_submit_button("Añadir al historial", type="primary")
        if anotar:
            st.session_state.rrhh_historia_laboral.append({"ID": seleccion_id, "Evento": clase_evento, "Fecha": fecha_evento, "Referencia": ref_evento})
            registrar_auditoria(rol_activo, rol_activo, "REGISTRO_HISTORIAL", seleccion_id, clase_evento)
            st.success("Antecedente agregado a la sesión.")
        otros_emp = [r for r in st.session_state.rrhh_historia_laboral if r["ID"] == seleccion_id]
        if otros_emp:
            st.dataframe(pd.DataFrame(otros_emp), hide_index=True, width="stretch")
        st.markdown("#### Sanciones disciplinarias (registro administrativo)")
        st.caption("El registro no determina causas de despido ni valida la legalidad de la sanción. Requiere revisión laboral y acceso restringido en producción.")
        with st.form(f"sancion_{seleccion_id}"):
            x1, x2 = st.columns(2)
            tipo_sancion = x1.selectbox("Tipo de actuación", ["Apercibimiento", "Advertencia formal", "Suspensión", "Otra medida"])
            fecha_sancion = x2.date_input("Fecha de actuación", value=HOY_AR)
            motivo_sancion = st.text_area("Resumen administrativo breve (sin diagnósticos)", max_chars=500)
            estado_respaldo = st.selectbox("Estado del respaldo", ["Pendiente de firma/documento", "Documento firmado aportado"])
            archivo_sancion = st.file_uploader("Constancia o acta (PDF/JPG/PNG; opcional si está pendiente)", type=["pdf", "jpg", "jpeg", "png"], key=f"doc_sanc_{seleccion_id}")
            boton_sancion = st.form_submit_button("Registrar actuación disciplinaria", type="primary")
        if boton_sancion:
            if not motivo_sancion.strip():
                st.error("Completa un resumen administrativo de la actuación.")
            elif estado_respaldo == "Documento firmado aportado" and archivo_sancion is None:
                st.error("Para declarar un documento firmado debes adjuntarlo.")
            elif archivo_sancion is not None and archivo_sancion.size > 6 * 1024 * 1024:
                st.error("El adjunto supera 6 MB.")
            else:
                nuevo_n = 1 + max([r["N"] for r in st.session_state.rrhh_sanciones] or [0])
                st.session_state.rrhh_sanciones.append({"N": nuevo_n, "ID": seleccion_id, "Nombre": emp["Nombre"],
                    "Fecha": fecha_sancion, "Tipo": tipo_sancion, "Resumen": motivo_sancion.strip(),
                    "Estado documental": estado_respaldo, "Archivo": archivo_sancion.name if archivo_sancion else "—"})
                if archivo_sancion is not None:
                    st.session_state.rrhh_sanciones_archivos[nuevo_n] = {"nombre": archivo_sancion.name, "contenido": archivo_sancion.getvalue()}
                registrar_auditoria(rol_activo, rol_activo, "REGISTRA_ACTUACION_DISCIPLINARIA", seleccion_id, tipo_sancion)
                st.success("Actuación agregada al historial de esta sesión.")
        sanciones_emp = [r for r in st.session_state.rrhh_sanciones if r["ID"] == seleccion_id]
        if sanciones_emp:
            st.dataframe(pd.DataFrame(sanciones_emp), hide_index=True, width="stretch")
        st.caption("Los legajos históricos y litigios requieren permisos reales y almacenamiento seguro. Las novedades del contador no se asignan a días específicos sin evidencia.")


# ============================================================
# 12. MÓDULO 3: CALENDARIO & PLANIFICADOR DE TURNOS
# ============================================================

elif pagina == "📅 Calendario & Turnos":
    cabecera(
        "Calendario Laboral Oficial & Planificador de Turnos",
        "Vista operativa por trabajador con matriz semanal o mensual, feriados nacionales, control de cobertura y sustitución de personal.",
        "Sección 4.4 · Turnos y Cobertura",
    )

    st.info("Los horarios del Excel tienen prioridad. Sin días laborables confirmados se muestra 'Sin registro'. Puedes activar turnos simulados únicamente para presentar la demo.")
    st.toggle("Mostrar turnos simulados (solo demostración)", key="rrhh_simular_turnos", value=False)
    c1, c2, c3, c4 = st.columns([1, 1, 1, 1.1])
    mes_sel = c1.selectbox("Mes", range(1, 13), index=HOY_AR.month - 1, format_func=lambda m: MESES[m - 1])
    sucursal_sel = c2.selectbox("Sucursal", sorted(base["Local"].unique().tolist()))
    area_sel = c3.selectbox("Unidad de Negocio", ["Todas"] + UNIDADES_NEGOCIO)
    vista_modo = c4.selectbox("Vista del Planificador", ["Semanal", "Mensual", "Control de Cobertura Diaria"])

    feriados_anio = feriados_argentina(anio_filtro)
    sub_personal = base.loc[base["Local"] == sucursal_sel].copy()
    if area_sel != "Todas":
        sub_personal = sub_personal.loc[sub_personal["Unidad de Negocio"] == area_sel]

    if sub_personal.empty:
        st.warning("No hay personal cargado para esa combinación de sucursal y unidad de negocio.")
        st.stop()

    if vista_modo == "Control de Cobertura Diaria":
        st.markdown("### Dotación requerida por área y franja")
        st.caption("Cristian debe definir los mínimos por local, área y franja. No hemos supuesto mínimos universales. Hasta entonces la cobertura no es verificable.")
        with st.form("form_minimos_operacion"):
            op1, op2, op3 = st.columns([2, 1.3, 1])
            area_min = op1.selectbox("Área a configurar", sorted(sub_personal["Unidad de Negocio"].unique().tolist()))
            franja_min = op2.selectbox("Franja", list(FRANJAS))
            valor_min = op3.number_input("Mínimo de trabajadores", min_value=0, max_value=100, value=1, step=1)
            if st.form_submit_button("Guardar mínimo configurado", type="primary"):
                st.session_state.rrhh_dotacion_configurada[(sucursal_sel, area_min, franja_min)] = int(valor_min)
                registrar_auditoria(rol_activo, rol_activo, "CAMBIO_MINIMO_OPERATIVO", sucursal_sel, f"{area_min}/{franja_min}: {valor_min}")
                st.success("Requisito de planificación guardado en la sesión.")
        configurados = [{"Sucursal": local, "Área": a, "Franja": f, "Mínimo": v}
                        for (local, a, f), v in st.session_state.rrhh_dotacion_configurada.items() if local == sucursal_sel]
        if configurados:
            st.dataframe(pd.DataFrame(configurados), hide_index=True, width="stretch")
        else:
            st.warning("No hay mínimos configurados para esta sucursal.")
        dia_inspeccion = st.date_input("Fecha a evaluar", value=HOY_AR)
        df_cob = evaluar_cobertura_sucursal(personal, sucursal_sel, dia_inspeccion)
        if df_cob.empty:
            st.info("Define al menos un requisito antes de calcular la cobertura.")
        else:
            t1, t2, t3 = st.columns(3)
            t1.metric("Sin déficit en planificación", int((df_cob["Estado"] == "Planificación suficiente*").sum()))
            t2.metric("No verificables", int((df_cob["Estado"] == "No verificable").sum()))
            t3.metric("Con déficit", int((df_cob["Estado"] == "Déficit de planificación").sum()))
            st.dataframe(df_cob[["Área", "Franja", "Mínimo Requerido", "Presentes", "Turnos simulados", "Sin datos de turno", "Déficit", "Estado"]], width="stretch", hide_index=True)
            if (df_cob["Estado"] == "Déficit de planificación").any():
                st.error("Hay áreas con déficit de planificación incluso considerando jornadas sin registrar.")
            if (df_cob["Estado"] == "No verificable").any():
                st.warning("La cobertura no es verificable hasta completar jornadas por persona y franja.")
            if (df_cob["Estado"] == "Planificación suficiente*").all():
                st.info("La planificación cumple el mínimo configurado. Esto no verifica fichadas ni asistencia efectiva.")
        with st.expander("Consultar posibles reemplazos por área"):
            emp_reemplazado = st.selectbox("Trabajador a cubrir", sub_personal["ID"].tolist(), format_func=lambda x: f"{x} - {sub_personal.loc[sub_personal['ID']==x,'Nombre'].iloc[0]}")
            ausente = sub_personal.loc[sub_personal["ID"] == emp_reemplazado].iloc[0]
            candidatos = candidatos_misma_razon_social(personal, emp_reemplazado)
            candidatos["Turno programado"] = candidatos["ID"].map(lambda x: turno_efectivo(x, dia_inspeccion))
            st.dataframe(candidatos[["Nombre", "Local", "Rol", "Turno programado"]], hide_index=True, width="stretch")
            st.caption(f'Solo candidatos de la misma razón social ({ausente["Razón social"]}) y área. No significa disponibilidad real: validar jornada, descanso y cobertura de origen antes de reasignar.')

    else:
        cal = calendar.Calendar(firstweekday=0)
        semanas_mes = cal.monthdatescalendar(anio_filtro, mes_sel)

        st.markdown(f"### Matriz de turnos del personal — {sucursal_sel}")
        k1, k2, k3, k4 = st.columns(4)
        k1.metric("Trabajadores en la vista", entera(len(sub_personal)))
        k2.metric("Con jornada registrada", entera(sub_personal['Jornada horaria'].astype(str).str.strip().replace({'nan': ''}).ne('').sum()))
        k3.metric("Con días laborables declarados", entera(sub_personal['Días laborables'].astype(str).str.strip().replace({'nan': ''}).ne('').sum()))
        k4.metric("Mes seleccionado", MESES[mes_sel - 1])

        st.caption("La vista semanal muestra una sola semana con columnas de lunes a domingo. La vista mensual apila todas las semanas del mes con el mismo formato para facilitar la lectura por aprobador.")

        if vista_modo == "Semanal":
            semana_sel = st.selectbox(
                "Semana del mes",
                range(len(semanas_mes)),
                format_func=lambda i: f"Semana {i + 1} · {semanas_mes[i][0]:%d/%m} – {semanas_mes[i][-1]:%d/%m}",
            )
            semana = semanas_mes[semana_sel]
            html_matriz = render_matriz_turnos(
                sub_personal,
                semana,
                feriados_anio,
                titulo=f"Semana {semana_sel + 1}: {semana[0]:%d/%m} – {semana[-1]:%d/%m}",
                subtitulo=f"Sucursal {sucursal_sel} · {MESES[mes_sel - 1]} {anio_filtro} · {len(sub_personal)} trabajadores",
            )
            st.markdown(html_matriz, unsafe_allow_html=True)
        else:
            for idx, semana in enumerate(semanas_mes, start=1):
                html_matriz = render_matriz_turnos(
                    sub_personal,
                    semana,
                    feriados_anio,
                    titulo=f"Semana {idx}: {semana[0]:%d/%m} – {semana[-1]:%d/%m}",
                    subtitulo=f"Vista mensual consolidada · {MESES[mes_sel - 1]} {anio_filtro}",
                )
                st.markdown(html_matriz, unsafe_allow_html=True)


# ============================================================
# 13. MÓDULO 4: VACACIONES & RÉGIMEN LCT (LEY 20.744)
# ============================================================

elif pagina == "🏖️ Vacaciones & Régimen LCT":
    cabecera(
        "Gestión de Vacaciones, Licencias y Plus Vacacional (Ley 20.744)",
        "Escala de antigüedad legal, seguimiento de vacaciones y otras licencias, verificación de dotación mínima, cálculo de plus vacacional y flujo de aprobaciones.",
        "Sección 4.5 · Vacaciones LCT y Licencias",
    )

    with st.expander("📖 Marco Legal Argentino: Régimen de Vacaciones LCT N° 20.744"):
        st.markdown(
            """
            - **Escala de Licencia Anual Ordinaria (Art. 150 LCT):**
              - Antigüedad <= 5 años: 14 días corridos
              - 5 < Antigüedad <= 10 años: 21 días corridos
              - 10 < Antigüedad <= 20 años: 28 días corridos
              - Antigüedad > 20 años: 35 días corridos
            - **Cálculo del Plus Vacacional (Art. 155 LCT):**
              El día de vacación se remunera dividiendo el sueldo mensual por 25 (y no por 30).
            - **Observación funcional pedida por Cecilia:** la vista aprobador debe permitir detectar solapes, backups y cobertura por persona. Además, la **ART** debe tratarse como licencia separada respecto de la cobertura médica.
            """
        )

    tab_solic, tab_matriz, tab_aprob = st.tabs(["📝 Registro & Simulación de Solicitud", "📊 Matriz de Saldos por Empleado", "🗓️ Vista Aprobador"])

    with tab_solic:
        st.markdown("### Nueva Solicitud de Licencia")
        col_s1, col_s2 = st.columns(2)

        with col_s1:
            tipo_licencia = st.selectbox("Tipo de solicitud", ["Vacaciones LCT", "Enfermedad / Certificado", "ART / Accidente laboral", "Otra licencia"])
            emp_vac_id = st.selectbox(
                "Colaborador",
                base["ID"].tolist(),
                format_func=lambda x: f"{x} - {base.loc[base['ID']==x, 'Nombre'].iloc[0]} ({base.loc[base['ID']==x, 'Local'].iloc[0]})",
            )
            emp_sel = base.loc[base["ID"] == emp_vac_id].iloc[0]
            antig_anios = antiguedad_a_cierre(emp_sel["Fecha Ingreso"], anio_filtro)
            cupo_legal = escala_vacaciones_lct(antig_anios)
            dias_usados = dias_aprobados_empleado(emp_vac_id, anio_filtro)
            saldo_disp = max(0, cupo_legal - dias_usados) if cupo_legal is not None else None

            if tipo_licencia == "Vacaciones LCT":
                if saldo_disp is None:
                    st.warning("Fecha de ingreso sin registrar: cupo legal y saldo no verificables. Puede simular una solicitud, pero no aprobarla como licencia validada.")
                else:
                    st.info(f"Antigüedad: {antig_anios} años · Cupo estimado: {cupo_legal} días · Saldo: {saldo_disp} días")
            elif tipo_licencia == "ART / Accidente laboral":
                st.info("Seguimiento diferencial solicitado por Cecilia: la licencia ART se registra aparte y puede distinguir días a cargo del empleador y días recuperables vía aseguradora.")
            else:
                st.info("Esta licencia se registra en la bandeja y en la vista aprobador, sin consumir cupo legal de vacaciones.")

            inicio_vac = st.date_input("Fecha Inicio", value=HOY_AR + timedelta(days=10))
            max_dias = max(1, saldo_disp) if tipo_licencia == "Vacaciones LCT" and saldo_disp is not None else 35
            valor_default = min(14, max_dias) if tipo_licencia == "Vacaciones LCT" else 3
            dias_pedidos = st.number_input("Días Corridos Solicitados", min_value=1, max_value=max_dias, value=valor_default)
            fin_vac = inicio_vac + timedelta(days=int(dias_pedidos) - 1)

        with col_s2:
            if tipo_licencia == "Vacaciones LCT":
                st.markdown("#### Impacto Salarial Estimado (LCT Art. 155)")
                jornal_vac, monto_total_vac, plus_neto = calcular_plus_vacacional(emp_sel["Mensual ARS"], int(dias_pedidos))
                fecha_pago_prev = inicio_vac - timedelta(days=3)

                st.write(f"**Período Solicitado:** {inicio_vac.strftime('%d/%m/%Y')} al {fin_vac.strftime('%d/%m/%Y')} ({dias_pedidos} días)")
                st.write(f"**Jornal Vacacional (Base 25):** {ars(jornal_vac)} / día")
                st.write(f"**Monto Total Vacaciones Estimado:** {ars(monto_total_vac)}")
                st.metric("Diferencia vacacional estimada", ars(plus_neto), help="Diferencia adicional a favor del trabajador por base divisor 25.")
                st.write(f"**Fecha Límite Prevista de Pago:** `{fecha_pago_prev.strftime('%d/%m/%Y')}`")
            elif tipo_licencia == "ART / Accidente laboral":
                st.markdown("#### Estimación de impacto ART")
                jornal_art, dias_emp, dias_art, costo_emp, costo_art = calcular_pago_art(emp_sel["Mensual ARS"], int(dias_pedidos))
                st.write(f"**Período Solicitado:** {inicio_vac.strftime('%d/%m/%Y')} al {fin_vac.strftime('%d/%m/%Y')} ({dias_pedidos} días)")
                st.write(f"**Jornal de referencia (base 30):** {ars(jornal_art)} / día")
                st.metric("Días a cargo del empleador", f"{dias_emp} días")
                st.metric("Días a tramitar con ART", f"{dias_art} días")
                st.write(f"**Costo estimado a cargo del empleador:** {ars(costo_emp)}")
                st.write(f"**Monto estimado para consultar con ART (no confirmado):** {ars(costo_art)}")
                fecha_pago_prev = inicio_vac
            else:
                st.markdown("#### Seguimiento operativo")
                st.write(f"**Período Solicitado:** {inicio_vac.strftime('%d/%m/%Y')} al {fin_vac.strftime('%d/%m/%Y')} ({dias_pedidos} días)")
                st.metric("Impacto salarial directo", "Revisión manual")
                st.caption("Para enfermedad, certificados u otras licencias, la plataforma registra el evento y permite evaluarlo en la cobertura y la vista aprobador.")
                jornal_vac = monto_total_vac = plus_neto = None
                fecha_pago_prev = inicio_vac

            conflictos = solapamientos_vacaciones(
                st.session_state.rrhh_vacaciones, emp_sel["ID"], emp_sel["Local"],
                emp_sel["Unidad de Negocio"], inicio_vac, fin_vac,
            ) if tipo_licencia == "Vacaciones LCT" else []
            if conflictos:
                st.warning(f"Atención: {len(conflictos)} solicitud(es) de vacaciones pendiente(s) o aprobada(s) coinciden con el área y el período. Revisar capacidad y backup.")
                st.dataframe(pd.DataFrame(conflictos)[["Nombre", "Local", "Área", "Inicio", "Fin", "Estado"]], hide_index=True, width="stretch")
            disabled_btn = (tipo_licencia == "Vacaciones LCT" and (saldo_disp == 0 or pd.isna(emp_sel["Mensual ARS"])))
            if st.button("Registrar solicitud de prueba", type="primary", disabled=disabled_btn):
                nueva_solicitud = {
                    "N": len(st.session_state.rrhh_vacaciones) + 1,
                    "Tipo": tipo_licencia,
                    "ID": emp_sel["ID"],
                    "Nombre": emp_sel["Nombre"],
                    "Local": emp_sel["Local"],
                    "Área": emp_sel["Unidad de Negocio"],
                    "Inicio": inicio_vac,
                    "Fin": fin_vac,
                    "Dias": int(dias_pedidos),
                    "Estado": "Pendiente",
                    "Plus Vacacional ARS": plus_neto,
                    "Total Vacaciones ARS": monto_total_vac,
                    "Fecha Pago Prevista": fecha_pago_prev,
                    "Aprobado Por": "—",
                }
                if tipo_licencia == "ART / Accidente laboral":
                    _, dias_emp, dias_art, costo_emp, costo_art = calcular_pago_art(emp_sel["Mensual ARS"], int(dias_pedidos))
                    nueva_solicitud["Días cargo empleador"] = dias_emp
                    nueva_solicitud["Días cargo ART"] = dias_art
                    nueva_solicitud["Costo estimado empleador"] = costo_emp
                    nueva_solicitud["Monto recuperable ART"] = costo_art
                st.session_state.rrhh_vacaciones.append(nueva_solicitud)
                registrar_auditoria(rol_activo, rol_activo, "SOLICITUD_LICENCIA", emp_sel["ID"], f"{tipo_licencia}: {dias_pedidos} días del {inicio_vac} al {fin_vac}.")
                st.success("Solicitud registrada con éxito y remitida a la bandeja de autorizaciones.")
                st.rerun()

        st.markdown("### Simulación de cobertura durante la licencia")
        st.caption("Disponibilidad orientativa según jornadas registradas y turnos simulados; no representa asistencia confirmada ni autorización de traslado.")
        pares = candidatos_misma_razon_social(personal, emp_vac_id)
        filas = []
        for offset in range(int(dias_pedidos)):
            dia = inicio_vac + timedelta(days=offset)
            turno_actual = turno_efectivo(emp_vac_id, dia)
            candidatos = []
            for _, r in pares.iterrows():
                t = turno_efectivo(r["ID"], dia)
                if r["Local"] == emp_sel["Local"] and t.startswith("Descanso"):
                    candidatos.append(r["Nombre"] + " (descanso: requiere autorización)")
            cobertura = evaluar_cobertura_sucursal(personal, emp_sel["Local"], dia)
            area_c = cobertura.loc[cobertura["Área"] == emp_sel["Unidad de Negocio"]]
            disponibles = int(area_c["Presentes"].iloc[0]) if not area_c.empty else 0
            minimo = int(area_c["Mínimo Requerido"].iloc[0]) if not area_c.empty else None
            presente = (turno_actual not in ["Vacaciones", "Enfermedad / Certificado", "ART / Accidente laboral", "Otra licencia", "Inasistencia", "Sin registro"] and not turno_actual.startswith("Descanso"))
            despues = max(0, disponibles - int(presente))
            filas.append({"Fecha":dia, "Estado previo":turno_actual,"Programados luego":despues,
                          "Mínimo configurado":minimo if minimo is not None else "Sin configurar",
                          "Estado de cobertura": "Sin configurar" if minimo is None else "Requiere validar jornadas" if not area_c.empty and (area_c["Estado"] == "No verificable").any() else "Posible déficit" if minimo > despues else "Planificación suficiente*",
                          "Posibles reemplazos": "; ".join(candidatos) or "Ninguno identificado"})
        st.dataframe(pd.DataFrame(filas), hide_index=True, width="stretch")
        st.divider()
        st.markdown("### Bandeja de Solicitudes y Licencias")
        vac_filtradas = [v for v in st.session_state.rrhh_vacaciones if v["ID"] in set(base["ID"])]
        if vac_filtradas:
            st.dataframe(pd.DataFrame(vac_filtradas), width="stretch", hide_index=True)

            solic_pendientes = [s for s in vac_filtradas if s["Estado"] == "Pendiente"]
            if solic_pendientes and "Auditor" not in rol_activo:
                st.markdown("#### Resolver Solicitudes Pendientes")
                idx_res = st.selectbox("Seleccione Solicitud a Resolver", range(len(solic_pendientes)), format_func=lambda i: f"#{solic_pendientes[i]['N']} - {solic_pendientes[i]['Nombre']} · {solic_pendientes[i].get('Tipo', 'Vacaciones LCT')} ({solic_pendientes[i]['Dias']} días desde {solic_pendientes[i]['Inicio'].strftime('%d/%m')})")
                sol_elegida = solic_pendientes[idx_res]

                b_ap, b_rec = st.columns(2)
                if sol_elegida.get("Tipo", "Vacaciones LCT") == "Vacaciones LCT":
                    ingreso_sol = personal.loc[personal["ID"] == sol_elegida["ID"], "Fecha Ingreso"].iloc[0]
                    cupo_sol = escala_vacaciones_lct(antiguedad_a_cierre(ingreso_sol, sol_elegida["Inicio"].year))
                    puede_aprobar = cupo_sol is not None and sol_elegida["Dias"] <= cupo_sol - dias_aprobados_empleado(sol_elegida["ID"], sol_elegida["Inicio"].year)
                    if not puede_aprobar:
                        st.warning("Aprobación bloqueada: falta validar ingreso y saldo suficiente.")
                else:
                    puede_aprobar = True
                    st.info("Licencias no vacacionales pueden aprobarse sin consumir cupo LCT; mantener respaldo documental según corresponda.")
                conflicts_approve = solapamientos_vacaciones(
                    st.session_state.rrhh_vacaciones, sol_elegida["ID"],
                    sol_elegida["Local"], sol_elegida["Área"], sol_elegida["Inicio"], sol_elegida["Fin"],
                ) if sol_elegida.get("Tipo", "Vacaciones LCT") == "Vacaciones LCT" else []
                if conflicts_approve:
                    st.warning(f"Hay {len(conflicts_approve)} superposición(es) en la misma área y sucursal. La revisión de cobertura es obligatoria antes de autorizar.")
                    confirmacion = st.checkbox("Revisé cobertura y disponibilidad de reemplazo para esta superposición")
                    puede_aprobar = puede_aprobar and confirmacion
                if b_ap.button("✅ Aprobar Solicitud", type="primary", disabled=not puede_aprobar):
                    for s in st.session_state.rrhh_vacaciones:
                        if s["N"] == sol_elegida["N"]:
                            s["Estado"] = "Aprobada"
                            s["Aprobado Por"] = rol_activo
                    registrar_auditoria(rol_activo, rol_activo, "APROBACION_LICENCIA", sol_elegida["ID"], f"Aprobada licencia #{sol_elegida['N']} ({sol_elegida['Tipo']}).")
                    st.success("Solicitud APROBADA exitosamente.")
                    st.rerun()
                if b_rec.button("❌ Rechazar Solicitud"):
                    for s in st.session_state.rrhh_vacaciones:
                        if s["N"] == sol_elegida["N"]:
                            s["Estado"] = "Rechazada"
                            s["Aprobado Por"] = rol_activo
                    registrar_auditoria(rol_activo, rol_activo, "RECHAZO_LICENCIA", sol_elegida["ID"], f"Rechazada licencia #{sol_elegida['N']}." )
                    st.warning("Solicitud RECHAZADA.")
                    st.rerun()

    with tab_matriz:
        st.markdown(f"### Matriz Consolidada de Vacaciones — Período {anio_filtro}")
        filas_matriz = []
        for _, r in base.iterrows():
            ant = antiguedad_a_cierre(r["Fecha Ingreso"], anio_filtro)
            cupo = escala_vacaciones_lct(ant)
            aprob = dias_aprobados_empleado(r["ID"], anio_filtro)
            filas_matriz.append({
                "ID": r["ID"],
                "Nombre": r["Nombre"],
                "Sucursal": r["Local"],
                "Área": r["Unidad de Negocio"],
                "Antigüedad (Años)": ant,
                "Días por Ley LCT": cupo,
                "Días Gozados / Aprobados": aprob,
                "Saldo Disponible": max(0, cupo - aprob) if cupo is not None else None,
            })
        st.dataframe(pd.DataFrame(filas_matriz), width="stretch", hide_index=True)
        st.caption("Esta matriz conserva el enfoque legal de cupo y saldo. Las otras licencias no descuentan vacaciones, pero sí aparecen en la vista aprobador.")

    with tab_aprob:
        st.markdown("### Vista aprobador de vacaciones y licencias")
        cva1, cva2 = st.columns(2)
        local_vista = cva1.selectbox("Sucursal a visualizar", sorted(base["Local"].unique().tolist()), key="vac_local_view")
        mes_vista = cva2.selectbox("Mes a visualizar", range(1, 13), index=HOY_AR.month - 1, format_func=lambda m: MESES[m - 1], key="vac_month_view")
        sub_vista = base.loc[base["Local"] == local_vista].copy()
        tipo_vista = st.radio("Diseño del calendario de aprobación", ["Mensual", "Anual (365/366 días)"], horizontal=True, key="tipo_vista_vacaciones")
        if tipo_vista == "Mensual":
            st.markdown(render_matriz_aprobador_vacaciones(sub_vista, anio_filtro, mes_vista), unsafe_allow_html=True)
        else:
            ancho = st.slider("Ancho de cada día (px)", min_value=18, max_value=35, value=22, key="vac_ancho")
            st.markdown("🟠 **V** = aprobado · 🔵 **P** = pendiente. Desplaza la matriz horizontalmente para ver todo el año.")
            st.markdown(matriz_anual_vacaciones(sub_vista, st.session_state.rrhh_vacaciones, anio_filtro, ancho), unsafe_allow_html=True)
        st.markdown("#### Tendencia mensual de vacaciones aprobadas")
        datos_tendencia = tendencia_vacaciones(st.session_state.rrhh_vacaciones, anio_filtro, {local_vista})
        st.bar_chart(datos_tendencia.set_index("Mes"), color="#2F6BFF")
        st.caption("La vista anual permite comparar solicitudes y aprobaciones de la misma área. Las solicitudes no se autorizan automáticamente.")


# ============================================================
# 14. MÓDULO 5: REMUNERACIONES, ANTICIPOS & COSTO LABORAL
# ============================================================

elif pagina == "💰 Remuneraciones & Anticipos":
    cabecera(
        "Administración Salarial, Anticipos y Costos Laborales",
        "Presupuesto sobre salario base o semanal real, gestión auditable de anticipos, estimación de cargas patronales y provisiones de aguinaldo (SAC).",
        "Sección 4.6 · Gestión Salarial",
    )

    t_nom, t_ant, t_costo = st.tabs([
        "💵 Nómina Salarial",
        "💳 Gestión de Anticipos",
        "🏢 Costo Total Empresa & Cargas Patronales",
    ])

    with t_nom:
        base_nomina = st.radio("Base visual de remuneración", ["Salario mensual calculado", "Semanal real anualizado"], horizontal=True)
        col_base = "Mensual ARS" if base_nomina == "Salario mensual calculado" else "Mensual real ARS"
        etiqueta_base = "Masa Mensual Base" if col_base == "Mensual ARS" else "Masa Mensual Realizada"
        total_sal_base = base[col_base].sum(min_count=1)
        total_sac_jun = base["Aguinaldo junio"].sum(min_count=1)
        total_sac_dic = base["Aguinaldo diciembre"].sum(min_count=1)

        c1, c2, c3, c4 = st.columns(4)
        c1.metric(etiqueta_base, millones(total_sal_base))
        c2.metric("Proyección Anual", millones(total_sal_base * 12) if pd.notna(total_sal_base) else "Sin datos")
        c3.metric("SAC Junio (Aguinaldo)", millones(total_sac_jun))
        c4.metric("SAC Diciembre (Aguinaldo)", millones(total_sac_dic))

        st.markdown("#### Detalle de Planilla y Comparación")
        st.caption(f"SAC informado: junio {base['Aguinaldo junio'].notna().sum()}/{len(base)}, diciembre {base['Aguinaldo diciembre'].notna().sum()}/{len(base)}. Cecilia indicó que conviene poder alternar entre salario base y semanal real; por eso la vista permite ambas lecturas. Todos los montos en ARS.")
        cols_mostrar = ["ID", "Nombre", "Local", "Rol", "Salario en recibo de sueldo", "Mensual ARS", "Semanal", "semanal real", "Mensual real ARS", "Semanal equivalente ARS", "Aguinaldo junio", "Aguinaldo diciembre", "Semanas 2026", "Total (sin aguinaldo)", "Total real (sin aguinaldo)", "Diferencia"]
        st.dataframe(base[cols_mostrar], width="stretch", hide_index=True)

    with t_ant:
        st.markdown("### Solicitud y Autorización de Anticipos de Sueldo")
        with st.form("form_anticipo"):
            col_a1, col_a2 = st.columns(2)
            with col_a1:
                emp_ant_id = st.selectbox("Colaborador Solicitante", base["ID"].tolist(), format_func=lambda x: f"{x} - {base.loc[base['ID']==x, 'Nombre'].iloc[0]}")
                monto_ant = st.number_input("Monto del Anticipo (ARS)", min_value=5000.0, value=60000.0, step=5000.0)
            with col_a2:
                fecha_ant = st.date_input("Fecha de Solicitud", value=HOY_AR)
                tope_porc = st.slider("Tope Máximo Permitido sobre Salario", 10, 50, 30, 5, help="Política de empresa: habitualmente tope del 30% o 50% de la remuneración mensual.")

            btn_ant = st.form_submit_button("Registrar Solicitud de Anticipo", type="primary")

        if btn_ant:
            sueldo_emp = base.loc[base["ID"] == emp_ant_id, "Mensual ARS"].iloc[0]
            nombre_emp = base.loc[base["ID"] == emp_ant_id, "Nombre"].iloc[0]
            local_emp = base.loc[base["ID"] == emp_ant_id, "Local"].iloc[0]
            limite_dinero = sueldo_emp * (tope_porc / 100.0)

            if pd.isna(sueldo_emp):
                st.error("Salario mensual no registrado; no se puede estimar el límite.")
            elif monto_ant > limite_dinero:
                st.error(f"El anticipo solicitado ({ars(monto_ant)}) supera el límite del {tope_porc}% del sueldo ({ars(limite_dinero)}).")
            else:
                nuevo_ant = {
                    "N": len(st.session_state.rrhh_anticipos) + 1,
                    "ID": emp_ant_id,
                    "Nombre": nombre_emp,
                    "Local": local_emp,
                    "Monto": monto_ant,
                    "Fecha Solicitud": fecha_ant,
                    "Fecha Pago": fecha_ant + timedelta(days=2),
                    "Estado": "Solicitado",
                    "Saldo Pendiente": monto_ant,
                    "Aprobado Por": "—",
                }
                st.session_state.rrhh_anticipos.append(nuevo_ant)
                registrar_auditoria(rol_activo, rol_activo, "SOLICITUD_ANTICIPO", emp_ant_id, f"Anticipo solicitado por {ars(monto_ant)}.")
                st.success("Anticipo registrado en el sistema.")
                st.rerun()

        st.markdown("#### Historial y Control de Anticipos")
        ant_filtrados = [a for a in st.session_state.rrhh_anticipos if a["ID"] in set(base["ID"])]
        if ant_filtrados:
            st.dataframe(pd.DataFrame(ant_filtrados), width="stretch", hide_index=True)

            pendientes_ant = [a for a in ant_filtrados if a["Estado"] == "Solicitado"]
            if pendientes_ant and "Auditor" not in rol_activo:
                st.markdown("#### Autorizar Anticipos Pendientes")
                idx_ant = st.selectbox("Seleccione Anticipo a Autorizar", range(len(pendientes_ant)), format_func=lambda i: f"#{pendientes_ant[i]['N']} - {pendientes_ant[i]['Nombre']} ({ars(pendientes_ant[i]['Monto'])})")
                ant_sel = pendientes_ant[idx_ant]
                if st.button("✅ Autorizar y Programar Descuento", type="primary"):
                    for a in st.session_state.rrhh_anticipos:
                        if a["N"] == ant_sel["N"]:
                            a["Estado"] = "Aprobado"
                            a["Aprobado Por"] = rol_activo
                    registrar_auditoria(rol_activo, rol_activo, "APROBACION_ANTICIPO", ant_sel["ID"], f"Anticipo #{ant_sel['N']} aprobado por {rol_activo}.")
                    st.success("Anticipo APROBADO.")
                    st.rerun()

    with t_costo:
        base_costos = st.radio("Base para costo empresa", ["Salario mensual calculado", "Semanal real anualizado"], horizontal=True, key="base_costos_radio")
        col_base_cost = "Mensual ARS" if base_costos == "Salario mensual calculado" else "Mensual real ARS"
        st.markdown("### Estructura de Costo Laboral Total por Empleado y Sucursal")
        st.info("Escenario de presupuesto: la base puede alternarse entre salario calculado y semanal real anualizado. Las tasas de cargas y ART son ilustrativas para la demo.")
        costo_df_list = []
        for _, r in base.iterrows():
            c = costo_laboral_total(r[col_base_cost])
            costo_df_list.append({
                "ID": r["ID"],
                "Nombre": r["Nombre"],
                "Sucursal": r["Local"],
                "Base utilizada": base_costos,
                "Salario base considerado": r[col_base_cost],
                "Cargas Patronales (24%)": c["cargas_patronales"],
                "Alícuota ART (3%)": c["art"],
                "Provisión SAC Mensual": c["provision_sac"],
                "Costo Total Mensual": c["costo_total_mensual"],
                "Costo Total Anual": c["costo_total_anual"],
            })
        df_costos = pd.DataFrame(costo_df_list)
        st.dataframe(df_costos, width="stretch", hide_index=True)


# ============================================================
# 15. MÓDULO 6: PRODUCTIVIDAD OPERATIVA (POS)
# ============================================================

elif pagina == "📈 Productividad Operativa (POS)":
    cabecera(
        "Conexión con Productividad Operativa (Punto de Venta / Mostrador)",
        "Seguimiento de actividad por puesto sin emitir juicios causales automáticos: operaciones atendidas y volúmenes facturados por turno.",
        "Sección 4.7 · Productividad",
    )

    st.markdown(
        """
        > [!NOTE]
        > Conforme a los principios de diseño de la especificación técnica (Sección 4.7), el sistema presenta
        > indicadores cuantitativos de actividad operativa y atención de caja sin inferir conclusiones disciplinarias automáticas.
        """
    )

    st.info("sueldos.xlsx no contiene operaciones POS ni ventas por trabajador. No se muestran métricas de productividad inventadas vinculadas a personas reales.")
    st.markdown("### Puestos con atención al público registrada")
    st.dataframe(base[["ID", "Nombre", "Local", "Rol", "Atiende al publico?"]].replace("", "Sin registrar"), hide_index=True, width="stretch")

# ============================================================
# 16. MÓDULO 7: CENTRO DE ALERTAS & WHATSAPP BUSINESS
# ============================================================

elif pagina == "🔔 Centro de Alertas & WhatsApp":
    cabecera(
        "Centro de Notificaciones & Simulador WhatsApp Business",
        "Alertas administrativas categorizadas por prioridad e integración simulada con WhatsApp Business Platform (Cloud API).",
        "Sección 5.1 · Notificaciones y Alertas",
    )

    alertas = []

    for _, r in base.iterrows():
        faltantes = []
        for campo, valor in [("nombre/apellido", r["Identidad completa"]), ("DNI", bool(r["DNI"])), ("nacimiento", pd.notna(r["Fecha Nacimiento"])), ("ingreso", pd.notna(r["Fecha Ingreso"])), ("domicilio", bool(r["Domicilio"])), ("jornada", bool(r["Jornada horaria"]))]:
            if not valor:
                faltantes.append(campo)
        if faltantes:
            alertas.append({"Clave": f"DAT-{r['ID']}", "Tipo": "Legajo incompleto", "Prioridad": "Media", "Referencia": f"{r['ID']} - {r['Nombre']}", "Descripción": "Pendiente: " + ", ".join(faltantes), "Accion": "Completar datos de origen"})

    for s in st.session_state.rrhh_vacaciones:
        if s["Estado"] == "Pendiente" and s["ID"] in set(base["ID"]):
            alertas.append({
                "Clave": f"VAC-{s['N']}",
                "Tipo": "Vacaciones",
                "Prioridad": "Media",
                "Referencia": f"{s['ID']} - {s['Nombre']}",
                "Descripción": f"Solicitud de {s['Dias']} días ({s['Inicio'].strftime('%d/%m')} al {s['Fin'].strftime('%d/%m')}) pendiente de resolución.",
                "Accion": "Aprobar Vacación",
            })

    for a in st.session_state.rrhh_anticipos:
        if a["Estado"] == "Solicitado" and a["ID"] in set(base["ID"]):
            alertas.append({
                "Clave": f"ANT-{a['N']}",
                "Tipo": "Anticipo de Sueldo",
                "Prioridad": "Media",
                "Referencia": f"{a['ID']} - {a['Nombre']}",
                "Descripción": f"Solicitud de anticipo por {ars(a['Monto'])} pendiente de aprobación.",
                "Accion": "Autorizar Anticipo",
            })

    for doc in st.session_state.rrhh_libretas:
        if doc.get("Registro activo", True) and doc["ID"] in set(base["ID"]) and isinstance(doc.get("Vencimiento"), date):
            faltan = (doc["Vencimiento"] - HOY_AR).days
            if faltan <= 30:
                alertas.append({
                    "Clave": f'LIB-{doc["N"]}', "Tipo": "Libreta sanitaria vencida" if faltan < 0 else "Libreta sanitaria próxima a vencer",
                    "Prioridad": "Alta" if faltan < 0 else "Media", "Referencia": f'{doc["ID"]} - {doc["Nombre"]}',
                    "Descripción": f'Documento {doc["Código"]}: vencimiento {doc["Vencimiento"]:%d/%m/%Y} ({faltan} días restantes).',
                    "Accion": "Revisar o renovar documento",
                })

    for h in st.session_state.rrhh_horas_extras:
        if h["Estado"] == "Pendiente" and h["ID"] in set(base["ID"]):
            alertas.append({
                "Clave": f"HEX-{h['N']}", "Tipo": "Horas extras por autorizar", "Prioridad": "Media",
                "Referencia": f"{h['ID']} - {h['Nombre']}",
                "Descripción": f"Solicitud de {h['Horas']} horas para {h['Fecha'].strftime('%d/%m/%Y')}.",
                "Accion": "Revisar Horas Extras",
            })
    for r in st.session_state.rrhh_ausencias:
        if r.get("Estado") != "Anulada" and r.get("Documentación") == "Pendiente" and r["ID"] in set(base["ID"]):
            alertas.append({
                "Clave": f"AUS-{r['N']}", "Tipo": "Respaldo de ausencia pendiente", "Prioridad": "Media",
                "Referencia": f"{r['ID']} - {r['Nombre']}",
                "Descripción": f"Incidencia {r['Tipo']} de {r['Inicio'].strftime('%d/%m')} a {r['Fin'].strftime('%d/%m')}.",
                "Accion": "Revisar incidencia y documento",
            })
    for suc in base["Local"].unique():
        df_c = evaluar_cobertura_sucursal(personal, suc, HOY_AR)
        def_crit = df_c.loc[df_c["Déficit"] > 0]
        for _, dc in def_crit.iterrows():
            alertas.append({
                "Clave": f"COB-{suc}-{dc['Área']}-{dc['Franja']}",
                "Tipo": "Déficit de planificación",
                "Prioridad": "Alta",
                "Referencia": f"{suc} · {dc['Área']}",
                "Descripción": f"Posible déficit de {dc['Déficit']} personas según el mínimo configurado para {dc['Franja']}.",
                "Accion": "Asignar Reemplazo",
            })

    for suc in base["Local"].unique():
        if not any(k[0] == suc for k in st.session_state.rrhh_dotacion_configurada):
            alertas.append({
                "Clave": f"CFG-COV-{suc}", "Tipo": "Mínimos operativos pendientes", "Prioridad": "Media",
                "Referencia": suc, "Descripción": "Cristian debe confirmar mínimos por área y franja antes de medir cobertura.",
                "Accion": "Configurar mínimo",
            })
    visibles = [a for a in alertas if a["Clave"] not in st.session_state.rrhh_alertas_vistas]

    col_izq, col_der = st.columns([1.2, 1])

    with col_izq:
        st.markdown("### Alertas Abiertas en el Sistema")
        m1, m2 = st.columns(2)
        m1.metric("Total Pendientes", len(visibles))
        m2.metric("Prioridad Alta", sum(1 for a in visibles if a["Prioridad"] == "Alta"))

        if visibles:
            st.dataframe(pd.DataFrame(visibles).drop(columns=["Clave"]), width="stretch", hide_index=True)
            sel_alerta_idx = st.selectbox("Seleccionar Alerta para gestionar", range(len(visibles)), format_func=lambda i: f"[{visibles[i]['Prioridad']}] {visibles[i]['Tipo']} — {visibles[i]['Referencia']}")
            al_activa = visibles[sel_alerta_idx]

            if st.button("Marcar como Revisada / Descartar Alerta"):
                st.session_state.rrhh_alertas_vistas.add(al_activa["Clave"])
                registrar_auditoria(rol_activo, rol_activo, "REVISION_ALERTA", al_activa["Referencia"], f"Alerta {al_activa['Clave']} descartada.")
                st.success("Alerta marcada como revisada.")
                st.rerun()
        else:
            st.success("✓ No hay alertas abiertas en esta vista de la demo.")

    with col_der:
        st.markdown("### 📱 Simulador WhatsApp Business Platform (API)")
        st.markdown(
            """
            <div class="wa-container">
                <div class="wa-header">
                    <div class="wa-header-avatar">EL</div>
                    <div>
                        <div style="font-weight:700; color:#E9EDEF; font-size:14px;">El Luchador · RR. HH.</div>
                        <div style="font-size:11px; color:#00A884;">● Vista simulada · sin conexión API</div>
                    </div>
                </div>
                <div class="wa-body">
            """,
            unsafe_allow_html=True,
        )

        if visibles:
            al_ejemplo = visibles[0]
            txt_wa = f"⚠️ *NOTIFICACIÓN DE RECURSOS HUMANOS*\n\n*Tipo:* {al_ejemplo['Tipo']}\n*Afectado:* {al_ejemplo['Referencia']}\n*Detalle:* {al_ejemplo['Descripción']}\n\nAcción directa requerida por la jefatura."
        else:
            txt_wa = "✓ *SISTEMA DE GESTIÓN EL LUCHADOR*\nNo hay alertas abiertas en esta vista. Las dotaciones y la nómina requieren validación documental."

        txt_wa_html = html.escape(txt_wa).replace("\n", "<br>")

        st.markdown(
            f"""
            <div class="wa-bubble">
                <div class="wa-bubble-title">EL LUCHADOR IN-APP BOT</div>
                <div>{txt_wa_html}</div>
                <div class="wa-bubble-time">{HOY_AR.strftime('%H:%M')} ✓✓</div>
            </div>
            </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.markdown("#### Botones de Acción Rápida (Interactive Quick Actions)")
        if visibles:
            b_wa1, b_wa2 = st.columns(2)
            if b_wa1.button("🟢 Resolver desde WhatsApp", type="primary"):
                st.session_state.rrhh_alertas_vistas.add(visibles[0]["Clave"])
                registrar_auditoria(rol_activo, rol_activo, "RESOLUCION_WHATSAPP", visibles[0]["Referencia"], "Resuelto vía botón rápido de WhatsApp API.")
                st.success("Simulación: alerta marcada como revisada en esta sesión.")
                st.rerun()
            if b_wa2.button("📲 Reenviar Plantilla"):
                st.info("Simulación: no se ha enviado ningún mensaje real.")


# ============================================================
# 17. MÓDULO 8: REGISTRO DE AUDITORÍA (AUDIT LOG)
# ============================================================

elif pagina == "🛡️ Registro de Auditoría":
    cabecera(
        "Pistas de Auditoría y Trazabilidad (Event Sourcing)",
        "Registro de las acciones de la sesión, no persistente ni inmutable.",
        "Sección 2.2 · Seguridad y Auditoría",
    )

    if st.session_state.rrhh_audit_log:
        df_audit = pd.DataFrame(st.session_state.rrhh_audit_log)
        st.dataframe(df_audit.iloc[::-1], width="stretch", hide_index=True)
    else:
        st.info("No hay eventos registrados en la sesión actual.")

    if st.button("Descargar Registro de Auditoría (.CSV)"):
        st.download_button(
            label="Descargar CSV",
            data=pd.DataFrame(st.session_state.rrhh_audit_log).to_csv(index=False),
            file_name="auditoria_rrhh_luchador.csv",
            mime="text/csv",
        )


# ============================================================
# 18. PIE DE PÁGINA INSTITUCIONAL
# ============================================================

st.divider()
st.markdown(
    f"""
    <div style="display:flex; justify-content:space-between; align-items:center; font-size:12px; color:{GRIS_TEXTO};">
        <div><b>El Luchador</b> · Plataforma de Gestión e Inteligencia Empresarial (Etapa 1: Recursos Humanos)</div>
        <div>Demo no certifica cumplimiento legal · Multiempresa: Misión & Il Comendatori</div>
    </div>
    """,
    unsafe_allow_html=True,
)
