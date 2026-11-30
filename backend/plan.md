# API y Supabase · Plan de implementación

1. Preparar Python 3.12 con las versiones del README. Usar psycopg 3 con una conexión TLS a PostgreSQL mediante `DATABASE_URL` en el servidor. Crear las cuatro tablas, claves e índice del contrato y precargar la fuente y el dispositivo. Registrar la versión exacta del controlador al validar la instalación.
2. Implementar modelos Pydantic, autenticación de ingesta y consultas. Arranque previsto desde la raíz: `python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000`. Publicar una dirección HTTPS accesible al ESP32.
3. Integrar la función de analítica. Comprobar la identidad y persistir lectura y alerta de forma atómica. Verificar consultas temporales y fichas tras reenvíos concurrentes.
4. Configurar la publicación, permisos y políticas de lectura de la demo. Verificar con la clave publicable que llegan los cambios confirmados de la estación y que el navegador carece de permisos de escritura. Probar la recuperación del histórico tras una reconexión.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).
