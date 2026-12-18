from __future__ import annotations

import io
import os
import secrets
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from app.config import BASE_DIR, DIAS_SEMANA
from app.lct import feriados_argentina, hoy_ar

SCHEDULES_CONTAINER = os.getenv("AZURE_STORAGE_SCHEDULES_CONTAINER", "horarios-semanales").strip() or "horarios-semanales"
LOCAL_EXPORT_DIR = BASE_DIR / "data" / "horarios_exports"

# Tokens locales temporales (fallback cuando no hay Azure Blob Storage configurado)
_LOCAL_TOKENS: dict[str, dict[str, Any]] = {}


def next_monday(ref: date | None = None) -> date:
    base = ref or hoy_ar()
    days_ahead = (7 - base.weekday()) % 7
    if days_ahead == 0:
        days_ahead = 7
    return base + timedelta(days=days_ahead)


def build_branch_schedule_xlsx(
    branch: str,
    razon_social: str,
    week_start: date,
    rows: list[dict[str, Any]],
    coverage_report: list[dict[str, Any]] | None = None,
    rebalanced_count: int = 0,
) -> bytes:
    """Genera un Excel (.xlsx) profesional con el horario semanal (lunes a domingo) de toda la sucursal."""
    wb = Workbook()
    ws = wb.active
    ws.title = "Horarios Semana"

    fechas = [week_start + timedelta(days=i) for i in range(7)]
    feriados = feriados_argentina(week_start.year)
    if (week_start + timedelta(days=6)).year != week_start.year:
        feriados.update(feriados_argentina(week_start.year + 1))

    # Estilos
    title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    title_fill = PatternFill(start_color="1D4ED8", end_color="1D4ED8", fill_type="solid")
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    fill_descanso = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    fill_licencia = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    fill_reemplazo = PatternFill(start_color="EDE9FE", end_color="EDE9FE", fill_type="solid")
    fill_laboral = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")

    # Título
    ws.merge_cells("A1:J1")
    ws["A1"] = (
        f"EL LUCHADOR · Horarios Semanales — Sucursal {branch} ({razon_social}) "
        f"| {week_start.strftime('%d/%m/%Y')} al {(week_start + timedelta(days=6)).strftime('%d/%m/%Y')}"
    )
    ws["A1"].font = title_font
    ws["A1"].fill = title_fill
    ws["A1"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[1].height = 28

    headers = ["Trabajador", "Unidad / Área", "Puesto"] + [
        f"{DIAS_SEMANA[d.weekday()][:3]} {d.strftime('%d/%m')}"
        + (" ★" if d.isoformat() in feriados else "")
        for d in fechas
    ]
    ws.append(headers)
    for col_idx in range(1, len(headers) + 1):
        cell = ws.cell(row=2, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.row_dimensions[2].height = 22

    for r_idx, emp_row in enumerate(rows, start=3):
        values = [emp_row["nombre"], emp_row["unidad_negocio"], emp_row["rol"]]
        for c in emp_row["cells"]:
            values.append(c["turno"])
        ws.append(values)
        for c_idx, c in enumerate(emp_row["cells"], start=4):
            cell = ws.cell(row=r_idx, column=c_idx)
            cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
            tipo = c.get("tipo", "laboral")
            if tipo == "descanso":
                cell.fill = fill_descanso
            elif tipo == "licencia":
                cell.fill = fill_licencia
            elif tipo == "reemplazo":
                cell.fill = fill_reemplazo
            else:
                cell.fill = fill_laboral

    # Anchos de columna
    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 18
    for col_letter in ["D", "E", "F", "G", "H", "I", "J"]:
        ws.column_dimensions[col_letter].width = 20

    # Hoja 2: Cobertura vs. Dotación Mínima por Área (Lun–Dom) + Resumen Diario
    ws2 = wb.create_sheet("Cobertura vs Mínimo")
    fill_ok = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    fill_deficit = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")

    if coverage_report:
        cov_headers = ["Área / Unidad", "Mínimo Requerido"] + [
            f"{DIAS_SEMANA[d.weekday()][:3]} {d.strftime('%d/%m')}" for d in fechas
        ] + ["Estado Semana"]
        ws2.append(cov_headers)
        for col_idx in range(1, len(cov_headers) + 1):
            cell = ws2.cell(row=1, column=col_idx)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = Alignment(horizontal="center", vertical="center")
        ws2.row_dimensions[1].height = 22

        for r_idx, area_cov in enumerate(coverage_report, start=2):
            min_req = int(area_cov["minimo"])
            dias_vals = area_cov["dias"]
            all_ok = all(d_info["cumple"] for d_info in dias_vals)
            row_vals = [area_cov["area"], min_req] + [
                f"{d_info['activos']} / {min_req}" + ("" if d_info["cumple"] else f" (Faltan {d_info['deficit']})")
                for d_info in dias_vals
            ] + ["OK" if all_ok else "CON DÉFICIT"]
            ws2.append(row_vals)
            for c_idx, d_info in enumerate(dias_vals, start=3):
                cell = ws2.cell(row=r_idx, column=c_idx)
                cell.alignment = Alignment(horizontal="center", vertical="center")
                cell.fill = fill_ok if d_info["cumple"] else fill_deficit
            st_cell = ws2.cell(row=r_idx, column=len(cov_headers))
            st_cell.alignment = Alignment(horizontal="center", vertical="center")
            st_cell.fill = fill_ok if all_ok else fill_deficit

        ws2.append([])
        ws2.append([
            "Nota:",
            f"Regla operativa aplicada: registros 'Sin identificar' o 'Posible duplicado' no cuentan como cobertura real. "
            f"Francos rotativos reacomodados automáticamente para proteger mínimos: {rebalanced_count}.",
        ])
        ws2.append([])

    start_daily = ws2.max_row + 1
    ws2.append(["Día", "Fecha", "Activos Validados", "En Descanso / Licencia", "Feriado AR"])
    for col_idx in range(1, 6):
        cell = ws2.cell(row=start_daily, column=col_idx)
        cell.font = header_font
        cell.fill = header_fill
    for i, d in enumerate(fechas):
        activos = sum(
            1
            for r in rows
            if r["cells"][i]["tipo"] in ("laboral", "reemplazo")
            and r.get("estado_validacion") not in ("Sin identificar", "Posible duplicado")
        )
        inactivos = len(rows) - activos
        ws2.append([DIAS_SEMANA[d.weekday()], d.strftime("%d/%m/%Y"), activos, inactivos, feriados.get(d.isoformat(), "—")])
    for col_letter in ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]:
        ws2.column_dimensions[col_letter].width = 18
    ws2.column_dimensions["A"].width = 24

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _pdf_safe(text: Any) -> str:
    """Normaliza texto para fuentes estándar Latin-1 de FPDF sin fallar con símbolos Unicode."""
    s = str(text or "")
    s = s.replace("—", "-").replace("–", "-").replace("·", "-").replace("★", "*").replace("…", "...")
    return s.encode("latin-1", errors="replace").decode("latin-1")


def build_branch_schedule_pdf(
    branch: str,
    razon_social: str,
    week_start: date,
    rows: list[dict[str, Any]],
    coverage_report: list[dict[str, Any]] | None = None,
    rebalanced_count: int = 0,
) -> bytes:
    """Genera un PDF apaisado (A4 Landscape) con el horario semanal y el control de dotación mínima por área."""
    from fpdf import FPDF

    fechas = [week_start + timedelta(days=i) for i in range(7)]
    feriados = feriados_argentina(week_start.year)
    if (week_start + timedelta(days=6)).year != week_start.year:
        feriados.update(feriados_argentina(week_start.year + 1))

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=10)
    pdf.add_page()

    # Encabezado azul
    pdf.set_fill_color(29, 78, 216)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 12)
    title = _pdf_safe(
        f"EL LUCHADOR - Horarios Semanales | Sucursal {branch} ({razon_social}) "
        f"| {week_start.strftime('%d/%m/%Y')} al {(week_start + timedelta(days=6)).strftime('%d/%m/%Y')}"
    )
    pdf.cell(0, 10, title, ln=True, fill=True, align="L")
    pdf.ln(3)

    # Anchos de columna (A4 landscape = 297mm - 20mm márgenes = 277mm)
    col_w = [38, 28, 29] + [26] * 7
    headers = ["Trabajador", "Unidad / Area", "Puesto"] + [
        _pdf_safe(f"{DIAS_SEMANA[d.weekday()][:3]} {d.strftime('%d/%m')}" + (" *" if d.isoformat() in feriados else ""))
        for d in fechas
    ]

    def draw_header() -> None:
        pdf.set_fill_color(15, 23, 42)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 7.5)
        for w, h in zip(col_w, headers):
            pdf.cell(w, 7, h, border=1, align="C", fill=True)
        pdf.ln()

    draw_header()
    pdf.set_font("Helvetica", "", 7)
    for emp_row in rows:
        if pdf.get_y() > 186:
            pdf.add_page()
            draw_header()
            pdf.set_font("Helvetica", "", 7)

        pdf.set_text_color(15, 23, 42)
        pdf.set_fill_color(255, 255, 255)
        pdf.cell(col_w[0], 6.5, _pdf_safe(emp_row["nombre"])[:25], border=1, align="L", fill=True)
        pdf.cell(col_w[1], 6.5, _pdf_safe(emp_row["unidad_negocio"])[:18], border=1, align="L", fill=True)
        pdf.cell(col_w[2], 6.5, _pdf_safe(emp_row["rol"])[:19], border=1, align="L", fill=True)

        for idx, c in enumerate(emp_row["cells"]):
            tipo = c.get("tipo", "laboral")
            if tipo == "descanso":
                pdf.set_fill_color(241, 245, 249)
            elif tipo == "licencia":
                pdf.set_fill_color(254, 243, 199)
            elif tipo == "reemplazo":
                pdf.set_fill_color(237, 233, 254)
            else:
                pdf.set_fill_color(239, 246, 255)
            pdf.cell(col_w[3 + idx], 6.5, _pdf_safe(c.get("turno", ""))[:17], border=1, align="C", fill=True)
        pdf.ln()

    # Tabla de Cobertura vs. Dotación Mínima por Área
    if coverage_report:
        pdf.ln(5)
        if pdf.get_y() > 160:
            pdf.add_page()
        pdf.set_fill_color(30, 41, 59)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 8.5)
        pdf.cell(
            0,
            7,
            _pdf_safe(
                f"CONTROL DE DOTACION MINIMA POR AREA (Sucursal {branch}) - "
                f"Francos rotativos balanceados: {rebalanced_count}"
            ),
            ln=True,
            fill=True,
        )
        cov_w = [66, 29] + [26] * 7
        pdf.set_fill_color(15, 23, 42)
        pdf.set_font("Helvetica", "B", 7.5)
        cov_heads = ["Area / Unidad", "Minimo Req."] + [
            _pdf_safe(f"{DIAS_SEMANA[d.weekday()][:3]} {d.strftime('%d/%m')}") for d in fechas
        ]
        for w, h in zip(cov_w, cov_heads):
            pdf.cell(w, 6.5, h, border=1, align="C", fill=True)
        pdf.ln()

        pdf.set_font("Helvetica", "", 7.5)
        for area_cov in coverage_report:
            min_req = int(area_cov["minimo"])
            pdf.set_text_color(15, 23, 42)
            pdf.set_fill_color(255, 255, 255)
            pdf.cell(cov_w[0], 6.5, _pdf_safe(area_cov["area"])[:38], border=1, align="L", fill=True)
            pdf.cell(cov_w[1], 6.5, str(min_req), border=1, align="C", fill=True)
            for idx, d_info in enumerate(area_cov["dias"]):
                if d_info["cumple"]:
                    pdf.set_fill_color(220, 252, 231)
                    lbl = f"{d_info['activos']}/{min_req} OK"
                else:
                    pdf.set_fill_color(254, 226, 226)
                    lbl = f"{d_info['activos']}/{min_req} (-{d_info['deficit']})"
                pdf.cell(cov_w[2 + idx], 6.5, _pdf_safe(lbl), border=1, align="C", fill=True)
            pdf.ln()

    raw = pdf.output(dest="S")
    return bytes(raw) if isinstance(raw, (bytes, bytearray)) else raw.encode("latin-1")


