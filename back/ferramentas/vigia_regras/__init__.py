"""O que toda regra do vigia compartilha: o achado, os niveis e o relogio."""

from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

# Brasilia e UTC-3 o ano todo (sem horario de verao desde 2019).
BRASILIA = timedelta(hours=-3)

ALERTA, AVISO, OK = "alerta", "aviso", "ok"


@dataclass
class Achado:
    nivel: str
    regra: str
    titulo: str
    detalhes: list = field(default_factory=list)


def agora_em_brasilia(agora):
    return agora.astimezone(UTC).replace(tzinfo=None) + BRASILIA


def data(texto):
    """ISO com Z, com fuso ou sem (UTC), -> datetime com fuso."""
    quando = datetime.fromisoformat(str(texto).replace("Z", "+00:00"))
    return quando if quando.tzinfo else quando.replace(tzinfo=UTC)


def horas(delta):
    horas = delta.total_seconds() / 3600
    return f"{horas:.1f}h" if horas < 48 else f"{horas / 24:.1f} dias"
