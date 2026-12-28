# Aguinaldo: referencia fija y estimación dinámica

## Local
Este parche parte de la versión local con **Reservas_Base_Declarada** y
**Calendario_Pagos_Semanales** ya aplicados (o el parche incremental si
Aguinaldo de doble vista ya está instalado). No contiene información de
trabajadores, credenciales, archivos SQL ni integración con Mercado Pago.
Verificar siempre con `git apply --check`.

## Salarios & Anticipos → Aguinaldo (SAC)
- **Fijo**: importe de Hoja1 en Aguinaldo junio/diciembre, respectivamente.
  Si falta, se muestra una estimación etiquetada (referencia mensual/2,
  o semanal × 2). Los importes explícitos no se recalculan con extras.
- **Dinámico**: la mitad del mayor mes computable estimado del semestre.
  Mes futuro o sin datos: calendario de pagos de la sucursal × salario
  semanal de la ficha. Mes parcial: máximo entre ordinario registrado y
  ordinario proyectado, más los extras remunerativos registrados.
  Mes cerrado: ordinario + extras confirmados. No se mezcla con otro semestre.
- Ambos: meta / 6 = provisión mensual; provisión mensual /
  días corridos del mes = objetivo diario. Las sucursales suman importes
  por sucursal base sin duplicar a quienes trabajan en varias.
- La referencia dinámica alimenta el costo y las nuevas metas de ahorro.
  Las metas capturadas anteriormente siguen intactas hasta que se revisen.
- Esto es un **presupuesto de caja**, no el cálculo legal definitivo:
  revisar los pagos devengados por mes (no necesariamente los pagados),
  la proporcionalidad por tiempo trabajado, las bases y los conceptos
  remunerativos. Un mes sin cierre no equivale a un mes confirmado.
- Patronal, ART y vacaciones mantienen la metodología previa; el SAC de caja
  se calcula separadamente de la base teórica aplicada a esas cargas.
  No se debe interpretar la falta de recibo como exención de obligaciones.

## Fuente nominal semanal e importación única a SQL

Se importa explícitamente **Semanal**, **Aguinaldo junio** y **Aguinaldo
diciembre** de Hoja1. Jamás se utiliza la columna `semanal real`.
El programa **no abre el CSV al iniciar ni al consultar la API**.
El CSV puede estar en Descargas; después de importar, puede retirarse.
No se incluye ningún CSV privado en Git.

1. Detener el backend local para evitar que su estado en memoria sobrescriba
   la importación.
2. Ejecutar desde la raíz (PowerShell):

```powershell
python .\backend\jobs\import_sac_reference.py --csv "$HOME\Downloads\sueldos.xlsx - Hoja1.csv"
```

3. Revisar las coincidencias y los conflictos (la vista previa es de solo
   lectura). Si son correctas, repetir agregando `--apply`.
4. Reiniciar el backend. En Aguinaldo, las referencias importadas muestran
   origen **SQL · Hoja1 importada**. Si un importe no quedó conciliado, se
   mantienen los datos anteriores o la estimación etiquetada.

El importador utiliza la tabla `empleados` para verificar ID, sucursal y
DNI/nombre. Escribe los campos `semanal_ars`, `aguinaldo_junio`,
`aguinaldo_diciembre` y sus marcas de origen dentro de
`estado_operativo.payload_json → employee_overrides[employee_id]`. El
resto de los datos de cada legajo, los salarios mensuales anteriores, las
vacaciones y el historial SAC se conservan. Si hay un valor explícito
distinto, se señala y se conserva; no se sustituye silenciosamente.
No se crean altas automáticamente a partir de filas anónimas, compartidas
o sin ID estable. El respaldo y la verificación SQL son automáticos.
El script opera exclusivamente sobre SQLite local (ruta opcional `--db`).
No inicia el backend ni conecta con el servidor.

El padrón original del proyecto conserva su mecanismo existente (Excel +
overrides SQL); este cambio elimina específicamente la dependencia del CSV
para calcular el SAC. Las referencias importadas son persistentes y tienen
prioridad sobre los valores iniciales del repositorio.

## Persistencia
- GET /api/v1/sac-budget?mes=2027-01
- PUT /api/v1/sac-budget/{employee_id}/months/{mes}
  recibe ordinario_ars, extras_ars y cerrado. No admite meses futuros.
- Se reutiliza RuntimeStateStore (estado_operativo, clave rrhh_runtime,
  payload_json) con clave nueva `sac_monthly_history`, por trabajador y
  mes; conserva los otros campos y el espejo runtime_state.json.
- Usa la auditoría existente; no crea tablas SQL nuevas ni inicia transferencias.
- Los importes nominales importados se guardan en SQL por trabajador, no
  como pagos mensuales reales. El historial debe introducirse o conciliarse con nómina.

## Pruebas
Desde backend:
```
python -m unittest discover -s tests -p "test_sac_budget.py" -v
python -m unittest discover -s tests -p "test_payroll_calendar.py" -v
```
Desde frontend: `npm run build`.
