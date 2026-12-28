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


def _safe_sheet_title(name: str) -> str:
    """Limpia caracteres inválidos para nombres de hojas de Excel (máx 31 caracteres)."""
    clean = str(name or "Sucursal")
    for ch in ("[", "]", "*", "?", "/", "\\", ":"):
        clean = clean.replace(ch, "-")
    return clean.strip()[:31] or "Sucursal"


def _write_branch_schedule_sheet(
    ws: Any,
    branch: str,
    razon_social: str,
    week_start: date,
    fechas: list[date],
    feriados: dict[str, str],
    rows: list[dict[str, Any]],
    highlight_employee_id: str | None = None,
) -> None:
    """Escribe la tabla semanal de una sucursal en la hoja `ws` con título y colores claros."""
    title_font = Font(name="Calibri", size=14, bold=True, color="FFFFFF")
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    highlight_font = Font(name="Calibri", size=10, bold=True, color="0F172A")
    title_fill = PatternFill(start_color="1D4ED8", end_color="1D4ED8", fill_type="solid")
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    fill_highlight = PatternFill(start_color="FEF08A", end_color="FEF08A", fill_type="solid")
    fill_descanso = PatternFill(start_color="F1F5F9", end_color="F1F5F9", fill_type="solid")
    fill_licencia = PatternFill(start_color="FEF3C7", end_color="FEF3C7", fill_type="solid")
    fill_reemplazo = PatternFill(start_color="EDE9FE", end_color="EDE9FE", fill_type="solid")
    fill_laboral = PatternFill(start_color="EFF6FF", end_color="EFF6FF", fill_type="solid")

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
        is_target = bool(highlight_employee_id and emp_row.get("employee_id") == highlight_employee_id)
        display_name = f"★ {emp_row['nombre']}" if is_target else emp_row["nombre"]
        values = [display_name, emp_row["unidad_negocio"], emp_row["rol"]]
        for c in emp_row["cells"]:
            values.append(c["turno"])
        ws.append(values)
        if is_target:
            for col_i in range(1, len(values) + 1):
                cell = ws.cell(row=r_idx, column=col_i)
                cell.fill = fill_highlight
                cell.font = highlight_font
                if col_i >= 4:
                    cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        else:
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

    ws.column_dimensions["A"].width = 24
    ws.column_dimensions["B"].width = 18
    ws.column_dimensions["C"].width = 18
    for col_letter in ["D", "E", "F", "G", "H", "I", "J"]:
        ws.column_dimensions[col_letter].width = 20

    # Resumen explícito de Feriados de la semana y Personal en Vacaciones / Licencia
    week_holidays = [
        f"{DIAS_SEMANA[d.weekday()]} {d.strftime('%d/%m/%Y')}: {feriados[d.isoformat()]}"
        for d in fechas
        if d.isoformat() in feriados
    ]
    vac_rows = []
    for emp_row in rows:
        lic_days = [
            f"{DIAS_SEMANA[fechas[idx].weekday()][:3]} {fechas[idx].strftime('%d/%m')} ({c['turno']})"
            for idx, c in enumerate(emp_row["cells"])
            if c.get("tipo") in ("licencia", "vacaciones") or "vacaci" in str(c.get("turno", "")).lower()
        ]
        if lic_days:
            vac_rows.append(f"{emp_row['nombre']} ({emp_row['unidad_negocio']}): {', '.join(lic_days)}")

    ws.append([])
    ws.append(["FERIADOS DE LA SEMANA:", " · ".join(week_holidays) if week_holidays else "Sin feriados oficiales esta semana."])
    ws.cell(row=ws.max_row, column=1).font = Font(name="Calibri", size=10, bold=True, color="B45309")
    ws.append(["VACACIONES / LICENCIAS:", " | ".join(vac_rows) if vac_rows else "Sin personal de vacaciones o licencia en esta sucursal."])
    ws.cell(row=ws.max_row, column=1).font = Font(name="Calibri", size=10, bold=True, color="1D4ED8")


