# iot · Monitoreo de calidad y nivel del agua (HidroAlerta)

Estación virtual `esp32-01` del canal `canal-demo`: pH, conductividad, turbidez y nivel del agua, con alertas al instante. **Todas las mediciones son simuladas.** Consulta el [contrato](../documents/docs/contrato-datos.md), la [especificación](../documents/iot/spec.md) y las [tareas](../documents/iot/tasks.md).

Para enviar lecturas a Supabase y al tablero autenticado, usa la instancia FastAPI descrita en el [README principal](../README.md#integración-de-la-demo). En la copia privada del firmware, configura `BACKEND_URL` con su URL HTTPS terminada en `/api/v1`, `DEVICE_TOKEN` con el valor del servidor, `USAR_HTTP 1` y `USAR_MQTT 0`. Después inicia el circuito desde Wokwi. Los comandos de abajo corresponden al servidor IoT de pruebas.

```
                      ┌── MQTT (broker.hivemq.com, tema agua/rodrigo123/datos) ──┐
ESP32 (Wokwi) ────────┤                                                          ├──> servidor.py ──SSE──> dashboard.html
simulador/simulador.py└── HTTP /api/v1 (contrato HidroAlerta, cola y reintentos) ┘    (modelo.py + contrato.py)
Simulador aleatorio de Python (modelo.py) ──────────────────────────────────────────>
```

## Cómo ejecutarlo

Desde la raíz del repositorio (`/workspaces/HidroAlerta` en Codespaces):

```bash
pip install -r iot/requirements.txt          # solo hace falta para MQTT
python3 iot/servidor.py                      # datos aleatorios del simulador de Python
python3 iot/servidor.py --fuente mqtt        # datos de la ESP32 de Wokwi por MQTT
python3 iot/servidor.py --fuente wokwi_http  # datos por HTTP con el contrato HidroAlerta
```

Abre **http://localhost:8000**. En Codespaces: pestaña **PUERTOS**, puerto 8000. No abras `dashboard.html` con doble clic: necesita el servidor.
La fuente también se cambia desde la página. Si el puerto está ocupado: `--puerto 8001`. Para salir: `Ctrl+C`.

Al elegir **HTTP · contrato HidroAlerta** se cargan los umbrales del perfil sintético v1 del equipo (pH 6–8, CE 300–900 µS/cm, turbidez 0–10 NTU). Con Simulador o MQTT se usan los propios (pH 6.5–8.5, CE hasta 800, turbidez hasta 50). En los dos casos el nivel crítico es con el agua a menos de 20 cm del sensor. Los umbrales se pueden editar desde la página.

### Machine learning con datos históricos

El servidor carga el Isolation Forest de [`analitica/`](../analitica/README.md). Si no existe, lo entrena solo con el histórico sintético. Necesita `pip install -r analitica/requirements.txt`; sin eso usa un sustituto simple.
Con la fuente **HTTP · contrato HidroAlerta**, cada lectura se clasifica como habitual o atípica. Si es atípica, el dashboard muestra la alerta "Combinación atípica según el modelo ML", y `/api/v1` guarda `clase_ml` y `version_modelo`.
Para probarlo, en el simulador escribe `ph 7`, `cond 880`, `turb 0.5`: pasa las reglas, pero el modelo lo marca.
Para entrenar con tus propios datos: exporta el CSV desde el dashboard y corre `python3 -m analitica.entrenar --datos monitoreo_agua.csv`. Luego reinicia el servidor.

### Guardar en Firestore

`python3 iot/servidor.py --fuente wokwi_http --firestore` guarda lecturas, alertas y estado con la estructura del contrato (`dispositivos/esp32-01/lecturas/{lectura_id}`, `/alertas/{lectura_id}`). Configurar la conexión (emulador o proyecto real) se explica en [analitica/README.md](../analitica/README.md#conexión).

### Probar el contrato HidroAlerta sin Wokwi

Terminal 1: `python3 iot/servidor.py --fuente wokwi_http`
Terminal 2: `python3 iot/simulador/simulador.py`

En la terminal 2 escribe (cada uno + Enter):

| Comando | Qué pasa en el dashboard |
|---|---|
| `turb 35` | Alerta de turbidez |
| `dist 12` | Nivel crítico (crecida) |
| `ph 5.5`, `cond 950` | Alerta del indicador |
| `fallo` | “ESP32 con fallo”; se omiten muestras hasta repetir `fallo` |
| `corte` | Corte de red simulado; al repetirlo llegan las muestras guardadas |
| `llenar` | 61 muestras a la cola: quedan 60 y se cuenta 1 pérdida (RF-20) |
| `e` / `q` | Estado interno / salir |

Para probar reintentos: `python3 iot/servidor.py --fuente wokwi_http --fallar 4` (cada 4.ª lectura recibe 503).

## Wokwi

1. En wokwi.com crea un proyecto **ESP32**.
2. Reemplaza `sketch.ino`, `diagram.json` y `libraries.txt` con los de `iot/wokwi/`. Con **▾ → New file** crea `configuracion.h` y `certificados.h` y pega su contenido.
3. Pulsa ▶.

**Por MQTT (lo más fácil, no necesitas configurar nada):** arranca `python3 iot/servidor.py --fuente mqtt`. En el monitor serie verás `[mqtt] publicado en agua/rodrigo123/datos` cada 5 s.

**Por HTTP (contrato del equipo):**
1. Arranca `python3 iot/servidor.py --fuente wokwi_http`. En Codespaces la consola muestra la `BACKEND_URL` que debes usar.
2. En Codespaces, pestaña **PUERTOS** → clic derecho en 8000 → **Visibilidad del puerto → Pública**. Fuera de Codespaces: `cloudflared tunnel --url http://localhost:8000`.
3. En `configuracion.h` pon `#define BACKEND_URL "https://<tu-direccion>/api/v1"`. Si el TLS falla, pon `VALIDAR_TLS 0` solo para depurar.

Los dos caminos pueden funcionar a la vez. Antes de compartir el proyecto de Wokwi como público, **borra el token** de `configuracion.h`.

### Circuito

| Elemento | Pin | Rango |
|---|---|---|
| `pot_ph` | GPIO 32 | 0–14 |
| `pot_conductividad` | GPIO 33 | 0–2000 µS/cm |
| `pot_turbidez` | GPIO 34 | 0–100 NTU |
| `ultra_nivel` (HC-SR04) | TRIG 5, ECHO 18 | cm hasta el agua (haz clic en el sensor para cambiar la distancia) |
| `sw_fallo_conductividad` | GPIO 27 | a la derecha = fallo |
| `sw_corte_red` | GPIO 26 | a la derecha = sin red |
| LED verde / rojo | GPIO 2 / 4 | envío correcto / problema |

Los potenciómetros arrancan cerca de pH 7.1, 600 µS/cm y 4 NTU. Para turbidez 35 NTU ponlo en 358 (de 1023). Si `diagram.json` no carga, conecta a mano según la tabla.
En el monitor serie: `h` ayuda, `e` estado, `l` llenar la cola con 61 muestras.

> Cambio respecto a la versión anterior de monitoreo_agua: los potenciómetros pasaron a los pines 32/33/34 que pide `spec.md`, y el envío pasó de 2 s a 5 s, como pide el contrato.

## Qué hay en cada archivo

| Archivo | Para qué sirve |
|---|---|
| `servidor.py` | Recibe los datos (simulador, MQTT o HTTP), aplica las alertas y los manda a la página en tiempo real. También expone las rutas `/api/v1` del contrato. |
| `modelo.py` | Lecturas, umbrales, reglas de alerta y fuentes de datos (simulador aleatorio, MQTT, HTTP). |
| `contrato.py` | Contrato HidroAlerta v1: valida, evita duplicados (200/201/409), guarda estados y responde `/api/v1/estaciones/esp32-01[/lecturas\|/alertas]`. |
| `dashboard.html` | La página: tarjetas, escala de pH, gráficas Plotly (cargan de cdn.plot.ly; necesitan internet), controles y tabla. |
| `simulador/simulador.py` | Hace lo mismo que la ESP32 pero en Python: envía por HTTP con cola, reintentos, fallo y corte. |
| `wokwi/` | Firmware de la ESP32 (`sketch.ino`, `configuracion.h`, `certificados.h`), circuito y librerías. |
| `escritorio/` | App de escritorio opcional (Tkinter, solo con pantalla): `python escritorio/main.py` desde `iot/`. |

## Contrato HTTP

`POST /api/v1/lecturas` con `Authorization: Bearer token-demo-cambiar`:

```json
{"dispositivo_id":"esp32-01","lectura_id":"arranque-a7f3-0001","capturada_en":"2026-11-30T18:00:00Z",
 "ph":7.1,"conductividad_us_cm":600,"turbidez_ntu":4,"distancia_cm":120}
```

`distancia_cm` es un campo **opcional extra**, para el nivel del agua. El contrato común no lo incluye. Si el backend del equipo no lo conoce, lo ignora, pero hay que proponerlo en `docs/contrato-datos.md` antes de usarlo en el tablero web.

| Respuesta | Cuándo | La ESP32... |
|---|---|---|
| 201 / 200 | creada / duplicada | retira la muestra |
| 401 / 404 / 409 / 422 | token, dispositivo, conflicto, mensaje inválido | registra el rechazo y la retira |
| sin respuesta / 5xx | fallo temporal | la conserva con la misma identidad y hora |

## Evidencias para [tasks.md](tasks.md)

| Tarea | Cómo demostrarla |
|---|---|
| IOT-1 pH | Mueve solo `pot_ph` a 0, a la mitad y al máximo: pH 0.00, ~7.00 y 14.00 con los demás iguales |
| IOT-2 conductividad + fallo | `sw_fallo_conductividad` a la derecha: “lectura inválida” y “ESP32 con fallo” en el dashboard. Regrésalo: vuelve a activa |
| IOT-3 turbidez 4 → 35 NTU | Con pH y CE fijos, `pot_turbidez` de 41 a 358: alerta en el dashboard |
| IOT-4 integración | Tres capturas seguidas a 5 s, `lectura_id` consecutivos y `HTTP 201` |
| IOT-5 corte y cola | `sw_corte_red` a la derecha, escribe `l`: “Cola 60/60, perdidas nuevas=…”. Regrésalo: la cola se vacía en orden |
