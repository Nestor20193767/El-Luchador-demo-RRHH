# Planificación semanal automática (RRHH)

## Uso local

En **Turnos & Feriados → Planificación automática**, seleccionar una sucursal
y una semana de lunes a domingo. Los mínimos habituales provienen de las reglas
de sucursal existentes; se pueden ajustar por área y día (cero = sin mínimo,
no necesariamente cerrado). Usar mínimos habituales restablece el borrador.

Generar no escribe en la base. Revisar el calendario por persona, cobertura
proyectada, franjas con déficit y advertencias. Exportar el PDF de propuesta
(marcado no confirmado) o guardar. Guardar mantiene los turnos como propuestas;
solo la confirmación explícita los marca confirmados. Los turnos sin asignación
viable nunca se confirman. Volver al calendario para revisar el resultado.

## Datos y alcance

- Usa la misma fuente de empleados y reglas y el mismo motor de cobertura de
  `/api/v1/planner/week`. Los mínimos semanales y los turnos quedan en el estado
  operativo SQL existente (`estado_operativo`, clave `rrhh_runtime`,
  campos `planner_week_requirements` y `planner_assignments`). No introduce
  tablas paralelas ni cambia el padrón.
- Se protegen turnos confirmados, asignaciones manuales, traslados existentes,
  fechas pasadas, francos fijos, vacaciones/licencias aprobadas y ausencias.
  Opcionalmente se protege también la disponibilidad de solicitudes pendientes
  (escenario, **no** aprobación ni modificación de solicitudes).
- Los turnos generados emplean horarios conocidos o alternativas ordinarias del
  área, sin inferir disponibilidad real ni habilitar traslados. Los trabajadores
  no identificados y los cruces ambiguos no cuentan como cobertura automática.
  Cada trabajador cuenta en un solo mínimo simultáneo; el puesto específico tiene
  prioridad sobre el área general cuando su mínimo es positivo.
- Límites de propuesta: hasta 8 h efectivas diarias, hasta 48 semanales (o la
  referencia menor configurada), 12 h entre jornadas conocidas y máximo 6
  días de trabajo por semana. No genera dobles turnos ni horas extra. Los turnos
  confirmados preexistentes posibles fuera de estos límites se conservan y se
  señalan. Es una herramienta de planificación, no una validación completa de
  convenios, jornada especial, descanso semanal, horas extra ni contratos.
  Debe revisarse disponibilidad, francos rotativos permitidos y horarios
  efectivos con Cristian/Cecilia antes de confirmar.
- Método heurístico determinista: prioriza reducción del déficit de
  personas-minuto, luego realiza mejoras locales. No garantiza un óptimo global
  ni disponibilidad de suficiente personal. Los porcentajes muestran franjas
  completas, igual que el monitor; los déficits se expresan en horas-persona.
- La propuesta y el PDF comparan un escenario específico, incluidos pendientes
  si se eligió. Guardar no convierte solicitudes pendientes en vacaciones reales.
  Después de un cambio de disponibilidad, generar una nueva propuesta.
- No conecta Mercado Pago, no envía notificaciones ni cambia GitHub. El proceso
  heredado de envío programado de horarios queda fuera del alcance de esta
  actualización; usar el PDF del calendario para publicar los turnos revisados.

## API

- GET `/api/v1/planner/auto/config?start=2027-01-04&local=Ruta%2026`
- POST `/api/v1/planner/auto/preview` con `start`, `local`, `minimos` (diccionario
  área -> 7 números), `incluir_pendientes`.
- POST `/api/v1/planner/auto/apply` y `/auto/pdf` con esos campos más el `token`
  de la propuesta; para aplicar también `confirmar` y `revisar_riesgos`.
  Si cambió el escenario, devuelve 409 y exige generar otra propuesta.

Pruebas: `cd backend; python -m unittest discover -s tests -v`. Para el frontend:
`cd frontend; npm run build` desde la raíz del proyecto.
