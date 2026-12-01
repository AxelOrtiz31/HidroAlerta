"""Capa de controladores de HidroAlerta: autenticación, ingesta, estaciones y vistas web."""

from controllers.auth_controller import router as auth_router
from controllers.cuentas_controller import router as cuentas_router
from controllers.estaciones_controller import router as estaciones_router
from controllers.estaciones_controller import simulacion
from controllers.ingesta_controller import router as ingesta_router
from controllers.web_controller import router as web_router

__all__ = [
    "auth_router",
    "cuentas_router",
    "estaciones_router",
    "ingesta_router",
    "simulacion",
    "web_router",
]
