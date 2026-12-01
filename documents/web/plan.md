# Aplicación web · Plan de implementación

1. Preparar HTML, CSS y JavaScript con la muestra del contrato. Servir los archivos desde FastAPI en `/`.
2. Inicializar Supabase Auth con la URL y la clave publicable desde `/config-entorno.js`. Validar el correo con el navegador antes de `signUp` y mostrar mensajes distintos para `email_address_invalid`, `email_address_not_authorized` y límites de correo. Con Confirm email temporalmente desactivado, hacer el alta con un cliente que no persiste sesión, pedir `signOut({ scope: 'local' })` y volver a login conservando correo y limpiando contraseñas; ante fallo de cierre, comunicarlo sin redirigir ni persistir la sesión. Antes de activar la confirmación después de la demo, configurar el envío de correo y añadir `http://localhost:8000/`, `http://127.0.0.1:8000/` y la URL de retorno desplegada a la lista permitida.
3. Al abrir el tablero, consultar en FastAPI la ficha de la estación, las lecturas, las alertas y el estado del simulador. Usar la sesión de Supabase en el canal Realtime sujeto a RLS. Enviar las acciones de iniciar y detener en las rutas autenticadas del contrato y actualizar la interfaz con el estado devuelto.
4. Escuchar `INSERT` mediante `postgres_changes` sobre `public.lecturas` y `public.alertas`, filtradas por el `dispositivo_id` activo. Un evento solicita una actualización de las consultas FastAPI. Agrupar avisos durante un ciclo en una única consulta posterior. Al suscribirse o reconectarse, recuperar el periodo completo. Al cambiar de periodo, descartar respuestas de la selección anterior.
5. Consultar cada cinco segundos como respaldo y para actualizar el estado y la ventana temporal aunque el sensor deje de emitir. Compartir el ciclo de actualización con Realtime para evitar consultas superpuestas.
6. Distribuir una copia local de Chart.js 4.4.8 y verificar el tablero en otra computadora.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).

Referencia técnica para suscripciones y permisos de lectura. [Postgres Changes de Supabase](https://supabase.com/docs/guides/realtime/postgres-changes)
