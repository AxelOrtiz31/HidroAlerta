# Estación virtual esp32-01 (Wokwi)

Estación **simulada**: lecturas, fallos y umbrales son de demostración.

## Archivos

| Archivo | Función |
|---|---|
| `sketch.ino` | Firmware: captura cada 5 s, estado cada 5 s, reenvío HTTPS desde la cola |
| `medicion.h` | Escala ADC 0–4095 → pH 0–14, 0–2000 µS/cm, 0–100 NTU |
| `cola.h` | Cola FIFO de 60 muestras con contador de pérdidas |
| `diagram.json` | Circuito (ver tabla de pines) |
| `secrets.h.example` | Plantilla de host, token y certificado raíz. Copiar a `secrets.h` (ignorado por Git) |

## Pines

| Elemento | GPIO | Notas |
|---|---|---|
| Potenciómetro pH | 32 | Alimentación 3,3 V y tierra comunes |
| Potenciómetro conductividad | 33 | |
| Potenciómetro turbidez | 34 | |
| Interruptor de fallo | 25 | Hacia tierra = conductividad inválida (diagnóstico `fallo`) |
| Interruptor de corte | 26 | Hacia tierra = el ESP32 no envía (simula pérdida de red) |
| Botón de ráfaga | 27 | Solo prueba RF-20: encola 61 muestras de golpe |

## Puesta en marcha

1. Crear un proyecto ESP32 en Wokwi y pegar `sketch.ino`, `medicion.h`, `cola.h`, `diagram.json`. Crear `secrets.h` a partir de la plantilla con la URL HTTPS pública del backend, el token de demo y el certificado raíz. No compartir ese archivo en un proyecto público.
2. Iniciar la simulación. El monitor serie muestra el id de arranque, la hora UTC y cada captura, envío y estado.
3. Anotar placa y versión de Wokwi en la primera prueba.

## Posiciones del control para la demo

| Indicador | Valor | Posición del potenciómetro (fracción del recorrido) | ADC aprox. |
|---|---|---|---|
| pH | 7,1 | 0,507 | 2076 |
| Conductividad | 600 µS/cm | 0,300 | 1229 |
| Turbidez | 4 NTU | 0,040 | 164 |
| Turbidez | 35 NTU | 0,350 | 1433 |

**IOT-3 (4 → 35 NTU):** dejar pH en 7,1 y conductividad en 600 µS/cm. Mover solo el potenciómetro de turbidez de 4 % a 35 % del recorrido (de 164 a 1433 de ADC) y comprobar en el monitor serie `turb=35.0` con `ph` y `ec` sin cambio.

## Pruebas por tarea

- **IOT-1 / IOT-2 / IOT-3:** mover cada control a extremo inferior, punto medio y extremo superior y registrar la línea `[captura]`. Solo debe cambiar su indicador.
- **IOT-2:** activar el interruptor de fallo. En el monitor aparece `[captura] omitida` y `[estado] fallo: conductividad: lectura inválida`. Al soltarlo vuelve `activo` y se reanudan las muestras.
- **IOT-4:** observar tres líneas `[envio] ... HTTP 201` con `capturada_en` separadas 5 s.
- **IOT-5:** activar el interruptor de corte y pulsar el botón de ráfaga. Esperado: `cola=60` y `perdidas=1`. Soltar el corte y comprobar que se envían en orden desde `-0002` hasta la última, con su hora original.

## Pruebas sin Wokwi

```bash
g++ -std=c++17 -Iiot/wokwi iot/pruebas/prueba_logica.cpp -o /tmp/pl && /tmp/pl   # escalas y cola 61→60
python iot/pruebas/servidor_falso.py --puerto 8000 --token demo                 # backend falso del contrato
```

El servidor falso solo habla HTTP; el firmware exige HTTPS, así que úsalo con `curl` o detrás de un túnel con certificado válido.
