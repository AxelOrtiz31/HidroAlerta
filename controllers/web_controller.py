"""Controlador de entrega de vistas HTML para acceso y tablero web."""

from __future__ import annotations

from fastapi import APIRouter
from fastapi.responses import FileResponse

from models.settings import WEB_DIR

router = APIRouter()


@router.get("/", include_in_schema=False)
@router.get("/index.html", include_in_schema=False)
def login() -> FileResponse:
    return FileResponse(WEB_DIR / "index.html")


@router.get("/dashboard.html", include_in_schema=False)
@router.get("/interfaces/dashboard.html", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(WEB_DIR / "interfaces" / "dashboard.html")


@router.get("/admin-usuarios.html", include_in_schema=False)
def admin_usuarios() -> FileResponse:
    return FileResponse(WEB_DIR / "admin-usuarios.html")


@router.get("/cambiar-contrasena.html", include_in_schema=False)
def cambiar_contrasena() -> FileResponse:
    return FileResponse(WEB_DIR / "cambiar-contrasena.html")
