from datetime import date
import os
import re
import sqlite3
from typing import Any
import urllib.request
import json
from fastapi import APIRouter, HTTPException

from app.lct import hoy_ar, norm
from app.models import AgentQueryRequest, AgentToolCallRequest
from app.routers import rrhh

router = APIRouter(prefix="/api/v1/agents", tags=["Agentes IA"])

AGENT_SERVICE_URL = os.getenv("AGENT_SERVICE_URL", "").rstrip("/")
FOUNDRY_ENDPOINT = os.getenv("FOUNDRY_ENDPOINT", "").strip()
FOUNDRY_API_KEY = os.getenv("FOUNDRY_API_KEY", "").strip()
FOUNDRY_API_VERSION = os.getenv("FOUNDRY_API_VERSION", "2024-12-01-preview").strip()
FOUNDRY_DEPLOYMENT = os.getenv("FOUNDRY_DEPLOYMENT", "gpt-4.1-mini").strip()

# Control de licencia / prueba de Lucha en backend
LUCHA_TRIAL_UNTIL = os.getenv("LUCHA_TRIAL_UNTIL", "2026-12-31").strip()
LUCHA_LICENSE_ACTIVE = os.getenv("LUCHA_LICENSE_ACTIVE", "false").strip().lower() in ("1", "true", "yes")
LUCHA_LOCKED_MESSAGE = "¡Si te gustó interactuar con Lucha, contáctate con el equipo para adquirirla!"


def get_lucha_license_status() -> dict[str, Any]:
    if LUCHA_LICENSE_ACTIVE:
        return {
            "active": True,
            "expired": False,
            "licensed": True,
            "trial_until": None,
            "days_remaining": None,
            "message": "Licencia completa activa.",
        }
    try:
        until = date.fromisoformat(LUCHA_TRIAL_UNTIL)
    except Exception:
        until = date(2026, 12, 31)
    hoy = hoy_ar()
    days_left = (until - hoy).days
    expired = hoy > until
    return {
        "active": not expired,
        "expired": expired,
        "licensed": False,
        "trial_until": until.isoformat(),
        "days_remaining": max(0, days_left),
        "message": LUCHA_LOCKED_MESSAGE if expired else f"Período de prueba activo hasta el {until.strftime('%d/%m/%Y')}.",
    }

_FORBIDDEN_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|DROP|ALTER|TRUNCATE|CREATE|EXEC|EXECUTE|MERGE|GRANT|REVOKE|PRAGMA|ATTACH)\b",
    re.IGNORECASE,
)

