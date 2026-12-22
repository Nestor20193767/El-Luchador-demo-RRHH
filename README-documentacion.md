# Documentación y habilitaciones (RRHH)

Menú lateral: **Documentación y habilitaciones**. Filtra por razón social, sucursal,
unidad, tipo de documento y estado. Desde «Registrar requisito» selecciona al
trabajador real por ID, completa las fechas y, para licencias de conducir, las
clases que constan en el documento. Las demás habilitaciones pueden tener un
nombre propio. El vencimiento puede quedar pendiente; nunca equivale a vigente.
Los puestos explícitos de chofer/conductor generan un requisito pendiente; RRHH
puede corregirlo marcando si es requerido. No se infieren roles a partir de apodos
ni de experiencia anterior. La vigencia por fecha no certifica aptitud ni
habilitación legal independiente del documento.

## Persistencia y entorno local

- Reiniciar backend: `Base.metadata.create_all` crea la tabla aditiva
  `controles_documentales` si no existe. No se borran ni se trasladan empleados.
  La clave compuesta es (employee_id, categoria_key).
- Las fechas sanitarias reales siguen en `libretas_sanitarias`, sin mezclar
  simulaciones. Las licencias y otras habilitaciones tienen sus fechas y requisitos
  en `controles_documentales`. Los archivos se enlazan en `legajo_documentos`.
- Las nuevas cargas de estas categorías siempre se guardan en
  `backend/data/uploads/local-only/`, incluso si existe configuración de Azure.
  Las fotos de frente y dorso son dos adjuntos del mismo control. No se copian
  imágenes ni datos privados al parche. Mantener la carpeta de datos fuera de Git.
- El monitor, el dashboard y el centro de alertas calculan sobre la misma fuente.
  Las alertas documentales nuevas son solo locales, no forman parte del envío
  externo del digest. Los registros previos del centro de alertas se conservan.
- No hay asignación automática de licencias a personas no identificadas; comprobar
  el ID del trabajador antes de registrar. Los archivos previos se conservan;
  renovar un control no borra el historial de archivos.
- Una fecha de vencimiento puede registrarse sin archivo; la tabla distingue
  explícitamente la falta de adjunto. Para habilitaciones de sede ya existentes
  se mantiene el control de sucursales anterior.
- El sistema utiliza el día de Argentina y el umbral configurado en ajustes.
  No se habilita ninguna nueva integración ni se realiza un envío.

## Pruebas
```powershell
cd backend
python -m unittest discover -s tests -p test_document_controls.py -v
```
Verifica después el build del frontend, crea un control de prueba con un
trabajador identificado, recarga, revisa el legajo y comprueba que el semáforo
coincida. Para dejar de exigirlo, desmarca «Requerido para su puesto» sin borrar
el historial. No uses una licencia real como dato de prueba antes de confirmar
su identidad.
