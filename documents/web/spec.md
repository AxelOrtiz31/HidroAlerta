# Aplicación web · Especificación

Personal de vigilancia consulta una sola página en español. Web 1 presenta fuente, estado y tres tarjetas. Web 2 presenta gráficas, indicadores y detalle de alertas. Una nota al pie identifica la procedencia simulada de las mediciones. Un fallo HTTP conserva la última consulta exitosa y muestra la hora y el error.

El acceso empieza en `/` con correo y contraseña mediante Supabase Auth. La aplicación usa la URL y la clave publicable servidas desde `/config-entorno.js`; nunca lleva una clave administrativa en los archivos web. Tras una autenticación válida redirige a `/interfaces/dashboard.html`. El tablero valida la sesión al abrirse, envía su token a FastAPI y ofrece cierre de sesión. Si falta la configuración pública, el formulario explica que el servicio no está configurado.

Antes de llamar a Supabase, el registro comprueba el formato del correo con la validación nativa del campo. Los códigos `email_address_invalid` y `email_address_not_authorized` producen mensajes distintos. En la configuración actual de demo, **Confirm email está temporalmente desactivado** y Auth devuelve una sesión al completar el alta. El formulario usa para `signUp` un cliente temporal con persistencia desactivada, solicita `signOut({ scope: 'local' })` y vuelve al modo de inicio de sesión, conservando el correo y limpiando ambas contraseñas. Si Supabase no confirma el cierre, el formulario informa del resultado y sigue en login; la sesión de alta no se persiste ni dispara una redirección. La cuenta queda en `auth.users`. La prueba del formulario en navegador y la verificación de permisos por rol siguen pendientes.

Al reactivar la confirmación después de la demo, el enlace regresará a `/` en el origen del registro y una sesión válida abrirá el tablero. Supabase Auth debe permitir `http://localhost:8000/` y `http://127.0.0.1:8000/` en las pruebas locales, además de la URL de retorno del entorno desplegado. Se debe configurar y verificar el envío de correo antes de activar ese flujo.

La web obtiene el estado, el histórico y las alertas desde FastAPI. Supabase Realtime avisa al tablero cuando se confirma una nueva lectura o alerta de la estación. La clasificación queda sin datos cuando la lectura carece de evaluación de ML.

El usuario autenticado controla el simulador Python interno desde la sección **Dispositivo**, con el botón **Encender dispositivo** o **Apagar dispositivo** según el estado confirmado. La interfaz comunica errores del control. Las lecturas nuevas aparecen en el tablero y el historial sigue disponible después de apagar el dispositivo. El ESP32 externo se inicia desde Wokwi.

## Aceptación

- El acceso y el tablero usan la paleta de HidroAlerta. El azul profundo `#0B2545` da contraste a títulos y cabeceras. El verde azulado `#0E7C86` marca acciones. El cian `#2EC4D6` sirve de acento. El fondo usa `#F0F5FA` y el texto secundario `#5B6B7F`. Los controles conservan un foco visible y las alertas indican su gravedad con texto.

- Presentar fuente, última muestra y estado. Capturar pantalla sin datos, activa, con fallo y desconectada.
- Rechazar un correo mal formado desde el formulario antes de solicitar Auth, mostrar mensajes distintos para correo inválido y no autorizado, y confirmar que el enlace de correo vuelve al dashboard desde la URL local autorizada.
- Interrumpir únicamente el WebSocket de Realtime desde la red de prueba. Verificar que el sondeo actualiza el tablero y que, al recuperar el canal, cada lectura y alerta aparece una vez.
- Encender y apagar el dispositivo desde el tablero. Comprobar que aparecen muestras nuevas cada cinco segundos y que el histórico sigue visible después de apagarlo.
- Cambiar ventana, revisar huecos y comprobar 20 %, 30 % y cuatro alertas en el ejemplo.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
