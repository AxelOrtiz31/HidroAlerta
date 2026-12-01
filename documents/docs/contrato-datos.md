# Contrato de integración v1

Todas las rutas comparten la base `/api/v1` y usan JSON con números finitos y fechas ISO 8601 en UTC. Fuente ficticia `canal-demo`, tipo canal de riego, ubicación “Valle de demostración, México”, característica “cauce superficial simulado”. Dispositivo virtual `esp32-01`. El servidor resuelve su fuente desde el registro. El dispositivo usa `Authorization: Bearer <DEVICE_TOKEN>` para la ingesta. El tablero usa un token de Supabase Auth para las consultas y el control de la simulación.

## Enviar una muestra

`POST /lecturas`. Este ejemplo sirve para emisor, pruebas del backend y desarrollo inicial del tablero.

```json
{
  "dispositivo_id": "esp32-01",
  "lectura_id": "arranque-a7-0001",
  "capturada_en": "2026-11-30T18:00:00Z",
  "ph": 7.1,
  "conductividad_us_cm": 600,
  "turbidez_ntu": 4,
  "distancia_cm": 120
}
```

El identificador combina un valor aleatorio por arranque y una secuencia. El firmware sincroniza el reloj antes de iniciar capturas. El servidor añade `recibida_en`, `fuente_id`, unidades, evaluación y versión del perfil. El pH es adimensional. La conductividad se expresa en µS/cm y la turbidez en NTU. Rechazar pH fuera de [0,14], valores negativos en conductividad o turbidez y campos obligatorios ausentes.

`distancia_cm` es opcional y admite de 0 a 400 cm. En la estación de demo, el sensor está a 200 cm del fondo y el servidor calcula `nivel_cm` restando a 200 la distancia a la superficie. Si falta la distancia, es nula o supera 200 cm, la consulta devuelve `nivel_cm: null`. El firmware usa 400 cm para indicar ausencia de eco.

Se genera una alerta **Alta** si el nivel alcanza 150 cm o sube 30 cm o más frente a la lectura válida ya guardada más próxima, con hora de captura anterior, de la misma estación y dentro de los últimos 60 segundos de captura. Si la subida coincide con turbidez superior a 10 NTU, se añade el motivo **Posible crecida con sedimentos**. La alerta agrupa los motivos de la lectura. La llegada tardía de otra muestra conserva las alertas previas. Las reglas de nivel y sus límites son sintéticos.

| Situación | Respuesta |
|---|---|
| Creación | 201 con `{"lectura_id":"arranque-a7-0001","resultado":"creada"}` |
| Repetición del mismo contenido | 200 con `{"lectura_id":"arranque-a7-0001","resultado":"duplicada"}`. Mantener el análisis y el tiempo de recepción originales. |
| Mismo ID con contenido distinto | 409. Conservar el registro previo. |
| Token incorrecto, dispositivo desconocido o mensaje inválido | 401, 404 o 422 respectivamente. Registrar diagnóstico local. |
| Fallo temporal o ausencia de respuesta | Reintentar con la misma identidad y hora. |

## Diagnóstico y conectividad

`POST /estado` admite el siguiente mensaje. Durante funcionamiento normal usar `estado: activo` y `detalle: null`. Enviar un estado actual cada cinco segundos, también durante la recuperación de la cola. El servidor actualiza el último contacto al recibir el estado. Los reenvíos de lecturas históricas conservan el diagnóstico actual. Al detener la generación local, FastAPI marca la estación como desconectada si el último contacto pertenece a ese proceso. El tablero usa el estado de conexión devuelto por FastAPI.

```json
{"dispositivo_id":"esp32-01","estado":"fallo","detalle":"conductividad: lectura inválida"}
```

Respuesta 200 con `{"resultado":"registrado"}`. Un fallo de sensor omite esa muestra completa y permite continuar en el siguiente ciclo.

## Persistencia y consulta

### Cuentas y permisos

El navegador usa una sesión de Supabase Auth. `GET /cuenta` entrega el rol, el dispositivo asignado y el estado del cambio inicial. `POST /cuenta/contrasena` recibe `contrasena`. Las operaciones de monitoreo requieren que ese cambio se haya completado. El administrador principal usa `GET /admin/usuarios` para consultar clientes y `POST /admin/usuarios` para crearlos con `nombre` y `correo`. El alta devuelve la contraseña temporal una vez. HTTP y Realtime reservan el acceso de monitoreo al cliente habilitado y a su estación asignada. La cuenta administradora usa las rutas de gestión de usuarios.

Supabase aloja PostgreSQL. La migración del tablero define estas relaciones en el esquema `public`.

| Tabla | Claves, valores y relación |
|---|---|
| `fuentes` | Clave primaria `fuente_id`. Nombre, ubicación, tipo y características del cuerpo de agua. |
| `dispositivos` | Clave primaria `dispositivo_id` y clave foránea `fuente_id`. Conserva último diagnóstico y contacto. Una fuente puede tener varios dispositivos. |
| `lecturas` | Clave primaria compuesta `(dispositivo_id, lectura_id)`. Referencias a dispositivo y fuente de captura, tiempos `timestamptz`, tres indicadores numéricos, `distancia_cm` opcional, lista de excesos, `clase_ml`, versiones del perfil y del modelo. |
| `alertas` | La misma clave compuesta es primaria y foránea hacia `lecturas`. Cada muestra origina como máximo una alerta. Guardar indicadores, motivos, prioridad y estado. La API recupera captura y fuente al unir con la lectura. |

