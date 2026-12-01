"""SERVIDOR: puente entre Wokwi (MQTT o HTTP) o el simulador y la página web.

    ESP32 (Wokwi) --MQTT-----------------> servidor.py (modelo.py evalúa las alertas) --SSE--> dashboard.html
    ESP32 (Wokwi) --HTTP /api/v1 (contrato HidroAlerta)--^   (contrato.py valida y guarda)

Uso:
    python servidor.py                        # arranca con el simulador
    python servidor.py --fuente mqtt          # escucha a la ESP32 de Wokwi por MQTT
    python servidor.py --fuente wokwi_http    # recibe a la ESP32 (o simulador/simulador.py) por HTTP
    python servidor.py --puerto 8001          # si el 8000 está ocupado
    python servidor.py --token otro --fallar 4   # token del contrato / 503 cada 4 lecturas (prueba)

Luego abre http://localhost:8000 en el navegador.
Solo usa la librería estándar de Python (paho-mqtt únicamente para la fuente MQTT).
"""
import argparse
import csv
import sys
import io
import json
import math
import os
import queue
import threading
from collections import deque
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

sys.path.insert(1, str(Path(__file__).resolve().parent.parent))   # raíz del repo: permite importar analitica/

import modelo
from contrato import Contrato, ErrorContrato
from modelo import FuenteHTTP, FuenteMQTT, FuenteSimulada, Lectura, evaluar

PAGINA = Path(__file__).resolve().parent / "dashboard.html"
RANGOS = {"ph": (0, 14), "ec": (0, 2000), "turb": (0, 100), "dist": (0, 200)}  # rango de cada sensor
HOSTS_OK = ("localhost", "127.0.0.1", "::1")
HOSTS_EXTRA = set()   # nombres extra permitidos (p. ej. la URL reenviada de Codespaces)
# Umbrales que se cargan al elegir cada fuente (se pueden editar después desde la página)
UMBRALES_PROPIOS = {k: tuple(v) for k, v in modelo.LIMITES.items()}      # los de monitoreo_agua
UMBRALES_HIDROALERTA = {"ph": (6.0, 8.0), "ec": (300.0, 900.0), "turb": (0.0, 10.0)}   # perfil sintético v1


def numero(x) -> float:
    """Convierte a float y rechaza NaN/infinito (json.loads acepta NaN)."""
    if isinstance(x, bool):
        raise ValueError("Valor numérico inválido")
    v = float(x)
    if not math.isfinite(v):
        raise ValueError("Valor numérico inválido")
    return v