def store_schedule_and_get_24h_url(
    branch: str,
    week_start: date,
    xlsx_bytes: bytes,
    ttl_hours: int = 24,
    api_base_url: str = "",
) -> dict[str, Any]:
    """Sube el Excel a Azure Blob Storage y devuelve un SAS URL válido exactamente por `ttl_hours` (default 24h)."""
    safe_branch = branch.lower().replace(" ", "_")
    filename = f"horarios_{safe_branch}_{week_start.strftime('%Y%m%d')}.xlsx"
    expires_at = datetime.now(timezone.utc) + timedelta(hours=ttl_hours)

    conn_str = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "").strip()
    if conn_str:
        try:
            from azure.storage.blob import (
                BlobSasPermissions,
                BlobServiceClient,
                ContentSettings,
                generate_blob_sas,
            )

            svc = BlobServiceClient.from_connection_string(conn_str)
            container = svc.get_container_client(SCHEDULES_CONTAINER)
            try:
                container.create_container()
            except Exception:
                pass

            blob_name = f"{week_start.isoformat()}/{filename}"
            blob_client = container.get_blob_client(blob_name)
            blob_client.upload_blob(
                xlsx_bytes,
                overwrite=True,
                content_settings=ContentSettings(
                    content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                ),
            )
            sas_token = generate_blob_sas(
                account_name=svc.account_name,
                container_name=SCHEDULES_CONTAINER,
                blob_name=blob_name,
                account_key=svc.credential.account_key,
                permission=BlobSasPermissions(read=True),
                expiry=expires_at,
            )
            return {
                "filename": filename,
                "url": f"{blob_client.url}?{sas_token}",
                "expires_at": expires_at.isoformat(),
                "storage": "azure_blob_sas_24h",
            }
        except Exception:
            pass

    # Fallback local con token temporal de 24h
    LOCAL_EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    token = secrets.token_urlsafe(18)
    path = LOCAL_EXPORT_DIR / f"{token}_{filename}"
    path.write_bytes(xlsx_bytes)
    _LOCAL_TOKENS[token] = {
        "path": str(path),
        "filename": filename,
        "expires_at": expires_at,
    }
    base = api_base_url.rstrip("/")
    return {
        "filename": filename,
        "url": f"{base}/api/v1/schedule/download/{token}",
        "expires_at": expires_at.isoformat(),
        "storage": "local_token_24h",
    }


def resolve_local_download_token(token: str) -> tuple[Path, str] | None:
    meta = _LOCAL_TOKENS.get(token)
    if not meta:
        return None
    if datetime.now(timezone.utc) > meta["expires_at"]:
        _LOCAL_TOKENS.pop(token, None)
        return None
    p = Path(meta["path"])
    if not p.exists():
        return None
    return p, meta["filename"]
