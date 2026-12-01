# APP IoT · HidroAlerta

**The Nameless · Hackathon de 24 horas · ODS 11, Ciudades y comunidades sostenibles**

HidroAlerta propone una estación virtual para vigilar un canal de riego en México. El personal responsable puede revisar pH, conductividad, turbidez y nivel del agua, consultar alertas por reglas y por Machine Learning (`IsolationForest`), y decidir si conviene priorizar una inspección. Las mediciones se simulan con el ESP32 en Wokwi o con el simulador interno de FastAPI.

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

Abre `http://127.0.0.1:8000/` e inicia sesión con una cuenta aprovisionada. En macOS y Linux también puedes iniciar directamente con `.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8000`. Al iniciar `main.py`, el sistema carga (o entrena automáticamente si aún no existe) el artefacto `models/analitica/artefactos/isolation_forest.joblib` y clasifica cada lectura entrante como `habitual` o `atipica`.

### Habilitar el acceso administrado

1. Crea o elige la cuenta del administrador principal en **Supabase → Authentication → Users**. Pon su UUID en `ADMIN_USER_ID` y configura `SUPABASE_SECRET_KEY` en el `.env` privado de FastAPI.
2. Aplica primero la [migración del tablero](database/migrations/20261130_web_login_dashboard.sql) y después la [migración de cuentas](database/migrations/20261201_cuentas_y_acceso_por_estacion.sql). Aplica después la [migración de permisos de administración](database/migrations/20261202_admin_solo_gestion_usuarios.sql), la [restricción del predicado anónimo](database/migrations/20261202_revocar_predicado_anonimo.sql) y la [migración del nivel de agua](database/migrations/20261202_nivel_agua.sql). En una base existente, aplica en orden las que estén pendientes. En **Authentication → Sign In / Providers**, desactiva **Allow new users to sign up** para bloquear el alta pública también en Supabase Auth.
3. Reinicia FastAPI. Inicia sesión con el administrador, abre **Usuarios** y crea la cuenta de cliente. Entrega al cliente la contraseña temporal por tu canal acordado. El alta muestra esa contraseña una vez y el cliente puede usarla sin confirmar el correo.
4. El cliente inicia sesión con la contraseña temporal y, al guardar la nueva, entra automáticamente al tablero. La cuenta administradora abre directamente **Usuarios** y se dedica a gestionar cuentas. El histórico corresponde a la estación asignada a la cuenta. Los clientes asignados al mismo dispositivo ven el mismo histórico.

### Integración de la demo

1. En un entorno Supabase nuevo aplica la [migración del tablero](database/migrations/20261130_web_login_dashboard.sql).
2. Inicia el servidor desde `main.py`, entra al tablero y pulsa **Encender dispositivo**. El simulador interno guarda pH, conductividad, turbidez y distancia a la superficie cada cinco segundos. La secuencia alterna lecturas habituales, un caso atípico que detecta `isolation-forest-v1` y una crecida simulada con aumento de turbidez.
3. Para usar el ESP32 externo, configura `BACKEND_URL` con la URL HTTPS de FastAPI terminada en `/api/v1` y `DEVICE_TOKEN` en tu copia privada de `wokwi/configuracion.h` (`USAR_HTTP 1` y `USAR_MQTT 0`).
4. Reproduce los escenarios de la [guía de integración](documents/docs/integracion-y-demo.md).