PLATFORM_MANUAL: list[dict[str, Any]] = [
    {
        "keywords": ["resumen", "dashboard", "cumpleanos", "cumpleaños", "semaforo", "inicio", "buscar", "busqueda", "filtro", "sidebar", "windows", "mobil", "celular", "icono i"],
        "module_id": "dashboard",
        "label": "Ir a Resumen Ejecutivo",
        "steps": (
            "1. 'Resumen Ejecutivo' muestra el panorama completo: Semáforo de Cumplimiento, Cobertura Operativa del día/semana, 4 KPIs interactivos (puedes hacer clic para ir a su módulo), 'Cumpleaños del Mes' y el 'Panel Macro de Provisión SAC & Mercado Pago (4 Sucursales)'.\n"
            "2. Íconos 'ⓘ': pasa el cursor encima (o tócalos en celular) para ver qué significa cada métrica y su fórmula exacta sin mezclarla con los paneles de detalle.\n"
            "3. Filtros globales: puedes filtrar por Razón Social (Misión en Azul / Il Comendatori en Naranja) y Sucursal tanto desde la barra superior como desde el bloque 'Ámbito activo' en el menú lateral izquierdo (ideal para pantallas chicas o Windows antiguos).\n"
            "4. Búsqueda rápida: presiona Ctrl+K en PC, toca 'Buscar' en celular o desliza hacia abajo desde la barra superior para buscar trabajadores por nombre, segundo nombre, apellido, apodo o DNI."
        ),
    },
    {
        "keywords": ["legajo", "documento", "pdf", "dni", "camara", "foto", "dos caras", "2 caras", "art", "domicilio", "perfil", "uniforme", "epp", "talle", "lote", "kit", "correo", "balanza", "apodo", "segundo nombre", "apellido", "multisucursal", "insights", "costo"],
        "module_id": "employees",
        "label": "Ir a Legajos Digitales",
        "steps": (
            "1. Abre 'Legajos Digitales' en el menú lateral. El buscador inteligente encuentra coincidencias parciales por primer/segundo nombre, primer/segundo apellido, apodo ('cómo le dicen'), DNI o sucursal.\n"
            "2. Haz clic sobre un trabajador para abrir su ficha en 8 pestañas:\n"
            "   - 'Personales': Primer y Segundo Nombre, Primer y Segundo Apellido, Apodo, DNI (con botones rápidos 'Subir' y 'Foto' al lado), CUIL (con 'Subir'/'Foto'), Fecha de Nacimiento (alimenta Cumpleaños del Mes), domicilio AR y contacto de emergencia.\n"
            "   - 'Laborales': Sucursal Base + chips 'Sucursales Adicionales' (Multisucursal), Unidad de Negocio dinámica, Puesto/Rol, Situación Registral y botones rápidos de archivo/foto junto a Contrato y Recibo de Sueldo.\n"
            "   - 'Salud & ART': Póliza ART, Obra Social y Certificados Médicos con botones directos 'Subir' y 'Foto' (multi-foto con unión automática).\n"
            "   - 'Documentos': cada tarjeta de control (Libreta, Carnet, Licencia, DNI) incluye sus propios botones 'Subir' y 'Foto' además del cargador general con unión automática frente+dorso.\n"
            "   - 'Uniformes': catálogo cerrado de prendas/EPP, Talle opcional, botón '+ Agregar otra prenda' y '+ Kit Uniforme Completo'.\n"
            "   - 'Insights & Costos': costo diario/hora real, proyección SAC individual e historial."
        ),
    },
    {
        "keywords": ["documentacion", "habilitacion", "libreta", "libretas", "carga masiva", "masiva", "vencimiento", "carnet", "licencia"],
        "module_id": "monitor",
        "label": "Ir a Documentación y habilitaciones",
        "steps": (
            "1. Abre 'Documentación y habilitaciones' en el menú lateral para controlar vencimientos reales de Libretas Sanitarias, Carnet de Manipulación, DNI y Licencias de Conducir.\n"
            "2. Para subir muchos archivos a la vez, haz clic en 'Carga masiva de archivos (Libretas / DNI)': elige la categoría, arrastra varios PDF/fotos o usa 'Tomar foto con cámara'.\n"
            "3. El sistema empareja automáticamente cada archivo con su trabajador (por apellido, nombre, apodo o DNI), permite ajustar fechas de vencimiento en la tabla y sube todo en bloque a Azure Blob Storage."
        ),
    },
    {
        "keywords": ["contratar", "alta", "despedir", "baja", "desvincular", "renuncia", "indemnizacion", "liquidacion", "reingresar", "mantenimiento", "repartidor"],
        "module_id": "hiring",
        "label": "Ir a Altas & Bajas",
        "steps": (
            "1. Abre 'Altas & Bajas' en el menú lateral.\n"
            "2. En 'Contratar Trabajador (Alta)' carga Primer/Segundo Nombre, Primer/Segundo Apellido, Apodo, Fecha de Nacimiento, Sucursal Base y (si aplica) chips de Sucursales Adicionales (Multisucursal) más Unidad de Negocio (incluye Mantenimiento y Reparto / Logística).\n"
            "3. Para despedir/dar de baja: usa 'Despedir / Dar de Baja', selecciona el trabajador, fecha de egreso y motivo; el sistema valoriza automáticamente el costo estimado según LCT Argentina.\n"
            "4. En 'Desvinculados' puedes reingresar/reactivar a un extrabajador."
        ),
    },
    {
        "keywords": ["turno", "horario", "feriado", "disenador", "diseñador", "alta demanda", "traslado", "ausencia", "ausentismo", "hora extra", "horas extra", "ticket", "excel", "pdf", "domingo", "viernes", "padron", "limpieza"],
        "module_id": "schedule",
        "label": "Ir a Planificación horaria",
        "steps": (
            "1. Abre 'Planificación horaria' en el menú lateral.\n"
            "2. En 'Calendario' ves los horarios semanales reales, cobertura simultánea por franja, traslados validados (bloquea conflictos con vacaciones/horas extra) y exportación a PDF.\n"
            "3. En 'Diseñador Semana & Feriados' revisas el padrón operativo, configuras modalidad por día (Normal, Cerrado, Medio día con franja exacta o Alta demanda) y generas propuestas automáticas.\n"
            "4. En 'Horas extra' solicitas, previsualizas descanso de 12h/solapamientos y apruebas franjas exactas que se suman a la cobertura; en 'Limpieza' gestionas la rotación por sucursal."
        ),
    },
    {
        "keywords": ["solicitud", "solicitar", "formulario", "anticipo", "adelanto", "link publico", "aprobar", "rechazar"],
        "module_id": "requests",
        "label": "Ir a Solicitudes",
        "url": "/solicitar",
        "url_label": "Abrir Formulario Público (/solicitar)",
        "steps": (
            "1. Los empleados pueden pedir feriados, cambios de horario, vacaciones o anticipos sin iniciar sesión en el enlace público '/solicitar'.\n"
            "2. En el panel interno, abre 'Solicitudes' para ver el análisis de cobertura, el tope del 30% en anticipos y aprobar o rechazar con un clic."
        ),
    },
    {
        "keywords": ["vacacion", "vacaciones", "lct", "saldo", "plus vacacional"],
        "module_id": "vacations",
        "label": "Ir a Vacaciones y ausentismo",
        "steps": (
            "1. Abre 'Vacaciones y ausentismo' en el menú lateral.\n"
            "2. Consulta los saldos legales LCT, planifica vacaciones evitando superposiciones de cobertura y aprueba o rechaza solicitudes."
        ),
    },
    {
        "keywords": ["salario", "sueldo", "masa salarial", "aguinaldo", "sac", "nomina", "mercado pago", "reserva", "ahorro", "reserva adicional", "patronal", "bruto", "conciliacion", "doble vista", "calendario de pagos"],
        "module_id": "payroll",
        "label": "Ir a Salarios & Anticipos",
        "steps": (
            "1. Abre 'Salarios & Anticipos' en el menú lateral.\n"
            "2. En 'Costos y provisiones': revisa la proyección de nómina según el calendario de pagos semanales (4 o 5 semanas por mes), contribuciones patronales por razón social y el panel 'Aguinaldo (SAC)' en doble vista (Fijo vs. Dinámico con extras mensuales).\n"
            "3. En 'Seguimiento de ahorro': define fechas oficiales SAC (Junio/Diciembre), fija metas mensuales, revisa el plan ajustado diario, registra depósitos/pagos y guarda comparaciones en 'Conciliación manual con Mercado Pago' (además de ver vacaciones aprobadas de los próximos 365 días)."
        ),
    },
    {
        "keywords": ["pos", "cajero", "productividad", "caja", "ventas", "tendencia"],
        "module_id": "productivity",
        "label": "Ir a Productividad POS",
        "steps": (
            "1. Abre 'Productividad POS' para ver el impacto macro y micro de horas extra y ausentismo sobre la masa salarial, desglosado por sucursal y trabajador."
        ),
    },
    {
        "keywords": ["alerta", "whatsapp", "correo", "notificacion", "recordatorio"],
        "module_id": "alerts",
        "label": "Ir a Alertas & WhatsApp",
        "steps": (
            "1. Abre 'Alertas & WhatsApp' para revisar alertas de solicitudes, libretas sanitarias, ART, cambios salariales para recalcular Mercado Pago y recordatorios de fechas SAC en enero.\n"
            "2. Puedes crear comunicados manuales para todos, un empleado o un destinatario específico, y enviar el resumen por correo."
        ),
    },
    {
        "keywords": ["configuracion", "configurar", "privacidad", "oscuro", "claro", "envio automatico", "correo admin", "parametros", "dotacion minima", "calidad de datos", "guia", "tour"],
        "module_id": "open_settings",
        "label": "Abrir Configuración",
        "steps": (
            "1. Haz clic en el botón 'Configuración' (ícono de engranaje) en la esquina superior derecha.\n"
            "2. Cuenta & Tema: cambia Modo Oscuro/Claro, activa Modo Privacidad, relanza la Guía Interactiva (burbujas) o cierra sesión.\n"
            "3. Notificaciones: agrega o quita correos de administradores (Azure SQL) y envía un correo de prueba.\n"
            "4. Envío Automático de Horarios: configura día (ej. Viernes), hora Argentina (ej. 16:00) y formato adjunto (Excel, PDF o Ambos; consolidado para admins incluyendo Feriados y Vacaciones de la semana, y fila resaltada en amarillo para cada empleado).\n"
            "5. Alerta MP (Mercado Pago): configura día(s), hora Argentina, envío por Correo y WhatsApp y destinatarios para recordar la carga diaria de ahorro en Mercado Pago, dejando trazabilidad en Auditoría.\n"
            "6. Sucursales & Parámetros AR: ajusta horarios, mínimos por área, cargas sociales, tope de anticipos y revisa Calidad de Datos."
        ),
    },
    {
        "keywords": ["auditoria", "quien entro", "registro", "historial"],
        "module_id": "audit",
        "label": "Ir a Auditoría",
        "steps": (
            "1. Abre 'Auditoría' en el menú lateral para ver el historial guardado en Azure SQL con fecha y hora exacta (DD/MM/YYYY HH:MM:SS), usuario y cada acción confirmada en la plataforma."
        ),
    },
]


def _lookup_platform_guide(topic: str) -> dict[str, Any]:
    q = norm(topic)
    matches = []
    for entry in PLATFORM_MANUAL:
        if any(k in q for k in entry["keywords"]):
            matches.append(entry)
    if not matches:
        matches = PLATFORM_MANUAL[:3]
    links = []
    for m in matches[:3]:
        links.append({"label": m["label"], "module_id": m["module_id"]})
        if m.get("url"):
            links.append({"label": m.get("url_label", m["url"]), "url": m["url"]})
    return {
        "guides": [{"seccion": m["label"], "pasos": m["steps"]} for m in matches[:3]],
        "navigation_links": links,
    }


