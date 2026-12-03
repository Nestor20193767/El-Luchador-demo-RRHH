# -*- coding: utf-8 -*-
"""Lectura y conciliación de fuentes de RR.HH. de El Luchador.

No modifica planillas de origen y nunca fusiona identidades por similitud de nombres.
Las liquidaciones se presentan como borradores, sin homologarlas ni recalcularlas.
"""

from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

COLUMNAS_NOVEDADES = {
    "DIAS TRABAJADOS": "Días trabajados",
    "FERIADOS TRABAJADOS": "Feriados trabajados",
    "INASISTENCIA": "Inasistencias",
    "LICENCIA ENFERMEDAD": "Días de enfermedad",
    "HORAS EXTRAS 50": "Horas extras 50%",
    "HORAS EXTRAS 100": "Horas extras 100%",
    "DIAS NO TRAB VACACIONES": "Días no trabajados vacaciones",
    "DIAS DE VACACIONES": "Días de vacaciones",
}


def _normalizar(texto):
    if texto is None or pd.isna(texto):
        return ""
    return unicodedata.normalize("NFKD", str(texto)).encode("ascii", "ignore").decode().lower().strip()


def _texto(valor):
    if valor is None or pd.isna(valor):
        return ""
    if isinstance(valor, float) and valor.is_integer():
        return str(int(valor))
    return str(valor).strip()


def _clave_documento(valor, minimo=7, maximo=11):
    s = _texto(valor)
    if s.endswith(".0"):
        s = s[:-2]
    digitos = re.sub(r"\D", "", s)
    if not (minimo <= len(digitos) <= maximo):
        return ""
    return digitos.lstrip("0") or "0"


def _fecha(valor):
    if valor is None or (isinstance(valor, float) and pd.isna(valor)) or pd.isna(valor):
        return None
    if isinstance(valor, (datetime, date)):
        return valor.date() if isinstance(valor, datetime) else valor
    if isinstance(valor, (float, int)) and 15000 < valor < 75000:
        return (datetime(1899, 12, 30) + timedelta(days=int(valor))).date()
    conv = pd.to_datetime(valor, errors="coerce", dayfirst=True)
    return conv.date() if pd.notna(conv) else None


def _cantidad(valor):
    v = pd.to_numeric(valor, errors="coerce")
    return float(v) if pd.notna(v) else None


def _celda(fila, indice):
    return fila.iloc[indice] if indice < len(fila) else None


def _local(etiqueta):
    original = _texto(etiqueta)
    valor = _normalizar(original)
    if valor in {"r26", "ruta26", "ruta 26"}:
        return "Ruta 26"
    if valor in {"central", "entrada", "pilar"}:
        return "Entrada"  # Equivalencia operativa; verificar la correspondencia en la empresa.
    if "colectora" in valor:
        return "Colectora"
    if "savio" in valor:
        return "Savio"
    return original


def _leer(path, hoja, encabezado=0):
    return pd.read_excel(path, sheet_name=hoja, header=encabezado, dtype=object, engine="openpyxl")


def _identificar_archivos(carpeta):
    encontrados = {}
    for ruta in sorted(Path(carpeta).glob("*.xlsx")):
        nom = _normalizar(ruta.name)
        if "legajos y categorias" in nom:
            key = "legajos_il" if "commendat" in nom else "legajos_mision" if "mision" in nom else None
        elif "sueldos il" in nom and "borrador" in nom:
            key = "borrador_il"
        elif "sueldos mision" in nom and "borrador" in nom:
            key = "borrador_mision"
        elif "comercio" in nom and "categor" in nom:
            key = "categorias"
        else:
            key = None
        if key:
            encontrados[key] = ruta
    return encontrados