FastAPI valida la muestra y evalúa los rangos de la demo, las reglas de nivel e Isolation Forest. Usa psycopg para insertar la lectura y su alerta en la misma transacción. Las alertas por reglas tienen prioridad `alta` y las anomalías de ML sin alertas por reglas tienen prioridad `revision`. Cuando el modelo no está disponible, `clase_ml` es `null` y el KPI de ML excluye esa muestra. Ante una colisión de clave, comparar los campos normalizados con los ya persistidos, incluida la distancia, para responder 200 o 409. Un reintento conserva la evaluación original. Responder 201 después del commit.

El [SQL de la migración del tablero](../../database/migrations/20261130_web_login_dashboard.sql) versiona estas tablas, la fuente y el dispositivo de demo, las políticas de lectura y la publicación de Realtime.

El [script de diseño institucional](../../database/hidro_alerta_supabase.sql) define `lecturas` y `alertas` con otra estructura. Para preparar la demo en un proyecto nuevo, aplica la migración del tablero. Un proyecto que ya use el esquema institucional necesita una migración de compatibilidad antes de servir este contrato.

Indexar lecturas por `(dispositivo_id, capturada_en)`. Seleccionar la última muestra según captura y ordenar el histórico por esa misma fecha. La llegada tardía de una lectura se refleja en su periodo original.

### Actualización en tiempo real

Publicar `public.lecturas` y `public.alertas` en `supabase_realtime`. Con la URL del proyecto y su clave publicable, el navegador escucha eventos `postgres_changes` de tipo `INSERT` para el dispositivo seleccionado. Cada aviso solicita actualizar la vista desde FastAPI. Agrupar avisos concurrentes de lectura y alerta. Al abrir el tablero y al restablecer la suscripción, recuperar la ventana completa por HTTP para incorporar los cambios ocurridos durante el corte. [Postgres Changes](https://supabase.com/docs/guides/realtime/postgres-changes)

Las tablas tienen Row Level Security (RLS). La [migración de cuentas](../../database/migrations/20261201_cuentas_y_acceso_por_estacion.sql) restringe Realtime según la sesión, la estación asignada y el estado del cambio inicial de contraseña. El backend usa una conexión privada con permisos de ingesta y consulta. El ESP32 utiliza su token de dispositivo. Un sondeo de cinco segundos actualiza la vista cuando el canal se interrumpe. [Políticas de acceso por fila](https://supabase.com/docs/guides/database/postgres/row-level-security)

### Consultas HTTP

| GET | Respuesta JSON |
|---|---|
| `/estaciones/esp32-01` | Objeto con `dispositivo_id`, `fuente` (id, nombre, ubicación, tipo, características), `estado`, `ultimo_contacto` y `ultima_lectura` (objeto o null). |
| `/estaciones/esp32-01/lecturas?minutos=5` | Lista por captura ascendente. Cada objeto incluye `distancia_cm` y `nivel_cm` (número o null), `recibida_en`, `fuente_id`, `fuera_de_rango` (excesos de calidad), `clase_ml` (habitual, atipica o null), `version_perfil` y `version_modelo`. `ultima_lectura` utiliza los mismos campos. |
| `/estaciones/esp32-01/alertas?minutos=5` | Lista de alertas por captura descendente, con motivos, ubicación, prioridad y estado. |

Para consultas temporales aceptar 5 o 15 minutos (5 por defecto), incluyendo los extremos. `hasta` permite fijar el fin del periodo en una fecha ISO 8601 con zona horaria. En su ausencia se usa la hora UTC del servidor. Responder con listas vacías si no hay datos. Ejemplo de alerta para otra lectura:

```json
{"lectura_id":"arranque-a7-0002","dispositivo_id":"esp32-01","fuente_id":"canal-demo","ubicacion":"Valle de demostración, México","capturada_en":"2026-11-30T18:00:05Z","indicadores":["turbidez_ntu"],"motivos":["turbidez_ntu=35 supera máximo de demo 10"],"prioridad":"alta","estado":"pendiente"}
```

Una desviación exclusivamente multivariable indica los tres campos evaluados. Si coinciden reglas y ML, conservar ambos motivos en el mismo objeto.

### Control de la simulación desde el tablero

Las rutas requieren la sesión de Supabase Auth y devuelven `{"activa":true}` o `{"activa":false}` según el estado confirmado por FastAPI. La respuesta puede incluir un campo `error` con un diagnóstico. Se admite un único proceso servidor para compartir este estado y el control es común a los usuarios del tablero de demo.

| Método y ruta | Resultado |
|---|---|
| `GET /estaciones/{id}/simulacion` | Consultar el estado del simulador Python interno. |
| `POST /estaciones/{id}/simulacion/iniciar` | Iniciar la generación de una muestra cada cinco segundos. |
| `POST /estaciones/{id}/simulacion/detener` | Detener la generación de muestras. El histórico sigue consultable. |

Estas rutas controlan el simulador interno de FastAPI. Para usar el ESP32, se inicia el proyecto desde Wokwi y se configura el firmware para que envíe HTTPS a FastAPI.
