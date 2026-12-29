# Ajustes RRHH – observaciones 28/12/2026

Base: main c9e8485. Rama independiente de prueba. No fusionar ni desplegar sin validar con Cecilia y Néstor.

| Hora del mensaje (WhatsApp) | Pantalla | Cambios |
|---|---|---|
| 07:43–07:47 | Resumen ejecutivo – dotación por unidad | Selección múltiple de sucursales dentro de filtros generales; recuento por base principal, desplegable de personas y apertura de legajo. |
| 07:46–07:48 | Cumpleaños | Carga y persistencia de tarjeta PNG/JPG (hasta 1 MB), vista previa. Envío automático aún desactivado; requiere integración y validación de plantilla multimedia de Meta. |
| 07:50–07:54 | Provisiones – vacaciones | Desglose por persona, objetivo, plazo y días de referencia faltantes; no se convierte un dato desconocido en un cero. Pendiente acordar calendario de financiación por fecha de inicio/anticipo y resolver antigüedades. |
| 08:15–08:16 | Provisiones – SAC y cargas sociales | Desglose de bases, tasas, inclusión y faltantes por trabajador/sucursal. No se cambian tasas ni importes para forzar coincidencia con los valores de audio; comparar con planillas y recibos recientes. |
| 08:28–08:29 | Vacaciones y ausentismo | Registro de certificado; revisión desde Planificación → Ausentismo; retorno en hora argentina, plazo operativo de 48 h desde retorno y resolución manual. No es afirmación de obligación legal; confirmar política aplicable. No aplica descuentos automáticos. |
| 08:35–08:36 | Calendario de pagos | Quincenal como 15 y último día del mes (24 pagos/año). Referencia de cada pago = sueldo mensual / 2. Confirmar convención y feriados antes de usar. |
| 08:43–08:49 | Legajos digitales | Clic en tipos de pendientes, lista de personas navegable; filtro de sucursal principal; clic en tarjetas de sucursales. |
| 09:01–09:02 | Número de legajo | Número oficial editable con control de duplicados por razón social; referencia interna AUTO-ID para quien no dispone de número confirmado. Pendiente importar Excel fuente. |
| 11:29–11:31 | Legajo – apercibimientos | Categoría de documento firmado y tipo de evento disciplinario en historial. No se suben datos/documentos de personas reales. |
| 16:04–16:05 | Altas y Bajas – desvinculación | Búsqueda por nombre/ID, sin trabajador preseleccionado. |
| 16:26–16:28 | Planificación – mapa de calor | Selector de una o más sucursales; candidatos del mismo local y área, libres durante franja de déficit. Se abre el flujo de horas extra existente, sujeto a validación y aprobación. No comunica ni promete cobertura automáticamente. |
| 17:00 | Legajo – uniformes | Talle XXXL. |

## Ejecutar exclusivamente en local
PowerShell (en terminal backend, **antes** hasta de levantar el servidor):
```powershell
$env:RRHH_BLOCK_NOTIFICATIONS="1"
# Asegurar SQLite local; no apuntar a SQL de producción.
$env:DATABASE_URL="sqlite:///./data/rrhh_local.db"
.\.venv\Scripts\Activate.ps1
python -m uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
Bloquea el envío real por los adaptadores ACS/Meta y evita iniciar el watcher programado. No abrir enlaces manuales de WhatsApp durante pruebas. No modifica el comportamiento de producción si no se configura la variable.

## Pendientes antes de homologar
- Excel "2026.12 - SAC IL COMMENDATORI v1.xlsx": importar con cotejo de DNI/CUIL, sin modificar IDs operativos; confirmar si las numeraciones oficiales se administran por empleador o globalmente. Las referencias AUTO son internas.
- Validar importes exactos de SAC/cargas con archivos reales y calendario de caja de vacaciones (meta total, fecha de disponibilidad y ahorro acumulado). La lógica existente de vacaciones aún usa el plazo por trabajador y no el calendario exacto de anticipos.
- Verificar acceso administrativo al historial/documentos y al seguimiento de certificados antes de publicar; no adjuntar datos reales en Git.
- Configurar y probar plantilla multimedia de cumpleaños con destinatario de prueba y control de duplicados. No se habilitó el envío real.
- El cálculo de candidatos de refuerzo no prueba elegibilidad definitiva: usar la vista previa y aprobación del motor existente.
