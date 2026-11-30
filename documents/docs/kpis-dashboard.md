# Indicadores del tablero

La fuente seleccionada y el periodo de 5 o 15 minutos aplican al histórico, porcentajes y alertas. Las tarjetas de última lectura y estado se consultan incluso si la ventana está vacía. Actualizar al recibir un aviso de Realtime y usar el sondeo de cinco segundos para el estado y como respaldo.

| Indicador | Cálculo y procedencia | Presentación y caso vacío |
|---|---|---|
| pH, conductividad y turbidez actuales | Tres campos de la última muestra válida por hora de captura en la ficha de estación. | Tres tarjetas con hora y unidad (pH adimensional, µS/cm, NTU). Sin muestra: “Sin datos”. |
| Tendencias | Una serie por campo del histórico ordenado por captura. | Ejes con unidades y horas locales, tres escalas separadas. Interrumpir la línea si dos muestras distan más de 7,5 s. |
| Lecturas fuera de rango | 100 × número de lecturas con lista de excesos no vacía / lecturas válidas de la ventana. | Porcentaje y fracción. Una muestra cuenta una vez aunque exceda dos límites. |
| Lecturas atípicas | 100 × lecturas con clase atipica / lecturas con clase asignada en el periodo. | Porcentaje y número evaluado. Un denominador cero muestra “Sin datos” en ambos porcentajes. |
| Alertas pendientes | Contar alertas únicas del periodo con estado pendiente. | Total y lista con prioridad, fecha, ubicación y motivos. Lista vacía tras consulta exitosa: cero. |
| Estado de estaciones | Contar fichas por estado sobre el total registrado (una en la demo). Sin contacto previo: sin datos. A partir de 15 s sin contacto: desconectado. Con contacto reciente: con fallo o activo según diagnóstico. | Mostrar categoría y cantidad. Un error de consulta se indica como error de actualización. |
| Antigüedad | Segundos entre ahora y la captura más reciente. El último contacto usa la recepción del estado. | Mostrar ambos tiempos con etiquetas distintas. Sin captura: “Sin datos”. |

## Ejemplo de aceptación

Con 10 muestras válidas, dos fuera de rango, tres atípicas y una que cumple ambos criterios, deben mostrarse 20 % fuera de rango, 30 % atípicas y cuatro alertas pendientes si todas siguen abiertas. Tras un corte, el último valor sigue visible con su antigüedad y la estación cambia a desconectada. Al reanudar el envío, una muestra atrasada puede completar una gráfica histórica.