def _append_branch_coverage_block_xlsx(
    ws2: Any,
    branch: str,
    razon_social: str,
    fechas: list[date],
    feriados: dict[str, str],
    rows: list[dict[str, Any]],
    coverage_report: list[dict[str, Any]] | None = None,
    rebalanced_count: int = 0,
) -> None:
    """Agrega un bloque claramente titulado de Cobertura vs Mínimo + Resumen Diario para una sucursal."""
    banner_font = Font(name="Calibri", size=12, bold=True, color="FFFFFF")
    header_font = Font(name="Calibri", size=10, bold=True, color="FFFFFF")
    banner_fill = PatternFill(start_color="1D4ED8", end_color="1D4ED8", fill_type="solid")
    sub_fill = PatternFill(start_color="334155", end_color="334155", fill_type="solid")
    header_fill = PatternFill(start_color="0F172A", end_color="0F172A", fill_type="solid")
    fill_ok = PatternFill(start_color="DCFCE7", end_color="DCFCE7", fill_type="solid")
    fill_deficit = PatternFill(start_color="FEE2E2", end_color="FEE2E2", fill_type="solid")

    start_row = ws2.max_row + (2 if ws2.max_row > 1 or ws2["A1"].value is not None else 0)
    if start_row < 1:
        start_row = 1

    # Banner principal de la sucursal
    ws2.merge_cells(start_row=start_row, start_column=1, end_row=start_row, end_column=10)
    bcell = ws2.cell(row=start_row, column=1)
    bcell.value = (
        f"SUCURSAL {branch.upper()} ({razon_social}) — Cobertura Diaria y Control de Dotación Mínima "
        f"| Francos rebalanceados: {rebalanced_count}"
    )
    bcell.font = banner_font
    bcell.fill = banner_fill
    bcell.alignment = Alignment(horizontal="left", vertical="center")
    ws2.row_dimensions[start_row].height = 24

    # Cuadro 1: Cobertura vs Mínimo por Área (Lun–Dom)
    if coverage_report:
        cov_header_row = start_row + 1
        cov_headers = [f"Área / Unidad ({branch})", "Mínimo Req."] + [
            f"{DIAS_SEMANA[d.weekday()][:3]} {d.strftime('%d/%m')}" for d in fechas
        ] + ["Estado Semana"]
        for col_idx, val in enumerate(cov_headers, start=1):
            c = ws2.cell(row=cov_header_row, column=col_idx, value=val)
            c.font = header_font
            c.fill = header_fill
            c.alignment = Alignment(horizontal="center", vertical="center")
        ws2.row_dimensions[cov_header_row].height = 20

        cur_row = cov_header_row + 1
        for area_cov in coverage_report:
            min_req = int(area_cov["minimo"])
            dias_vals = area_cov["dias"]
            all_ok = all(d_info["cumple"] for d_info in dias_vals)
            row_vals = [area_cov["area"], min_req] + [
                f"{d_info['activos']} / {min_req}" + ("" if d_info["cumple"] else f" (Faltan {d_info['deficit']})")
                for d_info in dias_vals
            ] + ["OK" if all_ok else "CON DÉFICIT"]
            for col_idx, val in enumerate(row_vals, start=1):
                cell = ws2.cell(row=cur_row, column=col_idx, value=val)
                if col_idx >= 2:
                    cell.alignment = Alignment(horizontal="center", vertical="center")
                if 3 <= col_idx <= 9:
                    cell.fill = fill_ok if dias_vals[col_idx - 3]["cumple"] else fill_deficit
                elif col_idx == 10:
                    cell.fill = fill_ok if all_ok else fill_deficit
            cur_row += 1

    # Cuadro 2: Resumen Diario de Sucursal
    daily_title_row = ws2.max_row + 1
    ws2.merge_cells(start_row=daily_title_row, start_column=1, end_row=daily_title_row, end_column=5)
    dt_cell = ws2.cell(row=daily_title_row, column=1, value=f"Resumen Diario — Sucursal {branch} ({razon_social})")
    dt_cell.font = header_font
    dt_cell.fill = sub_fill
    dt_cell.alignment = Alignment(horizontal="left", vertical="center")
    ws2.row_dimensions[daily_title_row].height = 20

    daily_header_row = daily_title_row + 1
    daily_headers = ["Día", "Fecha", "Activos Validados", "En Descanso / Licencia", "Feriado AR"]
    for col_idx, val in enumerate(daily_headers, start=1):
        c = ws2.cell(row=daily_header_row, column=col_idx, value=val)
        c.font = header_font
        c.fill = header_fill
        c.alignment = Alignment(horizontal="center", vertical="center")

    cur_d_row = daily_header_row + 1
    for i, d in enumerate(fechas):
        activos = sum(
            1
            for r in rows
            if r["cells"][i]["tipo"] in ("laboral", "reemplazo")
            and r.get("estado_validacion") not in ("Sin identificar", "Posible duplicado")
        )
        inactivos = len(rows) - activos
        vals = [DIAS_SEMANA[d.weekday()], d.strftime("%d/%m/%Y"), activos, inactivos, feriados.get(d.isoformat(), "—")]
        for col_idx, val in enumerate(vals, start=1):
            c = ws2.cell(row=cur_d_row, column=col_idx, value=val)
            if col_idx >= 2:
                c.alignment = Alignment(horizontal="center", vertical="center")
        cur_d_row += 1

    for col_letter in ["A", "B", "C", "D", "E", "F", "G", "H", "I", "J"]:
        ws2.column_dimensions[col_letter].width = 18
    ws2.column_dimensions["A"].width = 26


