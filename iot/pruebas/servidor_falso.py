"""Backend falso del contrato v1 para probar IoT sin FastAPI (solo biblioteca estándar).

    python servidor_falso.py [--puerto 8000] [--token demo]

Implementa POST /api/v1/lecturas (201/200/409/401/404/422) y POST /api/v1/estado.
Solo HTTP plano: sirve para curl y pruebas; el firmware real exige HTTPS (use un túnel).
"""
import argparse, json, math, sys
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

LECTURAS = {}          # lectura_id -> (contenido, resultado)
ESTADOS = []
CAMPOS = ("dispositivo_id", "lectura_id", "capturada_en", "ph", "conductividad_us_cm", "turbidez_ntu")


def validar(d):
    if not isinstance(d, dict) or any(c not in d for c in CAMPOS):
        return False
    for c in ("ph", "conductividad_us_cm", "turbidez_ntu"):
        v = d[c]
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
            return False
    if not 0 <= d["ph"] <= 14 or d["conductividad_us_cm"] < 0 or d["turbidez_ntu"] < 0:
        return False
    try:
        datetime.fromisoformat(d["capturada_en"].replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        return False
    return isinstance(d["lectura_id"], str) and bool(d["lectura_id"])


class Manejador(BaseHTTPRequestHandler):
    token = "demo"

    def responder(self, codigo, cuerpo):
        datos = json.dumps(cuerpo).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_POST(self):
        if self.headers.get("Authorization") != f"Bearer {self.token}":
            return self.responder(401, {"detalle": "token incorrecto"})
        try:
            n = int(self.headers.get("Content-Length", 0))
            if n > 10_000:
                raise ValueError
            d = json.loads(self.rfile.read(n))
        except (ValueError, json.JSONDecodeError):
            return self.responder(422, {"detalle": "mensaje inválido"})
        if not isinstance(d, dict) or d.get("dispositivo_id") != "esp32-01":
            return self.responder(404 if isinstance(d, dict) and "dispositivo_id" in d else 422,
                                  {"detalle": "dispositivo desconocido o mensaje inválido"})
        if self.path == "/api/v1/lecturas":
            if not validar(d):
                return self.responder(422, {"detalle": "mensaje inválido"})
            previo = LECTURAS.get(d["lectura_id"])
            if previo is None:
                LECTURAS[d["lectura_id"]] = d
                resultado, codigo = "creada", 201
            elif previo == d:
                resultado, codigo = "duplicada", 200
            else:
                return self.responder(409, {"detalle": "mismo id con contenido distinto"})
            print(f"lectura {d['lectura_id']} {resultado} (total {len(LECTURAS)})", flush=True)
            return self.responder(codigo, {"lectura_id": d["lectura_id"], "resultado": resultado})
        if self.path == "/api/v1/estado":
            if d.get("estado") not in ("activo", "fallo") or "detalle" not in d:
                return self.responder(422, {"detalle": "mensaje inválido"})
            ESTADOS.append(d)
            print(f"estado {d['estado']} {d['detalle']}", flush=True)
            return self.responder(200, {"resultado": "registrado"})
        self.responder(404, {"detalle": "ruta desconocida"})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--puerto", type=int, default=8000)
    p.add_argument("--token", default="demo")
    a = p.parse_args()
    Manejador.token = a.token
    print(f"Servidor falso en http://127.0.0.1:{a.puerto}/api/v1 (token: {a.token})", file=sys.stderr)
    ThreadingHTTPServer(("127.0.0.1", a.puerto), Manejador).serve_forever()
