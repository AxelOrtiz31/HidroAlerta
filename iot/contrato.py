"""CONTRATO HidroAlerta v1 (docs/contrato-datos.md): parte del MODELO.

Guarda en memoria las lecturas y estados que manda la ESP32 por HTTP, los valida,
aplica el perfil sintético v1 y arma las respuestas de las consultas /api/v1.
No sabe nada de HTTP ni de la página: servidor.py le pasa los datos ya leídos.

Respuestas de POST /lecturas: 201 creada · 200 duplicada · 409 · 401 · 404 · 422
"""
import math
import threading
from datetime import datetime, timedelta, timezone

VERSION_PERFIL = "perfil-sintetico-v1"
VERSION_SUSTITUTO = "sustituto-prueba-0"   # se usa solo si no hay modelo entrenado en analitica/modelo/
PERFIL_V1 = {                            # límites inclusivos del perfil sintético v1
    "ph": (6.0, 8.0),
    "conductividad_us_cm": (300.0, 900.0),
    "turbidez_ntu": (0.0, 10.0),
}
UNIDADES = {"ph": None, "conductividad_us_cm": "µS/cm", "turbidez_ntu": "NTU"}
SEGUNDOS_DESCONEXION = 15

FUENTES = {
    "canal-demo": {
        "id": "canal-demo",
        "nombre": "Canal de riego de demostración",
        "ubicacion": "Valle de demostración, México",
        "tipo": "canal de riego",
        "caracteristicas": "cauce superficial simulado",
    }
}


class ErrorContrato(Exception):
    def __init__(self, codigo, detalle):
        super().__init__(detalle)
        self.codigo, self.detalle = codigo, detalle


def ahora_utc():
    return datetime.now(timezone.utc)


def iso(dt):
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def parse_iso(texto):
    if not isinstance(texto, str):
        raise ValueError("capturada_en debe ser texto ISO 8601")
    t = texto.strip()
    if t.endswith("Z"):
        t = t[:-1] + "+00:00"
    dt = datetime.fromisoformat(t)
    if dt.tzinfo is None:
        raise ValueError("capturada_en debe indicar zona horaria (usa Z para UTC)")
    return dt.astimezone(timezone.utc)


def numero(valor, campo):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        raise ValueError(f"{campo} debe ser numérico")
    if not math.isfinite(valor):
        raise ValueError(f"{campo} debe ser finito")
    return float(valor)


def _fmt(v):
    return int(v) if float(v).is_integer() else round(v, 2)


def evaluar_perfil(ph, ce, tu, detector=None):
    """Reglas del perfil v1 + modelo ML. Devuelve (fuera_de_rango, motivos, clase_ml, version_modelo).
    detector = analitica.detector.Detector (Isolation Forest entrenado con datos históricos) o None."""
    valores = {"ph": ph, "conductividad_us_cm": ce, "turbidez_ntu": tu}
    fuera, motivos = [], []
    for campo, (minimo, maximo) in PERFIL_V1.items():
        v = valores[campo]
        if v > maximo:
            fuera.append(campo)
            motivos.append(f"{campo}={_fmt(v)} supera máximo de demo {_fmt(maximo)}")
        elif v < minimo:
            fuera.append(campo)
            motivos.append(f"{campo}={_fmt(v)} está debajo del mínimo de demo {_fmt(minimo)}")
    if detector is not None:
        clase, puntaje = detector.clasificar(ph, ce, tu)
        if clase == "atipica":
            motivos.append(f"combinación atípica según el modelo {detector.version} (puntaje {puntaje})")
        return fuera, motivos, clase, detector.version
    # Sustituto (NO es el modelo real): solo revisa muestras que pasan las reglas
    d = math.sqrt(((ph - 7.1) / 0.5) ** 2 + ((ce - 600) / 150) ** 2 + ((tu - 4) / 3) ** 2)
    clase = "atipica" if (not fuera and d > 3.5) else "habitual"
    if clase == "atipica":
        motivos.append("combinación atípica según el modelo (sustituto de prueba)")
    return fuera, motivos, clase, VERSION_SUSTITUTO


