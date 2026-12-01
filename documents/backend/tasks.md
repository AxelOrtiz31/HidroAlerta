# API y Supabase · Tareas

- [x] **BACKEND-5 · Datos 1 · Prueba de esquema y conexión.** Aplicar en Supabase la tabla `public.prueba_conexion` con RLS habilitado y la columna `public.prueba.columna_ejemplo`. Preparar `.env.example`, `backend/requirements.txt` y `backend/test_connection.py` para probar PostgreSQL sin escribir datos. Verificado mediante MCP y conexión local: el `SELECT count(*)` respondió 0. El script oculta detalles del driver para no revelar segmentos de conexión en errores.

Registrar evidencia y resultado junto a cada casilla antes de cerrarla.

- [ ] **BACKEND-1 · Datos 1 · RF-03, RF-04, RF-18.** Precargar canal y dispositivo. Consultar sus atributos y rechazar un ID desconocido. Dependencia: Proyecto Supabase.
- [ ] **BACKEND-2 · Datos 1 · RF-05, RF-11, RF-12, RF-17, RF-20.** Crear una lectura con alerta. Probar reenvío idéntico, conflicto y fallo temporal. Comprobar que la predicción y la alerta se confirman juntas y que un duplicado conserva sus versiones. Dependencia: Contrato y evaluador.
- [ ] **BACKEND-3 · Datos 1 · RF-06, RF-07, RF-13, RF-19.** Verificar ficha de estación y consultas de 5 y 15 minutos con datos de captura atrasados. Probar entrega Realtime y recuperación HTTP al reconectar. Dependencia: Lecturas y estados persistidos.
- [ ] **BACKEND-4 · Datos 1 · RF-01, RF-02, RF-03, RF-04, RF-08, RF-12, RF-14.** Habilitar Supabase Auth y permisos en servidor. Probar CRUD de fuentes y dispositivos, edición de límites, atención de alertas y reporte con datos del periodo. Dependencia: Posterior · demo aceptada.

**Revisión documental · BACKEND-1 a BACKEND-3 · contrato v1.** Se contrastaron los ejemplos JSON y los nombres de campos con el diseño de claves, la predicción y las consultas. Las pruebas con PostgreSQL y el navegador quedan abiertas hasta implementar la integración.
