from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "CARI Procurement Project Tracking"
    database_url: str = "sqlite:///./data/procurement.db"
    auth_mode: Literal["disabled", "w3", "idaas"] = "disabled"
    local_actor_id: str = "local-test-user"
    local_actor_name: str = "Local Test User"
    # Full W3 employee IDs only, comma-separated; names are display metadata.
    initial_admin_ids: str = "local-test-user"
    site_url: str = "http://localhost:8080/ai_procurement"
    trusted_hosts: str = "localhost,127.0.0.1,testserver,ai4news.rnd.huawei.com,cari.rnd.huawei.com"
    session_secret: SecretStr = SecretStr("dev-only-change-me")
    session_cookie_name: str = "cari_session"
    session_cookie_path: str = "/ai_procurement"
    session_cookie_secure: bool = False
    session_max_age_seconds: int = 8 * 60 * 60
    w3_client_id: str = ""
    w3_client_secret: SecretStr = SecretStr("")
    w3_authorize_url: str = "https://uniportal.huawei.com/saaslogin1/oauth2/authorize"
    w3_access_token_url: str = "https://uniportal.huawei.com/saaslogin1/oauth2/accesstoken"
    w3_refresh_token_url: str = "https://uniportal.huawei.com/saaslogin1/oauth2/refreshtoken"
    w3_userinfo_url: str = "https://uniportal.huawei.com/saaslogin1/oauth2/userinfo"
    w3_logout_url: str = "https://uniportal.huawei.com/saaslogin1/oauth2/logout"
    w3_scope: str = "base.profile"
    w3_redirect_uri: str = "https://cari.rnd.huawei.com/ai_procurement/authorize"
    w3_request_timeout_seconds: float = 10.0
    w3_verify_ssl: bool = True
    # Legacy setting accepted for existing deployments, but never used to grant permissions.
    w3_default_role: Literal["admin", "editor", "viewer"] = "admin"
    w3_directory_enabled: bool = True
    w3_directory_url: str = "https://wework-digitalspace-g.rnd.huawei.com/gw/etipublicconfig/etipublicconfig/v1/w3"
    w3_directory_timeout_seconds: float = Field(default=3.0, gt=0, le=10)
    cors_origins: str = "http://localhost:5173,http://localhost:8080"
    exchange_rate_api_url: str = "https://apig.his.huawei.com/api/idata/fin/v2/projects/com.huawei.caplatform/getBatchRatemsRateList"
    exchange_rate_tenant_id: str = ""
    exchange_rate_rate_type: str = "SPOT-SAFE"
    exchange_rate_timeout_seconds: float = 10.0
    exchange_rate_lookback_days: int = 7
    exchange_rate_cache_seconds: int = 30 * 60
    exchange_rate_stale_seconds: int = 24 * 60 * 60
    exchange_rate_iam_token_cache_seconds: int = 5 * 60
    exchange_rate_iam_token_url: str = "https://iam.his-op.huawei.com/iam/auth/token"
    exchange_rate_iam_account: str = ""
    exchange_rate_iam_secret: SecretStr = SecretStr("")
    exchange_rate_iam_project_id: str = ""
    exchange_rate_iam_enterprise_id: str = ""
    error_log_file: str = "data/logs/backend-errors.log"
    access_log_file: str = "data/logs/backend-access.log"
    operation_log_file: str = "data/logs/backend-operations.log"
    integration_log_file: str = "data/logs/backend-integrations.log"
    integration_log_response_max_chars: int = 2000
    error_log_max_bytes: int = 5_000_000
    error_log_backup_count: int = 5

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def trusted_host_list(self) -> list[str]:
        return [item.strip() for item in self.trusted_hosts.split(",") if item.strip()]

    @property
    def initial_admin_id_set(self) -> set[str]:
        return {item.strip().lower() for item in self.initial_admin_ids.split(",") if item.strip()}


settings = Settings()
Path("data").mkdir(parents=True, exist_ok=True)