class Estado:
    """Estado compartido: fuente activa, registro de lecturas y clientes conectados."""

    def __init__(self):
        self.cola = queue.Queue()                 # aquí dejan sus lecturas las fuentes
        self.fuentes = {"simulador": FuenteSimulada(self.cola), "mqtt": FuenteMQTT(self.cola),
                        "wokwi_http": FuenteHTTP(self.cola)}
        self.nombre = None
        self.error = ""
        self.registro = deque(maxlen=5000)        # historial (también alimenta el CSV)
        self.clientes = []                        # una cola por navegador conectado
        self.candado = threading.RLock()

    # ---------- clientes SSE ----------
    def suscribir(self):
        q = queue.Queue(maxsize=200)
        with self.candado:
            self.clientes.append(q)
        return q

    def cancelar(self, q):
        with self.candado:
            if q in self.clientes:
                self.clientes.remove(q)

    def publicar(self, tipo, datos):
        with self.candado:
            clientes = list(self.clientes)
        for q in clientes:
            try:
                q.put_nowait((tipo, datos))
            except queue.Full:
                pass                              # cliente lento: se salta el mensaje

    # ---------- configuración visible para la página ----------
    def config(self):
        fuente = self.fuentes[self.nombre]
        sim = self.fuentes["simulador"]
        lim = modelo.LIMITES
        return {
            "fuente": self.nombre,
            "conectado": True if self.nombre == "simulador" else bool(fuente.conectado),
            "error": self.error,
            "evento": sim.evento,
            "manual": sim.manual is not None,
            "aleatorio": sim.eventos_aleatorios,
            "evento_auto": sim.evento_auto,
            "altura_cm": modelo.ALTURA_SENSOR_CM,
            "intervalo_ms": int(sim.intervalo * 1000),
            "broker": modelo.BROKER,
            "tema": modelo.TEMA,
            "estado_esp32": contrato_v1.estado_dispositivo("esp32-01"),
            "modelo_ml": contrato_v1.detector.version if contrato_v1.detector else None,
            "detalle_esp32": contrato_v1.dispositivos["esp32-01"]["detalle"],
            "umbrales": {
                "ph": list(lim["ph"]), "ec": list(lim["ec"]), "turb": list(lim["turb"]),
                "dist_min": modelo.DIST_MIN_CM,
            },
        }

    # ---------- acciones ----------
    def cambiar_fuente(self, nombre):
        if nombre not in self.fuentes:
            raise ValueError("Fuente desconocida")
        with self.candado:
            actual = self.fuentes.get(self.nombre)
            if actual:
                actual.detener()
            while True:                           # descarta lecturas de la fuente anterior
                try:
                    self.cola.get_nowait()
                except queue.Empty:
                    break
            self.nombre = nombre
            self.error = ""
            modelo.LIMITES.update(UMBRALES_HIDROALERTA if nombre == "wokwi_http" else UMBRALES_PROPIOS)
            self.registro.clear()                 # el historial/CSV no mezcla fuentes distintas
            try:
                self.fuentes[nombre].iniciar()
            except ModuleNotFoundError:
                self.error = "Falta instalar paho-mqtt: pip install paho-mqtt"
            except Exception as e:
                self.error = f"No se pudo iniciar la fuente: {e}"
        self.publicar("limpiar", {})
        self.publicar("config", self.config())

    def solo_simulador(self):
        if self.nombre != "simulador":
            raise ValueError("Esto solo funciona con el Simulador; con MQTT mueve los potenciómetros en Wokwi")
        return self.fuentes["simulador"]

    def fijar_evento(self, evento):
        sim = self.solo_simulador()
        if evento not in FuenteSimulada.EVENTOS:
            raise ValueError("Evento desconocido")
        sim.provocar(evento)
        self.publicar("config", self.config())

    def fijar_manual(self, d):
        sim = self.solo_simulador()
        if not d.get("activo"):
            sim.manual = None
        else:
            v = d.get("valores")
            if not isinstance(v, dict):
                raise ValueError("Faltan los valores manuales")
            try:
                sim.manual = {k: min(max(numero(v[k]), lo), hi) for k, (lo, hi) in RANGOS.items()}
            except (KeyError, TypeError):
                raise ValueError("Valores manuales inválidos")
        self.publicar("config", self.config())

    def fijar_aleatorio(self, activo):
        sim = self.solo_simulador()
        sim.eventos_aleatorios = bool(activo)
        self.publicar("config", self.config())

    def fijar_intervalo(self, ms):
        sim = self.solo_simulador()
        ms = numero(ms)
        if not 250 <= ms <= 10000:
            raise ValueError("El intervalo debe estar entre 0.25 y 10 segundos")
        sim.intervalo = ms / 1000
        self.publicar("config", self.config())

    def fijar_umbrales(self, d):
        try:
            ph = [numero(x) for x in d["ph"]]
            ec = [numero(x) for x in d["ec"]]
            turb = [numero(x) for x in d["turb"]]
            dist_min = numero(d["dist_min"])
        except (KeyError, TypeError):
            raise ValueError("Umbrales inválidos")
        if len(ph) != 2 or len(ec) != 2 or len(turb) != 2:
            raise ValueError("Umbrales inválidos")
        if not ph[0] < ph[1]:
            raise ValueError("El pH mínimo debe ser menor que el máximo")
        if not ec[0] < ec[1] or not turb[0] < turb[1]:
            raise ValueError("El mínimo debe ser menor que el máximo")
        if dist_min < 0:
            raise ValueError("La distancia mínima no puede ser negativa")
        modelo.LIMITES["ph"], modelo.LIMITES["ec"], modelo.LIMITES["turb"] = tuple(ph), tuple(ec), tuple(turb)
        modelo.DIST_MIN_CM = dist_min
        self.publicar("config", self.config())

    def limpiar(self):
        self.registro.clear()
        self.publicar("limpiar", {})

    # ---------- procesamiento de lecturas ----------
    def preparar(self, lectura):
        d = asdict(lectura)
        d["nivel"] = round(lectura.nivel_pct, 1)
        d["alertas"] = evaluar(lectura)           # <- las alertas las decide modelo.py (Python)
        detector = contrato_v1.detector
        if self.nombre == "wokwi_http" and detector:   # el modelo aprendió el perfil de HidroAlerta
            clase, puntaje = detector.clasificar(lectura.ph, lectura.ec, lectura.turb)
            d["clase_ml"] = clase
            if clase == "atipica":
                d["alertas"]["ml"] = f"Combinación atípica según el modelo ML (puntaje {puntaje})"
        return d

    def bucle(self):
        """Hilo que toma las lecturas de la fuente, las evalúa y las reparte a los navegadores."""
        ultimo = None
        while True:
            try:
                lectura = self.cola.get(timeout=1)
            except queue.Empty:
                lectura = None
            if lectura is not None:
                try:
                    dato = self.preparar(lectura)
                except Exception:
                    continue                      # lectura rara: se ignora
                self.registro.append(dato)
                self.publicar("lectura", dato)
            cfg = self.config()
            clave = (cfg["conectado"], cfg["evento_auto"], cfg["estado_esp32"], cfg["detalle_esp32"])
            if clave != ultimo:                   # avisa si cambia la conexión o empieza/termina un evento aleatorio
                ultimo = clave
                self.publicar("config", cfg)

    def csv(self) -> bytes:
        salida = io.StringIO()
        w = csv.writer(salida)
        w.writerow(["hora", "ph", "ec_uScm", "turbidez_ntu", "dist_cm", "nivel_pct", "alerta"])
        for r in list(self.registro):
            w.writerow([r["hora"], f'{r["ph"]:.2f}', f'{r["ec"]:.0f}', f'{r["turb"]:.1f}',
                        f'{r["dist"]:.1f}', r["nivel"], "; ".join(r["alertas"].values())])
        return ("﻿" + salida.getvalue()).encode("utf-8")   # BOM para que Excel lea los acentos


