"""Gestión autenticada de cuentas y asignación de estaciones."""

from __future__ import annotations

import hashlib
import json
import secrets
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field

from controllers.auth_controller import require_user
from models.database import conectar, row_dict
from models.settings import (
    ADMIN_USER_ID,
    DEVICE_ID,
    SUPABASE_ADMIN_KEY,
    SUPABASE_KEY,
    SUPABASE_URL,
    es_clave_secreta,
)

router = APIRouter(prefix="/api/v1")


class CambioContrasena(BaseModel):
    contrasena: str = Field(min_length=12, max_length=128)


class AltaUsuario(BaseModel):
    nombre: str = Field(min_length=1, max_length=120)
    correo: str = Field(min_length=3, max_length=254)


def _hash_temporal(contrasena: str, salt: str) -> str:
    digest = hashlib.pbkdf2_hmac("sha256", contrasena.encode(), salt.encode(), 240_000)
    return f"{salt}${digest.hex()}"


def _verificar_hash(contrasena: str, guardado: str | None) -> bool:
    if not guardado or "$" not in guardado:
        return False
    salt, digest = guardado.split("$", 1)
    return secrets.compare_digest(_hash_temporal(contrasena, salt), f"{salt}${digest}")


def obtener_perfil(usuario: dict[str, Any]) -> dict[str, Any]:
    """Carga el perfil de la sesión; el admin se reconoce solo por UID configurado."""
    if not ADMIN_USER_ID:
        # Sin bootstrap configurado, todas las cuentas se tratan como clientes.
        es_admin = False
    else:
        es_admin = secrets.compare_digest(str(usuario["id"]), ADMIN_USER_ID)
    try:
        with conectar() as conn, conn.cursor() as cursor:
            cursor.execute(
                """SELECT id, nombre, correo, rol, debe_cambiar_contrasena,
                          dispositivo_id, contrasena_temporal_hash
                   FROM public.perfiles WHERE id = %s""",
                (usuario["id"],),
            )
            fila = cursor.fetchone()
            if fila is None:
                if not es_admin:
                    raise HTTPException(status_code=403, detail="La cuenta no tiene perfil asignado.")
                # El bootstrap puede ser un usuario ya creado en Auth sin fila perfil.
                cursor.execute(
                    """INSERT INTO public.perfiles (id, nombre, correo, rol, debe_cambiar_contrasena)
                       VALUES (%s, %s, %s, 'administrador', false)
                       ON CONFLICT (id) DO NOTHING
                       RETURNING id, nombre, correo, rol, debe_cambiar_contrasena,
                                 dispositivo_id, contrasena_temporal_hash""",
                    (usuario["id"], usuario.get("email", "Administrador"), usuario.get("email", "")),
                )
                fila = cursor.fetchone()
                if fila is None:
                    raise HTTPException(status_code=503, detail="No se pudo inicializar el perfil administrador.")
            perfil = row_dict(cursor, fila)
            rol = "administrador" if es_admin else "cliente"
            if perfil["rol"] != rol:
                cursor.execute(
                    "UPDATE public.perfiles SET rol = %s WHERE id = %s",
                    (rol, usuario["id"]),
                )
                perfil["rol"] = rol
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail="No se pudo consultar el perfil de la cuenta.") from None

    # El UID configurado prevalece; el rol de perfiles no puede elevar otra cuenta en el API.
    if not es_admin and not perfil["dispositivo_id"]:
        raise HTTPException(status_code=403, detail="La cuenta no tiene una estación asignada.")
    return perfil


def require_account(usuario: dict[str, Any] = Depends(require_user)) -> dict[str, Any]:
    perfil = obtener_perfil(usuario)
    perfil["auth_user"] = usuario
    return perfil


def _requiere_admin(perfil: dict[str, Any]) -> None:
    if perfil["rol"] != "administrador":
        raise HTTPException(status_code=403, detail="Se requiere una cuenta administradora.")


def verificar_acceso_estacion(perfil: dict[str, Any], dispositivo_id: str) -> None:
    if perfil["rol"] == "administrador":
        raise HTTPException(status_code=403, detail="La cuenta administradora solo gestiona usuarios.")
    if perfil["debe_cambiar_contrasena"]:
        raise HTTPException(status_code=428, detail="Cambia la contraseña temporal para continuar.")
    if perfil["dispositivo_id"] != dispositivo_id:
        raise HTTPException(status_code=404, detail="No se encontró la estación solicitada.")


def _admin_key() -> str:
    if not SUPABASE_URL or not SUPABASE_ADMIN_KEY or not es_clave_secreta(SUPABASE_ADMIN_KEY):
        raise HTTPException(
            status_code=503,
            detail="La gestión administrativa de cuentas no está configurada en el servidor.",
        )
    return SUPABASE_ADMIN_KEY


