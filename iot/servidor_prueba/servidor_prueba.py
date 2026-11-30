#!/usr/bin/env python3
"""
HidroAlerta · Servidor de PRUEBA del contrato v1 (sin dependencias, solo Python 3.9+).

Sirve para que la parte IoT (Wokwi o el simulador en Python) pueda probarse sola,
sin esperar el backend real de FastAPI + Supabase. Implementa lo mismo que pide
docs/contrato-datos.md:

  POST /api/v1/lecturas                       -> 201 creada / 200 duplicada / 409 / 401 / 404 / 422
  POST /api/v1/estado                         -> 200 registrado
  GET  /api/v1/estaciones/esp32-01            -> ficha con estado y última lectura
  GET  /api/v1/estaciones/esp32-01/lecturas?minutos=5|15
  GET  /api/v1/estaciones/esp32-01/alertas?minutos=5|15
  GET  /                                      -> panel sencillo que se actualiza solo

Los datos viven en memoria (se borran al cerrar). Las reglas usan el perfil
sintético v1 (pH 6–8, CE 300–900 µS/cm, turbidez 0–10 NTU). La "clase_ml" es
un sustituto simple, NO el Isolation Forest de Datos 2.

Uso:
  python servidor_prueba.py                       # puerto 8000, token "token-demo-cambiar"
  python servidor_prueba.py --puerto 8080 --token otro-token
  python servidor_prueba.py --fallar 4            # cada 4.º POST /lecturas responde 503 (prueba reintentos)
"""
import argparse
import json
import math
import threading
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