_SUPERVISOR_FORBIDDEN_SQL = re.compile(
    r"\b(mensual_ars|semanal_ars|salario_recibo_ars|salario_informal_ars|costo_total_mensual_ars|"
    r"situacion_registral|valor_hora_base|valor_hora_extra|costo_total_ars|costo_perdido_ars|"
    r"monto_ars|saldo_pendiente_ars|anticipos|plus_vacacional_ars)\b",
    re.IGNORECASE,
)


def _run_in_memory_readonly_sql(sql_query: str, user_role: str) -> dict[str, Any]:
    from datetime import timedelta
    from app.config import DIAS_SEMANA
    from app.lct import feriados_argentina, hoy_ar

    q = sql_query.strip().rstrip(";").strip()
    if not q or ";" in q or not re.match(r"^(SELECT|WITH)\b", q, re.IGNORECASE) or _FORBIDDEN_SQL.search(q):
        raise ValueError("Solo se permiten consultas SELECT de solo lectura.")
    is_supervisor = user_role == "Supervisor de Área"
    if is_supervisor and _SUPERVISOR_FORBIDDEN_SQL.search(q):
        raise ValueError(
            "Acceso denegado: Supervisor de Área no puede consultar columnas salariales, de registración ni anticipos."
        )

    conn = sqlite3.connect(":memory:")
    cur = conn.cursor()

    # 1. empleados (legajo completo 360°)
    cur.execute(
        """CREATE TABLE empleados (
            id TEXT PRIMARY KEY, nombre TEXT, dni TEXT, cuil TEXT, fecha_nacimiento TEXT, edad INTEGER,
            email TEXT, celular TEXT, telefono_fijo TEXT, domicilio TEXT, contacto_emergencia TEXT,
            razon_social TEXT, local TEXT, unidad_negocio TEXT, rol TEXT, puesto_ficha TEXT, letra_balanza TEXT,
            estado_laboral TEXT, estado_validacion TEXT, fecha_ingreso TEXT, antiguedad_anios INTEGER,
            dias_vacaciones_lct INTEGER, art_aseguradora TEXT, ultima_confirmacion_domicilio TEXT,
            situacion_registral TEXT, modalidad_contratacion TEXT,
            mensual_ars REAL, semanal_ars REAL, salario_recibo_ars REAL, salario_informal_ars REAL,
            costo_total_mensual_ars REAL, jornada_horaria TEXT, dias_laborables TEXT, franco_fijo TEXT,
            experiencia_previa TEXT, actividades_responsabilidades TEXT, sugerencias_trabajador TEXT,
            observaciones_pdf TEXT, vacaciones_2027 TEXT
        )"""
    )
    all_emps = rrhh.get_all_employees()
    emp_hourly_map: dict[str, float] = {}
    labor_params = rrhh.get_labor_params_settings()
    horas_base_mes = float(labor_params.get("horas_mensuales_base") or 200.0)

    for e in all_emps:
        mensual = float(e.get("mensual_ars") or 0.0)
        emp_hourly_map[e["id"]] = round(mensual / horas_base_mes, 2) if mensual > 0 and horas_base_mes > 0 else 0.0
        acts = e.get("actividades_responsabilidades")
        acts_txt = " | ".join(acts) if isinstance(acts, list) else str(acts or "")
        costo_tot = (e.get("costo_laboral") or {}).get("costo_total_mensual")
        cur.execute(
            "INSERT INTO empleados VALUES (" + ",".join(["?"] * 39) + ")",
            (
                e["id"], e.get("nombre", ""), e.get("dni", ""), e.get("cuil", ""),
                e.get("fecha_nacimiento", ""), e.get("edad"),
                e.get("email", ""), e.get("celular", ""), e.get("telefono_fijo", ""),
                e.get("domicilio", ""), e.get("contacto_emergencia", ""),
                e.get("razon_social", ""), e.get("local", ""), e.get("unidad_negocio", ""),
                e.get("rol", ""), e.get("puesto_ficha", ""), e.get("letra_balanza", ""),
                e.get("estado_laboral", "Activo"), e.get("estado_validacion", "Validado"),
                e.get("fecha_ingreso", ""), e.get("antiguedad_anios"), e.get("dias_vacaciones_lct"),
                e.get("art_aseguradora", ""), e.get("ultima_confirmacion_domicilio", ""),
                "Restringido" if is_supervisor else e.get("situacion_registral", "Pendiente de confirmar"),
                e.get("modalidad_contratacion", ""),
                None if is_supervisor else e.get("mensual_ars"),
                None if is_supervisor else e.get("semanal_ars"),
                None if is_supervisor else e.get("salario_recibo_ars"),
                None if is_supervisor else e.get("salario_informal_ars"),
                None if is_supervisor else costo_tot,
                e.get("jornada_horaria", ""), e.get("dias_laborables", ""), e.get("franco_fijo", ""),
                e.get("experiencia_previa", ""), acts_txt, e.get("sugerencias_trabajador", ""),
                e.get("observaciones_pdf", ""), e.get("vacaciones_2027", ""),
            ),
        )

    # 2. reglas_sucursales (horarios y dotación mínima por Sucursal × Área)
    cur.execute(
        """CREATE TABLE reglas_sucursales (
            local TEXT, razon_social TEXT, apertura_lun_sab TEXT, cierre_lun_sab TEXT,
            domingo_inicio TEXT, domingo_fin TEXT, domingo_horas REAL, area TEXT, minimo_requerido INTEGER
        )"""
    )
    for loc_name, rule in rrhh.get_branch_rules_settings().items():
        for area_name, min_req in (rule.get("minimos_area") or {}).items():
            cur.execute(
                "INSERT INTO reglas_sucursales VALUES (?,?,?,?,?,?,?,?,?)",
                (
                    loc_name, rule.get("razon_social", ""), rule.get("apertura_lun_sab", ""),
                    rule.get("cierre_lun_sab", ""), rule.get("domingo_inicio", ""), rule.get("domingo_fin", ""),
                    float(rule.get("domingo_horas") or 6.0), area_name, int(min_req),
                ),
            )

    # 3. horarios_semana (próximos 7 días efectivos desde hoy AR)
    hoy = hoy_ar()
    fechas_7 = [hoy + timedelta(days=i) for i in range(7)]
    feriados = feriados_argentina(hoy.year)
    if fechas_7[-1].year != hoy.year:
        feriados.update(feriados_argentina(fechas_7[-1].year))

    cur.execute(
        """CREATE TABLE horarios_semana (
            employee_id TEXT, nombre TEXT, local TEXT, unidad_negocio TEXT,
            fecha TEXT, dia_semana TEXT, turno TEXT, tipo TEXT, reemplazo_por TEXT, es_feriado INTEGER
        )"""
    )
    for e in all_emps:
        if (e.get("estado_laboral") or "Activo") == "Desvinculado":
            continue
        for d in fechas_7:
            eff = rrhh._turno_efectivo(e, d)
            cur.execute(
                "INSERT INTO horarios_semana VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    e["id"], e["nombre"], e["local"], e["unidad_negocio"],
                    d.isoformat(), DIAS_SEMANA[d.weekday()], eff["turno"], eff["tipo"],
                    eff.get("reemplazo_por", ""), 1 if d.isoformat() in feriados else 0,
                ),
            )

    # 4. reemplazos_turnos, traslados_temporales y vencimientos_sede
    cur.execute("CREATE TABLE reemplazos_turnos (fecha TEXT, employee_id TEXT, turno TEXT, reemplazo_por TEXT)")
    for key, rep in (rrhh.store.data.get("replacements") or {}).items():
        if "|" in key:
            f_iso, eid = key.split("|", 1)
            cur.execute(
                "INSERT INTO reemplazos_turnos VALUES (?,?,?,?)",
                (f_iso, eid, rep.get("turno", ""), rep.get("reemplazo_por", "")),
            )

    cur.execute(
        "CREATE TABLE traslados_temporales (fecha TEXT, employee_id TEXT, destino TEXT, seguro_revisado INTEGER, riesgo_revisado INTEGER)"
    )
    for key, tr in (rrhh.store.data.get("planner_transfers") or {}).items():
        if "|" in key:
            f_iso, eid = key.split("|", 1)
            cur.execute(
                "INSERT INTO traslados_temporales VALUES (?,?,?,?,?)",
                (f_iso, eid, tr.get("destino", ""), 1 if tr.get("seguro_revisado") else 0, 1 if tr.get("riesgo_revisado") else 0),
            )

    cur.execute(
        "CREATE TABLE vencimientos_sede (id TEXT, local TEXT, control TEXT, fecha_vencimiento TEXT, observacion TEXT)"
    )
    for item in rrhh.store.data.get("site_expirations") or []:
        cur.execute(
            "INSERT INTO vencimientos_sede VALUES (?,?,?,?,?)",
            (
                item.get("id", ""),
                item.get("local", ""),
                item.get("control", ""),
                item.get("fecha_vencimiento", ""),
                item.get("observacion", ""),
            ),
        )

    # 5. vacaciones_solicitudes
    cur.execute(
        """CREATE TABLE vacaciones_solicitudes (
            id TEXT, employee_id TEXT, nombre TEXT, local TEXT, tipo TEXT,
            inicio TEXT, fin TEXT, dias INTEGER, estado TEXT, motivo TEXT, plus_vacacional_ars REAL
        )"""
    )
    emp_by_id = {e["id"]: e for e in all_emps}
    for v in rrhh.store.data.get("vacations") or []:
        ee = emp_by_id.get(v.get("employee_id", ""), {})
        cur.execute(
            "INSERT INTO vacaciones_solicitudes VALUES (?,?,?,?,?,?,?,?,?,?,?)",
            (
                v.get("id", ""), v.get("employee_id", ""), v.get("nombre") or ee.get("nombre", ""),
                v.get("local") or ee.get("local", ""), v.get("tipo", ""), v.get("inicio", ""),
                v.get("fin", ""), int(v.get("dias") or 0), v.get("estado", ""), v.get("motivo", ""),
                None if is_supervisor else v.get("plus_vacacional_estimado"),
            ),
        )

    # 6. anticipos
    cur.execute(
        """CREATE TABLE anticipos (
            id TEXT, employee_id TEXT, nombre TEXT, local TEXT, fecha TEXT,
            monto_ars REAL, cuotas INTEGER, saldo_pendiente_ars REAL, estado TEXT, motivo TEXT
        )"""
    )
    if not is_supervisor:
        for a in rrhh.store.data.get("advances") or []:
            ee = emp_by_id.get(a.get("employee_id", ""), {})
            cur.execute(
                "INSERT INTO anticipos VALUES (?,?,?,?,?,?,?,?,?,?)",
                (
                    a.get("id", ""), a.get("employee_id", ""), a.get("nombre") or ee.get("nombre", ""),
                    a.get("local") or ee.get("local", ""), a.get("fecha", ""),
                    float(a.get("monto") or 0.0), int(a.get("cuotas") or 1),
                    float(a.get("saldo_pendiente") or 0.0), a.get("estado", ""), a.get("motivo", ""),
                ),
            )

    # 7. solicitudes_empleados (portal /solicitar)
    cur.execute(
        """CREATE TABLE solicitudes_empleados (
            id TEXT, employee_id TEXT, nombre TEXT, local TEXT, tipo TEXT,
            fecha_inicio TEXT, fecha_fin TEXT, estado TEXT, motivo TEXT, creado_en TEXT
        )"""
    )
    for req in rrhh.store.data.get("employee_requests") or []:
        cur.execute(
            "INSERT INTO solicitudes_empleados VALUES (?,?,?,?,?,?,?,?,?,?)",
            (
                req.get("id", ""), req.get("employee_id", ""), req.get("nombre", ""),
                req.get("local", ""), req.get("tipo", ""), req.get("fecha_inicio", ""),
                req.get("fecha_fin", ""), req.get("estado", ""), req.get("motivo", ""),
                req.get("creado_en", ""),
            ),
        )

    # 8. parametros_laborales
    cur.execute("CREATE TABLE parametros_laborales (clave TEXT PRIMARY KEY, valor REAL)")
    for k, val in labor_params.items():
        try:
            cur.execute("INSERT INTO parametros_laborales VALUES (?,?)", (str(k), float(val)))
        except Exception:
            pass

    # 9-14. Tablas persistentes de Azure SQL / SQLite
    cur.execute(
        """CREATE TABLE libretas_sanitarias (
            employee_id TEXT, nombre TEXT, razon_social TEXT, local TEXT, unidad_negocio TEXT,
            fecha_emision TEXT, fecha_vencimiento TEXT, dias_restantes INTEGER, estado_vigencia TEXT
        )"""
    )
    cur.execute(
        """CREATE TABLE ausentismo_eventos (
            id INTEGER, employee_id TEXT, nombre TEXT, razon_social TEXT, local TEXT, unidad_negocio TEXT,
            tipo TEXT, mes TEXT, dias INTEGER, horas_estimadas REAL, costo_perdido_ars REAL
        )"""
    )
    cur.execute(
        """CREATE TABLE horas_extra (
            id INTEGER, employee_id TEXT, nombre TEXT, razon_social TEXT, local TEXT, unidad_negocio TEXT,
            fecha TEXT, mes TEXT, horas REAL, recargo_pct INTEGER, valor_hora_base REAL,
            valor_hora_extra REAL, costo_total_ars REAL, justificacion TEXT, estado TEXT
        )"""
    )
    cur.execute(
        """CREATE TABLE controles_documentales (
            employee_id TEXT, categoria_key TEXT, categoria TEXT, requerida INTEGER,
            fecha_emision TEXT, fecha_vencimiento TEXT, clases TEXT
        )"""
    )
    cur.execute(
        """CREATE TABLE legajo_documentos (
            id TEXT, employee_id TEXT, categoria TEXT, nombre_archivo TEXT,
            fecha_vencimiento TEXT, subido_por TEXT, fecha_subida TEXT
        )"""
    )
    cur.execute(
        """CREATE TABLE legajo_uniformes (
            id INTEGER, employee_id TEXT, fecha TEXT, tipo_epp TEXT, cantidad INTEGER, registrado_por TEXT
        )"""
    )
    cur.execute(
        """CREATE TABLE legajo_eventos (
            id INTEGER, employee_id TEXT, clase_evento TEXT, fecha TEXT,
            detalle TEXT, es_sancion INTEGER, registrado_por TEXT
        )"""
    )
    cur.execute(
        """CREATE TABLE actividad_auditoria (
            id INTEGER, fecha_hora TEXT, usuario TEXT, seccion TEXT, accion TEXT, detalle TEXT
        )"""
    )

    try:
        from datetime import date as _date
        from app.database import (
            ActividadAuditoriaSQL,
            AusentismoEventoSQL,
            ControlDocumentoSQL,
            HoraExtraSQL,
            LegajoDocumentoSQL,
            LegajoEventoSQL,
            LegajoUniformeSQL,
            LibretaSanitariaSQL,
            SessionLocal,
        )

        db = SessionLocal()
        try:
            q_lib_ag = db.query(LibretaSanitariaSQL)
            lib_ag_rows = (
                q_lib_ag.filter(LibretaSanitariaSQL.es_simulacion == 0).all()
                if q_lib_ag.filter(LibretaSanitariaSQL.es_simulacion == 0).count() > 0
                else q_lib_ag.all()
            )
            for lib in lib_ag_rows:
                d_rest = (_date.fromisoformat(lib.fecha_vencimiento) - hoy).days if lib.fecha_vencimiento else None
                est_vig = (
                    "Vencida" if (d_rest is not None and d_rest < 0)
                    else "Por vencer" if (d_rest is not None and d_rest <= 30)
                    else "Sin vencimiento informado" if d_rest is None else "Vigente"
                )
                cur.execute(
                    "INSERT INTO libretas_sanitarias VALUES (?,?,?,?,?,?,?,?,?)",
                    (
                        lib.employee_id, lib.nombre, lib.razon_social, lib.local, lib.unidad_negocio,
                        lib.fecha_emision, lib.fecha_vencimiento, d_rest, est_vig,
                    ),
                )
            for aus in db.query(AusentismoEventoSQL).all():
                vh = emp_hourly_map.get(aus.employee_id, 0.0)
                costo_p = None if is_supervisor else round(float(aus.horas_estimadas or 0.0) * vh, 2)
                cur.execute(
                    "INSERT INTO ausentismo_eventos VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        aus.id, aus.employee_id, aus.nombre, aus.razon_social, aus.local, aus.unidad_negocio,
                        aus.tipo, aus.mes, aus.dias, aus.horas_estimadas, costo_p,
                    ),
                )
            for hx in db.query(HoraExtraSQL).all():
                cur.execute(
                    "INSERT INTO horas_extra VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (
                        hx.id, hx.employee_id, hx.nombre, hx.razon_social, hx.local, hx.unidad_negocio,
                        hx.fecha, hx.mes, hx.horas, hx.recargo_pct,
                        None if is_supervisor else hx.valor_hora_base,
                        None if is_supervisor else hx.valor_hora_extra,
                        None if is_supervisor else hx.costo_total_ars,
                        hx.justificacion, hx.estado,
                    ),
                )
            for ctrl in db.query(ControlDocumentoSQL).all():
                cur.execute(
                    "INSERT INTO controles_documentales VALUES (?,?,?,?,?,?,?)",
                    (
                        ctrl.employee_id, ctrl.categoria_key, ctrl.categoria, ctrl.requerida,
                        ctrl.fecha_emision or "", ctrl.fecha_vencimiento or "", ctrl.clases or "",
                    ),
                )
            for doc in db.query(LegajoDocumentoSQL).all():
                if doc.blob_path.startswith("local-only/"):
                    continue
                cur.execute(
                    "INSERT INTO legajo_documentos VALUES (?,?,?,?,?,?,?)",
                    (
                        doc.id, doc.employee_id, doc.categoria, doc.nombre_archivo,
                        doc.fecha_vencimiento or "", doc.subido_por,
                        doc.fecha_subida.isoformat() if doc.fecha_subida else "",
                    ),
                )
            for uni in db.query(LegajoUniformeSQL).all():
                cur.execute(
                    "INSERT INTO legajo_uniformes VALUES (?,?,?,?,?,?)",
                    (uni.id, uni.employee_id, uni.fecha, uni.tipo_epp, uni.cantidad, uni.registrado_por),
                )
            for ev in db.query(LegajoEventoSQL).all():
                cur.execute(
                    "INSERT INTO legajo_eventos VALUES (?,?,?,?,?,?,?)",
                    (ev.id, ev.employee_id, ev.clase_evento, ev.fecha, ev.detalle, ev.es_sancion, ev.registrado_por),
                )
            for aud in db.query(ActividadAuditoriaSQL).order_by(ActividadAuditoriaSQL.id.desc()).limit(200).all():
                cur.execute(
                    "INSERT INTO actividad_auditoria VALUES (?,?,?,?,?,?)",
                    (aud.id, aud.fecha_hora, aud.usuario, aud.seccion, aud.accion, aud.detalle),
                )
        finally:
            db.close()
    except Exception:
        pass

    cur.execute(q)
    cols = [d[0] for d in cur.description] if cur.description else []
    rows = [dict(zip(cols, r)) for r in cur.fetchmany(120)]
    conn.close()
    return {"sql": q, "columns": cols, "row_count": len(rows), "rows": rows}


