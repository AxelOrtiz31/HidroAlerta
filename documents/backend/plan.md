# API y Supabase · Plan de implementación

1. Usar psycopg 3 con TLS mediante `DATABASE_URL`. Reutilizar la [migración del tablero](../../database/migrations/20261130_web_login_dashboard.sql) para las cuatro tablas y la estación precargada.
2. Validar la ingesta y el token de dispositivo en FastAPI. Evaluar los umbrales y persistir lectura y alerta de forma atómica. Comprobar idempotencia, estado de contacto y consultas por ventana. Mantener la clasificación de ML sin evaluar hasta integrar el modelo.
3. Iniciar el servidor con un proceso Uvicorn. Controlar el simulador por las tres rutas autenticadas del contrato. Para Wokwi, exponer FastAPI mediante una URL HTTPS y comprobar lecturas y estados.
4. Usar la publicación `supabase_realtime` y las políticas de lectura del rol `authenticated`. Comprobar que llegan los cambios confirmados de la estación y probar la recuperación del histórico tras una reconexión.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).
