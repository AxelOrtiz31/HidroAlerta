"""Controlador interno del monitor IoT local (MQTT / HTTP / SSE) conectado a models y views."""

import csv
import io
import json
import math
import queue
import threading
from collections import deque
from dataclasses import asdict
from http.server import BaseHTTPRequestHandler
from urllib.parse import parse_qs, urlparse

from models import sensores
from models.analitica.entrenar import asegurar_modelo
from models.analitica.predecir import DetectorML
from models.contrato import Contrato, ErrorContrato
from models.sensores import FuenteHTTP, FuenteMQTT, FuenteSimulada, Lectura, evaluar
from models.settings import IOT_VIEWS_DIR

PAGINA = IOT_VIEWS_DIR / "dashboard.html"
RANGOS = {"ph": (0, 14), "ec": (0, 2000), "turb": (0, 100), "dist": (0, 200)}
HOSTS_OK = ("localhost", "127.0.0.1", "::1")
HOSTS_EXTRA: set[str] = set()
UMBRALES_PROPIOS = {k: tuple(v) for k, v in sensores.LIMITES.items()}
UMBRALES_HIDROALERTA = {"ph": (6.0, 8.0), "ec": (300.0, 900.0), "turb": (0.0, 10.0)}


def numero(x) -> float:
    if isinstance(x, bool):
        raise ValueError("Valor numérico inválido")
    valor = float(x)
    if not math.isfinite(valor):
        raise ValueError("Valor numérico inválido")
    return valor


class EstadoMonitorIoT:
    """Estado compartido para el monitor IoT local: fuente activa, historial y clientes SSE."""

    def __init__(self, contrato: Contrato):
        self.contrato = contrato
        self.cola = queue.Queue()
        self.fuentes = {
            "simulador": FuenteSimulada(self.cola),
            "mqtt": FuenteMQTT(self.cola),
            "wokwi_http": FuenteHTTP(self.cola),
        }
        self.nombre = None
        self.error = ""
        self.registro = deque(maxlen=5000)
        self.clientes = []
        self.candado = threading.RLock()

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
                pass

    def config(self):
        fuente = self.fuentes[self.nombre]
        sim = self.fuentes["simulador"]
        lim = sensores.LIMITES
        return {
            "fuente": self.nombre,
            "conectado": True if self.nombre == "simulador" else bool(fuente.conectado),
            "error": self.error,
            "evento": sim.evento,
            "manual": sim.manual is not None,
            "aleatorio": sim.eventos_aleatorios,
            "evento_auto": sim.evento_auto,
            "altura_cm": sensores.ALTURA_SENSOR_CM,
            "intervalo_ms": int(sim.intervalo * 1000),
            "broker": sensores.BROKER,
            "tema": sensores.TEMA,
            "estado_esp32": self.contrato.estado_dispositivo("esp32-01"),
            "modelo_ml": self.contrato.detector.version if self.contrato.detector else None,
            "detalle_esp32": self.contrato.dispositivos["esp32-01"]["detalle"],
            "umbrales": {
                "ph": list(lim["ph"]),
                "ec": list(lim["ec"]),
                "turb": list(lim["turb"]),
                "dist_min": sensores.DIST_MIN_CM,
            },
        }

    def cambiar_fuente(self, nombre):
        if nombre not in self.fuentes:
            raise ValueError("Fuente desconocida")
        with self.candado:
            actual = self.fuentes.get(self.nombre)
            if actual:
                actual.detener()
            while True:
                try:
                    self.cola.get_nowait()
                except queue.Empty:
                    break
            self.nombre = nombre
            self.error = ""
            sensores.LIMITES.update(
                UMBRALES_HIDROALERTA if nombre == "wokwi_http" else UMBRALES_PROPIOS
            )
            self.registro.clear()
            try:
                self.fuentes[nombre].iniciar()
            except ModuleNotFoundError:
                self.error = "Falta instalar paho-mqtt: pip install paho-mqtt"
            except Exception as err:
                self.error = f"No se pudo iniciar la fuente: {err}"
        self.publicar("limpiar", {})
        self.publicar("config", self.config())

    def solo_simulador(self):
        if self.nombre != "simulador":
            raise ValueError("Esto solo funciona con el Simulador")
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
            except (KeyError, TypeError) as err:
                raise ValueError("Valores manuales inválidos") from err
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
        except (KeyError, TypeError) as err:
            raise ValueError("Umbrales inválidos") from err
        if len(ph) != 2 or len(ec) != 2 or len(turb) != 2:
            raise ValueError("Umbrales inválidos")
        if not ph[0] < ph[1] or not ec[0] < ec[1] or not turb[0] < turb[1]:
            raise ValueError("El mínimo debe ser menor que el máximo")
        if dist_min < 0:
            raise ValueError("La distancia mínima no puede ser negativa")
        sensores.LIMITES["ph"], sensores.LIMITES["ec"], sensores.LIMITES["turb"] = (
            tuple(ph),
            tuple(ec),
            tuple(turb),
        )
        sensores.DIST_MIN_CM = dist_min
        self.publicar("config", self.config())

    def limpiar(self):
        self.registro.clear()
        self.publicar("limpiar", {})

    def preparar(self, lectura):
        d = asdict(lectura)
        d["nivel"] = round(lectura.nivel_pct, 1)
        d["alertas"] = evaluar(lectura)
        detector = self.contrato.detector
        if self.nombre == "wokwi_http" and detector:
            clase, puntaje = detector.clasificar(lectura.ph, lectura.ec, lectura.turb)
            d["clase_ml"] = clase
            if clase == "atipica":
                d["alertas"]["ml"] = f"Combinación atípica según el modelo ML (puntaje {puntaje})"
        return d

    def csv(self) -> bytes:
        salida = io.StringIO()
        w = csv.writer(salida)
        w.writerow(["hora", "ph", "ec_uScm", "turbidez_ntu", "dist_cm", "nivel_pct", "alerta"])
        for r in list(self.registro):
            w.writerow(
                [
                    r["hora"],
                    f'{r["ph"]:.2f}',
                    f'{r["ec"]:.0f}',
                    f'{r["turb"]:.1f}',
                    f'{r["dist"]:.1f}',
                    r["nivel"],
                    "; ".join(r["alertas"].values()),
                ]
            )
        return ("\ufeff" + salida.getvalue()).encode("utf-8")


