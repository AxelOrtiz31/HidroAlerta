# Diseño del sistema y desarrollo guiado por especificaciones

## Contexto y problemática

En México, ríos, canales y presas sostienen ecosistemas y abastecen actividades agrícolas. Una inspección periódica ofrece información de un momento y lugar concretos. Si el agua cambia entre visitas o los registros quedan dispersos, el personal tiene dificultades para reconstruir cuándo ocurrió una desviación y dónde conviene inspeccionar primero.

## Objetivo, destinatarios y justificación

Centralizar indicadores de calidad del agua y detectar cambios que orienten la vigilancia ambiental y agrícola. El público previsto incluye personal de CONAGUA, PROFEPA y SADER. En el marco del ODS 11, el caso de uso vincula la gestión ambiental de una comunidad con una decisión operativa: revisar un canal tras un cambio sostenido o una lectura atípica. La combinación de tendencias, tiempos y alertas permite explicar la prioridad asignada. La participación de estas instituciones es hipotética.

## Alcance y funcionamiento

Wokwi simula un circuito y ejecuta firmware de ESP32 en el navegador. Tres potenciómetros virtuales representan las señales de sensores. El prototipo cubre una estación y un canal ficticios, con lecturas cada cinco segundos. La estación también se puede probar con un simulador Python interno que se inicia y detiene desde el tablero. Las salidas apoyan decisiones de inspección. La determinación de contaminación, potabilidad o aptitud para riego requiere evidencia especializada.

| Etapa | Decisión de diseño |
|---|---|
| Captura | El firmware convierte tres entradas en magnitudes, valida la captura y conserva muestras pendientes durante cortes breves. |
| Ingesta | El firmware envía lecturas y estados por HTTPS con su token. FastAPI identifica el dispositivo, valida el mensaje y resuelve la fuente desde el registro. El simulador interno usa la misma lógica de persistencia que el firmware. |
| Análisis | Las reglas de demo evalúan cada indicador y producen los motivos de alerta. La clasificación de ML queda vacía mientras falte integrar un modelo. |
| Persistencia | PostgreSQL en Supabase relaciona fuentes, dispositivos, lecturas y alertas mediante claves foráneas. FastAPI usa psycopg y una transacción para guardar cada lectura y su alerta. La clave compuesta evita duplicados al reintentar. |
| Consulta | Supabase Realtime avisa al tablero de las inserciones de lecturas y alertas. El navegador consulta FastAPI al recibir el aviso y mantiene la actualización periódica del estado y el respaldo por sondeo. Tarjetas y gráficas usan tiempos de captura, mientras el estado de conexión usa tiempos de recepción. |

## Control y base de datos del monitoreo

El usuario autenticado abre el tablero e inicia o detiene el simulador interno de `esp32-01`. FastAPI gestiona una sola simulación con un proceso servidor. Al detenerla, el historial sigue visible. La operación desde el tablero se aplica al simulador interno. El firmware externo se inicia desde Wokwi y necesita una URL HTTPS de FastAPI y un token de dispositivo.

Supabase utiliza la [migración del tablero](../../database/migrations/20261130_web_login_dashboard.sql). La revisión remota confirmó las cuatro tablas, la publicación de `lecturas` y `alertas` en `supabase_realtime` y las políticas de lectura para sesiones autenticadas. El flujo reutiliza el esquema verificado. Las instrucciones, dependencias y evidencias se registran en el [contrato](contrato-datos.md) y la [guía de integración](integracion-y-demo.md).

## Acceso administrado (RF-01 y RF-02)

El administrador principal se identifica mediante `ADMIN_USER_ID`. La pantalla **Usuarios** permite crear clientes con una contraseña temporal generada en el servidor. FastAPI habilita la cuenta en Supabase Auth sin enviar confirmación por correo y la asocia con la estación. Al terminar el alta, la interfaz muestra la contraseña temporal para que el administrador la entregue al cliente.

El cliente inicia sesión con correo y contraseña. Si su cuenta requiere cambio inicial, el servidor limita el acceso al cambio de contraseña. Una vez guardada la nueva contraseña, la aplicación inicia la sesión automáticamente y abre el tablero de la estación asignada. El administrador solo accede a la gestión de usuarios. FastAPI valida el permiso en cada petición y las políticas de Supabase limitan las filas disponibles mediante Realtime. Las cuentas asignadas a la misma estación comparten su histórico. Una nueva sesión puede consultar una ventana anterior seleccionando su fecha y hora de fin.

El [README](../../README.md#habilitar-el-acceso-administrado) describe la configuración y la restricción del alta pública en Supabase. Los [criterios web](../web/spec.md) y las [tareas del backend](../backend/tasks.md) registran las pruebas de aceptación.

## Alcance posterior

El catálogo de requisitos distingue registro y permisos, administración, edición de rangos, seguimiento y reportes de las funciones comprometidas para la demo. Las ampliaciones usarán las mismas identidades de fuente y dispositivo. El [catálogo](requisitos-funcionales.md) gobierna las prioridades y la [guía](integracion-y-demo.md) establece las pruebas cruzadas.
