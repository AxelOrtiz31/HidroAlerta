# Reglas y detección de anomalías · Especificación

Datos 2 entrega una función que recibe pH, conductividad y turbidez en ese orden y devuelve excesos, clase de ML, motivos y versiones. Perfil sintético v1 con límites inclusivos: pH 6–8, conductividad 300–900 µS/cm y turbidez 0–10 NTU. Estos valores sirven exclusivamente para ejercitar el prototipo y no se sustituyen por rangos del catálogo.

El archivo `datos/Catalogo_Maestro_Cuerpos_Agua_Hidalgo.csv` aporta escenarios de referencia para cuerpos de agua de Hidalgo. La versión recibida contiene 56 registros y 27 columnas. Para escenarios sintéticos, cada fila identifica un cuerpo con `Tipo`, `Nombre`, `Municipios`, `Cuenca_Region` y `Categoria_RENAMECA`; las columnas `pH_Intermedio`, `Conductividad_Intermedia` y `Turbidez_Intermedia` sirven como valores representativos, y sus pares `*_Min` / `*_Max` delimitan el rango de referencia de esa fila. Conservar `Fuente_Original` y `Observaciones_y_Notas` al documentar los escenarios.

El catálogo no es una serie de mediciones observadas ni una definición normativa: sus notas indican que algunos rangos son completados o estimados. No convertir textos de referencia normativa en umbrales, no presentar escenarios derivados como lecturas reales y no usar el catálogo para cambiar el perfil sintético v1. Las columnas `Nivel_Agua_*` describen contexto; no forman parte del evaluador actual ni del contrato de lecturas, que solo recibe pH, conductividad y turbidez.

En la ingesta, FastAPI invoca el modelo sobre la muestra actual. Su predicción es la clase `habitual` o `atipica`; PostgreSQL conserva `clase_ml` y `version_modelo` junto a los valores originales. La consulta histórica recupera esa evaluación aunque después cambie el modelo.

## Aceptación

- Probar límites exactos y valores apenas fuera. Cambiar perfil y verificar que los resultados nuevos indiquen la versión.
- Validar que el catálogo se lea con sus 27 columnas y registros, que cada nombre sea único y que cada valor intermedio esté dentro de su rango. Mantener la procedencia y distinguir el escenario derivado de una lectura observada.
- Entrenar y evaluar con conjuntos separados. Guardar tabla de resultados y un escenario reproducible de la clase atípica, incluyendo un escenario base derivado del catálogo sin cambiar el perfil v1.
- Entregar al backend ejemplos de salida por regla, por modelo y por ambos. Verificar una alerta por lectura.
- Revisar trazabilidad y evidencias del ensayo final. Registrar alcance entregado y saldos por RF.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
