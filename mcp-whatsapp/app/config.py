import os
from dataclasses import dataclass
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")


@dataclass(frozen=True)
class WhatsAppSettings:
    access_token: str
    phone_number_id: str
    business_account_id: str
    api_version: str
    verify_token: str
    default_country_code: str
    force_dry_run: bool
    http_host: str
    http_port: int

    @property
    def is_configured(self) -> bool:
        return bool(self.access_token and self.phone_number_id)

    @property
    def dry_run(self) -> bool:
        return self.force_dry_run or not self.is_configured

    @property
    def messages_url(self) -> str:
        return f"https://graph.facebook.com/{self.api_version}/{self.phone_number_id}/messages"


def get_settings() -> WhatsAppSettings:
    return WhatsAppSettings(
        access_token=os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip(),
        phone_number_id=os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip(),
        business_account_id=os.getenv("WHATSAPP_BUSINESS_ACCOUNT_ID", "").strip(),
        api_version=os.getenv("WHATSAPP_API_VERSION", "v21.0").strip() or "v21.0",
        verify_token=os.getenv("WHATSAPP_VERIFY_TOKEN", "el-luchador-verify-token").strip(),
        default_country_code=os.getenv("WHATSAPP_DEFAULT_COUNTRY_CODE", "54").strip(),
        force_dry_run=os.getenv("WHATSAPP_DRY_RUN", "false").strip().lower() in {"1", "true", "yes"},
        http_host=os.getenv("MCP_HTTP_HOST", "0.0.0.0").strip(),
        http_port=int(os.getenv("MCP_HTTP_PORT", "8090")),
    )
