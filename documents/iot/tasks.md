# Estación virtual Wokwi · Tareas

Registrar evidencia y resultado junto a cada casilla antes de cerrarla.

- [ ] **IOT-1 · IoT 1 · RF-15.** Implementar pH. Registrar tres posiciones del control y verificar independencia de los otros canales. Dependencia: Circuito base.
- [ ] **IOT-2 · IoT 2 · RF-15, RF-16.** Implementar conductividad y un interruptor de fallo simulado. Comprobar diagnóstico al activarlo y recuperación al soltarlo. Dependencia: Circuito base.
- [ ] **IOT-3 · IoT 3 · RF-15.** Implementar turbidez y documentar cómo pasar de 4 a 35 NTU con los otros canales constantes. Dependencia: Circuito base.
- [ ] **IOT-4 · IoT 4 · RF-16, RF-17, RF-18, RF-19.** Integrar entradas, mensajes de estado, reloj e identidad. Demostrar tres envíos espaciados y diagnóstico de fallo. Dependencia: Contrato y URL pública.
- [ ] **IOT-5 · IoT 4 · RF-20.** Probar corte y recuperación. Simular 61 muestras pendientes y verificar las 60 retenidas y el contador de pérdida. Dependencia: Ingesta idempotente.
- [ ] **IOT-6 · IoT 4 · RF-05, RF-06, RF-17, RF-19.** Iniciar el ESP32 en Wokwi y cotejar un `lectura_id` y el estado en monitor serie, FastAPI, Supabase y tablero autenticado. Dependencia: URL HTTPS e ingesta del contrato.

La prueba de la API reprodujo la carga HTTP del firmware, confirmó estado y lectura en Supabase y verificó una alerta de turbidez. Queda pendiente el envío desde el firmware en Wokwi y su visualización en el navegador.
