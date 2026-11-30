# Aplicación web · Plan de implementación

1. Preparar HTML, CSS y JavaScript con la muestra del contrato. Servir los archivos desde FastAPI en `/`.
2. Al abrir el tablero, consultar en FastAPI la ficha de la estación, las lecturas y las alertas del periodo elegido. Conectar `@supabase/supabase-js` con la URL del proyecto y su clave publicable. Datos 1 habilita la publicación de las tablas y las políticas de lectura RLS para las filas sintéticas de la demo.
3. Escuchar `INSERT` mediante `postgres_changes` sobre `public.lecturas` y `public.alertas`, filtradas por el `dispositivo_id` activo. Un evento solicita una actualización de las consultas FastAPI. Agrupar avisos durante un ciclo en una única consulta posterior. Al suscribirse o reconectarse, recuperar el periodo completo. Al cambiar de periodo, descartar respuestas de la selección anterior.
4. Consultar cada cinco segundos como respaldo y para actualizar el estado y la ventana temporal aunque el sensor deje de emitir. Compartir el ciclo de actualización con Realtime para evitar consultas superpuestas.
5. Distribuir una copia local de Chart.js 4.4.8 y verificar el tablero en otra computadora.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).

Referencia técnica para suscripciones y permisos de lectura. [Postgres Changes de Supabase](https://supabase.com/docs/guides/realtime/postgres-changes)
