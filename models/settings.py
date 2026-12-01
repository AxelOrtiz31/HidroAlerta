"""Configuración centralizada de entorno y validación de claves de Supabase."""

from __future__ import annotations

import base64
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VIEWS_DIR = ROOT / "views"
WEB_DIR = VIEWS_DIR / "web"
IOT_VIEWS_DIR = VIEWS_DIR / "iot"
DATOS_DIR = ROOT / "datos"


def _cargar_env(ruta_env: Path) -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(ruta_env)
    except ModuleNotFoundError:
        if not ruta_env.is_file():
            return
        for linea in ruta_env.read_text(encoding="utf-8").splitlines():
            texto = linea.strip()
            if not texto or texto.startswith("#") or "=" not in texto:
                continue
            clave, _, valor = texto.partition("=")
            os.environ.setdefault(clave.strip(), valor.strip().strip("'\""))


_cargar_env(ROOT / ".env")

SUPABASE_URL = os.getenv("SUPABASE_URL", "").strip().rstrip("/")
SUPABASE_KEY = (os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_KEY", "")).strip()
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DEVICE_TOKEN = os.getenv("DEVICE_TOKEN", "").strip()
DEVICE_ID = os.getenv("DISPOSITIVO_ID", "esp32-01").strip() or "esp32-01"
SUPABASE_ADMIN_KEY = (
    os.getenv("SUPABASE_SECRET_KEY")
    or os.getenv("SUPABASE_SERVICE_ROLE_KEY")
    or ""
).strip()
ADMIN_USER_ID = os.getenv("ADMIN_USER_ID", "").strip()


def rol_jwt(clave: str) -> str | None:
    """Obtiene el campo role de un JWT únicamente para clasificar la clave antes de exponerla."""
    partes = clave.split(".")
    if len(partes) != 3:
        return None
    try:
        carga = partes[1] + "=" * (-len(partes[1]) % 4)
        return json.loads(base64.urlsafe_b64decode(carga)).get("role")
    except (ValueError, json.JSONDecodeError):
        return None


def es_clave_secreta(clave: str) -> bool:
    """Detecta claves administrativas que jamás deben llegar al navegador."""
    if clave.startswith("sb_secret_"):
        return True
    return clave.startswith("eyJ") and rol_jwt(clave) == "service_role"


def es_clave_publica(clave: str) -> bool:
    """Comprueba que la clave sea publicable o anon para el cliente web."""
    if not clave or es_clave_secreta(clave):
        return False
    if clave.startswith("sb_publishable_"):
        return True
    return clave.startswith("eyJ") and rol_jwt(clave) == "anon"
