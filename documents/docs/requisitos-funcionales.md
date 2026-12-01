# Requerimientos funcionales

Demo indica aceptación obligatoria. Parcial distingue la parte demostrable del saldo pendiente. Posterior preserva el requisito para la siguiente iteración. Las referencias RF enlazan el catálogo con las tareas locales.

## A. Aplicación web

### RF-01 · Registro e inicio de sesión

El sistema deberá permitir que los usuarios se autentiquen para acceder a la plataforma.

**Demo · Datos 1 / Web 1.** Iniciar y cerrar sesión con una cuenta creada por el administrador. Exigir el cambio de la contraseña temporal antes de consultar el tablero. Una ruta protegida rechaza un token inválido.

### RF-02 · Gestión de usuarios y roles

El sistema deberá permitir administrar usuarios y asignar permisos de acuerdo con sus funciones dentro de la plataforma.

**Parcial · Datos 1.** Un administrador principal crea cuentas de cliente y las asocia con su estación. Un cliente solo consulta los datos de su estación una vez completado el cambio de contraseña. La gestión de roles adicionales queda para una iteración posterior.

### RF-03 · Gestión de fuentes de agua

El sistema deberá permitir registrar y administrar las fuentes de agua monitoreadas, incluyendo su nombre, ubicación, tipo y características generales.

**Parcial · Datos 1.** La demo consulta una fuente precargada con los cuatro atributos. Alta y edición web quedan pendientes.

### RF-04 · Gestión de dispositivos IoT

El sistema deberá permitir registrar, asociar y administrar los dispositivos IoT instalados en las distintas fuentes de agua.

**Parcial · Datos 1.** Una estación virtual figura asociada a la fuente precargada. Alta y edición web quedan pendientes.

### RF-05 · Recepción y almacenamiento de datos

El sistema deberá recibir y almacenar las mediciones enviadas por los dispositivos IoT, incluyendo su valor, unidad, fecha, hora y dispositivo de origen.

**Demo · Datos 1.** Tras dos envíos idénticos se consulta una sola lectura con valores, unidades, origen y ambos tiempos.

### RF-06 · Monitoreo de la calidad del agua

El sistema deberá mostrar las mediciones actuales de pH, conductividad eléctrica y turbidez obtenidas mediante los sensores IoT.

**Demo · Web 1.** Al mover un control se actualizan valor y hora en un máximo de 15 s.

### RF-07 · Análisis de tendencias

El sistema deberá mostrar gráficas e historiales que permitan visualizar el comportamiento de los indicadores monitoreados durante distintos periodos.

**Demo · Web 2.** Alternar entre 5 y 15 minutos cambia la serie visible según la hora de captura.

### RF-08 · Configuración de parámetros de referencia

El sistema deberá permitir establecer y modificar los rangos de referencia de los indicadores monitoreados para evaluar las condiciones del agua.

**Parcial · Datos 2.** Cambiar la configuración versionada afecta las nuevas evaluaciones. Editor web posterior.

### RF-09 · Detección de anomalías

El sistema deberá identificar mediciones que se encuentren fuera de los rangos de referencia establecidos.

**Demo · Datos 2.** El límite exacto está dentro del rango. Un exceso identifica indicador, valor y límite.

### RF-10 · Análisis mediante Machine Learning

El sistema deberá procesar los datos recopilados mediante modelos de Machine Learning para identificar patrones, reconocer comportamientos anormales y clasificar las condiciones del agua de acuerdo con los criterios definidos y los datos disponibles.

**Demo · Datos 2.** Evaluar escenarios reservados, registrar resultados y recuperar la clase habitual o atípica de cada lectura.

### RF-11 · Sistema de alertas

El sistema deberá generar alertas cuando se detecten valores anormales o patrones que puedan representar un riesgo para la calidad del agua y su uso ambiental o agrícola.

**Demo · Datos 1 / Datos 2.** Una lectura con dos motivos produce una alerta con ambos.

### RF-12 · Historial y seguimiento de alertas

El sistema deberá almacenar las alertas generadas y permitir consultar su fecha, ubicación, indicador relacionado, nivel de prioridad y estado de atención.

**Parcial · Web 2 / Datos 1.** La alerta persiste tras recargar y muestra esos campos con estado pendiente. Cambio de estado y asignación posteriores.

### RF-13 · Panel de control

El sistema deberá presentar un resumen general de las fuentes de agua monitoreadas, el estado de los dispositivos, las mediciones recientes y las alertas generadas.

**Demo · Web 1.** Abrir el panel permite identificar el canal, la estación, su estado, última muestra y alertas.

### RF-14 · Generación de reportes

El sistema deberá permitir generar y descargar reportes con las mediciones, tendencias y alertas registradas durante un periodo determinado.

**Posterior · Web 2 / Datos 1.** Seleccionar dos fechas y descargar un reporte con lecturas del intervalo, tendencias y alertas.

## B. Dispositivos IoT simulados

### RF-15 · Captura de indicadores

Los dispositivos IoT deberán recopilar mediciones de la calidad del agua mediante sensores de pH, conductividad eléctrica y turbidez.

**Demo · IoT 1–3.** Modificar cada entrada virtual por separado cambia únicamente su indicador.

### RF-16 · Procesamiento de mediciones

Los dispositivos deberán preparar y validar las lecturas obtenidas, identificando errores de lectura o posibles fallos en los sensores antes de transmitir los datos.

**Demo · IoT 2 / IoT 4.** Un fallo inyectado envía diagnóstico. Un extremo válido se transmite como lectura.

### RF-17 · Transmisión de datos

Los dispositivos IoT deberán enviar periódicamente las mediciones recopiladas a la aplicación web mediante un mecanismo de comunicación compatible con la plataforma.

**Demo · IoT 4.** Observar tres envíos HTTPS sucesivos con capturas espaciadas cinco segundos.

### RF-18 · Identificación del dispositivo

Cada dispositivo deberá contar con un identificador único que permita relacionar las mediciones enviadas con su ubicación y fuente de agua correspondiente.

**Demo · IoT 4 / Datos 1.** Un ID conocido se asocia al canal correcto y uno desconocido se rechaza.

### RF-19 · Estado de los dispositivos

Los dispositivos deberán comunicar su estado de funcionamiento y conectividad para que la aplicación web pueda identificar cuándo se encuentran activos, desconectados o presentan fallos.

**Demo · IoT 4 / Web 1.** Mostrar sin datos, activo, con fallo y desconectado según diagnóstico y último contacto.

### RF-20 · Almacenamiento temporal de mediciones

Los dispositivos deberán conservar temporalmente las mediciones cuando pierdan la conexión y transmitirlas cuando se restablezca la comunicación, siempre que su capacidad de almacenamiento lo permita.

**Demo · IoT 4.** Tras un corte se recuperan las muestras en orden. Con 61 pendientes sobreviven las últimas 60 y se registra una pérdida.
