# Planificador RRHH — feature/rrhh-mejoras

## Pruebas, sin modificar main ni producción
Este cambio agrega el calendario semanal por intervalos, cobertura simultánea, traslados temporales dentro de la razón social, PDF por trabajador o área, calendario de vacaciones y planillas semanales de limpieza.

Trabajar únicamente en feature/rrhh-mejoras. Usar una base SQLite local, sin credenciales Azure, Meta o Foundry de producción. No activar el envío automático durante pruebas.

## Importación privada
El archivo de datos privado se entrega separado del código. Copiarlo a backend/data/private_rrhh_updates.json (ignorado por Git). No versionar ni compartir en un repositorio público. Desde backend:
```powershell
python -m jobs.import_private_rrhh --file data/private_rrhh_updates.json
python -m jobs.import_private_rrhh --file data/private_rrhh_updates.json --apply
```
La primera ejecución muestra las asociaciones por ID. La segunda guarda en SQLite local; el importador rechaza conexiones no SQLite. Los contactos y puestos ambiguos se registran como provisionales o pendientes, no como cobertura confirmada. La fecha de matafuegos no presume un día de julio.

## Ejecutar
Ver README.md para arrancar backend y frontend. Antes de publicar, validar datos, intervalos, mínimos por área, horarios y descansos, traslados y autorizaciones de seguros con RRHH. Los horarios exactos del PDF confirmados por Cristian son importados como confirmados; los horarios incompletos o de otra fuente no validada se identifican como simulados.

## Pruebas
Desde backend: `python -m unittest discover -s tests`.
Desde frontend: `npm run build`.

Las nuevas descargas de PDF usan el planificador. El envío semanal programado heredado no fue migrado ni probado con los nuevos traslados; no activarlo hasta unificarlo. Las tareas de limpieza son propuestas de responsable, no descuentan horas de cobertura porque la duración de cada tarea aún no está configurada. Feriados cerrados y horas de limpieza son opciones de generación; confirmar con el cliente.
