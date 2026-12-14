# MCP de WhatsApp — El Luchador RRHH

Servidor **Model Context Protocol (MCP)** independiente para enviar mensajes y alertas de RRHH a través de **Meta WhatsApp Business Cloud API** (Graph API `v21.0`).

Si aún no tienes credenciales configuradas en `.env`, el servidor funciona automáticamente en **modo simulación (`dry_run`)**, permitiéndote probar todas las herramientas sin costo ni errores.

## 1. Instalación local

```powershell
cd c:\ProyectosPython\MVPs\elLuchador\luchadorRRHH\mcp-whatsapp
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

## 2. Cómo obtener tus credenciales de Meta (Gratis)

1. Entra a [developers.facebook.com](https://developers.facebook.com/) e inicia sesión.
2. Crea una App de tipo **Business** y agrega el producto **WhatsApp**.
3. En **WhatsApp → API Setup** encontrarás:
   - **Temporary Access Token** (o genera uno permanente con un *System User* en Meta Business Suite) → pégalo en `WHATSAPP_ACCESS_TOKEN`.
   - **Phone Number ID** → pégalo en `WHATSAPP_PHONE_NUMBER_ID`.
   - **WhatsApp Business Account ID** → pégalo en `WHATSAPP_BUSINESS_ACCOUNT_ID`.
4. En modo prueba, agrega tu número personal en la sección **To (Manage phone number list)** y verifícalo con el código que te llegará por WhatsApp.

## 3. Ejecutar el servidor MCP

### Modo `stdio` (para IDE / clientes MCP locales)
```powershell
python main.py --transport stdio
```

### Modo `streamable-http` (para conectar con el backend o desplegar en Azure Container Apps)
```powershell
python main.py --transport streamable-http --host 0.0.0.0 --port 8090
```
El endpoint MCP quedará disponible en `http://localhost:8090/mcp`.

## 4. Herramientas MCP disponibles

| Herramienta | Descripción |
| :--- | :--- |
| `whatsapp_status` | Verifica si el MCP está en modo `live` o `dry_run` y muestra estado seguro. |
| `send_whatsapp_text` | Envía un mensaje de texto libre a un número (normaliza a E.164). |
| `send_whatsapp_template` | Envía una plantilla aprobada de Meta (ej. `hello_world` para primera prueba). |
| `send_rrhh_alert_whatsapp` | Envía una alerta formateada de El Luchador RRHH (Libreta, ART, Turno, Solicitud). |
| `send_bulk_whatsapp_text` | Envía un mensaje a múltiples números y devuelve resumen de éxitos/errores. |
| `list_recent_whatsapp_logs` | Devuelve el historial reciente de envíos o simulaciones. |
