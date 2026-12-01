
from __future__ import annotations

import base64
import json
import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import APIRouter
from fastapi.responses import Response

# Ruta a la raíz del proyecto
RAIZ_REPO = Path(__file__).resolve().parent.parent

# Cargar variables del archivo .env
load_dotenv(RAIZ_REPO / ".env")

router = APIRouter()


def es_clave_secreta(clave: str) -> bool:
    """Detecta claves que jamás deben llegar al navegador."""
    if clave.startswith("sb_secret_"):
        return True

    partes = clave.split(".")

    if len(partes) == 3:
        try:
            carga = json.loads(
                base64.urlsafe_b64decode(
                    partes[1] + "=" * (-len(partes[1]) % 4)
                )
            )
            return carga.get("role") == "service_role"

        except (ValueError, json.JSONDecodeError):
            return False

    return False


@router.get("/config-entorno.js", include_in_schema=False)
def config_entorno() -> Response:

    url = os.getenv("SUPABASE_URL", "").strip()
    clave = os.getenv("SUPABASE_PUBLISHABLE_KEY", "").strip()

    aviso = None

    if clave and es_clave_secreta(clave):
        clave = ""
        aviso = (
            "SUPABASE_PUBLISHABLE_KEY contiene una clave secreta; "
            "no se envía al navegador."
        )

    publica = {
        "supabaseUrl": url,
        "supabasePublishableKey": clave
    }

    cuerpo = (
        "window.HIDROALERTA_CONFIG = Object.assign("
        "window.HIDROALERTA_CONFIG || {}, "
        f"{json.dumps(publica)});\n"
    )

    if aviso:
        cuerpo += f"console.error({json.dumps(aviso, ensure_ascii=False)});\n"

    return Response(
        cuerpo,
        media_type="text/javascript",
        headers={"Cache-Control": "no-store"}
    )
