"""
A base de todo modelo do contrato: campo a mais e ignorado.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class Modelo(BaseModel):
    model_config = ConfigDict(extra="ignore")


Confianca = Literal["alta", "media", "baixa"]
