#!/usr/bin/env python3
"""
HidroAlerta · Simulador de la estación esp32-01 en Python (sin dependencias).

Hace exactamente lo mismo que el firmware de Wokwi, pero en tu computadora:
  - Cada 5 s captura pH, conductividad y turbidez (valores que tú controlas).
  - Envía primero POST /estado y después vacía la cola con POST /lecturas.
  - Cola FIFO de 60 muestras: si se llena descarta la más antigua y cuenta la pérdida.
  - Reintenta con la misma lectura_id y hora si el servidor falla (5xx o sin respuesta).
  - Retira la muestra si el servidor la rechaza (401, 404, 409, 422).

Uso:
  python simulador.py                                    # usa http://localhost:8000/api/v1
                                                         (arranca antes: python servidor.py --fuente wokwi_http)
  python simulador.py --url https://xxxx.trycloudflare.com/api/v1 --token mi-token
  python simulador.py --ruido                            # agrega pequeña variación a las lecturas

Comandos mientras corre (escribe y presiona Enter):
  ph 7.5 | cond 800 | turb 35   cambia el valor de un "potenciómetro"
  dist 12                        distancia del sensor al agua en cm (12 = crecida)
  fallo                          activa/desactiva el fallo de conductividad
  corte                          activa/desactiva un corte de red simulado
  llenar                         agrega 61 muestras de prueba a la cola (RF-20)
  e                              muestra el estado interno
  h                              ayuda
  q                              salir
"""
import argparse
import json
import random
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request
from collections import deque
from datetime import datetime, timedelta, timezone

CAPACIDAD = 60
LIMITES_FISICOS = {"ph": (0, 14), "cond": (0, 2000), "turb": (0, 100), "dist": (2, 400)}


