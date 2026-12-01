# Estación virtual Wokwi · Plan de implementación

1. Crear el circuito en `diagram.json` y el firmware en `sketch.ino`. Verificar extremo inferior, punto medio y extremo superior de cada control en el monitor serie.
2. Conectar a Wokwi-GUEST con `WiFi.h`, sincronizar UTC y transmitir con `HTTPClient.h` sobre TLS con validación del servidor. Configurar `BACKEND_URL` con la URL HTTPS de FastAPI terminada en `/api/v1` y usar el mismo `DEVICE_TOKEN` en el firmware y el servidor. Probar primero la URL pública con una muestra fija.
3. Separar el ciclo de captura del reenvío mediante una cola FIFO de 60 muestras. Ante 200 o 201 retirar la muestra. Ante error permanente registrar el rechazo y retirar esa muestra; ante fallo temporal conservarla. Registrar descartes por saturación. Enviar estado actual antes de drenar la cola.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).
