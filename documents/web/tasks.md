# Aplicación web · Tareas

Registrar evidencia y resultado junto a cada casilla antes de cerrarla.

- [ ] **WEB-1 · Web 1 · RF-03, RF-04, RF-06, RF-13, RF-19.** Presentar fuente, última muestra y estado. Capturar pantalla sin datos, activa, con fallo y desconectada. Dependencia: Contrato y ficha de estación.
- [ ] **WEB-2 · Web 2 · RF-07, RF-11, RF-12, RF-13.** Cambiar ventana, revisar huecos y comprobar 20 %, 30 % y cuatro alertas en el ejemplo. Dependencia: Consultas y ejemplo de KPI.
- [ ] **WEB-3 · Web 1 · RF-01, RF-02, RF-03, RF-04.** Integrar registro y sesión con Supabase Auth y formularios permitidos por rol. Probar alta, edición y cierre de sesión. Dependencia: Posterior · API protegida.

Verificado por API: con Confirm email desactivado temporalmente, Auth aceptó el registro, la misma cuenta pudo iniciar sesión después de cerrar sesión, y `auth.users` conservó la cuenta. El formulario valida correo y distingue `email_address_invalid` de `email_address_not_authorized`; también traduce límites de envío. Cambio RF-01: el alta usa un cliente Supabase temporal con `persistSession: false`, solicita cierre local con `signOut({ scope: 'local' })`, limpia ambas contraseñas y vuelve a login conservando el correo; si falla el cierre, muestra aviso y no redirige. Se verificó estáticamente y con flujo simulado: la sesión de alta no queda en el cliente persistente, incluso al fallar el cierre. La prueba real en navegador, las rutas protegidas por rol y la validación con Confirm email activo siguen pendientes. Decisión posterior a la demo: reactivar Confirm email tras configurar el envío y permitir las URLs de retorno `http://localhost:8000/`, `http://127.0.0.1:8000/` y la URL desplegada.

Para cerrar RF-01 en navegador, crear una cuenta desde una ventana privada y comprobar que el formulario vuelve a **Iniciar sesión** con el correo precargado y las contraseñas vacías. Recargar y verificar que el tablero sigue requiriendo sesión. Escribir correo y contraseña, enviar el formulario y comprobar que abre el tablero.

- [ ] **WEB-4 · Web 2 · RF-08, RF-12, RF-14.** Probar edición del perfil, atención de alerta y descarga de reporte limitado al periodo. Dependencia: Posterior · permisos y persistencia.

- [ ] **WEB-5 · Web 1 · RF-06, RF-11, RF-13, RF-19.** Verificar desde el navegador que una inserción actualiza el tablero, que el sondeo continúa al interrumpir Realtime y que la reconexión recupera el histórico sin duplicados. Dependencia: sesión autenticada, lectura vía RLS y rutas FastAPI.

Resultado documental de WEB-5 (contrato v1): se cotejaron los nombres de las consultas, el filtro por dispositivo y los criterios de reconexión en la especificación y el plan. La prueba con el canal y el tablero desplegados queda pendiente.

- [ ] **WEB-6 · Web 1 · RF-06, RF-13, RF-19.** Iniciar y detener el simulador desde el tablero. Verificar estado, cambios en las lecturas e histórico conservado al detenerlo. Dependencia: rutas de simulación y WEB-5.

El control por API guardó muestras en Supabase al encender y dejó de generar muestras al apagar. La prueba sustituyó la sesión para consultar los datos de la demo. Queda pendiente repetirla desde el tablero con inicio de sesión real y confirmar la entrega de eventos Realtime.
