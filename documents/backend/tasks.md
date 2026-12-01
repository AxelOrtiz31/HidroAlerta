# API y Supabase · Tareas

- [x] **BACKEND-5 · Datos 1 · Prueba de esquema y conexión.** Aplicar en Supabase la tabla `public.prueba_conexion` con RLS habilitado y la columna `public.prueba.columna_ejemplo`. Preparar `.env.example`, `backend/requirements.txt` y `backend/test_connection.py` para probar PostgreSQL sin escribir datos. Verificado mediante MCP y conexión local: el `SELECT count(*)` respondió 0. El script oculta detalles del driver para no revelar segmentos de conexión en errores.

- [x] **BACKEND-6 · Datos 1 · Servir login y tablero.** Crear FastAPI, publicar `/config-entorno.js` solo con clave publicable/anon, validar sesiones con Supabase Auth y exponer consultas autenticadas del contrato. Verificado localmente: `/`, `/config-entorno.js` y `/interfaces/dashboard.html` responden 200; Auth ofrece correo; la API de lecturas sin sesión devuelve 401. Aplicada la migración aditiva `database/migrations/20261130_web_login_dashboard.sql`; Supabase muestra la fuente `canal-demo`, el dispositivo `esp32-01` y tablas vacías de lecturas/alertas. Falta validar con una cuenta real.

Registrar evidencia y resultado junto a cada casilla antes de cerrarla.

El servidor integrado se inicia desde la raíz con `python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`. El punto de entrada `web.main:app` incorporado desde `main` arranca la misma aplicación, incluidas las consultas del tablero.

- [ ] **BACKEND-1 · Datos 1 · RF-03, RF-04, RF-18.** Precargar canal y dispositivo. Consultar sus atributos y rechazar un ID desconocido. Dependencia: Proyecto Supabase.
- [ ] **BACKEND-2 · Datos 1 · RF-05, RF-11, RF-12, RF-17, RF-20.** Crear una lectura con alerta. Probar reenvío idéntico, conflicto y fallo temporal. Comprobar que la lectura y su alerta se confirman juntas y que un duplicado conserva la evaluación original. Dependencia: Contrato y evaluador de rangos.
- [ ] **BACKEND-3 · Datos 1 · RF-06, RF-07, RF-13, RF-19.** Verificar ficha de estación y consultas de 5 y 15 minutos con datos de captura atrasados. Probar entrega Realtime y recuperación HTTP al reconectar. Dependencia: Lecturas y estados persistidos.
- [ ] **BACKEND-4 · Datos 1 · RF-01, RF-02, RF-03, RF-04, RF-08, RF-12, RF-14.** Habilitar Supabase Auth y permisos en servidor. Probar CRUD de fuentes y dispositivos, edición de límites, atención de alertas y reporte con datos del periodo. Dependencia: Posterior · demo aceptada.

**Revisión documental · BACKEND-1 a BACKEND-3 · contrato v1.** Se contrastaron los ejemplos JSON y los nombres de campos con el diseño de claves, la predicción y las consultas. Las pruebas con PostgreSQL y el navegador quedan abiertas hasta implementar la integración.

- [ ] **BACKEND-7 · Datos 1 · RF-05, RF-06, RF-13, RF-19.** Comprobar que las rutas del simulador requieren sesión válida, que iniciar dos veces conserva un solo ciclo de captura y que detenerlo conserva el historial. Dependencia: Ingesta y estación precargada.

**Esquema de monitoreo.** La revisión remota confirmó las tablas `fuentes`, `dispositivos`, `lecturas` y `alertas`, la publicación `supabase_realtime` para las dos últimas y políticas de lectura autenticada. El esquema corresponde al [SQL de la migración del tablero](../../database/migrations/20261130_web_login_dashboard.sql).

**Evidencia de integración para BACKEND-2 y BACKEND-7.** FastAPI rechazó solicitudes sin sesión o con token inválido (401). Una prueba de ingesta HTTP contra Supabase guardó el estado (200) y una lectura de 35 NTU (201), devolvió 200 al repetirla y 409 al modificarla con la misma clave. La alerta quedó consultable. Con una sesión sustituida en el entorno de prueba, dos solicitudes de inicio mantuvieron un solo ciclo y se guardaron dos muestras. Después de apagar el simulador, el recuento se mantuvo estable durante 5,2 segundos. Quedan pendientes la prueba de navegador con una sesión real y la del recorrido completo desde Wokwi.

- [x] **BACKEND-8 · Datos 1 · RF-05, RF-17, RF-19.** Unificar la instalación de dependencias Python del backend, web e IoT en el manifiesto raíz y verificar los comandos de ejecución locales. Dependencia: configuración del entorno.
  - Evidencia: Python 3.15.1. `.venv/bin/python -m pip install -r requirements.txt` finalizó correctamente; `pip check` no encontró dependencias rotas. FastAPI importó como `HidroAlerta`, `iot/servidor.py --help` y la carga IoT funcionaron, y los tres manifiestos antiguos resolvieron la lista raíz. El servidor IoT respondió HTTP en una prueba local. Cuatro pruebas de catálogo pasaron con `python -m unittest discover -s tests -v -k PruebasCatalogo`. La suite completa reporta errores en las pruebas de límites: esperan tres valores de `evaluar_perfil`, que devuelve cuatro.
