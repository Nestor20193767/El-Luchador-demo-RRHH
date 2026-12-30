# Gestión legal (RRHH V6)

El módulo permite registrar expedientes, cartas documento, adjuntos privados, tareas y previsiones de caja por caso. No efectúa pagos ni modifica el costo laboral.

## Prueba local

- Backend: desde `backend`, usar `python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000` y `RRHH_BLOCK_NOTIFICATIONS=1`.
- Base SQLite local: `backend/data/rrhh_local.db`. Las tablas `rrhh_legal_*` se crean al acceder al módulo autorizado.
- Frontend: `npm run dev` desde `frontend`. Abrir `http://localhost:5173` o `http://127.0.0.1:5173`. El proxy Vite sirve la API legal bajo el mismo origen.
- Los adjuntos se conservan en `backend/data/legal_uploads/`. Respaldar ese directorio junto con SQLite. No subir al repositorio ni la base ni los archivos.
- Pruebas: `python -m unittest discover -s tests` en backend y `npm run build` en frontend.

## Pendiente antes de habilitarlo en producción (Néstor)

El módulo se entrega **bloqueado en producción**, por diseño. El login de Static Web Apps y el rol `rrhh_admin` ya existen en la interfaz, pero el frontend utiliza una URL de backend independiente (`VITE_API_BASE_URL`). La autenticación de la interfaz no demuestra que esa URL proteja las operaciones o descargas de expedientes.

1. Definir el acceso autenticado del backend (por ejemplo, vincular Static Web Apps y Container Apps como API protegida si el plan lo admite, o usar tokens de Microsoft Entra ID verificados por el servidor). Evaluar antes los clientes existentes de la API para no romper integraciones.
2. Autorizar explícitamente al rol de RRHH correspondiente en todas las rutas de Gestión legal, incluyendo descargas. No confiar en cabeceras de identidad que un cliente directo pueda falsificar.
3. Persistir las tablas en la base de datos de producción y los adjuntos en almacenamiento privado y duradero (no en el filesystem efímero del contenedor). Definir respaldo, acceso y retención.
4. Adaptar el guard de `backend/app/routers/legal.py` y la pantalla `frontend/src/pages/LegalCasesPage.tsx` al mecanismo de autorización verificado. Mantener el bloqueo si falta configuración. No remover el guard para desplegar.
5. Probar con una cuenta autorizada, otra sin permisos y solicitudes directas sin sesión; comprobar que la API y los documentos privados rechazan accesos no autorizados.

Referencias de Microsoft:
- https://learn.microsoft.com/azure/static-web-apps/apis-container-apps
- https://learn.microsoft.com/azure/static-web-apps/user-information
- https://learn.microsoft.com/azure/static-web-apps/authentication-authorization

Los workflows existentes despliegan a partir de main. Esta entrega en feature/rrhh-mejoras-v6 no modifica los workflows ni main.
