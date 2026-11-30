# Aplicación web · Especificación

Personal de vigilancia consulta una sola página en español con el rótulo “Estación simulada”. Web 1 presenta fuente, estado y tres tarjetas. Web 2 presenta gráficas, indicadores y detalle de alertas. Un fallo HTTP conserva la última consulta exitosa y muestra la hora y el error.

La web obtiene el estado, los históricos y las predicciones de anomalía desde FastAPI. Supabase Realtime avisa al tablero cuando se confirma una nueva lectura o alerta de la estación. La clasificación que se muestra corresponde al modelo y la versión registrados para esa lectura.

## Aceptación

- Presentar fuente, última muestra y estado. Capturar pantalla sin datos, activa, con fallo y desconectada.
- Desconectar solo el canal Realtime. Verificar que el sondeo actualiza el tablero y que, al recuperar el canal, cada lectura y alerta aparece una vez.
- Cambiar ventana, revisar huecos y comprobar 20 %, 30 % y cuatro alertas en el ejemplo.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