contrato_v1 = Contrato()
estado_monitor = EstadoMonitorIoT(contrato_v1)


def cargar_modelo_ml() -> str:
    """Inicializa el detector Isolation Forest en el contrato en memoria."""
    try:
        nuevo = asegurar_modelo()
        contrato_v1.detector = DetectorML.cargar(entrenar_si_falta=False)
    except Exception as err:
        return f"no se pudo cargar ({err}); se usa el sustituto"
    if contrato_v1.detector is None:
        return "no se pudo cargar; se usa el sustituto"
    sufijo = " (recién entrenado)" if nuevo else ""
    return f"{contrato_v1.detector.version}{sufijo}"


def lectura_desde_contrato(lectura: dict) -> Lectura:
    dist = lectura["_distancia_cm"]
    return Lectura(
        lectura["ph"],
        lectura["conductividad_us_cm"],
        lectura["turbidez_ntu"],
        400.0 if dist is None else dist,
        lectura["_capturada_dt"].astimezone().strftime("%H:%M:%S"),
    )


ACCIONES = {
    "/api/fuente": lambda d: estado_monitor.cambiar_fuente(d.get("fuente")),
    "/api/evento": lambda d: estado_monitor.fijar_evento(d.get("evento")),
    "/api/manual": lambda d: estado_monitor.fijar_manual(d),
    "/api/intervalo": lambda d: estado_monitor.fijar_intervalo(d.get("ms")),
    "/api/aleatorio": lambda d: estado_monitor.fijar_aleatorio(d.get("activo")),
    "/api/umbrales": lambda d: estado_monitor.fijar_umbrales(d),
    "/api/limpiar": lambda d: estado_monitor.limpiar(),
}


