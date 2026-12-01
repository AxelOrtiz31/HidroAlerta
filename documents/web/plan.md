# Aplicación web · Plan de implementación

1. Preparar HTML, CSS y JavaScript con la muestra del contrato. Servir los archivos desde FastAPI en `/`.
2. Iniciar sesión con Supabase Auth. Consultar el perfil y dirigir al administrador a **Usuarios**. Enviar al cliente con cambio pendiente al formulario y abrir el tablero con una sesión autenticada automáticamente al guardar la nueva contraseña. Mostrar la contraseña temporal al crear una cuenta.
3. Al abrir el tablero, consultar en FastAPI la ficha de la estación, las lecturas, las alertas y el estado del simulador. Usar la sesión de Supabase en el canal Realtime sujeto a RLS. Enviar las acciones de iniciar y detener en las rutas autenticadas del contrato y actualizar la interfaz con el estado devuelto. Mostrar por separado la conexión registrada en FastAPI y el control de generación local. Usar el nivel calculado por FastAPI en la tarjeta y en una gráfica con huecos para las muestras que carecen de nivel.
4. Escuchar `INSERT` mediante `postgres_changes` sobre `public.lecturas` y `public.alertas`, filtradas por el `dispositivo_id` activo. Un evento solicita una actualización de las consultas FastAPI. Agrupar avisos durante un ciclo en una única consulta posterior. Al suscribirse o reconectarse, recuperar el periodo completo. Al cambiar de periodo o fecha de fin, descartar respuestas de la selección anterior.
5. Consultar cada cinco segundos como respaldo y para actualizar el estado y la ventana temporal aunque el sensor deje de emitir. Compartir el ciclo de actualización con Realtime para evitar consultas superpuestas.
6. Distribuir una copia local de Chart.js 4.4.8 y verificar el tablero en otra computadora.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).

Referencia técnica para suscripciones y permisos de lectura. [Postgres Changes de Supabase](https://supabase.com/docs/guides/realtime/postgres-changes)
