"""Punto de entrada único del sistema HidroAlerta (MVC: FastAPI + Web + ML)."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from controllers import (
    auth_router,
    cuentas_router,
    estaciones_router,
    ingesta_router,
    simulacion,
    web_router,
)
from models.repositorio import inicializar_detector_ml
from models.settings import WEB_DIR


@asynccontextmanager
async def ciclo_de_vida(_app: FastAPI):
    inicializar_detector_ml()
    try:
        yield
    finally:
        await simulacion.detener()


app = FastAPI(title="HidroAlerta", version="1.0.0", lifespan=ciclo_de_vida)

app.include_router(auth_router)
app.include_router(cuentas_router)
app.include_router(ingesta_router)
app.include_router(estaciones_router)
app.include_router(web_router)

for carpeta in ("css", "js", "vendor", "fonts", "img"):
    directorio = WEB_DIR / carpeta
    if directorio.is_dir():
        app.mount(f"/{carpeta}", StaticFiles(directory=directorio), name=carpeta)


if __name__ == "__main__":
    import uvicorn

    host = os.getenv("HOST", "127.0.0.1")
    puerto = int(os.getenv("PORT", "8000"))
    uvicorn.run("main:app", host=host, port=puerto)
