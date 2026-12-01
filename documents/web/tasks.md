# Aplicación web · Tareas

Registrar evidencia y resultado junto a cada casilla antes de cerrarla.

- [ ] **WEB-1 · Web 1 · RF-03, RF-04, RF-06, RF-13, RF-19.** Presentar fuente, última muestra y estado. Capturar pantalla sin datos, activa, con fallo y desconectada. Dependencia: Contrato y ficha de estación.
- [ ] **WEB-2 · Web 2 · RF-07, RF-11, RF-12, RF-13.** Cambiar ventana, revisar huecos y comprobar 20 %, 30 % y cuatro alertas en el ejemplo. Dependencia: Consultas y ejemplo de KPI.

Se verificó en Node que la tarjeta de lecturas atípicas indica si el periodo está vacío o si contiene lecturas que el modelo aún no ha evaluado. También se comprobó que muestra 0 % con una muestra habitual y 50 % cuando hay una habitual, una atípica y una sin evaluar en el periodo.

Se verificó en Node el flujo del tablero con respuestas simuladas de FastAPI. Una muestra de 152 cm activa la tarjeta de nivel alto, la gráfica interrumpe la serie si una muestra carece de nivel y el detalle identifica «Nivel del agua». La ausencia de nivel en el histórico conserva los recuentos previos de huecos y lecturas fuera de rango. El CSV conserva las columnas anteriores y agrega `distancia_cm` y `nivel_cm`, con celdas vacías para registros sin el dato.

- [ ] **WEB-3 · Web 1 · RF-01, RF-02.** Iniciar sesión con una cuenta aprovisionada. Verificar alta de cliente por el administrador, entrega de contraseña temporal, cambio inicial obligatorio y acceso automático al tablero con la contraseña elegida. Comprobar que el administrador solo llega a **Usuarios** y verificar los contadores y estados de las cuentas. Revisar acceso a un periodo anterior y rechazo de una estación ajena. Dependencia: migración de cuentas, administrador principal y clave privada de Auth.

Se verificó en Supabase que la contraseña nueva permite recuperar una sesión inmediatamente después del cambio. Las pruebas simuladas de interfaz verificaron el destino por rol, el acceso automático y el enlace de recuperación si Auth falla después de guardar. También se comprobó que el tablero respeta el diagnóstico de FastAPI, incluso cuando el último contacto es reciente.

Las pruebas simuladas del formulario comprobaron que el primer inicio abre el cambio obligatorio, que la contraseña se limpia después de actualizarla y que el cliente vuelve al formulario de acceso. Queda pendiente repetir el recorrido con Supabase configurado y un cliente real.

- [ ] **WEB-4 · Web 2 · RF-08, RF-12, RF-14.** Probar edición del perfil, atención de alerta y descarga de reporte limitado al periodo. Dependencia: Posterior · permisos y persistencia.

- [ ] **WEB-5 · Web 1 · RF-06, RF-11, RF-13, RF-19.** Verificar desde el navegador que una inserción actualiza el tablero, que el sondeo continúa al interrumpir Realtime y que la reconexión recupera el histórico sin duplicados. Dependencia: sesión autenticada, lectura vía RLS y rutas FastAPI.

Resultado documental de WEB-5 (contrato v1): se cotejaron los nombres de las consultas, el filtro por dispositivo y los criterios de reconexión. El tablero usa la suscripción automática y sondeo de respaldo. La prueba de recuperación queda pendiente y se realiza interrumpiendo solo el WebSocket en la red de prueba.

- [ ] **WEB-6 · Web 1 · RF-06, RF-13, RF-19.** Usar **Encender dispositivo** y **Apagar dispositivo** desde la sección **Generador de este servidor**. Verificar estado, cambios en las lecturas e histórico conservado al apagarlo. Dependencia: rutas de simulación y WEB-5.

El control por API guardó muestras en Supabase al encender y dejó de generar muestras al apagar. La prueba sustituyó la sesión para consultar los datos de la demo. Queda pendiente repetirla desde el tablero con inicio de sesión real y confirmar la entrega de eventos Realtime.

Se verificaron en Node los textos y las acciones de encendido y apagado. La revisión del HTML confirmó que se retiró el panel de pruebas y que las referencias del tablero apuntan a elementos presentes.

La prueba RF-19 en Node confirmó que una estación activa y un generador apagado se identifican por separado. El control queda deshabilitado durante el encendido o cuando no se conoce el estado del generador. Si falla la actualización del tablero, la ficha identifica el último estado conocido y recupera el indicador al recibir una respuesta válida.

- [ ] **WEB-7 · Web 1 · RF-01, RF-06, RF-13.** Aplicar la paleta de HidroAlerta al acceso y al tablero. Revisar en móvil y escritorio la lectura de etiquetas, métricas y alertas, el foco de teclado y el contraste de las acciones.

Se verificaron los cinco colores en ambas hojas de estilo, el contraste de los textos base y del botón principal, y las referencias del HTML y los recursos locales. Queda pendiente la revisión visual en navegador.
