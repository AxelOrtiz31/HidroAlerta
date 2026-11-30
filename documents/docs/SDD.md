# Diseño del sistema y desarrollo guiado por especificaciones

## Contexto y problemática

En México, ríos, canales y presas sostienen ecosistemas y abastecen actividades agrícolas. Una inspección periódica ofrece información de un momento y lugar concretos. Si el agua cambia entre visitas o los registros quedan dispersos, el personal tiene dificultades para reconstruir cuándo ocurrió una desviación y dónde conviene inspeccionar primero.

## Objetivo, destinatarios y justificación

Centralizar indicadores de calidad del agua y detectar cambios que orienten la vigilancia ambiental y agrícola. El público previsto incluye personal de CONAGUA, PROFEPA y SADER. En el marco del ODS 11, el caso de uso vincula la gestión ambiental de una comunidad con una decisión operativa: revisar un canal tras un cambio sostenido o una lectura atípica. La combinación de tendencias, tiempos y alertas permite explicar la prioridad asignada. La participación de estas instituciones es hipotética.

## Alcance y funcionamiento

Wokwi simula un circuito y ejecuta firmware de ESP32 en el navegador. Tres potenciómetros virtuales representan las señales de sensores. El prototipo cubre una estación y un canal ficticios, con lecturas cada cinco segundos. Las salidas apoyan decisiones de inspección. La determinación de contaminación, potabilidad o aptitud para riego requiere evidencia especializada.

| Etapa | Decisión de diseño |
|---|---|
| Captura | El firmware convierte tres entradas en magnitudes, valida la captura y conserva muestras pendientes durante cortes breves. |
| Ingesta | FastAPI identifica el dispositivo y valida el mensaje. Resuelve la fuente desde el registro del servidor. |
| Análisis | Reglas inclusivas por indicador y un Isolation Forest multivariable generan motivos distintos que pueden coexistir. |
| Persistencia | PostgreSQL en Supabase relaciona fuentes, dispositivos, lecturas y alertas mediante claves foráneas. Cada lectura conserva la predicción de anomalía y la versión del modelo. Una transacción evita duplicados y escrituras parciales. |
| Consulta | Supabase Realtime avisa al tablero de las inserciones de lecturas y alertas. El navegador consulta FastAPI al recibir el aviso y mantiene la actualización periódica del estado y el respaldo por sondeo. Tarjetas y gráficas usan tiempos de captura, mientras el estado de conexión usa tiempos de recepción. |

## Alcance posterior

El catálogo de requisitos distingue registro y permisos, administración, edición de rangos, seguimiento y reportes de las funciones comprometidas para la demo. Las ampliaciones usarán las mismas identidades de fuente y dispositivo. El [catálogo](requisitos-funcionales.md) gobierna las prioridades y la [guía](integracion-y-demo.md) establece las pruebas cruzadas.
