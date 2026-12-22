# Distribución automática de vacaciones — RRHH local

Menú **Vacaciones y ausentismo → Distribución automática**.

- Elige el año de derecho (distinto del año de calendario), la sucursal y el intervalo.
- Se usan los mínimos habituales y los mínimos diarios/semanales guardados en Turnos.
  Los turnos proyectados se consideran solo cuando existe horario explícito,
  plantilla o asignación; los horarios genéricos simulados no dan cobertura.
- Se calcula por franja horaria (incluidos turnos cortados), no por mera dotación diaria.
  Se excluyen ausencias completas y parciales sin tramo, vacaciones/otras licencias
  aprobadas y pendientes, solicitudes de portal y trabajadores no identificados.
  Se conservan los traslados previamente programados.
- Cobertura completa: todas las áreas con mínimos positivos de la sucursal quedan
  cubiertas en los días de cada propuesta. Alternativa: no aumentar déficits
  preexistentes (no significa cobertura completa). En ambos casos se informa
  la brecha confirmada y proyectada del conjunto.
- El derecho estimado viene del motor de antigüedad y servicios computables. Se
  reservan los días ya aprobados y pendientes imputados a ese año, y se bloquean
  los casos con períodos relevantes sin año de derecho, datos ambiguos, exceso
  o superposición. No se imputan automáticamente los períodos importados.
- Por defecto se propone un tramo corrido por saldo. El fraccionamiento sólo se
  habilita cuando RRHH declara haber verificado el acuerdo correspondiente; cada
  tramo nuevo fraccionado tiene al menos 7 días y se propone todo el saldo o nada.
- Ventana ordinaria: 1 octubre del año de derecho al 30 abril siguiente. Para
  fechas fuera de ella se requiere registrar revisión del acuerdo/autorización.
  Se exige margen mínimo de 30 días y se busca inicio compatible con franco
  semanal y feriados. Se priorizan diciembre, enero y febrero si no consta
  disfrute estival reciente. No es una certificación de cumplimiento del convenio
  ni de la rotación estival: revisar acuerdos, historial y preaviso fehaciente.
  Referencias: LCT arts. 150–154 y Ley 27.802 art. 41 (2026), texto oficial
  https://www.argentina.gob.ar/normativa/nacional/25552/actualizacion
- El algoritmo es determinista, voraz: primero intenta los trabajadores más
  restringidos y los saldos mayores, buscando intervalos sin brechas según la
  política elegida. No promete un óptimo global; si no encuentra un bloque,
  informa el motivo, no reduce el derecho, ni modifica los mínimos, asigna
  trabajadores nuevos o inventa turnos.

## Persistencia

La vista previa (incluido PDF) no escribe datos. Al seleccionar trabajadores
y confirmar revisión, se vuelve a calcular y se verifica un token de vigencia.
Se guardan todos los tramos seleccionados de cada trabajador como **Pendiente**
en el arreglo existente `vacations` de `estado_operativo` (clave `rrhh_runtime`),
con año de derecho y lote de planificación. Se realiza una única escritura SQL
estricta antes de actualizar memoria y auditoría. No se crea una tabla paralela.
El guardado está restringido a SQLite. Se conservan los datos importados y la
configuración de horarios. Para aprobar uno de estos períodos posteriormente,
se recalculan saldos, cruces, fechas y cobertura confirmada; un cambio que
invalide la propuesta impide su aprobación. La política sin agravamiento puede
mantener déficits previos, que requieren gestión individual de RRHH.

Las nuevas alertas son locales, excluidas del digest externo; no se efectúan
notificaciones ni pagos. Revisar el calendario, donde las propuestas pendientes
se muestran separadas de las vacaciones aprobadas. El PDF describe la propuesta
completa, no solo la selección de guardado. La previsualización de cobertura
también corresponde a la propuesta completa; quitar solicitudes no consume
capacidad adicional.

## Pruebas

Desde backend:
```powershell
python -m unittest discover -s tests -p test_vacation_planner.py -v
```

La prueba de persistencia usa una SQLite en memoria aislada del padrón real.
Verificar frontend con `npm run build` y realizar primera simulación sin guardar.