def build_branch_schedule_xlsx(
    branch: str,
    razon_social: str,
    week_start: date,
    rows: list[dict[str, Any]],
    coverage_report: list[dict[str, Any]] | None = None,
    rebalanced_count: int = 0,
    highlight_employee_id: str | None = None,
) -> bytes:
    """Genera el Excel (.xlsx) individual de una sucursal (enviado a empleados de esa sucursal)."""
    wb = Workbook()
    ws = wb.active
    ws.title = _safe_sheet_title(branch)

    fechas = [week_start + timedelta(days=i) for i in range(7)]
    feriados = feriados_argentina(week_start.year)
    if (week_start + timedelta(days=6)).year != week_start.year:
        feriados.update(feriados_argentina(week_start.year + 1))

    _write_branch_schedule_sheet(
        ws, branch, razon_social, week_start, fechas, feriados, rows, highlight_employee_id=highlight_employee_id
    )

    ws2 = wb.create_sheet("Cobertura Diaria")
    _append_branch_coverage_block_xlsx(
        ws2, branch, razon_social, fechas, feriados, rows, coverage_report, rebalanced_count
    )

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_consolidated_schedule_xlsx(
    week_start: date,
    branches_data: list[dict[str, Any]],
) -> bytes:
    """Genera UN solo Excel unificado para administradores:
    - Una pestaña por sucursal (con el nombre exacto de la sucursal y los mismos horarios que reciben los empleados).
    - Una última pestaña 'Cobertura Diaria' con los cuadros claramente titulados de cada sucursal.
    """
    wb = Workbook()
    fechas = [week_start + timedelta(days=i) for i in range(7)]
    feriados = feriados_argentina(week_start.year)
    if (week_start + timedelta(days=6)).year != week_start.year:
        feriados.update(feriados_argentina(week_start.year + 1))

    for idx, b in enumerate(branches_data):
        ws = wb.active if idx == 0 else wb.create_sheet()
        ws.title = _safe_sheet_title(b["branch"])
        _write_branch_schedule_sheet(
            ws,
            b["branch"],
            b["razon_social"],
            week_start,
            fechas,
            feriados,
            b["rows"],
        )

    ws_cov = wb.create_sheet("Cobertura Diaria")
    for b in branches_data:
        _append_branch_coverage_block_xlsx(
            ws_cov,
            b["branch"],
            b["razon_social"],
            fechas,
            feriados,
            b["rows"],
            b.get("coverage_report"),
            b.get("rebalanced_count", 0),
        )

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _pdf_safe(text: Any) -> str:
    """Normaliza texto para fuentes estándar Latin-1 de FPDF sin fallar con símbolos Unicode."""
    s = str(text or "")
    s = s.replace("—", "-").replace("–", "-").replace("·", "-").replace("★", "*").replace("…", "...")
    return s.encode("latin-1", errors="replace").decode("latin-1")


