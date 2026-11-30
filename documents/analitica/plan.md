# Reglas y detección de anomalías · Plan de implementación

1. Con NumPy (semilla 42) generar 1000 muestras habituales alrededor de pH 7, conductividad 600 y turbidez 4. Introducir correlación positiva entre conductividad y turbidez y ruido pequeño independiente. Con pandas revisar orden, duplicados, faltantes y unidades. Mantener extremos válidos en la evaluación.
2. Entrenar IsolationForest de scikit-learn con 100 árboles, `random_state=42` y `contamination=0.02`. Guardar modelo y metadatos de versión, campos y perfil. Comando de entrenamiento previsto desde la raíz: `python -m analitica.entrenar`. El backend carga el artefacto local al arrancar.
3. Reservar un conjunto independiente (semilla 43) antes de evaluar. Incluir habituales, excesos y combinaciones poco probables dentro de rango (por ejemplo, conductividad alta y turbidez baja). Registrar aciertos, omisiones y falsas alertas por escenario. Verificar la combinación del guion con el modelo entrenado.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).
