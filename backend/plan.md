# API y Firebase · Plan de implementación

1. Preparar Python 3.12 con las versiones del README. Inicializar Firebase Admin con credenciales del entorno y precargar los documentos identificados en el contrato.
2. Implementar modelos Pydantic, autenticación de ingesta y consultas. Arranque previsto desde la raíz: `python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000`. Publicar una dirección HTTPS accesible al ESP32.
3. Integrar la función de analítica. Comprobar la identidad y persistir lectura y alerta de forma atómica. Verificar consultas temporales y fichas tras reenvíos concurrentes.

Integrar en los hitos de la [guía común](../docs/integracion-y-demo.md).