def _draw_branch_schedule_pdf_page(
    pdf: Any,
    branch: str,
    razon_social: str,
    week_start: date,
    fechas: list[date],
    feriados: dict[str, str],
    rows: list[dict[str, Any]],
    highlight_employee_id: str | None = None,
) -> None:
    """Dibuja una hoja completa del horario semanal de una sucursal en el PDF."""
    pdf.add_page()
    pdf.set_fill_color(29, 78, 216)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 12)
    title = _pdf_safe(
        f"EL LUCHADOR - Horarios Semanales | Sucursal {branch} ({razon_social}) "
        f"| {week_start.strftime('%d/%m/%Y')} al {(week_start + timedelta(days=6)).strftime('%d/%m/%Y')}"
    )
    pdf.cell(0, 10, title, ln=True, fill=True, align="L")
    pdf.ln(3)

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
            pdf.set_fill_color(29, 78, 216)
            pdf.set_text_color(255, 255, 255)
            pdf.set_font("Helvetica", "B", 10)
            pdf.cell(0, 7, _pdf_safe(f"Sucursal {branch} ({razon_social}) - Continuacion"), ln=True, fill=True)
            pdf.ln(1)
            draw_header()
            pdf.set_font("Helvetica", "", 7)

        is_target = bool(highlight_employee_id and emp_row.get("employee_id") == highlight_employee_id)
        pdf.set_text_color(15, 23, 42)
        if is_target:
            pdf.set_font("Helvetica", "B", 7.2)
            pdf.set_fill_color(254, 240, 138)
        else:
            pdf.set_font("Helvetica", "", 7)
            pdf.set_fill_color(255, 255, 255)
        name_txt = _pdf_safe(f"* {emp_row['nombre']}" if is_target else emp_row["nombre"])[:25]
        pdf.cell(col_w[0], 6.5, name_txt, border=1, align="L", fill=True)
        pdf.cell(col_w[1], 6.5, _pdf_safe(emp_row["unidad_negocio"])[:18], border=1, align="L", fill=True)
        pdf.cell(col_w[2], 6.5, _pdf_safe(emp_row["rol"])[:19], border=1, align="L", fill=True)

        for idx, c in enumerate(emp_row["cells"]):
            if is_target:
                pdf.set_fill_color(254, 240, 138)
            else:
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


