# Aplicación web · Especificación

Personal de vigilancia consulta una sola página en español. Web 1 presenta fuente, estado y la última medición de pH, conductividad, turbidez y nivel del agua. Web 2 presenta gráficas, indicadores y detalle de alertas. Una nota al pie identifica la procedencia simulada de las mediciones. Un fallo HTTP conserva la última consulta exitosa y muestra la hora y el error.

El acceso empieza en `/` con correo y contraseña mediante Supabase Auth. El administrador principal entra a **Usuarios**, puede dar de alta clientes y ve la contraseña temporal en el resultado del alta. El cliente con cambio pendiente entra primero al formulario de nueva contraseña. Al guardar la nueva contraseña se abre el tablero automáticamente. La cuenta administradora solo tiene acceso a **Usuarios**, donde puede consultar el estado de acceso y la asignación de cada cuenta. El navegador recibe solamente la configuración pública de Supabase.

Cada cliente consulta los datos de la estación asignada. La conexión se muestra según el diagnóstico de FastAPI. El control de generación local se muestra por separado, porque Wokwi también puede emitir datos. Puede seguir el monitoreo en vivo o elegir la fecha y hora de fin de una ventana anterior para consultar el histórico de la misma estación, incluso al volver a iniciar sesión otro día.

La web obtiene el estado, el histórico y las alertas desde FastAPI. Supabase Realtime avisa al tablero cuando se confirma una nueva lectura o alerta de la estación. La clasificación queda sin datos cuando la lectura carece de evaluación de ML.

La tarjeta y la gráfica de nivel muestran `nivel_cm` en centímetros. Las muestras antiguas que carecen del campo se muestran como ausencias en la serie y las celdas correspondientes quedan vacías en el CSV. El detalle de alertas identifica por nombre el nivel del agua y conserva la prioridad y los motivos del servidor.

El usuario autenticado controla el simulador Python interno desde la sección **Dispositivo**, con el botón **Encender dispositivo** o **Apagar dispositivo** según el estado confirmado. La interfaz comunica errores del control. Las lecturas nuevas aparecen en el tablero y el historial sigue disponible después de apagar el dispositivo. El ESP32 externo se inicia desde Wokwi.

## Aceptación

- El acceso y el tablero usan la paleta de HidroAlerta. El azul profundo `#0B2545` da contraste a títulos y cabeceras. El verde azulado `#0E7C86` marca acciones. El cian `#2EC4D6` sirve de acento. El fondo usa `#F0F5FA` y el texto secundario `#5B6B7F`. Los controles conservan un foco visible y las alertas indican su gravedad con texto.

- Presentar fuente, última muestra y estado. Capturar pantalla sin datos, activa, con fallo y desconectada.
- Crear un cliente como administrador, iniciar sesión con su contraseña temporal y cambiarla y comprobar que el tablero abre sin volver a pedir las credenciales. Confirmar que el administrador siempre llega a **Usuarios**. Comprobar que un cliente no puede abrir la gestión ni consultar otra estación. Volver a iniciar sesión y consultar una ventana histórica.
- Interrumpir únicamente el WebSocket de Realtime desde la red de prueba. Verificar que el sondeo actualiza el tablero y que, al recuperar el canal, cada lectura y alerta aparece una vez.
- Encender y apagar el dispositivo desde el tablero. Comprobar que aparecen muestras nuevas cada cinco segundos y que el histórico sigue visible después de apagarlo.
- Cambiar ventana, revisar huecos y comprobar 20 %, 30 % y cuatro alertas en el ejemplo.
- Consultar una ventana con lecturas de nivel y muestras antiguas. Comprobar que la gráfica interrumpe la línea donde falta el nivel, que el CSV incluye distancia y nivel en centímetros y que las alertas identifican el nivel del agua.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
