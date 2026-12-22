import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

from .config import BASE_DIR

AZURE_STORAGE_CONNECTION_STRING = os.getenv("AZURE_STORAGE_CONNECTION_STRING", "").strip()
BLOB_CONTAINER = os.getenv("AZURE_STORAGE_CONTAINER", "legajos-digitales").strip()
LOCAL_UPLOADS_DIR = BASE_DIR / "data" / "uploads"


def is_azure_blob_enabled() -> bool:
    return bool(AZURE_STORAGE_CONNECTION_STRING)


def is_local_document(blob_path: str) -> bool:
    return blob_path.startswith("local-only/") or not is_azure_blob_enabled()


def upload_document_bytes(blob_path: str, content: bytes, content_type: str = "application/octet-stream") -> str:
    """Sube bytes a Azure Blob Storage (contenedor legajos-digitales) o fallback local en dev."""
    if not is_local_document(blob_path):
        from azure.storage.blob import BlobServiceClient, ContentSettings

        svc = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
        container = svc.get_container_client(BLOB_CONTAINER)
        try:
            container.create_container()
        except Exception:
            pass
        blob = container.get_blob_client(blob_path)
        blob.upload_blob(
            content,
            overwrite=True,
            content_settings=ContentSettings(content_type=content_type),
        )
        return f"azure_blob://{BLOB_CONTAINER}/{blob_path}"

    local_file = LOCAL_UPLOADS_DIR / blob_path
    local_file.parent.mkdir(parents=True, exist_ok=True)
    local_file.write_bytes(content)
    return f"local://{blob_path}"


def generate_download_url(blob_path: str, doc_id: str, employee_id: str) -> str:
    """Genera URL SAS temporal (15 min) en Azure Blob Storage o ruta de descarga directa."""
    if not is_local_document(blob_path):
        try:
            from azure.storage.blob import BlobSasPermissions, BlobServiceClient, generate_blob_sas

            svc = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
            account_name = svc.account_name
            account_key = svc.credential.account_key
            sas = generate_blob_sas(
                account_name=account_name,
                container_name=BLOB_CONTAINER,
                blob_name=blob_path,
                account_key=account_key,
                permission=BlobSasPermissions(read=True),
                expiry=datetime.now(timezone.utc) + timedelta(minutes=15),
            )
            return f"https://{account_name}.blob.core.windows.net/{BLOB_CONTAINER}/{blob_path}?{sas}"
        except Exception:
            pass
    return f"/api/v1/employees/{employee_id}/documents/{doc_id}/download"


def read_document_bytes(blob_path: str) -> Optional[bytes]:
    if not is_local_document(blob_path):
        from azure.storage.blob import BlobServiceClient

        svc = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
        blob = svc.get_container_client(BLOB_CONTAINER).get_blob_client(blob_path)
        return blob.download_blob().readall()
    local_file = LOCAL_UPLOADS_DIR / blob_path
    if local_file.exists():
        return local_file.read_bytes()
    return None


def delete_document_bytes(blob_path: str) -> None:
    if not is_local_document(blob_path):
        try:
            from azure.storage.blob import BlobServiceClient

            svc = BlobServiceClient.from_connection_string(AZURE_STORAGE_CONNECTION_STRING)
            svc.get_container_client(BLOB_CONTAINER).delete_blob(blob_path)
        except Exception:
            pass
        return
    local_file = LOCAL_UPLOADS_DIR / blob_path
    if local_file.exists():
        local_file.unlink(missing_ok=True)