def _admin_auth(method: str, path: str, payload: dict[str, Any] | None = None) -> Any:
    key = _admin_key()
    body = json.dumps(payload).encode() if payload is not None else None
    request = Request(
        f"{SUPABASE_URL}/auth/v1/admin/{path}",
        data=body,
        method=method,
        headers={"apikey": key, "Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=12) as response:
            return json.loads(response.read()) if response.status != 204 else None
    except HTTPError as error:
        if error.code in (400, 422):
            raise HTTPException(status_code=409, detail="Auth rechazó los datos de la cuenta.") from None
        raise HTTPException(status_code=503, detail="No se pudo completar la operación de Auth.") from None
    except (URLError, TimeoutError, json.JSONDecodeError):
        raise HTTPException(status_code=503, detail="No se pudo contactar Supabase Auth.") from None


@router.get("/cuenta")
def cuenta(perfil: dict[str, Any] = Depends(require_account)) -> dict[str, Any]:
    return {
        "rol": perfil["rol"],
        "debe_cambiar_contrasena": perfil["debe_cambiar_contrasena"],
        "dispositivo_id": perfil["dispositivo_id"],
    }


@router.post("/cuenta/contrasena")
def cambiar_contrasena(
    datos: CambioContrasena,
    authorization: str | None = Header(default=None),
    perfil: dict[str, Any] = Depends(require_account),
) -> dict[str, bool]:
    if not perfil["debe_cambiar_contrasena"]:
        raise HTTPException(status_code=409, detail="La cuenta no requiere cambio inicial de contraseña.")
    if _verificar_hash(datos.contrasena, perfil.get("contrasena_temporal_hash")):
        raise HTTPException(status_code=422, detail="La nueva contraseña debe ser distinta a la temporal.")
    if not authorization or not SUPABASE_KEY:
        raise HTTPException(status_code=503, detail="No se pudo actualizar la contraseña.")
    request = Request(
        f"{SUPABASE_URL}/auth/v1/user",
        data=json.dumps({"password": datos.contrasena}).encode(),
        method="PUT",
        headers={
            "apikey": SUPABASE_KEY,
            "Authorization": authorization,
            "Content-Type": "application/json",
        },
    )
    try:
        with urlopen(request, timeout=12):
            pass
    except HTTPError as error:
        if error.code in (400, 422):
            raise HTTPException(status_code=422, detail="Auth rechazó la nueva contraseña.") from None
        raise HTTPException(status_code=503, detail="No se pudo actualizar la contraseña.") from None
    except (URLError, TimeoutError):
        raise HTTPException(status_code=503, detail="No se pudo contactar Supabase Auth.") from None
    try:
        with conectar() as conn, conn.cursor() as cursor:
            cursor.execute(
                "UPDATE public.perfiles SET debe_cambiar_contrasena = false, contrasena_temporal_hash = NULL WHERE id = %s",
                (perfil["id"],),
            )
    except Exception:
        # Auth ya cambió la contraseña: marcar la cuenta como pendiente es fallo seguro.
        raise HTTPException(status_code=503, detail="La contraseña cambió; el perfil requiere sincronización.") from None
    return {"actualizada": True}


@router.get("/admin/usuarios")
def listar_usuarios(perfil: dict[str, Any] = Depends(require_account)) -> dict[str, list[dict[str, Any]]]:
    _requiere_admin(perfil)
    try:
        with conectar() as conn, conn.cursor() as cursor:
            cursor.execute(
                """SELECT id, nombre, correo, dispositivo_id, debe_cambiar_contrasena
                   FROM public.perfiles WHERE rol = 'cliente' ORDER BY nombre, correo"""
            )
            return {"usuarios": [row_dict(cursor, fila) for fila in cursor.fetchall()]}
    except HTTPException:
        raise
    except Exception:
        raise HTTPException(status_code=503, detail="No se pudo consultar la lista de usuarios.") from None


@router.post("/admin/usuarios", status_code=201)
def crear_usuario(
    datos: AltaUsuario,
    response: Response,
    perfil: dict[str, Any] = Depends(require_account),
) -> dict[str, Any]:
    _requiere_admin(perfil)
    response.headers["Cache-Control"] = "no-store"
    response.headers["Pragma"] = "no-cache"
    correo = datos.correo.strip().lower()
    nombre = datos.nombre.strip()
    if not nombre or not correo:
        raise HTTPException(status_code=422, detail="Nombre y correo son obligatorios.")
    temporal = "Ha-" + secrets.token_urlsafe(24) + "-9a"
    usuario = _admin_auth(
        "POST",
        "users",
        {"email": correo, "password": temporal, "email_confirm": True},
    )
    auth_user = usuario.get("user", usuario) if isinstance(usuario, dict) else {}
    user_id = auth_user.get("id")
    if not user_id:
        raise HTTPException(status_code=503, detail="Auth no devolvió el identificador de usuario.")
    salt = secrets.token_hex(16)
    try:
        with conectar() as conn, conn.cursor() as cursor:
            cursor.execute(
                """INSERT INTO public.perfiles
                       (id, nombre, correo, rol, debe_cambiar_contrasena, dispositivo_id, contrasena_temporal_hash)
                   VALUES (%s, %s, %s, 'cliente', true, %s, %s)
                   ON CONFLICT (id) DO UPDATE SET
                       nombre = EXCLUDED.nombre,
                       correo = EXCLUDED.correo,
                       rol = 'cliente',
                       debe_cambiar_contrasena = true,
                       dispositivo_id = EXCLUDED.dispositivo_id,
                       contrasena_temporal_hash = EXCLUDED.contrasena_temporal_hash
                   RETURNING id, nombre, correo, dispositivo_id, debe_cambiar_contrasena""",
                (user_id, nombre, correo, DEVICE_ID, _hash_temporal(temporal, salt)),
            )
            perfil_nuevo = row_dict(cursor, cursor.fetchone())
    except Exception:
        # Compensación: no dejar un Auth user huérfano si falla el registro del perfil.
        try:
            _admin_auth("DELETE", f"users/{user_id}")
        except HTTPException:
            pass
        raise HTTPException(status_code=503, detail="No se pudo guardar el perfil de la cuenta.") from None
    return {"usuario": perfil_nuevo, "contrasena_temporal": temporal}