class Contrato:
    def __init__(self, token="token-demo-cambiar", fallar=0):
        self.token = token
        self.fallar = fallar               # responder 503 cada N lecturas (prueba de reintentos)
        self.detector = None               # modelo ML entrenado (lo asigna servidor.py)
        self.almacen = None                # cliente de Firestore (servidor.py --firestore) o None
        self._contador = 0
        self.dispositivos = {
            "esp32-01": {"fuente_id": "canal-demo", "estado": None, "detalle": None, "ultimo_contacto": None}
        }
        self.lecturas = {}                 # (dispositivo_id, lectura_id) -> dict
        self.alertas = {}
        self.candado = threading.Lock()

    # ------------------------------------------------------------ escritura
    def _autorizar(self, cabecera):
        if cabecera != f"Bearer {self.token}":
            raise ErrorContrato(401, "token incorrecto")

    def recibir_lectura(self, cabecera_auth, datos):
        """Devuelve (codigo, cuerpo, lectura_nueva). lectura_nueva es None si no se creó."""
        self._autorizar(cabecera_auth)
        if not isinstance(datos, dict):
            raise ErrorContrato(422, "el cuerpo debe ser un objeto JSON")
        disp_id = datos.get("dispositivo_id")
        if isinstance(disp_id, str) and disp_id not in self.dispositivos:
            raise ErrorContrato(404, f"dispositivo desconocido: {disp_id}")
        faltan = [c for c in ("dispositivo_id", "lectura_id", "capturada_en", "ph",
                              "conductividad_us_cm", "turbidez_ntu") if datos.get(c) is None]
        if faltan:
            raise ErrorContrato(422, f"faltan campos obligatorios: {', '.join(faltan)}")
        try:
            if not isinstance(disp_id, str):
                raise ValueError("dispositivo_id debe ser texto")
            lectura_id = datos["lectura_id"]
            if not isinstance(lectura_id, str) or not lectura_id.strip():
                raise ValueError("lectura_id debe ser texto no vacío")
            capturada = parse_iso(datos["capturada_en"])
            ph = numero(datos["ph"], "ph")
            ce = numero(datos["conductividad_us_cm"], "conductividad_us_cm")
            tu = numero(datos["turbidez_ntu"], "turbidez_ntu")
            dist = datos.get("distancia_cm")           # campo opcional (nivel del agua)
            dist = None if dist is None else numero(dist, "distancia_cm")
            if not 0 <= ph <= 14:
                raise ValueError("ph fuera de [0,14]")
            if ce < 0:
                raise ValueError("conductividad_us_cm no puede ser negativa")
            if tu < 0:
                raise ValueError("turbidez_ntu no puede ser negativa")
            if dist is not None and dist < 0:
                raise ValueError("distancia_cm no puede ser negativa")
        except ValueError as e:
            raise ErrorContrato(422, str(e))

        with self.candado:
            self._contador += 1
            if self.fallar and self._contador % self.fallar == 0:
                raise ErrorContrato(503, "fallo temporal simulado")

            normalizada = (iso(capturada), round(ph, 4), round(ce, 4), round(tu, 4))
            clave = (disp_id, lectura_id)
            previa = self.lecturas.get(clave)
            if previa is not None:
                if previa["_normalizada"] == normalizada:
                    return 200, {"lectura_id": lectura_id, "resultado": "duplicada"}, None
                raise ErrorContrato(409, "mismo lectura_id con contenido distinto; se conserva el registro previo")

            fuente_id = self.dispositivos[disp_id]["fuente_id"]
            fuera, motivos, clase, version_modelo = evaluar_perfil(ph, ce, tu, self.detector)
            lectura = {
                "dispositivo_id": disp_id, "lectura_id": lectura_id, "capturada_en": iso(capturada),
                "ph": ph, "conductividad_us_cm": ce, "turbidez_ntu": tu,
                "recibida_en": iso(ahora_utc()), "fuente_id": fuente_id, "unidades": UNIDADES,
                "fuera_de_rango": fuera, "clase_ml": clase,
                "version_perfil": VERSION_PERFIL, "version_modelo": version_modelo,
                "_normalizada": normalizada, "_capturada_dt": capturada, "_distancia_cm": dist,
            }
            if dist is not None:
                lectura["distancia_cm"] = dist

            alerta = None
            if fuera or clase == "atipica":
                indicadores, todos = list(fuera), list(motivos)
                if clase == "atipica" and not fuera:      # desviación solo multivariable: los tres campos
                    indicadores = ["ph", "conductividad_us_cm", "turbidez_ntu"]
                alerta = {
                    "lectura_id": lectura_id, "dispositivo_id": disp_id, "fuente_id": fuente_id,
                    "ubicacion": FUENTES[fuente_id]["ubicacion"], "capturada_en": iso(capturada),
                    "indicadores": indicadores, "motivos": todos,
                    "prioridad": "alta" if fuera else "revision", "estado": "pendiente",
                }

            # Firestore: lectura y alerta en una sola escritura atómica (estructura del contrato)
            if self.almacen is not None:
                from analitica import firestore_datos as fs
                try:
                    resultado = fs.crear_lectura(self.almacen, self._publica(lectura), alerta)
                except Exception as e:                  # sin conexión: la ESP32 debe reintentar
                    raise ErrorContrato(503, f"Firestore no disponible: {e}")
                if resultado == "duplicada":
                    return 200, {"lectura_id": lectura_id, "resultado": "duplicada"}, None
                if resultado == "conflicto":
                    raise ErrorContrato(409, "mismo lectura_id con contenido distinto; se conserva el registro previo")

            self.lecturas[clave] = lectura
            if alerta:
                self.alertas[clave] = alerta
        return 201, {"lectura_id": lectura_id, "resultado": "creada"}, lectura

    def recibir_estado(self, cabecera_auth, datos):
        self._autorizar(cabecera_auth)
        if not isinstance(datos, dict):
            raise ErrorContrato(422, "el cuerpo debe ser un objeto JSON")
        disp_id = datos.get("dispositivo_id")
        if not isinstance(disp_id, str):
            raise ErrorContrato(422, "dispositivo_id es obligatorio")
        if disp_id not in self.dispositivos:
            raise ErrorContrato(404, f"dispositivo desconocido: {disp_id}")
        estado = datos.get("estado")
        if estado not in ("activo", "fallo"):
            raise ErrorContrato(422, "estado debe ser 'activo' o 'fallo'")
        detalle = datos.get("detalle")
        if detalle is not None and not isinstance(detalle, str):
            raise ErrorContrato(422, "detalle debe ser texto o null")
        with self.candado:
            d = self.dispositivos[disp_id]
            d["estado"], d["detalle"], d["ultimo_contacto"] = estado, detalle, ahora_utc()
        if self.almacen is not None:
            from analitica import firestore_datos as fs
            try:
                fs.guardar_estado(self.almacen, disp_id, estado, detalle)
            except Exception as e:
                print(f"[firestore] no se pudo guardar el estado: {e}")
        return 200, {"resultado": "registrado"}

    # ------------------------------------------------------------ consultas
    @staticmethod
    def _publica(l):
        return {k: v for k, v in l.items() if not k.startswith("_")}

    def estado_dispositivo(self, disp_id):
        d = self.dispositivos[disp_id]
        if d["ultimo_contacto"] is None:
            return "sin_datos"
        if (ahora_utc() - d["ultimo_contacto"]).total_seconds() > SEGUNDOS_DESCONEXION:
            return "desconectado"
        return d["estado"] or "activo"

    def ficha(self, disp_id):
        if disp_id not in self.dispositivos:
            raise ErrorContrato(404, f"dispositivo desconocido: {disp_id}")
        with self.candado:
            d = self.dispositivos[disp_id]
            propias = [l for (did, _), l in self.lecturas.items() if did == disp_id]
            ultima = max(propias, key=lambda l: l["_capturada_dt"]) if propias else None
            return {
                "dispositivo_id": disp_id,
                "fuente": FUENTES[d["fuente_id"]],
                "estado": self.estado_dispositivo(disp_id),
                "detalle": d["detalle"],
                "ultimo_contacto": iso(d["ultimo_contacto"]) if d["ultimo_contacto"] else None,
                "ultima_lectura": self._publica(ultima) if ultima else None,
            }

    def ventana(self, disp_id, tipo, minutos="5"):
        if disp_id not in self.dispositivos:
            raise ErrorContrato(404, f"dispositivo desconocido: {disp_id}")
        if minutos not in ("5", "15"):
            raise ErrorContrato(422, "minutos debe ser 5 o 15")
        fin = ahora_utc()
        inicio = fin - timedelta(minutes=int(minutos))
        with self.candado:
            if tipo == "lecturas":
                filas = [l for (did, _), l in self.lecturas.items()
                         if did == disp_id and inicio <= l["_capturada_dt"] <= fin]
                filas.sort(key=lambda l: l["_capturada_dt"])
                return [self._publica(l) for l in filas]
            filas = [a for (did, _), a in self.alertas.items()
                     if did == disp_id and inicio <= parse_iso(a["capturada_en"]) <= fin]
            filas.sort(key=lambda a: a["capturada_en"], reverse=True)
            return filas
