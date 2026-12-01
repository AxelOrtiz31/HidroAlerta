# API y Supabase · Especificación

FastAPI recibe lecturas y estados del ESP32 autenticado con `DEVICE_TOKEN`. Evalúa los umbrales de demo, guarda el resultado y su alerta en una sola transacción PostgreSQL en Supabase, y sirve el tablero en el mismo origen. Si falta un modelo de ML, la clasificación queda sin evaluar. El esquema incluye una fuente precargada y un dispositivo registrado.

FastAPI guarda la distancia opcional del ultrasónico y devuelve el nivel calculado en las consultas. Las reglas de nivel alto y subida rápida aportan motivos a la alerta de la lectura según el contrato común.

El tablero autenticado consulta el estado del simulador Python interno y puede iniciarlo o detenerlo. El simulador inicia una sola tarea por proceso y guarda una muestra cada cinco segundos con la misma lógica de ingesta.

FastAPI valida la sesión, el estado del cambio de contraseña y el permiso sobre el dispositivo antes de servir datos a un cliente. El administrador principal puede consultar y crear cuentas con la API de administración de Supabase Auth. Las rutas de monitoreo y las políticas RLS reservan el acceso al cliente con cambio de contraseña completado y estación asignada. El histórico se consulta por dispositivo y puede acotarse a una ventana anterior.

## Aceptación

- Precargar canal y dispositivo. Consultar sus atributos y rechazar un ID desconocido.
- Crear una lectura con alerta. Probar reenvío idéntico, conflicto y fallo temporal. Comprobar identidad y atomicidad.
- Ingerir una distancia válida y verificar el nivel calculado. Comprobar nivel alto, subida rápida con turbidez elevada y consultas de lecturas anteriores sin nivel.
- Observar la lectura confirmada mediante Supabase Realtime. Recuperar por HTTP una muestra generada mientras el navegador estaba desconectado.
- Verificar ficha de estación y consultas de 5 y 15 minutos con datos de captura atrasados.
- Crear un cliente como administrador y comprobar que la contraseña temporal se muestra solo en la respuesta del alta. Rechazar el acceso del administrador al monitoreo. Permitir al cliente consultar y recibir eventos de su estación asignada después de cambiar su contraseña.
- Iniciar dos veces desde el tablero y comprobar que solo se generan muestras de un ciclo. Detener la simulación y confirmar que el número de muestras queda estable y se conserva el historial.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
