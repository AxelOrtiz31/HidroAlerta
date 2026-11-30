# Reglas y detección de anomalías · Especificación

Datos 2 entrega una función que recibe pH, conductividad y turbidez en ese orden y devuelve excesos, clase de ML, motivos y versiones. Perfil sintético v1 con límites inclusivos: pH 6–8, conductividad 300–900 µS/cm y turbidez 0–10 NTU. Estos valores sirven exclusivamente para ejercitar el prototipo.

En la ingesta, FastAPI invoca el modelo sobre la muestra actual. Su predicción es la clase `habitual` o `atipica`; PostgreSQL conserva `clase_ml` y `version_modelo` junto a los valores originales. La consulta histórica recupera esa evaluación aunque después cambie el modelo.

## Aceptación

- Probar límites exactos y valores apenas fuera. Cambiar perfil y verificar que los resultados nuevos indiquen la versión.
- Entrenar y evaluar con conjuntos separados. Guardar tabla de resultados y un escenario reproducible de la clase atípica.
- Entregar al backend ejemplos de salida por regla, por modelo y por ambos. Verificar una alerta por lectura.
- Revisar trazabilidad y evidencias del ensayo final. Registrar alcance entregado y saldos por RF.

Consultar el [contrato común](../docs/contrato-datos.md), el [catálogo RF](../docs/requisitos-funcionales.md) y las [tareas con responsable](tasks.md).