def _legajos(ruta, empresa, origen):
    raw = _leer(ruta, "Legajos")
    headers = {_normalizar(col): col for col in raw.columns}

    def campo(fila, candidatos):
        for candidato in candidatos:
            col = headers.get(_normalizar(candidato))
            if col is not None:
                return fila[col]
        return None

    rows = []
    for _, fila in raw.iterrows():
        dni = _clave_documento(campo(fila, ["DNI"]), 7, 9)
        cuil = _clave_documento(campo(fila, ["CUIL"]), 10, 11)
        if not dni and not cuil:
            continue
        fecha_alta = _fecha(campo(fila, ["FECHA ALTA", "FECHA DE ALTA"]))
        fecha_baja = _fecha(campo(fila, ["FECHA BAJA", "FECHA DE BAJA"]))
        rows.append({
            "DNI clave": dni,
            "CUIL clave": cuil,
            "DNI contador": dni,
            "CUIL contador": cuil,
            "Legajo contador": _texto(campo(fila, ["LEGAJO"])),
            "Apellido contador": _texto(campo(fila, ["APELLIDO"])),
            "Nombre contador": _texto(campo(fila, ["NOMBRES"])),
            "Razón social contador": empresa,
            "Establecimiento contador": _texto(campo(fila, ["ESTABLECIMIENTO"])),
            "Sucursal contador": _local(campo(fila, ["ESTABLECIMIENTO"])),
            "Obra social código": _texto(campo(fila, ["OBRA SOCIAL"])),
            "Función declarada": _texto(campo(fila, ["FUNCION (ARCA)", "FUNCION"])),
            "Categoría declarada": _texto(campo(fila, ["CATEGORIA (ARCA)", "CATEGORIA"])),
            "Contrato declarado": _texto(campo(fila, ["MOD. DE CONTRATO EN ALTA TEMP. (ARCA)", "MOD. DE CONTRATO EN ALTA TEMP."])),
            "Función real (si figura)": _texto(campo(fila, ["FUNCION (REAL)"])),
            "Categoría real (si figura)": _texto(campo(fila, ["CATEGORIA (REAL)"])),
            "Fecha alta contador": fecha_alta,
            "Fecha baja contador": fecha_baja,
            "Archivo origen": ruta.name,
            "Hoja origen": "Legajos",
            "Tipo origen": origen,
        })
    return pd.DataFrame(rows)


def _novedades(ruta, empresa):
    raw = _leer(ruta, "NOVEDADES")
    nom_col = {_normalizar(col): col for col in raw.columns}
    rows = []
    for _, fila in raw.iterrows():
        dni = _clave_documento(fila.get(nom_col.get('dni', 'DNI')), 7, 9)
        cuil = _clave_documento(fila.get(nom_col.get('cuil', 'CUIL')), 10, 11)
        if not dni and not cuil:
            continue
        data = {
            "DNI clave": dni,
            "CUIL clave": cuil,
            "Nombre contador": " ".join(filter(None, [_texto(fila.get(nom_col.get('nombres', 'NOMBRES'))), _texto(fila.get(nom_col.get('apellido', 'APELLIDO')))])),
            "Razón social contador": empresa,
            "Sucursal contador": _local(fila.get(nom_col.get('establecimiento', 'ESTABLECIMIENTO'))),
            "Establecimiento original": _texto(fila.get(nom_col.get('establecimiento', 'ESTABLECIMIENTO'))),
            "Legajo contador": _texto(fila.get(nom_col.get('legajo', 'LEGAJO'))),
            "Período": "2026-10",
            "Observaciones": _texto(fila.get(nom_col.get('observaciones', 'OBSERVACIONES'))),
            "Archivo origen": ruta.name,
            "Hoja origen": "NOVEDADES",
        }
        for campo, etiqueta in COLUMNAS_NOVEDADES.items():
            data[etiqueta] = _cantidad(fila.get(nom_col.get(_normalizar(campo), campo)))
        rows.append(data)
    return pd.DataFrame(rows)


