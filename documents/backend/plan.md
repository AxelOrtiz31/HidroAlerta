# API y Supabase · Plan de implementación

1. Usar psycopg 3 con TLS mediante `DATABASE_URL`. Reutilizar la [migración del tablero](../../database/migrations/20261130_web_login_dashboard.sql) para las cuatro tablas y la estación precargada.
2. Validar la ingesta y el token de dispositivo en FastAPI. Evaluar umbrales, clasificación y reglas de nivel, y persistir lectura y alerta de forma atómica. Aplicar la [migración de distancia opcional](../../database/migrations/20261202_nivel_agua.sql). Comprobar idempotencia, estado de contacto y consultas por ventana.
3. Iniciar el servidor con un proceso Uvicorn. Controlar el simulador por las tres rutas autenticadas del contrato. Para Wokwi, exponer FastAPI mediante una URL HTTPS y comprobar lecturas y estados.
4. Usar la publicación `supabase_realtime` y las políticas de lectura del rol `authenticated`. Comprobar que llegan los cambios confirmados de la estación y probar la recuperación del histórico tras una reconexión.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).

Para el acceso administrado, aplicar la migración de cuentas y las políticas por estación. Validar la sesión antes de resolver la cuenta. Usar el UUID configurado para autorizar el alta y una clave privada de Supabase para crear el usuario. Conservar el estado del cambio inicial en el servidor. Filtrar las consultas de históricos por dispositivo y hora de captura.
