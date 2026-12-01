from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config_entorno import router as router_config

BASE = Path(__file__).resolve().parent

app = FastAPI(title="HidroAlerta")

# Sirve /config-entorno.js con la URL y la clave publica de Supabase (desde el .env)
app.include_router(router_config)

# Solo carpetas publicas: nunca montes toda la carpeta del proyecto
for carpeta in ("css", "js", "vendor", "img"):
    ruta = BASE / carpeta
    if ruta.is_dir():
        app.mount(f"/{carpeta}", StaticFiles(directory=ruta), name=carpeta)


@app.get("/", include_in_schema=False)
@app.get("/index.html", include_in_schema=False)
def login() -> FileResponse:
    return FileResponse(BASE / "index.html")


@app.get("/dashboard.html", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(BASE / "dashboard.html")