def _liquidaciones(ruta, empresa):
    # Encabezados multirenglón: se usan posiciones de la fila 4 (índices 0-based).
    raw = _leer(ruta, "Liq_Mes", encabezado=None)
    periodo = _fecha(_celda(raw.iloc[0], 2)) if not raw.empty else None
    periodo_texto = periodo.strftime("%Y-%m") if periodo else "Período no identificado"
    mapeo = {
        "Legajo contador": 0,
        "Apellido contador": 1,
        "Nombre contador": 2,
        "CUIL contador": 3,
        "Categoría liquidada": 4,
        "Función liquidada": 5,
        "Básico categoría": 6,
        "No remunerativo 1": 7,
        "No remunerativo 2": 8,
        "Días trabajados liquidación": 9,
        "Básico proporcional": 10,
        "Antigüedad liquidación": 20,
        "Presentismo liquidación": 21,
        "Total remunerativo": 23,
        "Total no remunerativo": 28,
        "Total informado bruto + no rem.": 29,
        "Jubilación": 31,
        "Ley 19032": 32,
        "Obra social descuento": 33,
        "Cuota sindical": 35,
        "Neto liquidado": 39,
        "Control Xubio": 40,
        "Diferencia control": 41,
    }
    texto_keys = {"Legajo contador", "Apellido contador", "Nombre contador", "CUIL contador", "Categoría liquidada", "Función liquidada"}
    rows = []
    for row_index in range(4, len(raw)):
        row = raw.iloc[row_index]
        cuil = _clave_documento(_celda(row, 3), 10, 11)
        if not cuil:
            continue
        dato = {k: (_texto(_celda(row, ix)) if k in texto_keys else _cantidad(_celda(row, ix))) for k, ix in mapeo.items()}
        dato.update({
            "CUIL clave": cuil,
            "Razón social contador": empresa,
            "Período": periodo_texto,
            "Archivo origen": ruta.name,
            "Hoja origen": "Liq_Mes",
            "Estado documento": "BORRADOR - importes no auditados",
        })
        rows.append(dato)
    return pd.DataFrame(rows)


def _escalas_categorias(ruta):
    raw = _leer(ruta, "Categorías y remuneraciones")
    cols = list(raw.columns)
    if len(cols) < 4:
        raise ValueError("Faltan las 4 columnas esperadas de categorías")
    rows = []
    for _, fila in raw.iterrows():
        categoria = _texto(fila.iloc[0])
        basico = _cantidad(fila.iloc[1])
        if not categoria or basico is None:
            continue
        rows.append({
            "Categoría": categoria,
            "Básico de referencia": basico,
            "Desde": _texto(fila.iloc[2]),
            "Hasta": _texto(fila.iloc[3]),
            "Archivo origen": ruta.name,
        })
    return pd.DataFrame(rows)


def _escalas_faecys(ruta, empresa):
    raw = _leer(ruta, "FAECYS")
    rows = []
    for _, fila in raw.iterrows():
        categoria = _texto(_celda(fila, 1))
        basico = _cantidad(_celda(fila, 2))
        periodo = _fecha(_celda(fila, 3))
        if not categoria or basico is None or periodo is None:
            continue
        rows.append({
            "Categoría": categoria,
            "Básico de referencia": basico,
            "Período": periodo.strftime("%Y-%m"),
            "No remunerativo": _cantidad(_celda(fila, 4)),
            "Suma adicional": _cantidad(_celda(fila, 5)),
            "Razón social contador": empresa,
            "Archivo origen": ruta.name,
        })
    return pd.DataFrame(rows)


def _concatenar(tablas):
    return pd.concat(tablas, ignore_index=True) if tablas else pd.DataFrame()


def comparar_legajos(legajos_origen, legajos_borrador):
    """Reglas de control; no resuelve discrepancias sin confirmación documental."""
    hallazgos = []
    if legajos_borrador.empty:
        return pd.DataFrame()
    for (empresa, dni), grupo in legajos_borrador.loc[legajos_borrador["DNI clave"] != ""].groupby(["Razón social contador", "DNI clave"]):
        if len(grupo) > 1:
            hallazgos.append({"Empresa": empresa, "DNI": dni, "Tipo": "DNI duplicado en borrador", "Detalle": f"Aparece en {len(grupo)} registros; no consolidar automáticamente"})
    if legajos_origen.empty:
        return pd.DataFrame(hallazgos)
    base = {(r["Razón social contador"], r["DNI clave"]): r for _, r in legajos_origen.iterrows() if r["DNI clave"]}
    for _, borr in legajos_borrador.iterrows():
        clave = (borr["Razón social contador"], borr["DNI clave"])
        ori = base.get(clave)
        if ori is None:
            hallazgos.append({"Empresa": clave[0], "DNI": clave[1], "Tipo": "Solo borrador", "Detalle": "No figura en el archivo original de legajos; revisar"})
            continue
        for campo, etiqueta in (("Fecha alta contador", "Fecha de alta"), ("Fecha baja contador", "Fecha de baja"), ("Sucursal contador", "Sucursal")):
            a, b = ori[campo], borr[campo]
            if a != b and a not in (None, "") and b not in (None, ""):
                hallazgos.append({"Empresa": clave[0], "DNI": clave[1], "Tipo": f"Discrepancia de {etiqueta.lower()}", "Detalle": f"Legajos origen: {a} | Borrador: {b}"})
            elif campo == "Fecha baja contador" and a in (None, "") and b not in (None, ""):
                hallazgos.append({"Empresa": clave[0], "DNI": clave[1], "Tipo": "Baja solo en borrador", "Detalle": f"Fecha de baja informada en borrador: {b}"})
    return pd.DataFrame(hallazgos)


