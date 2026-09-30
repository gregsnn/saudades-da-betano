"""
O rastro de cada pedido ao servidor (OpenTelemetry): quanto demorou cada
rota, com o status - para ver o /api/ao-vivo lento ou a aba que da 500
sem esperar alguem reclamar.

Desligado por padrao. Liga sozinho quando o servico tem
OTEL_EXPORTER_OTLP_ENDPOINT (a variavel padrao do OpenTelemetry, com o
endereco de quem guarda os rastros: Grafana Cloud, Honeycomb, um coletor
proprio...) e, se esse lugar pedir, OTEL_EXPORTER_OTLP_HEADERS com a chave
- as duas no painel do Render, nunca no codigo. Sem elas, nada e importado
e nada e mandado.

Os erros e as medidas da tela continuam em servidor/telemetria.py; aqui e
o lado do servidor.
"""

import logging
import os

log = logging.getLogger(__name__)

NOME_DO_SERVICO = "futebol-gols"


def ligar(app):
    """Instrumenta o app FastAPI se houver para onde mandar. Devolve se ligou."""
    if not os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        return False
    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    recurso = Resource.create({
        "service.name": os.getenv("OTEL_SERVICE_NAME", NOME_DO_SERVICO),
        # O commit que o Render publicou: o rastro diz de que versao era.
        "service.version": (os.getenv("RENDER_GIT_COMMIT") or "local")[:7],
    })
    provedor = TracerProvider(resource=recurso)
    provedor.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
    trace.set_tracer_provider(provedor)
    # A saude e a telemetria da tela sao pedidas o tempo todo e nao dizem
    # nada sobre o servidor: ficam de fora.
    FastAPIInstrumentor.instrument_app(app, excluded_urls="saude,api/telemetria")
    log.info("  rastros (OpenTelemetry) ligados")
    return True
