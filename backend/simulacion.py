"""Ciclo de monitoreo para la estación simulada controlada desde el tablero."""

import asyncio
from datetime import UTC, datetime
from queue import Queue
from uuid import uuid4

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from backend.ingesta import EstadoEntrada, LecturaEntrada, guardar_estado, guardar_lectura
from iot.modelo import FuenteSimulada

INTERVALO = 5


class Simulacion:
    def __init__(self, dispositivo_id: str):
        self.dispositivo_id = dispositivo_id
        self._tarea: asyncio.Task | None = None
        self._detener = asyncio.Event()
        self._control = asyncio.Lock()
        self._error: str | None = None

    def estado(self) -> dict:
        return {"activa": self._tarea is not None and not self._tarea.done(), "error": self._error}

    async def iniciar(self) -> dict:
        async with self._control:
            if not self.estado()["activa"]:
                fuente = FuenteSimulada(Queue())
                primera = self._capturar(fuente)
                await run_in_threadpool(self._guardar, primera)
                self._error = None
                self._detener.clear()
                self._tarea = asyncio.create_task(self._monitorear(fuente))
            return self.estado()

    async def detener(self) -> dict:
        async with self._control:
            self._detener.set()
            if self._tarea is not None:
                await self._tarea
            self._tarea = None
            self._error = None
            return self.estado()

    def _capturar(self, fuente: FuenteSimulada) -> LecturaEntrada:
        muestra = fuente.tomar_lectura()
        return LecturaEntrada(
            dispositivo_id=self.dispositivo_id,
            lectura_id=f"sim-{uuid4().hex}",
            capturada_en=datetime.now(UTC).replace(microsecond=0),
            ph=round(muestra.ph, 2),
            conductividad_us_cm=round(muestra.ec, 2),
            turbidez_ntu=round(muestra.turb, 2),
        )

    def _guardar(self, lectura: LecturaEntrada) -> None:
        guardar_estado(EstadoEntrada(dispositivo_id=self.dispositivo_id, estado="activo"))
        guardar_lectura(lectura)

    async def _monitorear(self, fuente: FuenteSimulada) -> None:
        pendiente = None
        while not self._detener.is_set():
            try:
                await asyncio.wait_for(self._detener.wait(), timeout=INTERVALO)
                break
            except TimeoutError:
                pass
            if pendiente is None:
                pendiente = self._capturar(fuente)
            try:
                await run_in_threadpool(self._guardar, pendiente)
            except HTTPException as error:
                self._error = str(error.detail)
            else:
                pendiente = None
                self._error = None