class Estacion:
    def __init__(self, args):
        self.url = args.url.rstrip("/")
        self.token = args.token
        self.dispositivo = args.dispositivo
        self.periodo = args.periodo
        self.ruido = args.ruido
        self.valores = {"ph": args.ph, "cond": args.cond, "turb": args.turb, "dist": args.dist}
        self.fallo = False
        self.corte = False
        self.arranque = secrets.token_hex(2)            # p. ej. "a7f3"
        self.secuencia = 0
        self.cola = deque()
        self.perdidas = self.rechazadas = self.enviadas = 0
        self.candado = threading.Lock()
        self.activo = True

    # ------------------------------------------------------------ utilidades
    @staticmethod
    def log(texto):
        print(f"{datetime.now().strftime('%H:%M:%S')} {texto}", flush=True)

    def _post(self, ruta, cuerpo):
        """Devuelve (código, texto). Código negativo = sin respuesta."""
        datos = json.dumps(cuerpo, ensure_ascii=False).encode("utf-8")
        req = urllib.request.Request(self.url + ruta, data=datos, method="POST", headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.token}",
        })
        try:
            with urllib.request.urlopen(req, timeout=6) as r:
                return r.status, r.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode("utf-8", "replace")
        except Exception as e:  # sin conexión, DNS, timeout, TLS...
            return -1, str(e)

    def _crear_muestra(self, cuando, ph, ce, tu, dist):
        self.secuencia += 1
        return {
            "dispositivo_id": self.dispositivo,
            "lectura_id": f"arranque-{self.arranque}-{self.secuencia:04d}",
            "capturada_en": cuando.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "ph": round(ph, 2),
            "conductividad_us_cm": round(ce, 1),
            "turbidez_ntu": round(tu, 1),
            "distancia_cm": round(dist, 1),      # campo opcional: nivel del agua (HC-SR04)
        }

    def _encolar(self, m):
        if len(self.cola) >= CAPACIDAD:
            viejo = self.cola.popleft()
            self.perdidas += 1
            self.log(f"[cola] LLENA: se descarta la más antigua {viejo['lectura_id']}")
        self.cola.append(m)

    def _leer_controles(self):
        v = dict(self.valores)
        if self.ruido:
            v["ph"] += random.uniform(-0.03, 0.03)
            v["cond"] += random.uniform(-5, 5)
            v["turb"] += random.uniform(-0.2, 0.2)
            v["dist"] += random.uniform(-1, 1)
        for k, (lo, hi) in LIMITES_FISICOS.items():
            v[k] = min(max(v[k], lo), hi)       # como un potenciómetro: no sale de su rango
        return v

    # ------------------------------------------------------------ ciclo
    def capturar(self):
        if self.fallo:
            self.log("[captura] FALLO conductividad: lectura inválida, se omite la muestra")
            return False
        v = self._leer_controles()
        m = self._crear_muestra(datetime.now(timezone.utc), v["ph"], v["cond"], v["turb"], v["dist"])
        self._encolar(m)
        self.log(f"[captura] {m['lectura_id']} {m['capturada_en']}  pH={m['ph']:.2f}  "
                 f"CE={m['conductividad_us_cm']:.1f} uS/cm  Turb={m['turbidez_ntu']:.1f} NTU  "
                 f"Dist={m['distancia_cm']:.0f} cm  "
                 f"(cola {len(self.cola)}/{CAPACIDAD})")
        return True

    def enviar_estado(self):
        cuerpo = {"dispositivo_id": self.dispositivo, "estado": "activo", "detalle": None}
        if self.fallo:
            cuerpo.update(estado="fallo", detalle="conductividad: lectura inválida")
        codigo, texto = self._post("/estado", cuerpo)
        if codigo == 200:
            return True
        self.log(f"[estado] sin registrar (HTTP {codigo}) {texto[:120]}")
        return False

    def enviar_siguiente(self):
        """Envía la muestra más antigua. True = seguir vaciando."""
        if not self.cola:
            return False
        m = self.cola[0]
        codigo, texto = self._post("/lecturas", m)
        if codigo in (200, 201):
            self.cola.popleft()
            self.enviadas += 1
            self.log(f"[envío] {m['lectura_id']} -> HTTP {codigo} {texto} (quedan {len(self.cola)})")
            return bool(self.cola)
        if codigo in (400, 401, 404, 409, 422):
            self.cola.popleft()
            self.rechazadas += 1
            self.log(f"[envío] RECHAZADA {m['lectura_id']} -> HTTP {codigo} {texto[:160]} (se retira)")
            if codigo == 401:
                self.log("        Revisa --token: debe coincidir con el del servidor")
            if codigo == 404:
                self.log("        Revisa --dispositivo y --url")
            return bool(self.cola)
        self.log(f"[envío] fallo temporal {m['lectura_id']} -> {codigo} {texto[:120]} "
                 f"(se conserva, cola {len(self.cola)}/{CAPACIDAD})")
        return False

    def ciclo(self):
        with self.candado:
            self.capturar()
            if self.corte:
                self.log(f"[red] sin conexión (simulado): {len(self.cola)} pendientes, {self.perdidas} perdidas")
                return
            if not self.enviar_estado():
                return
        # Vaciar la cola sin pasarse del siguiente ciclo
        limite = time.monotonic() + self.periodo - 0.5
        while time.monotonic() < limite and self.activo:
            with self.candado:
                if self.corte or not self.enviar_siguiente():
                    break

    def llenar(self):
        with self.candado:
            v = self._leer_controles()
            ahora = datetime.now(timezone.utc)
            antes = self.perdidas
            for i in range(60, -1, -1):
                self._encolar(self._crear_muestra(ahora - timedelta(seconds=5 * i), v["ph"], v["cond"], v["turb"], v["dist"]))
            self.log(f"[prueba] 61 muestras agregadas. Cola {len(self.cola)}/{CAPACIDAD}, "
                     f"perdidas nuevas={self.perdidas - antes}, más antigua={self.cola[0]['lectura_id']}")

    def info(self):
        self.log(f"[info] id={self.dispositivo} arranque={self.arranque} secuencia={self.secuencia} "
                 f"cola={len(self.cola)}/{CAPACIDAD} enviadas={self.enviadas} rechazadas={self.rechazadas} "
                 f"perdidas={self.perdidas} fallo={'SI' if self.fallo else 'no'} corte={'SI' if self.corte else 'no'} "
                 f"valores pH={self.valores['ph']} CE={self.valores['cond']} Turb={self.valores['turb']} "
                 f"Dist={self.valores['dist']}")