def leer_fuentes_contador(carpeta):
    """Lee solo hojas estructuradas; no importa automáticamente hojas ocultas históricas."""
    rutas = _identificar_archivos(carpeta)
    legajos = []
    legajos_borrador = []
    novedades = []
    liquidaciones = []
    faecys = []
    advertencias = []
    for key, empresa in (("il", "Il Comendatori"), ("mision", "Misión")):
        for categoria_fuente, ruta_key in (("origen", f"legajos_{key}"), ("borrador", f"borrador_{key}")):
            ruta = rutas.get(ruta_key)
            if ruta is None:
                advertencias.append(f"No se encontró el archivo: {ruta_key}")
                continue
            try:
                tabla = _legajos(ruta, empresa, categoria_fuente)
                (legajos if categoria_fuente == "origen" else legajos_borrador).append(tabla)
            except Exception as ex:
                advertencias.append(f"No se pudieron leer los legajos de {ruta.name}: {ex}")
        ruta = rutas.get(f"borrador_{key}")
        if ruta is None:
            continue
        for lector, destino, nombre in ((_novedades, novedades, "NOVEDADES"),
                                        (_liquidaciones, liquidaciones, "Liq_Mes"),
                                        (_escalas_faecys, faecys, "FAECYS")):
            try:
                destino.append(lector(ruta, empresa))
            except Exception as ex:
                advertencias.append(f"Error leyendo {nombre} en {ruta.name}: {ex}")
    escalas = pd.DataFrame()
    if rutas.get("categorias"):
        try:
            escalas = _escalas_categorias(rutas["categorias"])
        except Exception as ex:
            advertencias.append(f"Error leyendo Comercio - Categoría: {ex}")
    else:
        advertencias.append("No se encontró el archivo Comercio - Categoría.xlsx")
    legajos_final = _concatenar(legajos)
    borrador_final = _concatenar(legajos_borrador)
    return {
        "legajos": legajos_final,
        "legajos_borrador": borrador_final,
        "inconsistencias": comparar_legajos(legajos_final, borrador_final),
        "novedades": _concatenar(novedades),
        "liquidaciones": _concatenar(liquidaciones),
        "faecys": _concatenar(faecys),
        "escalas": escalas,
        "archivos": [p.name for p in rutas.values()],
        "advertencias": advertencias,
    }