def _draw_branch_coverage_pdf_block(
    pdf: Any,
    branch: str,
    razon_social: str,
    fechas: list[date],
    feriados: dict[str, str],
    rows: list[dict[str, Any]],
    coverage_report: list[dict[str, Any]] | None = None,
    rebalanced_count: int = 0,
    include_daily_summary: bool = True,
) -> None:
    """Dibuja el bloque de Cobertura vs Mínimo + Resumen Diario claramente titulado con la sucursal."""
    estimated_height = 24 + (len(coverage_report or []) * 7) + (28 if include_daily_summary else 0)
    if pdf.get_y() + estimated_height > 195:
        pdf.add_page()

    pdf.set_fill_color(29, 78, 216)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 9)
    pdf.cell(
        0,
        7.5,
        _pdf_safe(
            f"COBERTURA DIARIA Y DOTACION MINIMA - SUCURSAL {branch.upper()} ({razon_social}) "
            f"| Francos rebalanceados: {rebalanced_count}"
        ),
        ln=True,
        fill=True,
    )

    if coverage_report:
        cov_w = [66, 29] + [26] * 7
        pdf.set_fill_color(15, 23, 42)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 7.5)
        cov_heads = [_pdf_safe(f"Area / Unidad ({branch})"), "Minimo Req."] + [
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

    if include_daily_summary:
        pdf.ln(1.5)
        sum_w = [66, 29] + [26] * 7
        pdf.set_fill_color(51, 65, 85)
        pdf.set_text_color(255, 255, 255)
        pdf.set_font("Helvetica", "B", 7.5)
        pdf.cell(sum_w[0], 6, _pdf_safe(f"Resumen Diario - Sucursal {branch}"), border=1, align="L", fill=True)
        pdf.cell(sum_w[1], 6, "Totales", border=1, align="C", fill=True)
        for d in fechas:
            lbl = _pdf_safe(f"{DIAS_SEMANA[d.weekday()][:3]} {d.strftime('%d/%m')}" + ("*" if d.isoformat() in feriados else ""))
            pdf.cell(sum_w[2], 6, lbl, border=1, align="C", fill=True)
        pdf.ln()

        activos_por_dia = []
        inactivos_por_dia = []
        for i in range(len(fechas)):
            act = sum(
                1
                for r in rows
                if r["cells"][i]["tipo"] in ("laboral", "reemplazo")
                and r.get("estado_validacion") not in ("Sin identificar", "Posible duplicado")
            )
            activos_por_dia.append(act)
            inactivos_por_dia.append(len(rows) - act)

        pdf.set_font("Helvetica", "", 7.5)
        pdf.set_text_color(15, 23, 42)
        pdf.set_fill_color(239, 246, 255)
        pdf.cell(sum_w[0], 6, _pdf_safe(f"Activos Validados ({branch})"), border=1, align="L", fill=True)
        pdf.cell(sum_w[1], 6, str(len(rows)) + " emp.", border=1, align="C", fill=True)
        for act in activos_por_dia:
            pdf.cell(sum_w[2], 6, str(act), border=1, align="C", fill=True)
        pdf.ln()

        pdf.set_fill_color(241, 245, 249)
        pdf.cell(sum_w[0], 6, _pdf_safe(f"Descanso / Licencia ({branch})"), border=1, align="L", fill=True)
        pdf.cell(sum_w[1], 6, "-", border=1, align="C", fill=True)
        for ina in inactivos_por_dia:
            pdf.cell(sum_w[2], 6, str(ina), border=1, align="C", fill=True)
        pdf.ln()

    pdf.ln(4)


def build_branch_schedule_pdf(
    branch: str,
    razon_social: str,
    week_start: date,
    rows: list[dict[str, Any]],
    coverage_report: list[dict[str, Any]] | None = None,
    rebalanced_count: int = 0,
    highlight_employee_id: str | None = None,
) -> bytes:
    """Genera el PDF individual apaisado de una sucursal (enviado a empleados de esa sucursal)."""
    from fpdf import FPDF

    fechas = [week_start + timedelta(days=i) for i in range(7)]
    feriados = feriados_argentina(week_start.year)
    if (week_start + timedelta(days=6)).year != week_start.year:
        feriados.update(feriados_argentina(week_start.year + 1))

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=10)
    _draw_branch_schedule_pdf_page(
        pdf, branch, razon_social, week_start, fechas, feriados, rows, highlight_employee_id=highlight_employee_id
    )
    pdf.ln(4)
    _draw_branch_coverage_pdf_block(
        pdf, branch, razon_social, fechas, feriados, rows, coverage_report, rebalanced_count, include_daily_summary=True
    )

    raw = pdf.output(dest="S")
    return bytes(raw) if isinstance(raw, (bytes, bytearray)) else raw.encode("latin-1")