BASE = "/api/v1"
VERSION_PERFIL = "perfil-sintetico-v1"
VERSION_MODELO = "sustituto-prueba-0"
LIMITES = {  # inclusivos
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
DISPOSITIVOS = {
    "esp32-01": {"fuente_id": "canal-demo", "estado": None, "detalle": None, "ultimo_contacto": None}
}
LECTURAS = {}   # (dispositivo_id, lectura_id) -> dict
ALERTAS = {}    # (dispositivo_id, lectura_id) -> dict
CANDADO = threading.Lock()
CONFIG = {"token": "token-demo-cambiar", "fallar": 0, "contador_post": 0}


# ---------------------------------------------------------------- utilidades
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


def fmt(v):
    return int(v) if float(v).is_integer() else round(v, 2)


def evaluar(ph, ce, tu):
    """Reglas del perfil v1 + sustituto de ML. Devuelve (fuera_de_rango, motivos_reglas, clase_ml)."""
    valores = {"ph": ph, "conductividad_us_cm": ce, "turbidez_ntu": tu}
    fuera, motivos = [], []
    for campo, (minimo, maximo) in LIMITES.items():
        v = valores[campo]
        if v > maximo:
            fuera.append(campo)
            motivos.append(f"{campo}={fmt(v)} supera máximo de demo {fmt(maximo)}")
        elif v < minimo:
            fuera.append(campo)
            motivos.append(f"{campo}={fmt(v)} está debajo del mínimo de demo {fmt(minimo)}")
    # Sustituto de ML (NO es el modelo real): solo revisa muestras que pasan las reglas
    # y marca "atipica" si la combinación se aleja mucho del punto habitual (7.1, 600, 4).
    d = math.sqrt(((ph - 7.1) / 0.5) ** 2 + ((ce - 600) / 150) ** 2 + ((tu - 4) / 3) ** 2)
    clase = "atipica" if (not fuera and d > 3.5) else "habitual"
    return fuera, motivos, clase


def estado_dispositivo(disp):
    if disp["ultimo_contacto"] is None:
        return "sin_datos"
    if (ahora_utc() - disp["ultimo_contacto"]).total_seconds() > SEGUNDOS_DESCONEXION:
        return "desconectado"
    return disp["estado"] or "activo"


def publica_lectura(l):
    return {k: v for k, v in l.items() if not k.startswith("_")}


# ---------------------------------------------------------------- manejador HTTP
class Manejador(BaseHTTPRequestHandler):
    server_version = "HidroAlertaPrueba/1.0"

    def log_message(self, formato, *args):  # registro compacto
        print(f"[{datetime.now().strftime('%H:%M:%S')}] {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")

    # -- respuestas
    def _json(self, codigo, datos):
        cuerpo = json.dumps(datos, ensure_ascii=False).encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(cuerpo)

    def _error(self, codigo, detalle):
        self._json(codigo, {"detail": detalle})

    def _token_ok(self):
        return self.headers.get("Authorization", "") == f"Bearer {CONFIG['token']}"

    def _leer_json(self):
        largo = int(self.headers.get("Content-Length") or 0)
        crudo = self.rfile.read(largo) if largo else b""
        try:
            datos = json.loads(crudo.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        return datos if isinstance(datos, dict) else None

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.end_headers()

    # -- POST
    def do_POST(self):
        ruta = urlparse(self.path).path.rstrip("/")
        if ruta == f"{BASE}/lecturas":
            return self._post_lectura()
        if ruta == f"{BASE}/estado":
            return self._post_estado()
        self._error(404, "ruta no encontrada")

    def _post_lectura(self):
        if not self._token_ok():
            return self._error(401, "token incorrecto")
        datos = self._leer_json()
        if datos is None:
            return self._error(422, "el cuerpo debe ser un objeto JSON")
        disp_id = datos.get("dispositivo_id")
        if isinstance(disp_id, str) and disp_id not in DISPOSITIVOS:
            return self._error(404, f"dispositivo desconocido: {disp_id}")

        faltan = [c for c in ("dispositivo_id", "lectura_id", "capturada_en", "ph",
                              "conductividad_us_cm", "turbidez_ntu") if c not in datos or datos[c] is None]
        if faltan:
            return self._error(422, f"faltan campos obligatorios: {', '.join(faltan)}")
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
            if not 0 <= ph <= 14:
                raise ValueError("ph fuera de [0,14]")
            if ce < 0:
                raise ValueError("conductividad_us_cm no puede ser negativa")
            if tu < 0:
                raise ValueError("turbidez_ntu no puede ser negativa")
        except ValueError as e:
            return self._error(422, str(e))

        # Fallo temporal simulado (para probar que el ESP32 reintenta con la misma identidad)
        with CANDADO:
            CONFIG["contador_post"] += 1
            if CONFIG["fallar"] and CONFIG["contador_post"] % CONFIG["fallar"] == 0:
                return self._error(503, "fallo temporal simulado")

        normalizada = (iso(capturada), round(ph, 4), round(ce, 4), round(tu, 4))
        clave = (disp_id, lectura_id)
        with CANDADO:
            previa = LECTURAS.get(clave)
            if previa is not None:
                if previa["_normalizada"] == normalizada:
                    return self._json(200, {"lectura_id": lectura_id, "resultado": "duplicada"})
                return self._error(409, "mismo lectura_id con contenido distinto; se conserva el registro previo")

            fuente_id = DISPOSITIVOS[disp_id]["fuente_id"]
            fuera, motivos, clase = evaluar(ph, ce, tu)
            lectura = {
                "dispositivo_id": disp_id,
                "lectura_id": lectura_id,
                "capturada_en": iso(capturada),
                "ph": ph,
                "conductividad_us_cm": ce,
                "turbidez_ntu": tu,
                "recibida_en": iso(ahora_utc()),
                "fuente_id": fuente_id,
                "unidades": UNIDADES,
                "fuera_de_rango": fuera,
                "clase_ml": clase,
                "version_perfil": VERSION_PERFIL,
                "version_modelo": VERSION_MODELO,
                "_normalizada": normalizada,
                "_capturada_dt": capturada,
            }
            LECTURAS[clave] = lectura

            if fuera or clase == "atipica":
                indicadores = list(fuera)
                todos_motivos = list(motivos)
                if clase == "atipica":
                    todos_motivos.append("combinación atípica según el modelo (sustituto de prueba)")
                    if not fuera:
                        indicadores = ["ph", "conductividad_us_cm", "turbidez_ntu"]
                ALERTAS[clave] = {
                    "lectura_id": lectura_id,
                    "dispositivo_id": disp_id,
                    "fuente_id": fuente_id,
                    "ubicacion": FUENTES[fuente_id]["ubicacion"],
                    "capturada_en": iso(capturada),
                    "indicadores": indicadores,
                    "motivos": todos_motivos,
                    "prioridad": "alta" if fuera else "revision",
                    "estado": "pendiente",
                }
        self._json(201, {"lectura_id": lectura_id, "resultado": "creada"})

    def _post_estado(self):
        if not self._token_ok():
            return self._error(401, "token incorrecto")
        datos = self._leer_json()
        if datos is None:
            return self._error(422, "el cuerpo debe ser un objeto JSON")
        disp_id = datos.get("dispositivo_id")
        if not isinstance(disp_id, str):
            return self._error(422, "dispositivo_id es obligatorio")
        if disp_id not in DISPOSITIVOS:
            return self._error(404, f"dispositivo desconocido: {disp_id}")
        estado = datos.get("estado")
        if estado not in ("activo", "fallo"):
            return self._error(422, "estado debe ser 'activo' o 'fallo'")
        detalle = datos.get("detalle")
        if detalle is not None and not isinstance(detalle, str):
            return self._error(422, "detalle debe ser texto o null")
        with CANDADO:
            d = DISPOSITIVOS[disp_id]
            d["estado"], d["detalle"], d["ultimo_contacto"] = estado, detalle, ahora_utc()
        self._json(200, {"resultado": "registrado"})

    # -- GET
    def do_GET(self):
        url = urlparse(self.path)
        ruta = url.path.rstrip("/")
        if ruta in ("", "/panel"):
            return self._panel()
        partes = ruta[len(BASE):].strip("/").split("/") if ruta.startswith(BASE) else []
        if len(partes) >= 2 and partes[0] == "estaciones":
            disp_id = partes[1]
            if disp_id not in DISPOSITIVOS:
                return self._error(404, f"dispositivo desconocido: {disp_id}")
            if len(partes) == 2:
                return self._ficha(disp_id)
            if len(partes) == 3 and partes[2] in ("lecturas", "alertas"):
                minutos = parse_qs(url.query).get("minutos", ["5"])[0]
                if minutos not in ("5", "15"):
                    return self._error(422, "minutos debe ser 5 o 15")
                return self._ventana(disp_id, partes[2], int(minutos))
        self._error(404, "ruta no encontrada")

    def _ficha(self, disp_id):
        with CANDADO:
            d = DISPOSITIVOS[disp_id]
            propias = [l for (did, _), l in LECTURAS.items() if did == disp_id]
            ultima = max(propias, key=lambda l: l["_capturada_dt"]) if propias else None
            self._json(200, {
                "dispositivo_id": disp_id,
                "fuente": FUENTES[d["fuente_id"]],
                "estado": estado_dispositivo(d),
                "detalle": d["detalle"],
                "ultimo_contacto": iso(d["ultimo_contacto"]) if d["ultimo_contacto"] else None,
                "ultima_lectura": publica_lectura(ultima) if ultima else None,
            })

    def _ventana(self, disp_id, tipo, minutos):
        fin = ahora_utc()
        inicio = fin - timedelta(minutes=minutos)
        with CANDADO:
            if tipo == "lecturas":
                filas = [l for (did, _), l in LECTURAS.items()
                         if did == disp_id and inicio <= l["_capturada_dt"] <= fin]
                filas.sort(key=lambda l: l["_capturada_dt"])
                return self._json(200, [publica_lectura(l) for l in filas])
            filas = [a for (did, _), a in ALERTAS.items()
                     if did == disp_id and inicio <= parse_iso(a["capturada_en"]) <= fin]
            filas.sort(key=lambda a: a["capturada_en"], reverse=True)
            return self._json(200, filas)

    def _panel(self):
        cuerpo = PANEL_HTML.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)


PANEL_HTML = r"""<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>HidroAlerta · panel de prueba</title>
<style>
 body{font-family:system-ui,sans-serif;margin:0;background:#f4f7f8;color:#17323a}
 header{background:#0e5a6b;color:#fff;padding:14px 20px}
 header h1{margin:0;font-size:20px} header p{margin:4px 0 0;font-size:13px;opacity:.85}
 main{padding:16px 20px;max-width:1100px;margin:auto}
 .fila{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px;margin-bottom:14px}
 .tarjeta{background:#fff;border-radius:10px;padding:14px;box-shadow:0 1px 3px #0002}
 .tarjeta h3{margin:0 0 6px;font-size:13px;color:#56707a;font-weight:600}
 .valor{font-size:30px;font-weight:700} .sub{font-size:12px;color:#6b8790}
 .fuera{color:#b42318} .estado{display:inline-block;padding:3px 10px;border-radius:99px;font-weight:600;font-size:14px}
 .activo{background:#d1fadf;color:#05603a} .fallo{background:#fee4e2;color:#b42318}
 .desconectado{background:#fef0c7;color:#93370d} .sin_datos{background:#eaecf0;color:#475467}
 table{width:100%;border-collapse:collapse;font-size:13px;background:#fff}
 th,td{padding:6px 8px;border-bottom:1px solid #e4e7ec;text-align:left}
 .alerta{border-left:4px solid #b42318;background:#fff;padding:8px 12px;margin-bottom:8px;border-radius:6px;font-size:13px}
 .alerta.revision{border-color:#dc6803} button{padding:6px 12px;border:1px solid #0e5a6b;background:#fff;border-radius:6px;cursor:pointer}
 button.on{background:#0e5a6b;color:#fff} canvas{width:100%;height:60px}
</style></head><body>
<header><h1>HidroAlerta · panel de prueba</h1><p id="fuente">Estación esp32-01 · datos simulados</p></header>
<main>
 <div class="fila">
  <div class="tarjeta"><h3>Estado de la estación</h3><span id="estado" class="estado sin_datos">Sin datos</span>
   <div class="sub" id="contacto">Último contacto: —</div><div class="sub" id="detalle"></div></div>
  <div class="tarjeta"><h3>pH</h3><div class="valor" id="v_ph">—</div><div class="sub">Rango demo 6–8</div><canvas id="g_ph"></canvas></div>
  <div class="tarjeta"><h3>Conductividad (µS/cm)</h3><div class="valor" id="v_ce">—</div><div class="sub">Rango demo 300–900</div><canvas id="g_ce"></canvas></div>
  <div class="tarjeta"><h3>Turbidez (NTU)</h3><div class="valor" id="v_tu">—</div><div class="sub">Rango demo 0–10</div><canvas id="g_tu"></canvas></div>
 </div>
 <p class="sub" id="captura">Última captura: —</p>
 <p>Periodo: <button id="b5" class="on" onclick="periodo(5)">5 min</button> <button id="b15" onclick="periodo(15)">15 min</button>
  <span class="sub" id="conteo"></span></p>
 <h2 style="font-size:16px">Alertas</h2><div id="alertas"><p class="sub">Sin alertas en el periodo.</p></div>
 <h2 style="font-size:16px">Lecturas recientes</h2>
 <table><thead><tr><th>lectura_id</th><th>Captura (UTC)</th><th>pH</th><th>CE</th><th>Turbidez</th><th>Fuera de rango</th><th>ML</th></tr></thead><tbody id="tabla"></tbody></table>
</main>
<script>
const API = "/api/v1/estaciones/esp32-01"; let minutos = 5;
const NOMBRES = {sin_datos:"Sin datos", activo:"Activo", fallo:"Con fallo", desconectado:"Desconectado"};
function periodo(m){minutos=m;b5.className=m==5?"on":"";b15.className=m==15?"on":"";cargar();}
function hora(t){return t?new Date(t).toLocaleTimeString():"—";}
function grafica(id, datos, lo, hi){
  const c=document.getElementById(id), w=c.width=c.clientWidth*2, h=c.height=120, x=c.getContext("2d");
  x.clearRect(0,0,w,h); if(datos.length<2) return;
  const min=Math.min(lo,...datos), max=Math.max(hi,...datos), y=v=>h-6-(v-min)/((max-min)||1)*(h-12);
  x.fillStyle="#e8f3f5"; x.fillRect(0,y(hi),w,y(lo)-y(hi));
  x.strokeStyle="#0e5a6b"; x.lineWidth=3; x.beginPath();
  datos.forEach((v,i)=>{const px=i/(datos.length-1)*w; i?x.lineTo(px,y(v)):x.moveTo(px,y(v));}); x.stroke();
}
async function cargar(){
  try{
    const [f,l,a]=await Promise.all([fetch(API),fetch(API+"/lecturas?minutos="+minutos),fetch(API+"/alertas?minutos="+minutos)].map(p=>p.then(r=>r.json())));
    fuente.textContent=`${f.fuente.nombre} · ${f.fuente.ubicacion} · estación ${f.dispositivo_id} · datos simulados`;
    estado.textContent=NOMBRES[f.estado]||f.estado; estado.className="estado "+f.estado;
    contacto.textContent="Último contacto: "+hora(f.ultimo_contacto); detalle.textContent=f.detalle||"";
    const u=f.ultima_lectura;
    if(u){ v_ph.textContent=u.ph.toFixed(2); v_ce.textContent=u.conductividad_us_cm.toFixed(0); v_tu.textContent=u.turbidez_ntu.toFixed(1);
      v_ph.className="valor"+(u.fuera_de_rango.includes("ph")?" fuera":""); v_ce.className="valor"+(u.fuera_de_rango.includes("conductividad_us_cm")?" fuera":"");
      v_tu.className="valor"+(u.fuera_de_rango.includes("turbidez_ntu")?" fuera":""); captura.textContent="Última captura: "+hora(u.capturada_en)+" ("+u.lectura_id+")"; }
    conteo.textContent=`${l.length} lecturas · ${a.length} alertas`;
    grafica("g_ph",l.map(r=>r.ph),6,8); grafica("g_ce",l.map(r=>r.conductividad_us_cm),300,900); grafica("g_tu",l.map(r=>r.turbidez_ntu),0,10);
    alertas.innerHTML=a.length?a.map(x=>`<div class="alerta ${x.prioridad}"><b>${x.prioridad.toUpperCase()}</b> · ${hora(x.capturada_en)} · ${x.ubicacion} · ${x.lectura_id}<br>${x.motivos.join("<br>")}</div>`).join(""):'<p class="sub">Sin alertas en el periodo.</p>';
    tabla.innerHTML=l.slice(-20).reverse().map(r=>`<tr><td>${r.lectura_id}</td><td>${r.capturada_en}</td><td>${r.ph}</td><td>${r.conductividad_us_cm}</td><td>${r.turbidez_ntu}</td><td>${r.fuera_de_rango.join(", ")||"—"}</td><td>${r.clase_ml}</td></tr>`).join("");
  }catch(e){console.log(e);}
}
cargar(); setInterval(cargar, 2000);
</script></body></html>"""


def main():
    p = argparse.ArgumentParser(description="Servidor de prueba del contrato HidroAlerta v1")
    p.add_argument("--puerto", type=int, default=8000)
    p.add_argument("--host", default="0.0.0.0")
    p.add_argument("--token", default="token-demo-cambiar", help="DEVICE_TOKEN que debe mandar el ESP32")
    p.add_argument("--fallar", type=int, default=0, help="responder 503 cada N POST /lecturas (0 = nunca)")
    a = p.parse_args()
    CONFIG["token"], CONFIG["fallar"] = a.token, a.fallar
    srv = ThreadingHTTPServer((a.host, a.puerto), Manejador)
    print(f"Servidor de prueba HidroAlerta en http://localhost:{a.puerto}  (panel en /, API en {BASE})")
    print(f"Token esperado: {a.token}" + (f" · fallo temporal cada {a.fallar} lecturas" if a.fallar else ""))
    print("Ctrl+C para detener.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nDetenido.")


if __name__ == "__main__":
    main()
