"""Controlador de consultas autenticadas de estaciones, histórico, alertas y simulación."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from controllers.cuentas_controller import require_account, verificar_acceso_estacion
from models.repositorio import (
    obtener_alertas,
    obtener_estacion,
    obtener_lecturas,
    verificar_estacion_demo,
)
from models.settings import DEVICE_ID
from models.simulacion import Simulacion

router = APIRouter(prefix="/api/v1/estaciones")
simulacion = Simulacion(DEVICE_ID)


@router.get("/{dispositivo_id}/simulacion")
async def estado_simulacion(
    dispositivo_id: str,
    _user: dict[str, Any] = Depends(require_account),
) -> dict[str, Any]:
    verificar_acceso_estacion(_user, dispositivo_id)
    verificar_estacion_demo(dispositivo_id)
    return simulacion.estado()


@router.post("/{dispositivo_id}/simulacion/iniciar")
async def iniciar_simulacion(
    dispositivo_id: str,
    _user: dict[str, Any] = Depends(require_account),
) -> dict[str, Any]:
    verificar_acceso_estacion(_user, dispositivo_id)
    verificar_estacion_demo(dispositivo_id)
    return await simulacion.iniciar()


@router.post("/{dispositivo_id}/simulacion/detener")
async def detener_simulacion(
    dispositivo_id: str,
    _user: dict[str, Any] = Depends(require_account),
) -> dict[str, Any]:
    verificar_acceso_estacion(_user, dispositivo_id)
    verificar_estacion_demo(dispositivo_id)
    return await simulacion.detener()


@router.get("/{dispositivo_id}")
def get_station(
    dispositivo_id: str,
    _user: dict[str, Any] = Depends(require_account),
) -> dict[str, Any]:
    verificar_acceso_estacion(_user, dispositivo_id)
    return obtener_estacion(dispositivo_id)


@router.get("/{dispositivo_id}/lecturas")
def get_readings(
    dispositivo_id: str,
    minutos: int = Query(default=5),
    hasta: AwareDatetime | None = Query(default=None),
    _user: dict[str, Any] = Depends(require_account),
) -> list[dict[str, Any]]:
    verificar_acceso_estacion(_user, dispositivo_id)
    return obtener_lecturas(dispositivo_id, minutos, hasta=(hasta or datetime.now(UTC)))


@router.get("/{dispositivo_id}/alertas")
def get_alerts(
    dispositivo_id: str,
    minutos: int = Query(default=5),
    hasta: AwareDatetime | None = Query(default=None),
    _user: dict[str, Any] = Depends(require_account),
) -> list[dict[str, Any]]:
    verificar_acceso_estacion(_user, dispositivo_id)
    return obtener_alertas(dispositivo_id, minutos, hasta=(hasta or datetime.now(UTC)))