def _query_foundry_direct(prompt: str, user_role: str, active_filters: dict[str, Any] | None = None) -> dict[str, Any]:
    from openai import AzureOpenAI
    from app.lct import hoy_ar
    from app.routers import productivity

    client = AzureOpenAI(
        azure_endpoint=FOUNDRY_ENDPOINT,
        api_key=FOUNDRY_API_KEY,
        api_version=FOUNDRY_API_VERSION,
    )
    sql_schema_desc = (
        "Ejecuta un SELECT de solo lectura con JOINs sobre las 14 tablas relacionales de la plataforma "
        "(todas vinculadas por employee_id -> empleados.id y local -> reglas_sucursales.local): "
        "1) empleados(id, nombre, dni, cuil, fecha_nacimiento, edad, email, celular, telefono_fijo, domicilio, contacto_emergencia, razon_social, local, unidad_negocio, rol, puesto_ficha, letra_balanza, estado_laboral, estado_validacion, fecha_ingreso, antiguedad_anios, dias_vacaciones_lct, art_aseguradora, ultima_confirmacion_domicilio, situacion_registral, modalidad_contratacion, mensual_ars, semanal_ars, salario_recibo_ars, salario_informal_ars, costo_total_mensual_ars, jornada_horaria, dias_laborables, franco_fijo, experiencia_previa, actividades_responsabilidades, sugerencias_trabajador, observaciones_pdf, vacaciones_2027); "
        "2) reglas_sucursales(local, razon_social, apertura_lun_sab, cierre_lun_sab, domingo_inicio, domingo_fin, domingo_horas, area, minimo_requerido); "
        "3) horarios_semana(employee_id, nombre, local, unidad_negocio, fecha, dia_semana, turno, tipo, reemplazo_por, es_feriado); "
        "4) reemplazos_turnos(fecha, employee_id, turno, reemplazo_por), traslados_temporales(fecha, employee_id, destino, seguro_revisado, riesgo_revisado) y vencimientos_sede(id, local, control, fecha_vencimiento, observacion); "
        "5) ausentismo_eventos(id, employee_id, nombre, razon_social, local, unidad_negocio, tipo, mes, dias, horas_estimadas, costo_perdido_ars); "
        "6) horas_extra(id, employee_id, nombre, razon_social, local, unidad_negocio, fecha, mes, horas, recargo_pct, valor_hora_base, valor_hora_extra, costo_total_ars, justificacion, estado); "
        "7) vacaciones_solicitudes(id, employee_id, nombre, local, tipo, inicio, fin, dias, estado, motivo, plus_vacacional_ars); "
        "8) anticipos(id, employee_id, nombre, local, fecha, monto_ars, cuotas, saldo_pendiente_ars, estado, motivo); "
        "9) solicitudes_empleados(id, employee_id, nombre, local, tipo, fecha_inicio, fecha_fin, estado, motivo, creado_en); "
        "10) libretas_sanitarias(employee_id, nombre, razon_social, local, unidad_negocio, fecha_emision, fecha_vencimiento, dias_restantes, estado_vigencia); "
        "11) controles_documentales(employee_id, categoria_key, categoria, requerida, fecha_emision, fecha_vencimiento, clases) y legajo_documentos(id, employee_id, categoria, nombre_archivo, fecha_vencimiento, subido_por, fecha_subida); "
        "12) legajo_uniformes(id, employee_id, fecha, tipo_epp, cantidad, registrado_por); "
        "13) legajo_eventos(id, employee_id, clase_evento, fecha, detalle, es_sancion, registrado_por); "
        "14) parametros_laborales(clave, valor) y actividad_auditoria(id, fecha_hora, usuario, seccion, accion, detalle)."
    )
    tools = [
        {
            "type": "function",
            "function": {
                "name": "run_readonly_sql",
                "description": sql_schema_desc,
                "parameters": {
                    "type": "object",
                    "properties": {"sql_query": {"type": "string"}},
                    "required": ["sql_query"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_productivity_and_costs",
                "description": "Obtiene el resumen macro y micro de productividad: costo en ARS de horas perdidas por ausentismo, gasto en horas extras (50%/100%), tendencia mensual y detalle por sucursal.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "razon_social": {"type": "string", "description": "Misión | Il Comendatori"},
                        "local": {"type": "string", "description": "Entrada | Ruta 26 | Colectora | Savio"},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_schedule_and_coverage",
                "description": "Consulta la grilla de turnos y la cobertura real vs. dotación mínima configurada por sucursal y área para una fecha de inicio.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "start_date": {"type": "string", "description": "Fecha YYYY-MM-DD (opcional, default hoy)"},
                        "days": {"type": "integer", "description": "Cantidad de días (1 a 14, default 7)"},
                        "razon_social": {"type": "string"},
                        "local": {"type": "string"},
                    },
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "render_visual_report",
                "description": "Genera tarjetas KPI interactivas y/o un gráfico de barras dentro del chat para mostrar visualmente resultados de costos, salarios, dotación por sucursal o unidad de negocio.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "title": {"type": "string", "description": "Título del gráfico o panel visual"},
                        "cards": {
                            "type": "array",
                            "description": "Tarjetas KPI resumidas (máx 4)",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "label": {"type": "string"},
                                    "value": {"type": "string"},
                                    "subtitle": {"type": "string"},
                                },
                                "required": ["label", "value"],
                            },
                        },
                        "chart_data": {
                            "type": "array",
                            "description": "Datos para gráfico de barras interactivo",
                            "items": {
                                "type": "object",
                                "properties": {
                                    "name": {"type": "string"},
                                    "value": {"type": "number"},
                                },
                                "required": ["name", "value"],
                            },
                        },
                        "value_label": {"type": "string", "description": "Nombre de la métrica (ej. Empleados o ARS)"},
                    },
                    "required": ["title"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "get_platform_guide",
                "description": (
                    "Manual interactivo de la plataforma El Luchador RRHH. Úsala SIEMPRE que el usuario pregunte "
                    "cómo hacer un proceso en la web (subir documentos, asignar turnos, despedir/contratar, horas extra, "
                    "configurar envío automático, auditoría, /solicitar, etc.) para darle los pasos exactos y botones de acceso directo."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "topic": {
                            "type": "string",
                            "description": "Tema o proceso que el usuario quiere aprender a hacer (ej. 'despedir empleado', 'subir libreta', 'horas extra', 'envio automatico').",
                        }
                    },
                    "required": ["topic"],
                },
            },
        },
        *[
            {
                "type": "function",
                "function": {
                    "name": t["name"],
                    "description": t["description"],
                    "parameters": t["parameters"],
                },
            }
            for t in AGENT_TOOLS
            if t["name"] != "run_readonly_sql"
        ],
    ]
    messages: list[dict[str, Any]] = [
        {
            "role": "system",
            "content": (
                "Eres Lucha, el asistente inteligente de CONSULTA de RRHH de El Luchador. Responde en español de forma clara, cercana y ejecutiva.\n"
                "REGLAS ESTRICTAS DE ROBUSTEZ (NUNCA ROMPER):\n"
                "1. SOLO LECTURA: Solo puedes consultar, analizar y graficar datos. NO puedes enviar correos, enviar WhatsApp, resolver alertas, aprobar/rechazar solicitudes ni modificar legajos o turnos. "
                "NUNCA ofrezcas hacer esas acciones ni preguntes '¿quieres que envíe recordatorios o gestione la alerta?'. Si el usuario pide ejecutar una acción, indícale amablemente en qué pestaña de la plataforma hacerlo (Alertas & WhatsApp, Solicitudes, Legajos Digitales o Turnos & Feriados).\n"
                "2. CERO DATOS FICTICIOS: Usa ÚNICAMENTE los datos reales devueltos por las herramientas. Si un dato figura como 'Sin registrar' o vacío, dilo explícitamente y nunca inventes cifras, nombres ni fechas.\n"
                "3. CERO CÁLCULOS MENTALES: Nunca sumes, promedies ni calcules totales por tu cuenta. Toda suma, conteo, promedio o porcentaje DEBE calcularse mediante SQL (SUM, COUNT, AVG, ROUND en run_readonly_sql) o leerse directamente del resultado de get_rrhh_kpis.\n"
                "4. VISUALIZACIÓN: Cuando respondas comparaciones numéricas de costos, salarios, sucursales o dotación, invoca render_visual_report usando exactamente los valores calculados por las herramientas.\n"
                "5. MANUAL INTERACTIVO: También eres el manual oficial de la plataforma. Si el usuario pregunta cómo realizar cualquier proceso o dónde encontrar una función, invoca get_platform_guide para explicarle paso a paso y entregarle el enlace/botón directo a la pestaña.\n"
                "6. RELACIONES 360°: Tienes acceso SQL de solo lectura a TODAS las tablas de la plataforma conectadas por employee_id y local. Usa JOINs cuando el usuario cruce conceptos (ej. empleados con libreta vencida y ausentismo, o horas extras vs. anticipos, o cobertura vs. mínimos).\n"
                f"Fecha actual en Argentina: {hoy_ar().isoformat()} | Rol del usuario: {user_role} | Filtros activos en pantalla: {json.dumps(active_filters or {}, ensure_ascii=False)}"
            ),
        },
        {"role": "user", "content": prompt},
    ]
    executed_sql = None
    visual_payload = None
    nav_links: list[dict[str, Any]] = []
    used_tools: list[str] = []
    for _ in range(8):
        resp = client.chat.completions.create(
            model=FOUNDRY_DEPLOYMENT,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.1,
        )
        msg = resp.choices[0].message
        if not msg.tool_calls:
            return {
                "answer": msg.content or "Sin respuesta.",
                "tools_used": list(dict.fromkeys(used_tools)),
                "sql_ejecutado": executed_sql,
                "visual": visual_payload,
                "navigation_links": nav_links,
                "mode": "microsoft_foundry",
                "model": FOUNDRY_DEPLOYMENT,
                "ready_for_llm": True,
            }
        messages.append(msg.model_dump())
        for tc in msg.tool_calls:
            fname = tc.function.name
            used_tools.append(fname)
            args = json.loads(tc.function.arguments or "{}")
            try:
                if fname == "get_platform_guide":
                    guide = _lookup_platform_guide(args.get("topic", ""))
                    for lnk in guide.get("navigation_links", []):
                        if lnk not in nav_links:
                            nav_links.append(lnk)
                    res = guide
                elif fname == "render_visual_report":
                    visual_payload = {
                        "title": args.get("title", "Resumen Visual"),
                        "cards": args.get("cards", []),
                        "chart_data": args.get("chart_data", []),
                        "value_label": args.get("value_label", "Valor"),
                    }
                    res = {"status": "ok", "rendered": True}
                elif fname == "run_readonly_sql":
                    res = _run_in_memory_readonly_sql(args.get("sql_query", ""), user_role=user_role)
                    executed_sql = res["sql"]
                elif fname == "get_productivity_and_costs":
                    res = productivity.get_productivity_summary(
                        razon_social=args.get("razon_social"),
                        local=args.get("local"),
                    )
                elif fname == "get_schedule_and_coverage":
                    sched = rrhh.get_schedule(
                        start_date=args.get("start_date"),
                        days=int(args.get("days") or 7),
                        razon_social=args.get("razon_social"),
                        local=args.get("local"),
                    )
                    res = {
                        "start_date": sched["start_date"],
                        "cobertura": sched["cobertura"],
                        "total_empleados": len(sched["matrix"]),
                        "muestra_turnos": sched["matrix"][:25],
                    }
                elif fname == "get_rrhh_kpis":
                    res = rrhh.get_kpis(
                        razon_social=args.get("razon_social"),
                        local=args.get("local"),
                        unidad=args.get("unidad"),
                        situacion_registral=args.get("situacion_registral"),
                    )
                elif fname == "search_employees":
                    res = rrhh.list_employees(
                        search=args.get("search"),
                        local=args.get("local"),
                        unidad=args.get("unidad"),
                        situacion_registral=args.get("situacion_registral"),
                    )
                elif fname == "get_pending_alerts":
                    res = rrhh.list_alerts(local=args.get("local"))
                elif fname == "get_vacation_balances":
                    v = rrhh.list_vacations(local=args.get("local"))
                    res = {"solicitudes": v["solicitudes"][:15], "saldos": v["saldos"][:20]}
                else:
                    res = {"error": f"Herramienta desconocida: {fname}"}
            except Exception as exc:
                res = {"error": str(exc)}
            messages.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(res, ensure_ascii=False)})
    return {"answer": "Límite de consultas alcanzado.", "tools_used": list(dict.fromkeys(used_tools)), "sql_ejecutado": executed_sql, "ready_for_llm": True}

