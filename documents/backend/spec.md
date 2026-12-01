# API y Supabase · Especificación

FastAPI recibe lecturas y estados del ESP32 autenticado con `DEVICE_TOKEN`. Evalúa los umbrales de demo, guarda el resultado y su alerta en una sola transacción PostgreSQL en Supabase, y sirve el tablero en el mismo origen. Si falta un modelo de ML, la clasificación queda sin evaluar. El esquema incluye una fuente precargada y un dispositivo registrado.

El tablero autenticado consulta el estado del simulador Python interno y puede iniciarlo o detenerlo. El simulador inicia una sola tarea por proceso y guarda una muestra cada cinco segundos con la misma lógica de ingesta.

## Aceptación

- Precargar canal y dispositivo. Consultar sus atributos y rechazar un ID desconocido.
- Crear una lectura con alerta. Probar reenvío idéntico, conflicto y fallo temporal. Comprobar identidad y atomicidad.
- Observar la lectura confirmada mediante Supabase Realtime. Recuperar por HTTP una muestra generada mientras el navegador estaba desconectado.
- Verificar ficha de estación y consultas de 5 y 15 minutos con datos de captura atrasados.
- Iniciar dos veces desde el tablero y comprobar que solo se generan muestras de un ciclo. Detener la simulación y confirmar que el número de muestras queda estable y se conserva el historial.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
