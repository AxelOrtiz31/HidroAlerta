# API y Supabase · Especificación

FastAPI recibe lecturas y estados del ESP32, llama al evaluador y guarda el resultado en PostgreSQL en Supabase. Expone las rutas v1 del contrato y sirve el tablero en el mismo origen. Datos 1 conserva una fuente precargada y un dispositivo registrado.

## Aceptación

- Precargar canal y dispositivo. Consultar sus atributos y rechazar un ID desconocido.
- Crear una lectura con alerta. Probar reenvío idéntico, conflicto y fallo temporal. Comprobar identidad y atomicidad.
- Observar la lectura confirmada mediante Supabase Realtime. Recuperar por HTTP una muestra generada mientras el navegador estaba desconectado.
- Verificar ficha de estación y consultas de 5 y 15 minutos con datos de captura atrasados.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
