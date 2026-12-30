"""Operational areas, not individual job titles.

Only the explicit bakery/cashier aliases below are equivalent. Other local
units keep their own labels; no worker or minimum is invented.
"""
import re
import unicodedata


def normalized(value):
    return " ".join(re.findall(r"[a-z0-9]+", unicodedata.normalize(
        "NFKD", str(value or "")).encode("ascii", "ignore").decode().lower()))


MEAT = {"carniceria", "carnicero", "carnicera", "carniceros", "carniceras",
        "cortador", "cortadora", "cortadores", "cortadoras"}
CASH = {"cajas", "caja", "facturacion", "cajas facturacion", "caja facturacion",
        "cajero", "cajera", "cajeros", "cajeras"}
PREFERRED = {"carniceria": "Carnicería", "cajas": "Cajas / Facturación"}


def family(value):
    key = normalized(value)
    if key in MEAT or re.fullmatch(r"cortador(?:a)? \d+", key):
        return "carniceria"
    if key in CASH:
        return "cajas"
    return key


def label_for(value, configured=()):
    key = family(value)
    same = [a for a in configured if family(a) == key]
    if key in PREFERRED:
        preferred = PREFERRED[key]
        if any(normalized(a) == normalized(preferred) for a in same):
            return preferred
        # Preserve the short, explicitly configured operational label "Cajas".
        if key == "cajas" and any(normalized(a) == "cajas" for a in same):
            return "Cajas"
        return preferred
    return same[0] if same else value


def merged_minima(values, configured=()):
    """Duplicate requirements represent one area; never sum the same demand."""
    grouped = {}
    for area, count in values.items():
        label = label_for(area, configured)
        grouped[label] = max(grouped.get(label, 0), int(count))
    return grouped


def branch_defaults(rule):
    values = rule.get("minimos_area") or {}
    return merged_minima(values, values)


def available_area_labels(rule):
    keys = list(rule.get("minimos_area") or {}) + list(rule.get("horarios_area") or {})
    return {label_for(key, keys) for key in keys}
