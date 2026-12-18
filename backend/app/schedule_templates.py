"""Plantillas reales de horarios semanales y dotación mínima por Sucursal × Área
extraídas de Contexto/El_Luchador_Horarios_Semanales_Por_Sucursal.xlsx."""
from __future__ import annotations

from typing import Any
from app.lct import norm

# Dotación mínima por Sucursal × Área (editable desde Configuración y persistida en Azure SQL)
DEFAULT_BRANCH_RULES: dict[str, dict[str, Any]] = {
    "Ruta 26": {
        "razon_social": "Il Comendatori",
        "apertura_lun_sab": "07:30",
        "cierre_lun_sab": "20:30",
        "domingo_inicio": "08:00",
        "domingo_fin": "13:30",
        "domingo_horas": 5.5,
        "minimos_area": {
            "Carnicería": 4,
            "Verdulería": 3,
            "Cajas / Facturación": 3,
        },
    },
    "Entrada": {
        "razon_social": "Misión",
        "apertura_lun_sab": "07:30",
        "cierre_lun_sab": "20:30",
        "domingo_inicio": "07:30",
        "domingo_fin": "13:30",
        "domingo_horas": 6.0,
        "minimos_area": {
            "Carnicería": 4,
            "Verdulería": 5,
            "Cajas / Facturación": 4,
            "Fiambrería": 1,
            "Administración": 1,
        },
    },
    "Colectora": {
        "razon_social": "Il Comendatori",
        "apertura_lun_sab": "07:30",
        "cierre_lun_sab": "20:30",
        "domingo_inicio": "07:30",
        "domingo_fin": "13:00",
        "domingo_horas": 5.5,
        "minimos_area": {
            "Carnicería": 4,
            "Cajas / Facturación": 1,
            "Producción / Avícola": 2,
        },
    },
    "Savio": {
        "razon_social": "Misión",
        "apertura_lun_sab": "07:30",
        "cierre_lun_sab": "20:30",
        "domingo_inicio": "07:30",
        "domingo_fin": "13:30",
        "domingo_horas": 6.0,
        "minimos_area": {
            "Carnicería": 3,
            "Cajas / Facturación": 2,
        },
    },
}

DEFAULT_LABOR_PARAMS: dict[str, Any] = {
    "horas_mensuales_base": 200.0,
    "horas_semanales_ref": 48.0,
    "cargas_sociales_pct": 35.0,
    "tope_anticipo_pct": 30.0,
    "alerta_vencimiento_dias": 30,
}

# Plantilla semanal por nombre normalizado: [Lun, Mar, Mié, Jue, Vie, Sáb, Dom]
WEEKLY_TEMPLATE_BY_WORKER: dict[str, list[str]] = {
    # Ruta 26
    "carlos silveira": ["Mañana (06:00-14:00)", "Mañana (06:00-14:00)", "Mañana (06:00-14:00)", "Mañana (06:00-14:00)", "Mañana (06:00-14:00)", "Mañana (06:00-14:00)", "Descanso"],
    "david callejovsky": ["Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Descanso", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Domingo (08:00-13:30)*"],
    "sergio fernandez": ["Mañana (06:00-14:00)*", "Descanso", "Mañana (06:00-14:00)*", "Tarde (12:30-20:30)*", "Mañana (06:00-14:00)*", "Tarde (12:30-20:30)*", "Domingo (08:00-13:30)*"],
    "yaneth gonzalez": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Descanso"],
    "sofia reynoso": ["Descanso", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Cortado (07:30-12:00 / 17:00-20:30)*", "Tarde (12:30-20:30)*", "Cortado (07:30-12:00 / 17:00-20:30)*", "Domingo (08:00-13:30)*"],
    "sandra aquino": ["Tarde (12:30-20:30)*", "Descanso", "Cortado (07:30-12:00 / 17:00-20:30)*", "Tarde (12:30-20:30)*", "Cortado (07:30-12:00 / 17:00-20:30)*", "Tarde (12:30-20:30)*", "Domingo (08:00-13:30)*"],
    # Entrada
    "hernan churravin": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Domingo (07:30-13:30)*"],
    "gerardo rostan": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Domingo (07:30-13:30)*"],
    "enzo ramirez": ["Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Domingo (07:30-13:30)*"],
    "tamara perez": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Domingo (07:30-13:30)*"],
    "erica encina": ["Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Domingo (07:30-13:30)*"],
    "bruno marelli": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Domingo (07:30-13:30)*"],
    "pablo galindez": ["Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Domingo (07:30-13:30)*"],
    "lazaro benitez": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Domingo (07:30-13:30)*"],
    "pablo serrano": ["Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Domingo (07:30-13:30)*"],
    "daniel olea": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Domingo (07:30-13:30)*"],
    # Colectora
    "alejandro salvatierra": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Colectora Domingo (07:30-13:00)*"],
    "german fiumara": ["Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Colectora Domingo (07:30-13:00)*"],
    "santiago": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Colectora Domingo (07:30-13:00)*"],
    "yael condori": ["Doble turno (pendiente)", "Doble turno (pendiente)", "Doble turno (pendiente)", "Doble turno (pendiente)", "Doble turno (pendiente)", "Doble turno (pendiente)", "Colectora Domingo (07:30-13:00)*"],
    "produccion 1": ["Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Descanso"],
    "produccion 2": ["Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Producción (05:00-13:00)*", "Descanso"],
    # Savio
    "adrian cordoba": ["Mañana Savio (07:30-13:30)*", "Mañana Savio (07:30-13:30)*", "Mañana Savio (07:30-13:30)*", "Mañana Savio (07:30-13:30)*", "Mañana Savio (07:30-13:30)*", "Mañana Savio (07:30-13:30)*", "Domingo (07:30-13:30)*"],
    "claudio silveria": ["Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Domingo (07:30-13:30)*"],
    "roberto pinto": ["Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Tarde (12:30-20:30)*", "Domingo (07:30-13:30)*"],
    "melanie cristaldo": ["Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Mañana (07:30-15:30)*", "Domingo (07:30-13:30)*"],
}


def lookup_worker_template(nombre: str) -> list[str] | None:
    n = norm(nombre)
    for k, sched in WEEKLY_TEMPLATE_BY_WORKER.items():
        if k == n or k in n or n in k:
            return sched
    return None
