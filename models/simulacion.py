"""Modelos de simulación: monitoreo interno de FastAPI y estación virtual HTTP con cola FIFO."""

from __future__ import annotations

import asyncio
import json
import random
import secrets
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone
from itertools import cycle
from uuid import uuid4

from fastapi import HTTPException
from starlette.concurrency import run_in_threadpool

from models.esquemas import EstadoEntrada, LecturaEntrada
from models.repositorio import desconectar_si_es_ultimo_contacto, guardar_lectura, registrar_contacto

INTERVALO = 5
CAPACIDAD_COLA = 60
LIMITES_FISICOS = {"ph": (0, 14), "cond": (0, 2000), "turb": (0, 100), "dist": (2, 400)}
MUESTRAS_DEMO = (
    # pH, conductividad (µS/cm), turbidez (NTU), distancia a la superficie (cm).
    (7.00, 600.0, 4.0, 120.0),
    (7.03, 612.0, 4.2, 119.0),
    (6.98, 591.0, 3.8, 121.0),
    (7.90, 895.0, 0.1, 120.0),  # Combinación atípica dentro del perfil.
    (7.01, 605.0, 4.1, 120.0),
    (7.60, 800.0, 18.0, 80.0),  # Crecida rápida con aumento de turbidez.
    (7.50, 760.0, 13.0, 45.0),  # Nivel superior al umbral de la demo.
    (7.01, 604.0, 4.0, 120.0),
)


class Simulacion:
    """Ciclo asíncrono de monitoreo para la estación simulada controlada desde el tablero web."""

    def __init__(self, dispositivo_id: str):
        self.dispositivo_id = dispositivo_id
        self._tarea: asyncio.Task | None = None
        self._detener = asyncio.Event()
        self._control = asyncio.Lock()
        self._error: str | None = None
        self._ultimo_contacto: datetime | None = None

    def estado(self) -> dict:
        return {
            "activa": self._tarea is not None and not self._tarea.done(),
            "error": self._error,
        }

    async def iniciar(self) -> dict:
        async with self._control:
            if not self.estado()["activa"]:
                muestras = cycle(MUESTRAS_DEMO)
                primera = self._capturar(*next(muestras))
                await run_in_threadpool(self._guardar, primera)
                self._error = None
                self._detener.clear()
                self._tarea = asyncio.create_task(self._monitorear(muestras))
            return self.estado()

    async def detener(self) -> dict:
        async with self._control:
            self._detener.set()
            if self._tarea is not None:
                await self._tarea
            self._tarea = None
            self._error = None
            if self._ultimo_contacto is not None:
                try:
                    await run_in_threadpool(
                        desconectar_si_es_ultimo_contacto, self.dispositivo_id, self._ultimo_contacto
                    )
                except HTTPException as error:
                    self._error = str(error.detail)
                else:
                    self._ultimo_contacto = None
            return self.estado()

    def _capturar(
        self, ph: float, conductividad_us_cm: float, turbidez_ntu: float, distancia_cm: float
    ) -> LecturaEntrada:
        return LecturaEntrada(
            dispositivo_id=self.dispositivo_id,
            lectura_id=f"sim-{uuid4().hex}",
            capturada_en=datetime.now(UTC).replace(microsecond=0),
            ph=ph,
            conductividad_us_cm=conductividad_us_cm,
            turbidez_ntu=turbidez_ntu,
            distancia_cm=distancia_cm,
        )

    def _guardar(self, lectura: LecturaEntrada) -> None:
        self._ultimo_contacto = registrar_contacto(
            EstadoEntrada(dispositivo_id=self.dispositivo_id, estado="activo")
        )
        guardar_lectura(lectura)

    async def _monitorear(self, muestras: Iterator[tuple[float, float, float, float]]) -> None:
        pendiente = None
        while not self._detener.is_set():
            try:
                await asyncio.wait_for(self._detener.wait(), timeout=INTERVALO)
                break
            except TimeoutError:
                pass
            if pendiente is None:
                pendiente = self._capturar(*next(muestras))
            try:
                await run_in_threadpool(self._guardar, pendiente)
            except HTTPException as error:
                self._error = str(error.detail)
            else:
                pendiente = None
                self._error = None


