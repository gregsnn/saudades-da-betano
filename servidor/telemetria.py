"""
O que a tela conta ao servidor (painel/src/util/telemetria.ts): os erros
que a pessoa viu e as medidas de como a tela anda (Core Web Vitals).

Guarda os ultimos em memoria (o resumo sai em GET /api/telemetria) e
escreve cada um numa linha do log - no Render, o log e o que sobrevive: o
servidor gratuito dorme e, ao acordar, comeca com a memoria vazia.
"""

import logging
import time
from collections import Counter, deque
from typing import Literal

from pydantic import BaseModel, Field

log = logging.getLogger(__name__)

GUARDADOS = 2000
UM_DIA = 24 * 3600


class Erro(BaseModel):
    tipo: Literal["erro"]
    onde: str = Field(max_length=80)
    mensagem: str = Field(max_length=300)
    pagina: str = Field(max_length=120)


class Medida(BaseModel):
    tipo: Literal["medida"]
    nome: Literal["LCP", "INP", "CLS", "FCP", "TTFB"]
    valor: float = Field(ge=0, le=600_000)
    nota: Literal["good", "needs-improvement", "poor"]
    pagina: str = Field(max_length=120)


_eventos: deque[tuple[float, Erro | Medida]] = deque(maxlen=GUARDADOS)


def registrar(evento, agora=None):
    agora = agora or time.time()
    _eventos.append((agora, evento))
    if isinstance(evento, Erro):
        log.warning(f"  telemetria: ERRO em {evento.onde} ({evento.pagina}): "
              f"{evento.mensagem}")
    else:
        log.info(f"  telemetria: {evento.nome} {evento.valor:g} "
              f"({evento.nota}, {evento.pagina})")


def _p75(valores):
    ordenados = sorted(valores)
    return ordenados[min(len(ordenados) - 1, int(0.75 * len(ordenados)))]


def resumo(agora=None):
    """
    Das ultimas 24 horas: cada medida no percentil 75 (a regua do Google -
    3 de cada 4 visitas foram assim ou melhor) e quantas foram "boas"; e os
    ultimos erros.
    """
    agora = agora or time.time()
    recentes = [(t, e) for t, e in _eventos if agora - t <= UM_DIA]
    medidas = {}
    for nome in ("LCP", "INP", "CLS", "FCP", "TTFB"):
        do_nome = [e for _, e in recentes if isinstance(e, Medida) and e.nome == nome]
        if do_nome:
            medidas[nome] = {
                "visitas": len(do_nome),
                "p75": round(_p75([e.valor for e in do_nome]), 3),
                "boas": round(sum(e.nota == "good" for e in do_nome) / len(do_nome), 2),
            }
    erros = [(t, e) for t, e in recentes if isinstance(e, Erro)]
    return {
        "desde": min((t for t, _ in _eventos), default=None),
        "medidas": medidas,
        "erros_por_lugar": dict(Counter(e.onde for _, e in erros)),
        "ultimos_erros": [
            {"quando": time.strftime("%d/%m %H:%M", time.localtime(t)),
             **e.model_dump()}
            for t, e in erros[-20:]
        ],
    }
