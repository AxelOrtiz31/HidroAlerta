# Contrato de integración v1

Base de todas las rutas: `/api/v1`. JSON con números finitos y fechas ISO 8601 en UTC. Fuente ficticia `canal-demo`, tipo canal de riego, ubicación “Valle de demostración, México”, característica “cauce superficial simulado”. Dispositivo virtual `esp32-01`. El servidor resuelve su fuente desde el registro. Las escrituras requieren `Authorization: Bearer <DEVICE_TOKEN>`. La demo expone consultas de datos sintéticos. Para el acceso institucional posterior se verificará el token de Firebase Auth en FastAPI.

## Enviar una muestra

`POST /lecturas`. Este ejemplo sirve para emisor, pruebas del backend y desarrollo inicial del tablero.

```json
{
  "dispositivo_id": "esp32-01",
  "lectura_id": "arranque-a7-0001",
  "capturada_en": "2026-11-30T18:00:00Z",
  "ph": 7.1,
  "conductividad_us_cm": 600,
  "turbidez_ntu": 4
}
```

El identificador combina un valor aleatorio por arranque y una secuencia. El firmware sincroniza el reloj antes de iniciar capturas. El servidor añade `recibida_en`, `fuente_id`, unidades, evaluación y versión del perfil. El pH es adimensional. La conductividad se expresa en µS/cm y la turbidez en NTU. Rechazar pH fuera de [0,14], valores negativos en conductividad o turbidez y campos obligatorios ausentes.

| Situación | Respuesta |
|---|---|
| Creación | 201 con `{"lectura_id":"arranque-a7-0001","resultado":"creada"}` |
| Repetición del mismo contenido | 200 con `{"lectura_id":"arranque-a7-0001","resultado":"duplicada"}`. Mantener el análisis y el tiempo de recepción originales. |
| Mismo ID con contenido distinto | 409. Conservar el registro previo. |
| Token incorrecto, dispositivo desconocido o mensaje inválido | 401, 404 o 422 respectivamente. Registrar diagnóstico local. |
| Fallo temporal o ausencia de respuesta | Reintentar con la misma identidad y hora. |

## Diagnóstico y conectividad

`POST /estado` admite el siguiente mensaje. Durante funcionamiento normal usar `estado: activo` y `detalle: null`. Enviar un estado actual cada cinco segundos, también durante la recuperación de la cola. El servidor actualiza el último contacto al recibir el estado. Los reenvíos de lecturas históricas nunca sustituyen el diagnóstico actual.

```json
{"dispositivo_id":"esp32-01","estado":"fallo","detalle":"conductividad: lectura inválida"}
```

Respuesta 200 con `{"resultado":"registrado"}`. Un fallo de sensor omite esa muestra completa y permite continuar en el siguiente ciclo.

## Persistencia y consulta

Firestore almacena `fuentes/{fuente_id}`, `dispositivos/{dispositivo_id}` y las subcolecciones `lecturas/{lectura_id}` y `alertas/{lectura_id}` de cada dispositivo. Crear lectura y alerta en la misma transacción. Guardar tiempos como timestamps y serializarlos a UTC en la API. Conservar el último valor por mayor hora de captura. La prioridad es `alta` si hay exceso de umbral o `revision` si el único motivo es ML.

| GET | Respuesta JSON |
|---|---|
| `/estaciones/esp32-01` | Objeto con `dispositivo_id`, `fuente` (id, nombre, ubicación, tipo, características), `estado`, `ultimo_contacto` y `ultima_lectura` (objeto o null). |
| `/estaciones/esp32-01/lecturas?minutos=5` | Lista por captura ascendente. Cada objeto extiende la muestra con `recibida_en`, `fuente_id`, `fuera_de_rango` (lista de indicadores), `clase_ml` (habitual o atipica), `version_perfil` y `version_modelo`. |
| `/estaciones/esp32-01/alertas?minutos=5` | Lista de alertas por captura descendente, con motivos, ubicación, prioridad y estado. |

Para consultas temporales aceptar 5 o 15 minutos (5 por defecto), medidos desde la hora UTC del servidor, incluyendo los extremos. Responder con listas vacías si no hay datos. Ejemplo de alerta para otra lectura:

```json
{"lectura_id":"arranque-a7-0002","dispositivo_id":"esp32-01","fuente_id":"canal-demo","ubicacion":"Valle de demostración, México","capturada_en":"2026-11-30T18:00:05Z","indicadores":["turbidez_ntu"],"motivos":["turbidez_ntu=35 supera máximo de demo 10"],"prioridad":"alta","estado":"pendiente"}
```

Una desviación exclusivamente multivariable indica los tres campos evaluados. Si coinciden reglas y ML, conservar ambos motivos en el mismo objeto.
