import re
from typing import Any
from sqlalchemy import text

from .db import engine

FORBIDDEN_KEYWORDS = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|EXEC|EXECUTE|MERGE|GRANT|REVOKE|PRAGMA|ATTACH)\b",
    re.IGNORECASE,
)

SCHEMA_DESCRIPTION = """
Tabla: empleados
Columnas:
- id (TEXT PK, ej. 'S1-E01')
- nombre (TEXT)
- dni (TEXT)
- razon_social (TEXT: 'Misión' | 'Il Comendatori')
- local (TEXT: 'Entrada' | 'Ruta 26' | 'Colectora' | 'Savio')
- unidad_negocio (TEXT: 'Carnicería', 'Verdulería', 'Cajas / Facturación', 'Fiambrería', 'Producción / Avícola', 'Almacén', 'Administración y Dirección')
- rol (TEXT)
- fecha_ingreso (TEXT ISO YYYY-MM-DD)
- jornada_horaria (TEXT)
- dias_laborables (TEXT)
- mensual_ars (REAL, salario mensual de referencia en ARS)
- estado_laboral (TEXT)
""".strip()


def validate_readonly_sql(sql_query: str, user_role: str = "Gerente de Recursos Humanos") -> str:
    q = sql_query.strip().rstrip(";").strip()
    if not q:
        raise ValueError("La consulta SQL está vacía.")
    if ";" in q:
        raise ValueError("No se permiten múltiples sentencias SQL.")
    if not re.match(r"^(SELECT|WITH)\b", q, re.IGNORECASE):
        raise ValueError("Solo se permiten consultas de lectura (SELECT / WITH).")
    if FORBIDDEN_KEYWORDS.search(q):
        raise ValueError("La consulta contiene palabras clave no permitidas en modo solo lectura.")
    if user_role == "Supervisor de Área" and "mensual_ars" in q.lower():
        raise ValueError("Acceso denegado: el rol Supervisor de Área no puede consultar columnas salariales.")
    return q


def run_readonly_sql(sql_query: str, user_role: str = "Gerente de Recursos Humanos", max_rows: int = 100) -> dict[str, Any]:
    clean_sql = validate_readonly_sql(sql_query, user_role=user_role)
    with engine.connect() as conn:
        result = conn.execute(text(clean_sql))
        columns = list(result.keys())
        rows = [dict(zip(columns, row)) for row in result.fetchmany(max_rows)]
    return {
        "sql": clean_sql,
        "columns": columns,
        "row_count": len(rows),
        "rows": rows,
    }
