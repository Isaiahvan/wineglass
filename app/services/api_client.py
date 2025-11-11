import os
import logging
from pathlib import Path
from typing import Any, Dict, Optional

import requests
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from dotenv import load_dotenv


class OrderPortClient:
    def __init__(self, api_key: Optional[str] = None, api_token: Optional[str] = None, base_url: Optional[str] = None, organization_id: Optional[str] = None) -> None:
        # Load .env file if it exists (in case it was updated)
        root_dir = Path(__file__).resolve().parents[2]
        env_path = root_dir / ".env"
        if env_path.exists():
            load_dotenv(env_path, override=True)
        
        # If organization_id is provided, get credentials from database
        if organization_id and not api_key:
            api_key, api_token = self._get_organization_credentials(organization_id)
        
        self.api_key = api_key or os.getenv("ORDERPORT_API_KEY")
        self.api_token = api_token or os.getenv("ORDERPORT_API_TOKEN")
        
        if not self.api_key:
            self._logger = logging.getLogger("orderport.api")
            self._logger.warning("ORDERPORT_API_KEY not found in environment variables or .env file")
        
        self.base_url = base_url or os.getenv(
            "ORDERPORT_API_BASE",
            "https://integrations-api.orderport.net/api/Integrations",
        )
        if not self.base_url.endswith("/Integrations"):
            # Ensure we are using the /Integrations base per docs
            pass
        self._logger = logging.getLogger("orderport.api")
        if not self._logger.handlers:
            logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    
    def _get_organization_credentials(self, organization_id: str) -> tuple[Optional[str], Optional[str]]:
        """Get API credentials for an organization from the database."""
        try:
            from app.db.database import create_db_engine
            from app.core.security import decrypt_secret
            from sqlalchemy import text
            
            engine = create_db_engine()
            with engine.connect() as conn:
                result = conn.execute(
                    text("""
                        SELECT orderport_api_key_encrypted, orderport_api_token_encrypted
                        FROM organizations
                        WHERE id = :org_id
                    """),
                    {"org_id": organization_id}
                )
                row = result.fetchone()
                
                if row:
                    api_key_encrypted = row[0]
                    api_token_encrypted = row[1]
                    
                    api_key = decrypt_secret(api_key_encrypted) if api_key_encrypted else None
                    api_token = decrypt_secret(api_token_encrypted) if api_token_encrypted else None
                    
                    return api_key, api_token
        except Exception as e:
            self._logger.error(f"Error getting organization credentials: {e}")
        
        return None, None

    def _headers(self) -> Dict[str, str]:
        if not self.api_key or not self.api_key.strip():
            raise ValueError(
                "ORDERPORT_API_KEY is missing! Please set it in the Settings page or environment variables."
            )
        headers: Dict[str, str] = {"x-api-key": self.api_key.strip()}
        if self.api_token and self.api_token.strip():
            headers["x-api-token"] = self.api_token.strip()
        return headers

    @retry(
        reraise=True,
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=8),
        retry=retry_if_exception_type((requests.RequestException, requests.Timeout)),
    )
    def get(self, path: str, params: Optional[Dict[str, Any]] = None, timeout: int = 60) -> requests.Response:
        url = f"{self.base_url.rstrip('/')}/{path.lstrip('/')}"
        self._logger.info("GET %s params=%s timeout=%d", url, params, timeout)
        headers = self._headers()
        # Log headers (but mask API key for security)
        masked_headers = {k: ("***" + v[-4:] if len(v) > 4 else "***") if k == "x-api-key" else v for k, v in headers.items()}
        self._logger.info("Request headers: %s", masked_headers)
        
        # Longer timeout for reports that might take longer
        resp = requests.get(url, headers=headers, params=params, timeout=timeout)
        resp.raise_for_status()
        self._logger.debug("Response %s bytes=%s", resp.status_code, len(resp.content))
        return resp