contrato_v1 = Contrato()   # lecturas que llegan por HTTP con el contrato HidroAlerta v1
estado = Estado()


def lectura_desde_contrato(l) -> Lectura:
    """Convierte una lectura del contrato al formato del dashboard (hora local de captura)."""
    dist = l["_distancia_cm"]
    return Lectura(l["ph"], l["conductividad_us_cm"], l["turbidez_ntu"],
                   400.0 if dist is None else dist,      # sin nivel = sin eco (400 cm), igual que el firmware
                   l["_capturada_dt"].astimezone().strftime("%H:%M:%S"))

ACCIONES = {
    "/api/fuente": lambda d: estado.cambiar_fuente(d.get("fuente")),
    "/api/evento": lambda d: estado.fijar_evento(d.get("evento")),
    "/api/manual": lambda d: estado.fijar_manual(d),
    "/api/intervalo": lambda d: estado.fijar_intervalo(d.get("ms")),
    "/api/aleatorio": lambda d: estado.fijar_aleatorio(d.get("activo")),
    "/api/umbrales": lambda d: estado.fijar_umbrales(d),
    "/api/limpiar": lambda d: estado.limpiar(),
}


class Manejador(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass                                      # sin ruido en la consola

    # ----- utilidades -----
    def _responder(self, codigo, cuerpo: bytes, tipo, extra=None):
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(cuerpo)

    def _json(self, codigo, obj):
        self._responder(codigo, json.dumps(obj).encode("utf-8"), "application/json; charset=utf-8")

    def _host_valido(self):
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0].strip("[]")
        return host in HOSTS_OK or host in HOSTS_EXTRA   # evita ataques de DNS rebinding

    def _evento_sse(self, tipo, datos):
        self.wfile.write(f"event: {tipo}\ndata: {json.dumps(datos)}\n\n".encode("utf-8"))
        self.wfile.flush()

    # ----- Contrato HidroAlerta /api/v1 (lo usa la ESP32; protegido con token) -----
    def _json_contrato(self, codigo, obj):
        self._responder(codigo, json.dumps(obj, ensure_ascii=False).encode("utf-8"),
                        "application/json; charset=utf-8", {"Access-Control-Allow-Origin": "*"})

    def _contrato_post(self, ruta):
        fuente = estado.fuentes["wokwi_http"]
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 10_000:
                raise ErrorContrato(413, "mensaje demasiado grande")
            try:
                datos = json.loads(self.rfile.read(n) or b"null")
            except (ValueError, UnicodeDecodeError):
                datos = None
            auth = self.headers.get("Authorization", "")
            if ruta == "/api/v1/lecturas":
                codigo, cuerpo, nueva = contrato_v1.recibir_lectura(auth, datos)
                if nueva:
                    fuente.recibir(lectura_desde_contrato(nueva))
                else:
                    fuente.contacto()
            elif ruta == "/api/v1/estado":
                codigo, cuerpo = contrato_v1.recibir_estado(auth, datos)
                fuente.contacto()
            else:
                raise ErrorContrato(404, "ruta no encontrada")
        except ErrorContrato as e:
            codigo, cuerpo = e.codigo, {"detail": e.detalle}
        self._json_contrato(codigo, cuerpo)

    def _contrato_get(self, url):
        partes = url.path.rstrip("/")[len("/api/v1"):].strip("/").split("/")
        try:
            if len(partes) == 2 and partes[0] == "estaciones":
                cuerpo = contrato_v1.ficha(partes[1])
            elif len(partes) == 3 and partes[0] == "estaciones" and partes[2] in ("lecturas", "alertas"):
                minutos = parse_qs(url.query).get("minutos", ["5"])[0]
                cuerpo = contrato_v1.ventana(partes[1], partes[2], minutos)
            else:
                raise ErrorContrato(404, "ruta no encontrada")
            codigo = 200
        except ErrorContrato as e:
            codigo, cuerpo = e.codigo, {"detail": e.detalle}
        self._json_contrato(codigo, cuerpo)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.end_headers()

    # ----- GET -----
    def do_GET(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/v1/"):
            return self._contrato_get(url)
        if not self._host_valido():
            return self._json(403, {"error": "Host no permitido"})
        ruta = self.path.split("?", 1)[0]
        if ruta in ("/", "/dashboard.html"):
            if not PAGINA.exists():
                return self._json(404, {"error": "No se encontró dashboard.html junto a servidor.py"})
            return self._responder(200, PAGINA.read_bytes(), "text/html; charset=utf-8")
        if ruta == "/api/estado":
            return self._json(200, {"config": estado.config(), "historial": list(estado.registro)[-40:]})
        if ruta == "/api/csv":
            return self._responder(200, estado.csv(), "text/csv; charset=utf-8",
                                   {"Content-Disposition": 'attachment; filename="monitoreo_agua.csv"'})
        if ruta == "/events":
            return self._eventos()
        self._json(404, {"error": "No encontrado"})

    def _eventos(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        q = estado.suscribir()
        try:
            self._evento_sse("config", estado.config())
            while True:
                try:
                    tipo, datos = q.get(timeout=15)
                    self._evento_sse(tipo, datos)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")      # mantiene viva la conexión
                    self.wfile.flush()
        except OSError:
            pass                                          # el navegador se desconectó
        finally:
            estado.cancelar(q)

    # ----- POST -----
    def do_POST(self):
        ruta = self.path.split("?", 1)[0]
        if ruta.startswith("/api/v1/"):
            return self._contrato_post(ruta.rstrip("/"))
        if not self._host_valido():
            return self._json(403, {"error": "Host no permitido"})
        accion = ACCIONES.get(ruta)
        if accion is None:
            return self._json(404, {"error": "No encontrado"})
        # Exigir JSON impide que otra página web mande órdenes a este servidor sin permiso
        if self.headers.get_content_type() != "application/json":
            return self._json(415, {"error": "Se requiere Content-Type: application/json"})
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n > 10_000:
                return self._json(413, {"error": "Mensaje demasiado grande"})
            datos = json.loads(self.rfile.read(n) or b"{}")
            if not isinstance(datos, dict):
                raise ValueError("Se esperaba un objeto JSON")
            accion(datos)
        except (ValueError, TypeError) as e:
            return self._json(400, {"error": str(e)})
        self._json(200, {"ok": True, "config": estado.config()})


def cargar_modelo_ml():
    """Carga el Isolation Forest de analitica/modelo/ (lo entrena si aún no existe)."""
    try:
        from analitica.detector import Detector
        from analitica.entrenar import asegurar_modelo
    except ModuleNotFoundError:
        return "sin scikit-learn, se usa el sustituto (pip install -r analitica/requirements.txt)"
    try:
        nuevo = asegurar_modelo()
    except Exception as e:
        return f"no se pudo entrenar ({e}); se usa el sustituto"
    contrato_v1.detector = Detector.cargar()
    if contrato_v1.detector is None:
        return "no se pudo cargar; se usa el sustituto"
    return f"{contrato_v1.detector.version}" + (" (recién entrenado con el histórico sintético)" if nuevo else "")


def main():
    ap = argparse.ArgumentParser(description="Servidor del monitoreo de agua (Python + web + Wokwi)")
    ap.add_argument("--puerto", type=int, default=8000)
    ap.add_argument("--fuente", choices=["simulador", "mqtt", "wokwi_http"], default="simulador")
    ap.add_argument("--token", default="token-demo-cambiar", help="DEVICE_TOKEN del contrato HidroAlerta")
    ap.add_argument("--fallar", type=int, default=0, help="responder 503 cada N POST /api/v1/lecturas (prueba)")
    ap.add_argument("--firestore", action="store_true",
                    help="guardar lecturas, alertas y estado en Firestore (estructura del contrato)")
    ap.add_argument("--host", action="append", default=[],
                    help="nombre de host extra permitido (si usas otro proxy o túnel)")
    args = ap.parse_args()
    contrato_v1.token, contrato_v1.fallar = args.token, args.fallar
    aviso_ml = cargar_modelo_ml()
    aviso_fs = "apagado (usa --firestore para guardar)"
    if args.firestore:
        from analitica import firestore_datos as fs
        try:
            contrato_v1.almacen = fs.cliente()
            fs.precargar(contrato_v1.almacen)
        except Exception as e:
            raise SystemExit(f"No se pudo conectar a Firestore: {e}")
        aviso_fs = f"{fs.descripcion_conexion()} -> dispositivos/{fs.DISPOSITIVO_ID}/lecturas y /alertas"

    # GitHub Codespaces: la página llega con un nombre como <codespace>-8000.app.github.dev
    codespace = os.environ.get("CODESPACE_NAME")
    url_publica = None
    if codespace:
        dominio = os.environ.get("GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN", "app.github.dev")
        url_publica = f"{codespace}-{args.puerto}.{dominio}"
        HOSTS_EXTRA.add(url_publica)
    HOSTS_EXTRA.update(args.host)

    try:
        servidor = ThreadingHTTPServer(("127.0.0.1", args.puerto), Manejador)
    except OSError as e:
        raise SystemExit(f"No se pudo abrir el puerto {args.puerto} ({e}). Prueba con --puerto {args.puerto + 1}")
    servidor.daemon_threads = True

    estado.cambiar_fuente(args.fuente)
    threading.Thread(target=estado.bucle, daemon=True).start()

    print("=" * 60)
    print(f"  Monitoreo del agua  ->  abre http://localhost:{args.puerto}")
    if url_publica:
        print(f"  En Codespaces: pestaña PUERTOS, puerto {args.puerto}, o https://{url_publica}")
    print(f"  Fuente inicial: {args.fuente} (cámbiala desde la página)")
    print(f"  MQTT: {modelo.BROKER}  tema: {modelo.TEMA}")
    print(f"  HTTP (contrato HidroAlerta): /api/v1   token: {args.token}")
    print(f"  Modelo ML: {aviso_ml}")
    print(f"  Firestore: {aviso_fs}")
    if url_publica:
        print(f"  BACKEND_URL para Wokwi (puerto en Public): https://{url_publica}/api/v1")
    if estado.error:
        print(f"  AVISO: {estado.error}")
    print("  Ctrl+C para salir")
    print("=" * 60)
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        for f in estado.fuentes.values():
            f.detener()
        servidor.server_close()


if __name__ == "__main__":
    main()
