# -*- coding: utf-8 -*-
"""Validador de integridad de archivos sin imprimir datos personales."""

from pathlib import Path
import sys

from rrhh_integracion import leer_fuentes_contador
from rrhh_listados_v4 import leer_listados_v4

CARPETA = Path(__file__).resolve().parent / "data"


def main():
    print("Validación inicial de fuentes RR.HH. — El Luchador")
    print("Carpeta:", CARPETA)
    if not CARPETA.is_dir():
        print("ERROR: No existe la carpeta data/")
        return 1
    if not (CARPETA / "sueldos.xlsx").is_file():
        print("ERROR: Falta data/sueldos.xlsx, requerida por app.py")
        return 1
    info = leer_fuentes_contador(CARPETA)
    print("Archivos complementarios detectados:", len(info["archivos"]), "/ 5")
    for nombre in info["archivos"]:
        print("   -", nombre)
    for nombre, etiqueta in (
        ("legajos", "Legajos de origen"),
        ("legajos_borrador", "Legajos de borradores"),
        ("novedades", "Novedades mensuales"),
        ("liquidaciones", "Liquidaciones borrador"),
        ("faecys", "Referencias FAECYS"),
        ("escalas", "Escalas Comercio"),
        ("inconsistencias", "Alertas de conciliación"),
    ):
        print(f"{etiqueta}: {len(info[nombre])} registros")
    for warning in info["advertencias"]:
        print("ADVERTENCIA:", warning)
    listados_v4, advertencias_v4 = leer_listados_v4(CARPETA)
    print("Listados laborales V4:", len(listados_v4), "legajos; archivos:",
          len({x for x in listados_v4["Origen V4"]}) if not listados_v4.empty else 0, "/ 2")
    if not listados_v4.empty:
        print("  Sin baja informada:", int(listados_v4["Fecha baja V4"].isna().sum()))
        print("  Con baja informada:", int(listados_v4["Fecha baja V4"].notna().sum()))
    for warning in advertencias_v4:
        print("ADVERTENCIA V4:", warning)
    print("Los archivos V4 NO se suben al repositorio público.")
    historicos_completos = (len(info["archivos"]) >= 5 and
                            all(not info[x].empty for x in ("legajos", "novedades", "liquidaciones", "escalas")))
    if not historicos_completos:
        print("ADVERTENCIA: no están todas las fuentes históricas del contador; "
              "las vistas de esos archivos podrían estar incompletas.")
    empresas_v4 = set(listados_v4["Razón social V4"]) if not listados_v4.empty else set()
    if len(empresas_v4) < 2:
        print("REVISAR: La versión V4 necesita ambos listados nuevos en data/.")
        return 1
    print("VALIDACIÓN OK V4: ambos listados disponibles y leídos sin exponer datos personales.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