class EstacionVirtualHTTP:
    """Modelo interno del emisor HTTP esp32-01 con cola FIFO de 60 muestras y reintentos."""

    def __init__(
        self,
        url: str = "http://localhost:8000/api/v1",
        token: str = "token-demo-cambiar",
        dispositivo: str = "esp32-01",
        periodo: float = 5.0,
        ruido: bool = False,
        ph: float = 7.1,
        cond: float = 600.0,
        turb: float = 4.0,
        dist: float = 120.0,
    ):
        self.url = url.rstrip("/")
        self.token = token
        self.dispositivo = dispositivo
        self.periodo = periodo
        self.ruido = ruido
        self.valores = {"ph": ph, "cond": cond, "turb": turb, "dist": dist}
        self.fallo = False
        self.corte = False
        self.arranque = secrets.token_hex(2)
        self.secuencia = 0
        self.cola: deque[dict] = deque()
        self.perdidas = self.rechazadas = self.enviadas = 0
        self.candado = threading.Lock()
        self.activo = True

    @staticmethod
    def log(texto: str) -> None:
        print(f"{datetime.now().strftime('%H:%M:%S')} {texto}", flush=True)

    def _post(self, ruta: str, cuerpo: dict) -> tuple[int, str]:
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(
            self.url + ruta,
            data=datos,
            method="POST",
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self.token}",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=6) as resp:
                return resp.status, resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as err:
            return err.code, err.read().decode("utf-8", "replace")
        except Exception as err:
            return -1, str(err)

    def _crear_muestra(self, cuando: datetime, ph: float, ce: float, tu: float, dist: float) -> dict:
        self.secuencia += 1
        return {
            "dispositivo_id": self.dispositivo,
            "lectura_id": f"arranque-{self.arranque}-{self.secuencia:04d}",
            "capturada_en": cuando.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ph": round(ph, 2),
            "conductividad_us_cm": round(ce, 1),
            "turbidez_ntu": round(tu, 1),
            "distancia_cm": round(dist, 1),
        }

    def _encolar(self, muestra: dict) -> None:
        if len(self.cola) >= CAPACIDAD_COLA:
            viejo = self.cola.popleft()
            self.perdidas += 1
            self.log(f"[cola] LLENA: se descarta la más antigua {viejo['lectura_id']}")
        self.cola.append(muestra)

    def _leer_controles(self) -> dict[str, float]:
        valores = dict(self.valores)
        if self.ruido:
            valores["ph"] += random.uniform(-0.03, 0.03)
            valores["cond"] += random.uniform(-5, 5)
            valores["turb"] += random.uniform(-0.2, 0.2)
            valores["dist"] += random.uniform(-1, 1)
        for clave, (lo, hi) in LIMITES_FISICOS.items():
            valores[clave] = min(max(valores[clave], lo), hi)
        return valores

    def capturar(self) -> bool:
        if self.fallo:
            self.log("[captura] FALLO conductividad: lectura inválida, se omite la muestra")
            return False
        valores = self._leer_controles()
        muestra = self._crear_muestra(
            datetime.now(timezone.utc),
            valores["ph"],
            valores["cond"],
            valores["turb"],
            valores["dist"],
        )
        self._encolar(muestra)
        return True

    def enviar_estado(self) -> bool:
        cuerpo = {"dispositivo_id": self.dispositivo, "estado": "activo", "detalle": None}
        if self.fallo:
            cuerpo.update(estado="fallo", detalle="conductividad: lectura inválida")
        codigo, _ = self._post("/estado", cuerpo)
        return codigo == 200

    def enviar_siguiente(self) -> bool:
        if not self.cola:
            return False
        muestra = self.cola[0]
        codigo, _ = self._post("/lecturas", muestra)
        if codigo in (200, 201):
            self.cola.popleft()
            self.enviadas += 1
            return bool(self.cola)
        if codigo in (400, 401, 404, 409, 422):
            self.cola.popleft()
            self.rechazadas += 1
            return bool(self.cola)
        return False

    def ciclo(self) -> None:
        with self.candado:
            self.capturar()
            if self.corte or not self.enviar_estado():
                return
        limite = time.monotonic() + self.periodo - 0.5
        while time.monotonic() < limite and self.activo:
            with self.candado:
                if self.corte or not self.enviar_siguiente():
                    break

    def llenar(self) -> None:
        with self.candado:
            valores = self._leer_controles()
            ahora = datetime.now(timezone.utc)
            for i in range(60, -1, -1):
                self._encolar(
                    self._crear_muestra(
                        ahora - timedelta(seconds=5 * i),
                        valores["ph"],
                        valores["cond"],
                        valores["turb"],
                        valores["dist"],
                    )
                )
