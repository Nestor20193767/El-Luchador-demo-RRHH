# Gestión legal (RRHH V6)

El módulo permite registrar expedientes, cartas documento, adjuntos privados, tareas y previsiones de caja por caso. No efectúa pagos ni modifica el costo laboral.

## Prueba local

- Backend: desde `backend`, usar `python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000` y `RRHH_BLOCK_NOTIFICATIONS=1`.
- Base SQLite local: `backend/data/rrhh_local.db`. Las tablas `rrhh_legal_*` se crean al acceder al módulo autorizado.
- Frontend: `npm run dev` desde `frontend`. Abrir `http://localhost:5173` o `http://127.0.0.1:5173`. El proxy Vite sirve la API legal bajo el mismo origen.
- Los adjuntos se conservan en `backend/data/legal_uploads/`. Respaldar ese directorio junto con SQLite. No subir al repositorio ni la base ni los archivos.
- Pruebas: `python -m unittest discover -s tests` en backend y `npm run build` en frontend.

## Habilitación en producción (Azure Container Apps + Azure SQL + Blob Storage)

El módulo permanece **bloqueado por defecto (fail-closed, HTTP 403)** en la nube hasta configurar autenticación verificada en el backend:

1. **Base de datos:** Las 5 tablas `rrhh_legal_*` se crean automáticamente en **Azure SQL** (`reversa_de` indexada sin `UNIQUE` sobre `NULL`, compatible con MSSQL).
2. **Adjuntos privados:** Cuando `AZURE_STORAGE_CONNECTION_STRING` está configurada, los PDFs e imágenes se guardan en **Azure Blob Storage** (`legal_cases/{case_id}/{doc_id}` en el contenedor privado `legajos-digitales`) y se descargan únicamente vía backend autenticado (`Cache-Control: no-store`, `X-Content-Type-Options: nosniff`).
3. **Autorización verificada en servidor (`local_guard`):**
   - **Modo Clave Confidencial (plan SWA Free/Standard):** configurar el secreto `RRHH_LEGAL_ACCESS_KEY` en `ca-luchador-rrhh-api`. El backend valida la cabecera `X-Legal-Access-Key` en tiempo constante (`hmac.compare_digest`) + `Origin` estricto (`RRHH_LEGAL_ALLOWED_ORIGINS`, por defecto `https://witty-island-0859de90f.4.azurestaticapps.net`). La clave nunca se guarda en Git ni en el bundle frontend; el usuario la ingresa una vez por sesión (`sessionStorage`) y se borra al cerrar pestaña o hacer logout.
   - **Modo SWA Linked Backend (opcional, SWA Standard):** configurar `RRHH_LEGAL_SWA_AUTH=1` cuando `ca-luchador-rrhh-api` esté vinculado como backend de SWA y con ingress restringido a SWA; el servidor valida el rol `rrhh_admin` en `x-ms-client-principal`.
4. **Auditoría:** Todas las altas, ediciones, subidas/descargas de adjuntos y movimientos/reversiones quedan trazados en `actividad_auditoria` (Azure SQL).
