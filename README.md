# APP IoT · HidroAlerta

**The Nameless · Hackathon de 24 horas · ODS 11, Ciudades y comunidades sostenibles**

HidroAlerta propone una estación virtual para vigilar un canal de riego en México. El personal responsable puede revisar pH, conductividad y turbidez, consultar alertas por reglas y por Machine Learning (`IsolationForest`), y decidir si conviene priorizar una inspección. Las mediciones se simulan con el ESP32 en Wokwi o con el simulador interno de FastAPI.

## Arquitectura MVC

El sistema está estructurado bajo el patrón **Modelo-Vista-Controlador (MVC)** conectado a un único punto de entrada [`main.py`](main.py) en la raíz del repositorio:

| Carpeta o archivo | Responsabilidad |
|---|---|
| [`main.py`](main.py) | Único punto de entrada ejecutable: inicializa el detector `IsolationForest`, ensambla FastAPI, registra los controladores y monta las vistas estáticas. |
| [`models/`](models/__init__.py) | Configuración de entorno (`settings.py`), conexión PostgreSQL (`database.py`), contrato y evaluación combinada (`contrato.py`, `esquemas.py`), persistencia (`repositorio.py`), sensores/simulación (`sensores.py`, `simulacion.py`) y analítica ML (`models/analitica/`). |
| [`views/`](views/__init__.py) | Interfaz web principal (`views/web/`: `index.html`, `interfaces/dashboard.html`, `css/`, `js/`, `vendor/`, `fonts/`) y vistas auxiliares (`views/iot/`). |
| [`controllers/`](controllers/__init__.py) | Routers HTTP de autenticación (`auth_controller.py`), ingesta IoT (`ingesta_controller.py`), estaciones/simulación (`estaciones_controller.py`), páginas HTML (`web_controller.py`) y controladores internos (`controllers/iot/`). |
| [`wokwi/`](wokwi/README.md) | Firmware Arduino C++ y circuito simulado del ESP32 (`sketch.ino`, `diagram.json`, `configuracion.h`). |
| [`documents/`](documents/docs/SDD.md) | [Diseño del sistema](documents/docs/SDD.md), [contrato de datos](documents/docs/contrato-datos.md), [20 requisitos](documents/docs/requisitos-funcionales.md), [KPI](documents/docs/kpis-dashboard.md) y `tasks.md` por módulo. |
| [CONSTITUTION.md](CONSTITUTION.md) y [AGENTS.md](AGENTS.md) | Acuerdos del proyecto e instrucciones para contribuir. |

## Entorno y arranque

### Preparar las dependencias

Se requiere Python 3.11 o posterior. El archivo [`requirements.txt`](requirements.txt) de la raíz concentra todas las dependencias de FastAPI, PostgreSQL, MQTT y Machine Learning (`scikit-learn`, `pandas`, `numpy`, `joblib`).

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

### Iniciar el sistema

Desde la raíz `/HidroAlerta-main`:

```powershell
# Ejecución directa desde el único main.py
.venv\Scripts\python.exe main.py

# O mediante Uvicorn
.venv\Scripts\python.exe -m uvicorn main:app --host 127.0.0.1 --port 8000
```

Abre `http://127.0.0.1:8000/`, selecciona **Crear cuenta** o inicia sesión para acceder al tablero. Al iniciar `main.py`, el sistema carga (o entrena automáticamente si aún no existe) el artefacto `models/analitica/artefactos/isolation_forest.joblib` y clasifica cada lectura entrante como `habitual` o `atipica`.

### Integración de la demo

1. En un entorno Supabase nuevo aplica la [migración del tablero](database/migrations/20261130_web_login_dashboard.sql).
2. Inicia el servidor desde `main.py`, entra al tablero y pulsa **Encender dispositivo**. El simulador interno guarda pH, conductividad y turbidez cada cinco segundos evaluando tanto los umbrales de demo (`perfil-sintetico-v1`) como el modelo `isolation-forest-v1`.
3. Para usar el ESP32 externo, configura `BACKEND_URL` con la URL HTTPS de FastAPI terminada en `/api/v1` y `DEVICE_TOKEN` en tu copia privada de `wokwi/configuracion.h` (`USAR_HTTP 1` y `USAR_MQTT 0`).
4. Reproduce los escenarios de la [guía de integración](documents/docs/integracion-y-demo.md).
