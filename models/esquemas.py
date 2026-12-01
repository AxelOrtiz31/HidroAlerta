"""Esquemas Pydantic de entrada para la ingesta del contrato HidroAlerta v1."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints, field_validator

Identificador = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
Magnitud = Annotated[Decimal, Field(ge=0, le=Decimal("99999999.99"), allow_inf_nan=False)]
PRECISION = Decimal("0.01")


class LecturaEntrada(BaseModel):
    dispositivo_id: Identificador
    lectura_id: Identificador
    capturada_en: AwareDatetime
    ph: Annotated[Magnitud, Field(le=14)]
    conductividad_us_cm: Magnitud
    turbidez_ntu: Magnitud
    distancia_cm: Annotated[Magnitud, Field(le=400)] | None = None

    @field_validator("ph", "conductividad_us_cm", "turbidez_ntu", "distancia_cm", mode="before")
    @classmethod
    def validar_tipo_numerico(cls, valor):
        if valor is not None and (
            isinstance(valor, bool) or not isinstance(valor, (float, int, Decimal))
        ):
            raise ValueError("Debe ser un número.")
        return valor

    @field_validator("capturada_en", mode="before")
    @classmethod
    def validar_tipo_fecha(cls, valor):
        if not isinstance(valor, (str, datetime)):
            raise ValueError("Debe ser una fecha ISO 8601 con zona horaria.")
        return valor

    @field_validator("capturada_en")
    @classmethod
    def fecha_en_utc(cls, valor: datetime) -> datetime:
        return valor.astimezone(UTC)

    @field_validator("ph", "conductividad_us_cm", "turbidez_ntu", "distancia_cm")
    @classmethod
    def normalizar_magnitud(cls, valor: Decimal | None) -> Decimal | None:
        return None if valor is None else valor.quantize(PRECISION, rounding=ROUND_HALF_UP)


class EstadoEntrada(BaseModel):
    dispositivo_id: Identificador
    estado: Literal["activo", "fallo"]
    detalle: Annotated[str, Field(max_length=256)] | None = None
