# APP IoT · HidroAlerta

**The Nameless · Hackathon de 24 horas · ODS 11, Ciudades y comunidades sostenibles**

HidroAlerta propone una estación virtual para vigilar un canal de riego en México. El personal responsable puede revisar pH, conductividad y turbidez, consultar una alerta y decidir si conviene priorizar una inspección. Las mediciones se simulan con el ESP32 en Wokwi o con el simulador interno de FastAPI.

## Cómo empezar

El repositorio contiene el prototipo, su diseño y las tareas de desarrollo. Consulta el [diseño del sistema](documents/docs/SDD.md) y el [contrato con ejemplos](documents/docs/contrato-datos.md) para revisar la integración.

| Carpeta o documento | Contenido y responsables |
|---|---|
| [Web](documents/web/spec.md) | Web 1 construye el panel y Web 2 las gráficas, los KPI y las alertas. |
| [IoT](documents/iot/spec.md) | IoT 1 simula pH, IoT 2 conductividad, IoT 3 turbidez e IoT 4 integra firmware y transmisión. |
| [Backend](documents/backend/spec.md) | Datos 1 administra FastAPI, Supabase (PostgreSQL) y consultas. |
| [Analítica](documents/analitica/spec.md) | Datos 2 prepara los escenarios, reglas y modelo, mantiene la documentación común y coordina la validación. |
| [Diseño](documents/docs/SDD.md) | [20 requisitos](documents/docs/requisitos-funcionales.md), [KPI](documents/docs/kpis-dashboard.md) y [cronograma y demo](documents/docs/integracion-y-demo.md). |
| [CONSTITUTION.md](CONSTITUTION.md) y [AGENTS.md](AGENTS.md) | Acuerdos del proyecto e instrucciones para contribuir. |

La carpeta `documents/` contiene `spec.md` (qué entrega), `plan.md` (secuencia técnica), `tasks.md` (responsable, dependencia y evidencia) y `AGENTS.md` (instrucciones locales) por módulo.

## Entorno y arranque previsto

### Preparar las dependencias

Se requiere Python 3.11 o posterior. El archivo [`requirements.txt`](requirements.txt) de la raíz es la lista única de dependencias Python para backend, web e IoT; incluye MQTT para que también funcione ese modo de la estación. Los archivos `backend/requirements.txt`, `web/requirements.txt` e `iot/requirements.txt` se conservan como rutas compatibles y apuntan a esa misma lista.

Desde la raíz del repositorio:

```bash
# macOS / Linux
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

En Windows PowerShell:

```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Para usar Supabase, prepara `.env` a partir de [`.env.example`](.env.example) y completa sus valores privados. No subas ese archivo ni credenciales al repositorio.

### Probar el registro web en local

Desde la raíz del repositorio, donde están `README.md`, `.env` y `backend/`, ejecuta:

```bash
.venv/bin/python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

Después de preparar el entorno, inicia FastAPI con el último comando. En Windows reemplaza `.venv/bin/python` por `.venv\Scripts\python.exe`. Abre `http://127.0.0.1:8000/`, selecciona **Crear cuenta** y registra una cuenta de prueba. Para la demo, **Confirm email** está desactivado temporalmente en Supabase. Después del alta, la aplicación vuelve a **Iniciar sesión** con el correo precargado. Escribe tu contraseña y pulsa **Iniciar sesión** para abrir el tablero.

Cuando se reactive **Confirm email**, agrega `http://127.0.0.1:8000/` a **Authentication → URL Configuration → Redirect URLs** y usa un buzón al que tengas acceso. Con el servicio integrado de Supabase, el buzón debe pertenecer al equipo del proyecto. [Enviar correos con Supabase Auth](https://supabase.com/docs/guides/auth/auth-smtp)

Para detener FastAPI, usa `Ctrl+C` en la terminal. Consulta el [SDD y la evidencia de prueba](documents/docs/SDD.md#registro-web-rf-01).

El servidor usa `SUPABASE_URL` y una clave publicable en `SUPABASE_PUBLISHABLE_KEY` para Auth, y `DATABASE_URL` para guardar y consultar en PostgreSQL. Configura el entorno privado según [`.env.example`](.env.example).

### Integración de la demo

1. En un entorno Supabase nuevo aplica la [migración del tablero](database/migrations/20261130_web_login_dashboard.sql). Define las tablas de fuente, dispositivo, lecturas y alertas, y publica las dos últimas en Realtime con acceso por sesión autenticada. El esquema ya está presente en el proyecto de demo.
2. Inicia FastAPI con el comando anterior y un solo proceso Uvicorn. Entra al tablero y pulsa **Encender dispositivo**. El simulador interno guarda pH, conductividad y turbidez cada cinco segundos. **Apagar dispositivo** detiene la captura y permite seguir consultando el histórico.
3. Para usar el ESP32 externo, configura `BACKEND_URL` con la URL HTTPS de FastAPI terminada en `/api/v1`. Reutiliza el `DEVICE_TOKEN` del `.env` privado del servidor en la copia privada de `iot/wokwi/configuracion.h`. Configura `USAR_HTTP 1` y `USAR_MQTT 0` para este recorrido y después inicia el circuito desde Wokwi. Wokwi y el simulador interno envían lecturas para el mismo dispositivo `esp32-01`. Usa una fuente a la vez para distinguir las mediciones del ensayo.
4. Reproduce los escenarios de la [guía de integración](documents/docs/integracion-y-demo.md). En esta integración, las alertas se basan en umbrales de demo y la clasificación de ML queda sin evaluación.

Consulta las dependencias Python en [`requirements.txt`](requirements.txt). El tablero usa Chart.js 4.4.8 y supabase-js 2. El ESP32 usa Arduino en Wokwi.