def build_consolidated_schedule_pdf(
    week_start: date,
    branches_data: list[dict[str, Any]],
) -> bytes:
    """Genera UN solo PDF unificado para administradores:
    - Hojas de horarios con título por sucursal (idénticas a las que reciben los empleados).
    - Sección final de Cobertura Diaria y Dotación Mínima con cuadros titulados por cada sucursal.
    """
    from fpdf import FPDF

    fechas = [week_start + timedelta(days=i) for i in range(7)]
    feriados = feriados_argentina(week_start.year)
    if (week_start + timedelta(days=6)).year != week_start.year:
        feriados.update(feriados_argentina(week_start.year + 1))

    pdf = FPDF(orientation="L", unit="mm", format="A4")
    pdf.set_auto_page_break(auto=True, margin=10)

    # 1. Hojas de horarios por sucursal
    for b in branches_data:
        _draw_branch_schedule_pdf_page(
            pdf,
            b["branch"],
            b["razon_social"],
            week_start,
            fechas,
            feriados,
            b["rows"],
        )

    # 2. Sección final: Cobertura Diaria consolidada con títulos por sucursal
    pdf.add_page()
    pdf.set_fill_color(15, 23, 42)
    pdf.set_text_color(255, 255, 255)
    pdf.set_font("Helvetica", "B", 12)
    pdf.cell(
        0,
        10,
        _pdf_safe(
            f"EL LUCHADOR - COBERTURA DIARIA Y DOTACION MINIMA (TODAS LAS SUCURSALES) "
            f"| {week_start.strftime('%d/%m/%Y')} al {(week_start + timedelta(days=6)).strftime('%d/%m/%Y')}"
        ),
        ln=True,
        fill=True,
    )
    pdf.ln(3)

    # Cuadro resumen ejecutivo para Administración: Feriados y Vacaciones de la semana
    week_holidays = [
        f"{DIAS_SEMANA[d.weekday()]} {d.strftime('%d/%m')}: {feriados[d.isoformat()]}"
        for d in fechas
        if d.isoformat() in feriados
    ]
    vac_summary = []
    for b in branches_data:
        for emp_row in b["rows"]:
            lic_days = [
                f"{DIAS_SEMANA[fechas[idx].weekday()][:3]} {fechas[idx].strftime('%d/%m')} ({c['turno']})"
                for idx, c in enumerate(emp_row["cells"])
                if c.get("tipo") in ("licencia", "vacaciones") or "vacaci" in str(c.get("turno", "")).lower()
            ]
            if lic_days:
                vac_summary.append(f"{b['branch']} - {emp_row['nombre']} ({emp_row['unidad_negocio']}): {', '.join(lic_days)}")

    pdf.set_fill_color(254, 243, 199)
    pdf.set_text_color(146, 64, 14)
    pdf.set_font("Helvetica", "B", 8.5)
    pdf.multi_cell(
        0,
        5.5,
        _pdf_safe("FERIADOS DE LA SEMANA: " + (" | ".join(week_holidays) if week_holidays else "Sin feriados oficiales esta semana.")),
        border=1,
        fill=True,
    )
    pdf.set_fill_color(239, 246, 255)
    pdf.set_text_color(30, 58, 138)
    pdf.multi_cell(
        0,
        5.5,
        _pdf_safe("PERSONAL DE VACACIONES / LICENCIA: " + (" ; ".join(vac_summary) if vac_summary else "Sin personal de vacaciones o licencia esta semana.")),
        border=1,
        fill=True,
    )
    pdf.ln(3)

    for b in branches_data:
        _draw_branch_coverage_pdf_block(
            pdf,
            b["branch"],
            b["razon_social"],
            fechas,
            feriados,
            b["rows"],
            b.get("coverage_report"),
            b.get("rebalanced_count", 0),
            include_daily_summary=True,
        )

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
