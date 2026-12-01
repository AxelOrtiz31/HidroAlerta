"""Controlador de ingesta HTTP de mediciones y estado para estaciones IoT."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from controllers.auth_controller import autorizar_dispositivo
from models.esquemas import EstadoEntrada, LecturaEntrada
from models.repositorio import guardar_estado, guardar_lectura

router = APIRouter(prefix="/api/v1")


@router.post("/lecturas", status_code=201, dependencies=[Depends(autorizar_dispositivo)])
def publicar_lectura(lectura: LecturaEntrada, response: Response) -> dict[str, str]:
    response.status_code, resultado = guardar_lectura(lectura)
    return resultado


@router.post("/estado", dependencies=[Depends(autorizar_dispositivo)])
def publicar_estado(estado: EstadoEntrada) -> dict[str, str]:
    return guardar_estado(estado)