def hilo_comandos(est):
    nombres = {"ph": "ph", "cond": "cond", "ce": "cond", "conductividad": "cond", "turb": "turb", "turbidez": "turb",
               "dist": "dist", "distancia": "dist", "nivel": "dist"}
    for linea in sys.stdin:
        partes = linea.strip().lower().split()
        if not partes:
            continue
        cmd = partes[0]
        if cmd in nombres and len(partes) == 2:
            try:
                valor = float(partes[1].replace(",", "."))
            except ValueError:
                est.log("Valor no válido"); continue
            clave = nombres[cmd]
            lo, hi = LIMITES_FISICOS[clave]
            est.valores[clave] = min(max(valor, lo), hi)
            est.log(f"[control] {clave} = {est.valores[clave]}")
        elif cmd == "fallo":
            est.fallo = not est.fallo
            est.log("[interruptor] FALLO de conductividad ACTIVADO" if est.fallo
                    else "[interruptor] fallo de conductividad liberado: recuperación")
        elif cmd == "corte":
            est.corte = not est.corte
            est.log("[interruptor] CORTE de red simulado ACTIVADO" if est.corte
                    else "[interruptor] red restablecida: se envía la cola")
        elif cmd == "llenar":
            est.llenar()
        elif cmd in ("e", "estado"):
            est.info()
        elif cmd in ("h", "ayuda", "help"):
            print(__doc__.split("Comandos mientras corre")[1])
        elif cmd in ("q", "salir", "exit"):
            est.activo = False
            break
        else:
            est.log("Comando no reconocido. Escribe h para ayuda.")


def main():
    p = argparse.ArgumentParser(description="Simulador de la estación HidroAlerta esp32-01")
    p.add_argument("--url", default="http://localhost:8000/api/v1", help="URL base del backend (termina en /api/v1)")
    p.add_argument("--token", default="token-demo-cambiar")
    p.add_argument("--dispositivo", default="esp32-01")
    p.add_argument("--periodo", type=float, default=5.0, help="segundos entre capturas (contrato: 5)")
    p.add_argument("--ph", type=float, default=7.1)
    p.add_argument("--cond", type=float, default=600)
    p.add_argument("--turb", type=float, default=4)
    p.add_argument("--dist", type=float, default=120, help="cm del sensor al agua")
    p.add_argument("--ruido", action="store_true", help="agrega pequeña variación aleatoria")
    p.add_argument("--ciclos", type=int, default=0, help="terminar después de N ciclos (0 = infinito)")
    args = p.parse_args()

    est = Estacion(args)
    print(f"=== HidroAlerta · estación virtual {est.dispositivo} (datos simulados) ===")
    print(f"Arranque: {est.arranque}  Backend: {est.url}")
    print("Escribe h + Enter para ver los comandos.\n")
    threading.Thread(target=hilo_comandos, args=(est,), daemon=True).start()

    n = 0
    proximo = time.monotonic()
    try:
        while est.activo:
            est.ciclo()
            n += 1
            if args.ciclos and n >= args.ciclos:
                break
            proximo += args.periodo
            espera = proximo - time.monotonic()
            if espera < 0:
                proximo = time.monotonic()
                espera = 0
            fin = time.monotonic() + espera
            while est.activo and time.monotonic() < fin:
                time.sleep(0.1)
    except KeyboardInterrupt:
        pass
    est.info()
    print("Simulador detenido.")


if __name__ == "__main__":
    main()
