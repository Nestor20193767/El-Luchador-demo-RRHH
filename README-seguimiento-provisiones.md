# RRHH · Seguimiento local de provisiones y ahorro

En **Costos laborales, provisiones y anticipos → Seguimiento de ahorro**.
No hay conexión con Mercado Pago, transferencia bancaria, automatización de cobros, credenciales ni envíos externos. La vista usa ARS y fecha de Argentina.

## Uso de la pantalla

1. Elige mes, sucursal y concepto. Se utiliza la sucursal completa, sin filtrar por área o situación registral. La proyección vigente se consulta al motor de costos existente.
2. Selecciona la fecha límite para juntar la meta mensual y pulsa **Fijar meta mensual**. Es una decisión de planificación, no una liquidación fiscal. Los días transcurridos del mes también tendrán una meta; no se crean ahorros automáticamente. Por defecto se usa el fin del mes, excepto SAC de diciembre (18 de diciembre, ejemplo de Cecilia; fecha operativa editable).
3. Registra únicamente dinero que efectivamente se haya separado mediante **Ahorro registrado**. Para un saldo inicial efectivo, registra el importe y una nota de saldo inicial; no presupongas importes anteriores. **Pago con reserva** registra dinero utilizado para pagar el concepto; **Retiro de reserva** registra dinero retirado para otros fines o devuelto. No se permite saldo negativo al cierre de ningún día, tampoco con registros retroactivos.
4. Consulta la tabla diaria, semanal y de movimientos, y el resumen por sucursal. Para corregir un movimiento, revierte el original con motivo y registra un nuevo movimiento correcto. La reversión tiene la fecha efectiva original y conserva ambas filas; no borra el historial.
5. El objetivo no se modifica al cambiar los salarios o tasas del motor. Fija la meta del nuevo mes; si realmente necesitas corregir la de un mes existente, pulsa **Revisar / actualizar meta**, elige la fecha límite y detalla el motivo. Se conserva la versión anterior y se recalcula conscientemente la distribución de ese mes y los acumulados posteriores, no los movimientos ya guardados.
6. Cambia de mes para consultar periodos anteriores. Si no hay datos de una meta, se marca como desconocida, no como cero. Los meses no fijados no se rellenan con históricos inventados.

## Conceptos

- SAC: importe mensual del motor (1/12 del salario de referencia, aproximadamente 8,33%). Control semestral.
- Contribuciones patronales: provisión sobre salario, SAC y plus disponible calculada por el motor, con tasas de referencia por empleador. Control mensual.
- Vacaciones: objetivo de liquidez del pago vacacional bruto completo dividido entre 12. No sumar además el plus ni interpretar la reserva como costo incremental. Ciclo presupuestario octubre–septiembre.
- ART: solo para los valores conocidos; seguimiento mensual separado de contribuciones.

Los conceptos y objetivos son estimaciones con salarios de referencia vigentes, fechas de planificación y tasas configuradas. Los datos ausentes aparecen en la referencia y en cada captura; validar nómina y tasas con el contador. Los ciclos son agrupaciones para consultar información y no resetean dinero/faltantes. Si se acumula un faltante de un ciclo anterior, sigue pendiente; un pago del concepto puede ocurrir después. Se registran movimientos por sucursal y concepto, no por trabajador. No se compensan automáticamente locales ni conceptos.

## Cálculo

- La meta mensual se reparte en centavos enteros desde el día 1 hasta el límite elegido. Si hay resto, se reparte un centavo extra en los primeros días. Después del límite, la meta diaria es cero y los faltantes siguen pendientes.
- Meta acumulada: suma de objetivos mensuales fijados anteriores y los días transcurridos del mes seleccionado.
- Aportes netos = ahorros registrados menos retiros.
- Saldo de reserva registrado = aportes netos menos pagos con reserva.
- Faltante = máximo(0, meta acumulada − aportes netos). El pago no reduce dos veces la provisión: se reduce el saldo reservado, pero el aporte previo ya financió la meta.
- Excedente = máximo(0, aportes netos − meta acumulada).
- Sugerido al inicio del día = máximo(0, meta acumulada hasta ese día − aportes netos hasta el día anterior).
- Por ahorrar al corte = faltante después de los movimientos de ese día; si falta la meta del mes, no se presenta una recomendación diaria. Se avisa de los meses faltantes del ciclo.
- Las semanas son bloques lunes–domingo recortados al mes; los días futuros solo muestran metas programadas, no ahorros ni saldos futuros.

Ejemplo: meta diaria de ARS 4. Si el día 1 no se reserva, el día 2 se sugieren ARS 8. Si el día 2 se guardan ARS 5, el día 3 se sugieren ARS 7 (4 del día + 3 anteriores). Si hay excedente, reduce la recomendación siguiente. Los importes de un local no financian a otros.

## Persistencia y API

Se abren exclusivamente los archivos SQLite locales ya configurados en el backend (el mismo `engine.url.database`). Otros motores, URIs e in-memory no se habilitan. Se crean de forma idempotente al acceder por primera vez, sin importar datos y sin tocar tablas existentes:

- `rrhh_provision_objetivos`: clave local/concepto/mes/versión, importe en centavos, fecha límite, base agregada y motivo.
- `rrhh_provision_movimientos`: ID UUID idempotente, local/concepto/fecha efectiva, importe en centavos, tipo, nota, fecha de registro UTC y referencia a la reversión.

No crea un nuevo archivo DB si el existente no está disponible. Las escrituras usan transacciones SQLite serializadas; una corrección no puede dejar una reserva en negativo. La proyección usa el mismo endpoint y cálculos de costos, incluso cuando el usuario cambia el año de referencia para días de vacaciones.

Rutas locales:
- GET `/api/v1/provision-tracking?mes=2026-12`
- POST `/api/v1/provision-tracking/objetivos`
- POST `/api/v1/provision-tracking/movimientos`
- POST `/api/v1/provision-tracking/movimientos/{id}/revertir`

## Verificación

Desde backend:
```powershell
python -m unittest discover -s tests -p test_provision_tracking.py -v
```
Desde frontend:
```powershell
npm run build
```
Reinicia el backend y abre la pestaña. Guarda respaldo del SQLite antes de aplicar cambios. No versionar el archivo de base, sus backups, movimientos o datos privados.
