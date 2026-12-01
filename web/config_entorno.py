from __future__ import annotations

import base64
import json
import os
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import Response

RAIZ_REPO = Path(__file__).resolve().parent.parent

router = APIRouter()


def cargar_env(ruta: Path = RAIZ_REPO / ".env") -> None:
    """Lee un .env sencillo (CLAVE=valor) sin sobrescribir variables ya definidas."""
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding="utf-8").splitlines():
        linea = linea.strip()
        if not linea or linea.startswith("#") or "=" not in linea:
            continue
        clave, valor = linea.split("=", 1)
        clave = clave.strip().removeprefix("export ").strip()
        valor = valor.strip().strip('"').strip("'")
        os.environ.setdefault(clave, valor)


def es_clave_secreta(clave: str) -> bool:
    """Detecta claves que jamás deben llegar al navegador."""
    if clave.startswith("sb_secret_"):
        return True
    partes = clave.split(".")
    if len(partes) == 3:
        try:
            carga = json.loads(base64.urlsafe_b64decode(partes[1] + "=" * (-len(partes[1]) % 4)))
            return carga.get("role") == "service_role"
        except (ValueError, json.JSONDecodeError):
            return False
    return False


@router.get("/config-entorno.js", include_in_schema=False)
def config_entorno() -> Response:
    cargar_env()
    url = os.environ.get("SUPABASE_URL", "").strip()
    clave = os.environ.get("SUPABASE_PUBLISHABLE_KEY", "").strip()
    aviso = None
    if clave and es_clave_secreta(clave):
        clave = ""
        aviso = "SUPABASE_PUBLISHABLE_KEY contiene una clave secreta; no se envía al navegador."
    publica = {"supabaseUrl": url, "supabasePublishableKey": clave}
    cuerpo = f"window.HIDROALERTA_CONFIG = Object.assign(window.HIDROALERTA_CONFIG || {{}}, {json.dumps(publica)});\n"
    if aviso:
        cuerpo += f"console.error({json.dumps(aviso, ensure_ascii=False)});\n"
    return Response(cuerpo, media_type="text/javascript", headers={"Cache-Control": "no-store"})