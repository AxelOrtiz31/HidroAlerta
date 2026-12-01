# Estación virtual Wokwi · Especificación

Un ESP32 ejecuta firmware Arduino en Wokwi. Tres potenciómetros virtuales comparten alimentación de 3,3 V y tierra. Conectar sus salidas a GPIO 32 (pH), 33 (conductividad) y 34 (turbidez). Para la demo, escalar linealmente el ADC de 0–4095 a 0–14, 0–2000 µS/cm y 0–100 NTU respectivamente.

Para monitoreo integrado, el ESP32 envía `POST /api/v1/lecturas` y `POST /api/v1/estado` a la misma instancia FastAPI que sirve el tablero. Wokwi inicia la ejecución del firmware. Los controles del tablero operan el simulador Python interno.

## Aceptación

- Implementar pH. Registrar tres posiciones del control y verificar independencia de los otros canales.
- Implementar conductividad y un interruptor de fallo simulado. Comprobar diagnóstico al activarlo y recuperación al soltarlo.
- Implementar turbidez y documentar cómo pasar de 4 a 35 NTU con los otros canales constantes.
- Integrar entradas, mensajes de estado, reloj e identidad. Demostrar tres envíos espaciados y diagnóstico de fallo.
- Consultar desde el tablero autenticado una muestra enviada por Wokwi y guardada por FastAPI en Supabase.
- Probar corte y recuperación. Simular 61 muestras pendientes y verificar las 60 retenidas y el contador de pérdida.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