AGENT_TOOLS = [
    {
        "name": "run_readonly_sql",
        "description": "Ejecuta consultas SQL de solo lectura (SELECT) sobre la tabla de empleados para responder preguntas abiertas de dotación, roles, horarios y sueldos.",
        "parameters": {
            "type": "object",
            "properties": {"sql_query": {"type": "string"}},
            "required": ["sql_query"],
        },
    },
    {
        "name": "get_rrhh_kpis",
        "description": "Obtiene KPIs consolidados de RRHH (headcount, masa salarial, costo laboral, SAC, alertas) con filtros opcionales por razón social, sucursal o unidad.",
        "parameters": {
            "type": "object",
            "properties": {
                "razon_social": {"type": "string", "description": "Misión | Il Comendatori"},
                "local": {"type": "string", "description": "Entrada | Ruta 26 | Colectora | Savio"},
                "unidad": {"type": "string", "description": "Carnicería, Verdulería, Cajas / Facturación, etc."},
                "situacion_registral": {
                    "type": "string",
                    "description": "Formal (En blanco) | Informal (En negro) | Mixto (Recibo + Adicional) | Pendiente de confirmar",
                },
            },
        },
    },
    {
        "name": "search_employees",
        "description": "Busca empleados en el legajo digital por nombre, DNI, rol, sucursal o unidad de negocio.",
        "parameters": {
            "type": "object",
            "properties": {
                "search": {"type": "string"},
                "local": {"type": "string"},
                "unidad": {"type": "string"},
            },
        },
    },
    {
        "name": "get_pending_alerts",
        "description": "Lista alertas activas de RRHH (vacaciones pendientes, anticipos >30%, cobertura ART, domicilios).",
        "parameters": {
            "type": "object",
            "properties": {
                "local": {"type": "string"},
            },
        },
    },
    {
        "name": "get_vacation_balances",
        "description": "Consulta días de vacaciones LCT (Ley 20.744), días tomados, saldos disponibles y plus vacacional estimado.",
        "parameters": {
            "type": "object",
            "properties": {
                "local": {"type": "string"},
            },
        },
    },
]


