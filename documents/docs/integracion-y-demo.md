# Integración y demostración

| Hora efectiva | Responsable y resultado observable |
|---|---|
| 0–1 | Los ocho revisan el contrato. Datos 2 distribuye una muestra compartida, el perfil sintético y los criterios. Web puede trabajar con datos de ejemplo. |
| 1–4 | Datos 1 habilita PostgreSQL en Supabase y la API HTTPS; IoT 4 envía una lectura fija; Web 1 la recupera después de recargar. Registrar versiones y URL de prueba sin secretos. |
| 4–9 | IoT 1–3 integran las entradas. Datos 2 entrega las reglas y el modelo. Web 2 conecta periodos, gráficas y alertas. |
| 9–13 | Datos 1 y Datos 2 coordinan pruebas de límites, anomalías, fallos, reintentos, cola y KPI con los responsables locales. |
| 13–16 | Todo el equipo ensaya desde otra computadora, corrige bloqueos y registra RF verificados y pendientes. |

## Guion reproducible

### Control desde el tablero

1. Iniciar FastAPI con un proceso y abrir el tablero con sesión de Supabase Auth. Comprobar que el simulador interno empieza apagado.
2. Pulsar **Encender dispositivo** y verificar muestras nuevas de `esp32-01` en Supabase y en el histórico web. El generador repite una secuencia con lecturas habituales, una combinación atípica dentro de rango y un pico de turbidez. Las muestras habituales varían alrededor de pH 7, conductividad de 600 µS/cm y turbidez de 4 NTU.
3. Abrir **Detalle de alertas del periodo**. Aproximadamente a los 15 segundos aparece **Revisión** por una combinación atípica dentro de los límites. A los 25 segundos, el nivel sube de 80 a 120 cm y la turbidez llega a 18 NTU. La misma alerta **Alta** incluye el motivo **Posible crecida con sedimentos**. A los 30 segundos, el nivel llega a 155 cm. Alrededor de los 35 segundos, el nivel regresa a 80 cm y el ciclo se repite cada 40 segundos.
4. Pulsar **Apagar dispositivo**. Registrar la última muestra y comprobar que la generación se detiene y el histórico sigue disponible. Al encender de nuevo, la secuencia comienza con lecturas habituales.

La conexión de la estación se calcula con el último estado recibido por FastAPI. El botón controla el generador del servidor que atiende el tablero. Si Wokwi u otro servidor siguen escribiendo en la misma estación, la conexión puede seguir activa después de apagar ese generador. Para probar el control en Render, usar una instancia y un proceso Uvicorn. Detener también los otros generadores que usan la estación de demo antes de comprobar el apagado.

### Monitoreo con el ESP32 de Wokwi

1. Usar la estación precargada. Apagar el simulador interno y abrir el tablero autenticado. Configurar `BACKEND_URL` para HTTPS y `DEVICE_TOKEN` en la copia privada del firmware. Iniciar el circuito desde Wokwi con entradas cercanas a 7,1, 600 µS/cm y 4 NTU.
2. Mantener las entradas durante tres ciclos. Verificar estado activo y lecturas separadas por cinco segundos. Subir solo la turbidez a 35 NTU. Cronometrar desde el cambio hasta la alerta visible (máximo 15 s). Abrir el detalle y explicar qué canal se priorizaría para inspección.
3. Recargar y consultar el mismo evento. Reenviar su mensaje con el mismo ID. Comprobar un registro y una sola alerta. Desconectar únicamente el canal Realtime del navegador y confirmar que el sondeo sigue mostrando las lecturas. Reconectar y comprobar que la consulta recupera el histórico sin duplicados. Alternar los dos periodos y comparar los KPI con los recuentos.
4. Confirmar que las alertas indican el umbral superado. Con el modelo activo, la ficha muestra también la clasificación de la última muestra.
   Para comprobar el nivel, fijar el HC-SR04 en 120 cm hasta ver 80 cm en el tablero. Cambiar la distancia a 80 cm y comprobar que el nivel sube a 120 cm y que aparece la alerta por subida rápida.
5. Interrumpir la conexión durante cuatro ciclos manteniendo el simulador encendido. Verificar desconexión, recuperar el enlace y comprobar las muestras anteriores con sus horas originales. Inyectar el fallo de conductividad y verificar diagnóstico y recuperación.
6. Guardar tiempos, ID de muestra y capturas junto a cada tarea probada. Explicar al jurado que un cambio observado apoya la priorización de una inspección y que la estación y sus umbrales son simulados.

Si falla el primer recorrido, comprobar por orden el monitor serie, el código HTTP, la escritura en PostgreSQL en Supabase y la respuesta consultada por el navegador. El ejemplo JSON permite ensayar módulos por separado mientras se restablece el enlace. Registrar la demo integrada como pendiente hasta observar la transmisión desde Wokwi.
