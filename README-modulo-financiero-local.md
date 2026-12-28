# Finanzas RRHH: presupuesto y control local

## SAC
- Ahorro habitual = salario semanal nominal × 4 o mensual fijo, más el máximo extra mensual registrado de ese semestre. Meta semestral = base / 2; referencia mensual = base / 12; diaria = mensual / días corridos del mes.
- Los cuatro o cinco pagos semanales siguen figurando en la proyección de sueldos. La vista fija importada y la vista por calendario de pagos se conservan como comparaciones, no como liquidaciones.
- No se infiere el sueldo habitual histórico ni la proporcionalidad legal de los meses no documentados. La estimación usa sueldo vigente. Los extras deben registrarse en Aguinaldo / Liquidación mensual una sola vez; no se importan automáticamente del planificador de horas extra.
- En Seguimiento, el plan ajustado usa la meta del semestre vigente menos aportes netos registrados del ciclo. Divide el faltante por los meses todavía disponibles; la cuota del mes se distribuye entre los días disponibles desde hoy, incluido hoy. Muestra plazos vencidos sin inventar aportes ni reabrir metas anteriores. La tasa diaria sugerida se redondea hacia arriba al centavo.
- Configurar fechas semestrales de ahorro en Seguimiento. Se respeta la fecha configurada o la fecha fijada anterior si es más temprana. Las metas y movimientos anteriores se conservan.

## Cargas patronales
- Mantiene las tasas de referencia configuradas por razón social (24% por defecto, 26,4% alternativa), no certificadas. Calcula sobre remunerativo registrado o bruto sin desglose; si falta base se etiqueta el presupuesto del sueldo habitual completo como provisional, nunca como exención. Desglose mensual de contribución ordinaria, previsión sobre SAC y plus vacacional. ART es independiente y queda sin estimar si no hay tasa.
- La localización monetaria es sucursal base, sin duplicar trabajadores por asignaciones adicionales.
- Confirmar bases, alícuotas reales, componentes y obligaciones con contador, recibos y F.931.

## Vacaciones
- Sigue disponible la referencia de ahorro por trabajador (plazo de 1 a 12 meses). Seguimiento muestra además vacaciones futuras aprobadas sin confirmación de pago de los próximos 365 días, a sueldo habitual vigente, con fecha objetivo el día previo al inicio. Períodos iniciados sin confirmar pago, datos faltantes y solapamientos quedan señalados para revisión.
- El escenario de faltante y ahorro diario uniforme supone disponible todo el saldo de caja de esa bolsa para esos períodos, sin asignarlo en el registro. No sustituye la referencia por vacaciones todavía no programadas. No se infieren pagos efectivos.

## Conciliación manual (SQLite local)
1. Abrir Salarios & Anticipos → Seguimiento del ahorro.
2. Seleccionar sucursal, concepto y mes, verificar fecha de corte.
3. En Conciliación manual con Mercado Pago, ingresar saldo real de esa misma bolsa al corte y nota del extracto; guardar comparación.
4. Se guarda una fotografía independiente, con saldo interno, saldo externo y diferencia. No modifica ni genera movimientos. Si el saldo interno cambió desde la consulta, se rechaza hasta actualizar. Registrar movimientos reales faltantes por separado.
5. No hay conexión bancaria, transferencia, ni importación de datos financieros externos en esta versión.

## Pruebas
Desde backend:
```
python -m unittest tests.test_sac_budget tests.test_labor_costs tests.test_payroll_calendar tests.test_provision_tracking tests.test_vacation_entitlement tests.test_financial_funding
```
Desde frontend: `npm run build`.

Los importes son presupuestos operativos, no liquidaciones de haberes ni asesoramiento tributario.
