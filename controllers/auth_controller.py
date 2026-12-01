"""Controlador de autenticación (Supabase Auth / token de dispositivo) y configuración pública."""

from __future__ import annotations

import json
import os
from hmac import compare_digest
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, Header, HTTPException
from fastapi.responses import Response

from models.settings import (
    DEVICE_ID,
    SUPABASE_KEY,
    SUPABASE_URL,
    es_clave_publica,
    es_clave_secreta,
)

router = APIRouter()


@router.get("/config-entorno.js", include_in_schema=False)
def config_entorno() -> Response:
    """Expone únicamente configuración pública de Supabase para el navegador."""
    url = os.getenv("SUPABASE_URL", SUPABASE_URL).strip().rstrip("/")
    clave_bruta = (
        os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_KEY", SUPABASE_KEY)
    ).strip()

    aviso = None
    if clave_bruta and es_clave_secreta(clave_bruta):
        clave = ""
        aviso = (
            "SUPABASE_PUBLISHABLE_KEY contiene una clave secreta; "
            "no se envía al navegador."
        )
    else:
        clave = clave_bruta if es_clave_publica(clave_bruta) else ""

    ajustes = {
        "supabaseUrl": url,
        "supabasePublishableKey": clave,
        "dispositivoId": DEVICE_ID,
    }
    script = (
        "window.HIDROALERTA_CONFIG = Object.assign("
        f"window.HIDROALERTA_CONFIG || {{}}, {json.dumps(ajustes)});\n"
    )
    if aviso:
        script += f"console.error({json.dumps(aviso, ensure_ascii=False)});\n"
    return Response(
        script,
        media_type="text/javascript",
        headers={"Cache-Control": "no-store"},
    )


def require_user(authorization: str | None = Header(default=None)) -> dict[str, Any]:
    """Verifica el token Bearer de sesión contra Supabase Auth."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail="Inicia sesión para consultar el tablero.",
        )
    if not SUPABASE_URL or not es_clave_publica(SUPABASE_KEY):
        raise HTTPException(
            status_code=503,
            detail="Falta la configuración pública de Supabase.",
        )

    solicitud = Request(
        SUPABASE_URL + "/auth/v1/user",
        headers={"apikey": SUPABASE_KEY, "Authorization": authorization},
    )
    try:
        with urlopen(solicitud, timeout=8) as respuesta:
            usuario = json.loads(respuesta.read())
    except HTTPError as error:
        if error.code in (401, 403):
            raise HTTPException(
                status_code=401,
                detail="La sesión venció. Inicia sesión de nuevo.",
            ) from None
        raise HTTPException(
            status_code=503,
            detail="No se pudo verificar la sesión con Supabase Auth.",
        ) from None
    except (URLError, TimeoutError, json.JSONDecodeError):
        raise HTTPException(
            status_code=503,
            detail="No se pudo verificar la sesión con Supabase Auth.",
        ) from None
    if not isinstance(usuario, dict) or not usuario.get("id"):
        raise HTTPException(status_code=401, detail="La sesión no es válida.")
    return usuario


def autorizar_dispositivo(authorization: str | None = Header(default=None)) -> None:
    """Valida el token Bearer privado del dispositivo IoT."""
    token = os.getenv("DEVICE_TOKEN", "").strip()
    if not token:
        raise HTTPException(
            status_code=503,
            detail="Ingesta de dispositivos sin configurar.",
        )
    esquema, _, credencial = (authorization or "").partition(" ")
    if esquema.lower() != "bearer" or not compare_digest(credencial.encode(), token.encode()):
        raise HTTPException(status_code=401, detail="Token de dispositivo incorrecto.")
