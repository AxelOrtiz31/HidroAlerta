# APP IoT · HidroAlerta

**The Nameless · Hackathon de 24 horas · ODS 11, Ciudades y comunidades sostenibles**

HidroAlerta propone una estación virtual para vigilar un canal de riego en México. El personal responsable puede revisar pH, conductividad y turbidez, consultar una alerta y decidir si conviene priorizar una inspección. La demostración usa exclusivamente mediciones simuladas en Wokwi.

## Cómo empezar

El repositorio contiene el diseño y las tareas de desarrollo. La implementación del prototipo está pendiente. Primero lee el [diseño del sistema](docs/SDD.md) y el [contrato con ejemplos](docs/contrato-datos.md). Después abre la especificación de tu módulo y toma la tarea asignada a tu rol.

| Carpeta o documento | Contenido y responsables |
|---|---|
| [web/](web/spec.md) | Web 1 construye el panel y Web 2 las gráficas, los KPI y las alertas. |
| [iot/](iot/spec.md) | IoT 1 simula pH, IoT 2 conductividad, IoT 3 turbidez e IoT 4 integra firmware y transmisión. |
| [backend/](backend/spec.md) | Datos 1 (tu compañero) administra FastAPI, Supabase (PostgreSQL) y consultas. |
| [analitica/](analitica/spec.md) | Datos 2 (tú) prepara los escenarios, reglas y modelo, mantiene la documentación común y coordina la validación. |
| [docs/](docs/SDD.md) | Diseño, [20 requisitos](docs/requisitos-funcionales.md), [KPI](docs/kpis-dashboard.md) y [cronograma y demo](docs/integracion-y-demo.md). |
| [CONSTITUTION.md](CONSTITUTION.md) y [AGENTS.md](AGENTS.md) | Acuerdos del proyecto e instrucciones para contribuir. |

Cada módulo contiene `spec.md` (qué entrega), `plan.md` (secuencia técnica), `tasks.md` (responsable, dependencia y evidencia) y `AGENTS.md` (instrucciones locales).

## Entorno y arranque previsto

Base propuesta para verificar en la primera integración: Python 3.12, FastAPI 0.115.12, Uvicorn 0.34.2, psycopg 3, scikit-learn 1.6.1, pandas 2.2.3, NumPy 1.26.4 y Chart.js 4.4.8. La web usará HTML, CSS, JavaScript y supabase-js 2 para recibir eventos de Realtime. El ESP32 usará Arduino en Wokwi.

1. Datos 1 prepara las tablas y políticas del [contrato](docs/contrato-datos.md), habilita Realtime y precarga la fuente y el dispositivo. FastAPI recibe `DATABASE_URL` (conexión PostgreSQL con TLS) y `DEVICE_TOKEN` desde su entorno privado. El navegador usa `SUPABASE_URL` y `SUPABASE_PUBLISHABLE_KEY` para la suscripción de solo lectura.
2. Datos 2 genera el modelo con el entorno Python del proyecto. Datos 1 carga el modelo, levanta la API y sirve la web en el mismo origen. Los comandos previstos por implementar están en los planes locales.
3. IoT 4 configura la URL HTTPS pública del backend y el token de demostración en el simulador. Arranca el circuito y verifica que aparezca la primera lectura en el tablero.
4. Reproduce los escenarios de la [guía de integración](docs/integracion-y-demo.md).