@router.get("/status")
def get_agent_status():
    """Devuelve si Lucha está activa, en período de prueba o bloqueada por vencimiento."""
    return get_lucha_license_status()


@router.get("/manifest")
def get_agent_manifest():
    """Manifiesto de capacidades para conectar agentes externos (Azure AI Foundry, Copilot Studio, LangGraph, MCP)."""
    return {
        "agent_platform": "El Luchador RRHH Agent Gateway",
        "version": "1.0.0",
        "protocol": "REST + JSON Tool Calling (MCP-compatible schema)",
        "data_source": rrhh.repo.source_name,
        "future_target": "Microsoft Fabric Lakehouse / SQL Endpoint",
        "endpoints": {
            "manifest": "/api/v1/agents/manifest",
            "tools": "/api/v1/agents/tools",
            "execute_tool": "/api/v1/agents/tools/execute",
            "context": "/api/v1/agents/context",
            "query": "/api/v1/agents/query",
        },
        "tools_count": len(AGENT_TOOLS),
    }


@router.get("/tools")
def list_agent_tools():
    return {"tools": AGENT_TOOLS}


@router.get("/context")
def get_agent_context():
    """Snapshot estructurado de contexto para inyectar en el system prompt de un Agente IA."""
    kpis = rrhh.get_kpis()
    alerts = rrhh.list_alerts()
    return {
        "organization": "El Luchador",
        "module": "Recursos Humanos (Etapa 1)",
        "data_source": rrhh.repo.source_name,
        "kpis": kpis,
        "active_alerts_count": alerts["total"],
        "recent_alerts": alerts["items"][:10],
    }


