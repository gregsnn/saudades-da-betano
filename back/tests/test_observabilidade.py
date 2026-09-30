"""Os rastros do servidor (servidor/observabilidade.py)."""

from fastapi import FastAPI
from fastapi.testclient import TestClient

from servidor import observabilidade


def test_sem_endereco_nao_liga_nada(monkeypatch):
    monkeypatch.delenv("OTEL_EXPORTER_OTLP_ENDPOINT", raising=False)
    assert observabilidade.ligar(FastAPI()) is False


def test_com_endereco_rastreia_cada_pedido(monkeypatch):
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import (
        InMemorySpanExporter,
    )

    monkeypatch.setenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://127.0.0.1:9")
    guardados = InMemorySpanExporter()
    # O exportador de verdade manda para o endereco; aqui, para a memoria.
    monkeypatch.setattr(
        "opentelemetry.sdk.trace.export.BatchSpanProcessor",
        lambda _exportador: SimpleSpanProcessor(guardados),
    )
    app = FastAPI()

    @app.get("/api/teste")
    def teste():
        return {"ok": True}

    assert observabilidade.ligar(app) is True
    assert TestClient(app).get("/api/teste").status_code == 200
    rotas = {s.attributes.get("http.route") for s in guardados.get_finished_spans()}
    assert "/api/teste" in rotas