def conciliar_personal(operativo, fuentes):
    """Enriquece exclusivamente con matches únicos por DNI y razón social.

    Retorna (personal_enriquecido, conciliacion). Nunca añade una persona no verificada
    al total de personal operativo y no sobrescribe discrepancias de fecha de ingreso.
    """
    df = operativo.copy()
    legal = fuentes["legajos"]
    campos = ["Legajo contador", "Fecha alta contador", "Fecha baja contador",
              "Categoría declarada", "Función declarada", "Contrato declarado", "Sucursal contador",
              "Razón social contador", "Archivo origen"]
    for campo in campos:
        if campo not in df.columns:
            df[campo] = None
    df["Conciliación contador"] = "Pendiente"
    df["Estado registral contador"] = "Sin confirmar"
    filas = []
    if legal.empty:
        return df, pd.DataFrame()
    for idx, empleado in df.iterrows():
        dni = _clave_documento(empleado.get("DNI"), 7, 9)
        empresa = _normalizar(empleado.get("Razón social"))
        posibles = legal.loc[(legal["DNI clave"] == dni) & (legal["DNI clave"] != "")] if dni else legal.iloc[0:0]
        exactas = posibles.loc[posibles["Razón social contador"].map(_normalizar) == empresa]
        diferencia = []
        if not dni:
            estado = "Sin DNI en planilla operativa"
        elif len(exactas) > 1:
            estado = "Ambiguo: DNI duplicado en la misma razón social"
        elif len(exactas) == 0:
            estado = "Sin coincidencia exacta por DNI y empresa"
            if len(posibles) > 0:
                diferencia.append("DNI aparece bajo otra razón social")
        else:
            fuente = exactas.iloc[0]
            estado = "Coincidencia exacta (DNI + razón social)"
            for campo in campos:
                df.at[idx, campo] = fuente[campo]
            df.at[idx, "CUIL"] = fuente["CUIL contador"]
            df.at[idx, "Categoria Convenio"] = fuente["Categoría declarada"]
            df.at[idx, "Obra Social"] = fuente["Obra social código"] or "Sin registrar"
            alta = fuente["Fecha alta contador"]
            baja = fuente["Fecha baja contador"]
            ingreso_operativo = empleado.get("Fecha Ingreso")
            if alta and (ingreso_operativo is None or pd.isna(ingreso_operativo)):
                df.at[idx, "Fecha Ingreso"] = alta
            elif alta and ingreso_operativo and ingreso_operativo != alta:
                diferencia.append("Fecha de ingreso diferente: conservada la operativa")
            df.at[idx, "Estado registral contador"] = (
                "Baja registrada" if baja and baja <= date.today() else "Sin baja informada en este legajo"
            )
            if _local(empleado.get("Local")) != fuente["Sucursal contador"]:
                diferencia.append("Sucursal distinta: verificar traslado o equivalencia")
        df.at[idx, "Conciliación contador"] = estado
        filas.append({
            "ID operativo": empleado.get("ID"),
            "Nombre operativo": empleado.get("Nombre"),
            "Sucursal operativa": empleado.get("Local"),
            "Razón social operativa": empleado.get("Razón social"),
            "DNI": dni,
            "Estado": estado,
            "Observaciones": "; ".join(diferencia) if diferencia else "—",
            "Fuente": df.at[idx, "Archivo origen"] if estado.startswith("Coincidencia") else "—",
        })
    # Registros del contador que no pertenecen a la dotación operativa actual.
    claves_operativas = {
        (_clave_documento(r.get("DNI"), 7, 9), _normalizar(r.get("Razón social")))
        for _, r in df.iterrows()
    }
    for _, fuente in legal.iterrows():
        clave = (fuente["DNI clave"], _normalizar(fuente["Razón social contador"]))
        if clave not in claves_operativas:
            filas.append({
                "ID operativo": "—",
                "Nombre operativo": " ".join(filter(None, [fuente["Nombre contador"], fuente["Apellido contador"]])),
                "Sucursal operativa": fuente["Sucursal contador"],
                "Razón social operativa": fuente["Razón social contador"],
                "DNI": fuente["DNI clave"],
                "Estado": "Solo en legajos del contador (no añadir automáticamente)",
                "Observaciones": "Puede tratarse de otra fecha, alta/baja o persona excluida del alcance operativo",
                "Fuente": fuente["Archivo origen"],
            })
    return df, pd.DataFrame(filas)


def vincular_novedades(fuentes, personal):
    novedades = fuentes["novedades"].copy()
    if novedades.empty:
        return novedades
    exactos = {}
    for _, row in personal.iterrows():
        dni = _clave_documento(row.get("DNI"), 7, 9)
        clave = (dni, _normalizar(row.get("Razón social")))
        if not dni:
            continue
        exactos.setdefault(clave, []).append(row)
    ids = []
    for _, row in novedades.iterrows():
        candidatos = exactos.get((row["DNI clave"], _normalizar(row["Razón social contador"])), [])
        ids.append(candidatos[0]["ID"] if len(candidatos) == 1 else "Sin vincular")
    novedades["ID operativo"] = ids
    return novedades