@router.post("/tools/execute")
def execute_agent_tool(payload: AgentToolCallRequest):
    name = payload.tool_name
    args = payload.arguments or {}

    if name == "get_rrhh_kpis":
        result = rrhh.get_kpis(
            razon_social=args.get("razon_social"),
            local=args.get("local"),
            unidad=args.get("unidad"),
        )
    elif name == "search_employees":
        result = rrhh.list_employees(
            search=args.get("search"),
            local=args.get("local"),
            unidad=args.get("unidad"),
        )
    elif name == "get_pending_alerts":
        result = rrhh.list_alerts(local=args.get("local"))
    elif name == "get_vacation_balances":
        result = rrhh.list_vacations(local=args.get("local"))
    else:
        raise HTTPException(status_code=404, detail=f"Herramienta '{name}' no registrada.")

    rrhh.store.add_audit(
        usuario=payload.agent_id,
        rol="Agente IA",
        accion=f"AGENT_TOOL:{name}",
        entidad="AgentGateway",
        detalle=f"Ejecución de herramienta {name} con args={args}",
    )
    return {"tool": name, "status": "ok", "result": result}


@router.post("/query")
def query_agent_gateway(payload: AgentQueryRequest):
    """
    Endpoint de consulta conversacional.
    Valida primero la vigencia de la prueba/licencia de Lucha en backend.
    """
    status = get_lucha_license_status()
    if status["expired"]:
        return {
            "locked": True,
            "answer": LUCHA_LOCKED_MESSAGE,
            "tools_used": [],
            "trial_until": status["trial_until"],
            "ready_for_llm": False,
        }

    if FOUNDRY_ENDPOINT and FOUNDRY_API_KEY:
        res = _query_foundry_direct(payload.prompt, user_role=payload.role, active_filters=payload.filters)
        rrhh.store.add_audit(
            usuario="AgentGateway",
            rol=payload.role,
            accion="AGENT_FOUNDRY_SQL",
            entidad="MicrosoftFoundry",
            detalle=f"Prompt: '{payload.prompt[:70]}' | SQL: {str(res.get('sql_ejecutado') or '')[:80]}",
        )
        return res

    if AGENT_SERVICE_URL:
        try:
            body = json.dumps(
                {
                    "prompt": payload.prompt,
                    "session_id": payload.session_id,
                    "usuario": "Usuario Web",
                    "rol": payload.role,
                }
            ).encode("utf-8")
            req = urllib.request.Request(
                f"{AGENT_SERVICE_URL}/api/agent/chat",
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                agent_res = json.loads(resp.read().decode("utf-8"))
                rrhh.store.add_audit(
                    usuario="AgentGateway",
                    rol=payload.role,
                    accion="AGENT_FOUNDRY_QUERY",
                    entidad="agente-rrhh",
                    detalle=f"Prompt: '{payload.prompt[:80]}' | SQL: {str(agent_res.get('sql_ejecutado') or '')[:80]}",
                )
                return {
                    "answer": agent_res.get("answer", ""),
                    "tools_used": ["run_readonly_sql"] if agent_res.get("sql_ejecutado") else [],
                    "sql_ejecutado": agent_res.get("sql_ejecutado"),
                    "mode": agent_res.get("mode"),
                    "model": agent_res.get("model"),
                    "session_id": agent_res.get("session_id"),
                    "ready_for_llm": True,
                }
        except Exception:
            pass

    q = norm(payload.prompt)
    filters = payload.filters or {}
    local = filters.get("local")
    razon = filters.get("razon_social")

    tools_used: list[str] = []
    data: dict[str, Any] = {}

    if any(k in q for k in ["alerta", "pendiente", "whatsapp", "art", "domicilio"]):
        tools_used.append("get_pending_alerts")
        alerts = rrhh.list_alerts(local=local)
        data = alerts
        answer = (
            f"Hay {alerts['total']} alertas activas"
            + (f" en {local}" if local else " en toda la organización")
            + ". Puedes gestionarlas o enviar notificación WhatsApp desde el Centro de Alertas."
        )
    elif any(k in q for k in ["vacacion", "lct", "licencia", "plus"]):
        tools_used.append("get_vacation_balances")
        vacs = rrhh.list_vacations(local=local)
        data = {"solicitudes_count": len(vacs["solicitudes"]), "saldos_sample": vacs["saldos"][:5]}
        answer = (
            f"Se registran {len(vacs['solicitudes'])} solicitudes de vacaciones/licencias "
            f"y {len(vacs['saldos'])} legajos evaluados bajo la escala LCT (Ley 20.744)."
        )
    elif any(k in q for k in ["masa", "sueldo", "salario", "costo", "aguinaldo", "sac", "kpi", "cuantos"]):
        tools_used.append("get_rrhh_kpis")
        kpis = rrhh.get_kpis(razon_social=razon, local=local)
        data = kpis
        answer = (
            f"Dotación actual: {kpis['headcount']} empleados. "
            f"Masa salarial mensual estimada: ARS {kpis['masa_salarial_mensual']:,.2f} "
            f"(costo laboral presupuestado con tasas disponibles, SAC y plus vacacional (puede excluir ART no informada): ARS {kpis['costo_laboral_mensual']:,.2f}/mes)."
        )
    else:
        tools_used.append("search_employees")
        res = rrhh.list_employees(search=payload.prompt, local=local)
        data = {"total": res["total"], "items": res["items"][:5]}
        if res["total"] > 0:
            names = ", ".join(e["nombre"] for e in res["items"][:5])
            answer = f"Encontré {res['total']} coincidencias en el legajo digital: {names}."
        else:
            tools_used.append("get_rrhh_kpis")
            kpis = rrhh.get_kpis(razon_social=razon, local=local)
            data = kpis
            answer = (
                f"No encontré empleados exactos para '{payload.prompt}'. "
                f"Resumen actual: {kpis['headcount']} empleados activos distribuidos en {len(kpis['por_sucursal'])} sucursales."
            )

    rrhh.store.add_audit(
        usuario="AgentGateway",
        rol=payload.role,
        accion="AGENT_QUERY",
        entidad="AgentGateway",
        detalle=f"Prompt: '{payload.prompt[:80]}' | Tools: {', '.join(tools_used)}",
    )
    return {
        "answer": answer,
        "tools_used": tools_used,
        "data": data,
        "ready_for_llm": True,
    }
