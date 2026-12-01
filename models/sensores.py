"""Modelo de lecturas de sensores, reglas locales y fuentes de datos (Simulador / HTTP / MQTT)."""

import json
import queue
import random
import threading
import time
from dataclasses import dataclass
from datetime import datetime

LIMITES = {
    "ph": (6.5, 8.5),
    "ec": (0, 800),
    "turb": (0, 50),
}
NOMBRES = {"ph": "pH", "ec": "Conductividad", "turb": "Turbidez"}
DIST_MIN_CM = 20
ALTURA_SENSOR_CM = 200
BROKER = "broker.hivemq.com"
TEMA = "agua/rodrigo123/datos"


@dataclass
class Lectura:
    ph: float
    ec: float
    turb: float
    dist: float
    hora: str = ""

    def __post_init__(self):
        if not self.hora:
            self.hora = datetime.now().strftime("%H:%M:%S")

    @property
    def nivel_pct(self) -> float:
        pct = (ALTURA_SENSOR_CM - self.dist) / ALTURA_SENSOR_CM * 100
        return max(0.0, min(100.0, pct))


def evaluar(lectura: Lectura) -> dict:
    alertas = {}
    for clave, (minimo, maximo) in LIMITES.items():
        valor = getattr(lectura, clave)
        if not minimo <= valor <= maximo:
            alertas[clave] = f"{NOMBRES[clave]} fuera de rango ({valor:.1f})"
    if lectura.dist < DIST_MIN_CM:
        alertas["dist"] = f"Nivel crítico: agua a {lectura.dist:.0f} cm del sensor"
    return alertas


class FuenteSimulada:
    """Genera lecturas sintéticas con caminata aleatoria, ruido gaussiano y eventos ocasionales."""

    NORMAL = {"ph": 7.4, "ec": 400, "turb": 15, "dist": 120}
    PASEO = {"ph": (7.0, 7.9), "ec": (250, 650), "turb": (5, 35), "dist": (90, 150)}
    PASO = {"ph": 0.08, "ec": 20, "turb": 1.5, "dist": 3.0}
    RUIDO = {"ph": 0.1, "ec": 15, "turb": 1.5, "dist": 1.0}
    EVENTOS = {
        "normal": {},
        "descarga": {"ph": 4.2, "ec": 1500, "turb": 70},
        "crecida": {"dist": 12},
    }
    PROB_EVENTO = 0.025

    def __init__(self, salida: queue.Queue, intervalo: float = 2.0):
        self.salida = salida
        self.intervalo = intervalo
        self.evento = "normal"
        self.manual = None
        self.eventos_aleatorios = True
        self.evento_auto = None
        self._auto_obj = {}
        self._auto_restante = 0
        self._activa = False
        self._gen = 0
        self._base = dict(self.NORMAL)
        self._valores = dict(self.NORMAL)

    def iniciar(self):
        if self._activa:
            return
        self._activa = True
        self._gen += 1
        threading.Thread(target=self._bucle, args=(self._gen,), daemon=True).start()

    def detener(self):
        self._activa = False

    def provocar(self, evento: str):
        self.evento = evento
        self.manual = None
        self._terminar_auto()

    def _caminata(self):
        for k, (lo, hi) in self.PASEO.items():
            paso = self.PASO[k]
            self._base[k] = min(hi, max(lo, self._base[k] + random.uniform(-paso, paso)))

    def _iniciar_auto(self):
        tipo = random.choice(["descarga", "crecida"])
        if tipo == "descarga":
            ph = random.uniform(3.5, 5.5) if random.random() < 0.6 else random.uniform(9.5, 11.5)
            obj = {"ph": ph, "ec": random.uniform(1000, 1900), "turb": random.uniform(60, 95)}
        else:
            obj = {"dist": random.uniform(5, 17)}
        self.evento_auto, self._auto_obj = tipo, obj
        self._auto_restante = random.randint(5, 10)

    def _terminar_auto(self):
        self.evento_auto, self._auto_obj, self._auto_restante = None, {}, 0

    def _objetivo(self):
        if self.manual:
            return dict(self.manual)
        if self.evento != "normal":
            return {**self._base, **self.EVENTOS[self.evento]}
        if self.eventos_aleatorios:
            if self.evento_auto:
                self._auto_restante -= 1
                if self._auto_restante <= 0:
                    self._terminar_auto()
            elif random.random() < self.PROB_EVENTO:
                self._iniciar_auto()
        else:
            self._terminar_auto()
        return {**self._base, **self._auto_obj}

    def tomar_lectura(self):
        self._caminata()
        objetivo = self._objetivo()
        for k in self._valores:
            self._valores[k] += (objetivo[k] - self._valores[k]) * 0.5
        v = {k: random.gauss(self._valores[k], self.RUIDO[k]) for k in self._valores}
        return Lectura(v["ph"], max(0, v["ec"]), max(0, v["turb"]), max(0, v["dist"]))

    def _bucle(self, gen):
        while self._activa and gen == self._gen:
            self.salida.put(self.tomar_lectura())
            time.sleep(self.intervalo)


class FuenteHTTP:
    """Recibe las lecturas enviadas por HTTP con el contrato HidroAlerta v1."""

    SEGUNDOS_SIN_CONTACTO = 15

    def __init__(self, salida: queue.Queue):
        self.salida = salida
        self._activa = False
        self._ultimo_contacto = None

    def iniciar(self):
        self._activa = True

    def detener(self):
        self._activa = False

    @property
    def conectado(self) -> bool:
        return (
            self._ultimo_contacto is not None
            and time.monotonic() - self._ultimo_contacto < self.SEGUNDOS_SIN_CONTACTO
        )

    def contacto(self):
        self._ultimo_contacto = time.monotonic()

    def recibir(self, lectura: Lectura):
        self.contacto()
        if self._activa:
            self.salida.put(lectura)


class FuenteMQTT:
    """Recibe las lecturas publicadas por la ESP32 de Wokwi vía MQTT."""

    def __init__(self, salida: queue.Queue):
        self.salida = salida
        self.cliente = None
        self.conectado = False

    def iniciar(self):
        import paho.mqtt.client as mqtt

        self.cliente = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.cliente.on_connect = self._al_conectar
        self.cliente.on_disconnect = self._al_desconectar
        self.cliente.on_message = self._al_recibir
        self.cliente.connect_async(BROKER, 1883, keepalive=30)
        self.cliente.loop_start()

    def detener(self):
        self.conectado = False
        if self.cliente:
            self.cliente.loop_stop()
            self.cliente.disconnect()
            self.cliente = None

    def _al_conectar(self, cliente, userdata, flags, reason_code, properties):
        if reason_code == 0:
            cliente.subscribe(TEMA)
            self.conectado = True

    def _al_desconectar(self, cliente, userdata, flags, reason_code, properties):
        self.conectado = False

    def _al_recibir(self, cliente, userdata, msg):
        try:
            d = json.loads(msg.payload)
            self.salida.put(
                Lectura(float(d["ph"]), float(d["ec"]), float(d["turb"]), float(d["dist"]))
            )
        except (ValueError, KeyError, TypeError):
            pass