class ManejadorMonitorIoT(BaseHTTPRequestHandler):
    """Manejador HTTP/SSE del monitor IoT auxiliar."""

    def log_message(self, *args):
        pass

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
        return host in HOSTS_OK or host in HOSTS_EXTRA

    def _evento_sse(self, tipo, datos):
        self.wfile.write(f"event: {tipo}\ndata: {json.dumps(datos)}\n\n".encode("utf-8"))
        self.wfile.flush()

    def _json_contrato(self, codigo, obj):
        self._responder(
            codigo,
            json.dumps(obj, ensure_ascii=False).encode("utf-8"),
            "application/json; charset=utf-8",
            {"Access-Control-Allow-Origin": "*"},
        )

    def _contrato_post(self, ruta):
        fuente = estado_monitor.fuentes["wokwi_http"]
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
        except ErrorContrato as err:
            codigo, cuerpo = err.codigo, {"detail": err.detalle}
        self._json_contrato(codigo, cuerpo)

    def _contrato_get(self, url):
        partes = url.path.rstrip("/")[len("/api/v1") :].strip("/").split("/")
        try:
            if len(partes) == 2 and partes[0] == "estaciones":
                cuerpo = contrato_v1.ficha(partes[1])
            elif (
                len(partes) == 3
                and partes[0] == "estaciones"
                and partes[2] in ("lecturas", "alertas")
            ):
                minutos = parse_qs(url.query).get("minutos", ["5"])[0]
                cuerpo = contrato_v1.ventana(partes[1], partes[2], minutos)
            else:
                raise ErrorContrato(404, "ruta no encontrada")
            codigo = 200
        except ErrorContrato as err:
            codigo, cuerpo = err.codigo, {"detail": err.detalle}
        self._json_contrato(codigo, cuerpo)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.end_headers()

    def do_GET(self):
        url = urlparse(self.path)
        if url.path.startswith("/api/v1/"):
            return self._contrato_get(url)
        if not self._host_valido():
            return self._json(403, {"error": "Host no permitido"})
        ruta = self.path.split("?", 1)[0]
        if ruta in ("/", "/dashboard.html"):
            if not PAGINA.exists():
                return self._json(404, {"error": "No se encontró dashboard.html en views/iot"})
            return self._responder(200, PAGINA.read_bytes(), "text/html; charset=utf-8")
        if ruta == "/api/estado":
            return self._json(
                200,
                {"config": estado_monitor.config(), "historial": list(estado_monitor.registro)[-40:]},
            )
        if ruta == "/api/csv":
            return self._responder(
                200,
                estado_monitor.csv(),
                "text/csv; charset=utf-8",
                {"Content-Disposition": 'attachment; filename="monitoreo_agua.csv"'},
            )
        if ruta == "/events":
            return self._eventos()
        self._json(404, {"error": "No encontrado"})

    def _eventos(self):
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()
        q = estado_monitor.suscribir()
        try:
            self._evento_sse("config", estado_monitor.config())
            while True:
                try:
                    tipo, datos = q.get(timeout=15)
                    self._evento_sse(tipo, datos)
                except queue.Empty:
                    self.wfile.write(b": ping\n\n")
                    self.wfile.flush()
        except OSError:
            pass
        finally:
            estado_monitor.cancelar(q)

    def do_POST(self):
        ruta = self.path.split("?", 1)[0]
        if ruta.startswith("/api/v1/"):
            return self._contrato_post(ruta.rstrip("/"))
        if not self._host_valido():
            return self._json(403, {"error": "Host no permitido"})
        accion = ACCIONES.get(ruta)
        if accion is None:
            return self._json(404, {"error": "No encontrado"})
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
        except (ValueError, TypeError) as err:
            return self._json(400, {"error": str(err)})
        self._json(200, {"ok": True, "config": estado_monitor.config()})
