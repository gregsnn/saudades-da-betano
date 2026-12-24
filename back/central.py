"""
A central: o painel inteiro nesta maquina, num programa so.

    python back/central.py            (no Windows: iniciar.bat)

Sobe o servidor do painel (http://127.0.0.1:8000) e, enquanto ficar aberta:

    atualizar.py          de hora em hora (a primeira logo ao abrir, se os
                          dados tiverem mais de 1 hora)
    atualizar_ao_vivo.py  de 10 em 10 minutos, a qualquer hora
    os jogos rolando      lidos a cada 2 minutos, mesmo com a aba Ao vivo
                          fechada (com ela aberta, a cada 30 segundos)
    backup                uma copia por dia em backups/, as ultimas 30, no outro
                          disco e num repositorio privado (back/copias.py)
    vigia                 depois de cada atualizacao, em logs/vigia.md

Uma tarefa por vez, sempre: duas ao mesmo tempo escreveriam o banco uma por
cima da outra. Computador desligado nao atualiza; ao abrir de novo, a central
ve que os dados estao velhos e roda na hora. Ate 23/12/2026 quem fazia isto
era o GitHub Actions.
"""

import json
import logging
import os
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

import uvicorn

import copias
from nucleo import opcoes, registro

log = logging.getLogger(__name__)

PORTA = 8000
ENTRE_COMPLETAS = timedelta(hours=opcoes.HORAS_ENTRE_EXECUCOES)
# O dia inteiro: a Turquia joga de manha. Sem jogo rolando e um pedido so.
ENTRE_AO_VIVO = timedelta(minutes=10)
# Com a aba Ao vivo fechada (23/12/2026: antes o app parava de ler, e o que
# acontecia no meio tempo se perdia). Um ou dois pedidos a BSD por leitura.
ENTRE_LEITURAS_SOZINHO = 120  # segundos
# A completa que falhou nao espera 1 hora nem insiste sem parar.
DEPOIS_DE_FALHAR = timedelta(minutes=20)
TEMPO_MAXIMO = 60 * 60  # segundos
BACKUPS_GUARDADOS = 30

# A football-data.org aceita 10 pedidos por minuto por chave, e o servidor
# gasta 2 deles com o ao vivo aberto: a coleta fica com o resto.
PEDIDOS_DA_COLETA = "7"


def ultima_atualizacao(pasta_dados):
    """Quando os dados do painel foram feitos, ou None."""
    try:
        meta = json.loads((Path(pasta_dados) / "meta.json").read_text(encoding="utf-8"))
        return datetime.fromisoformat(meta["atualizado_em"]).astimezone(UTC)
    except (OSError, ValueError, KeyError, TypeError):
        return None


class Agenda:
    """O que rodar agora. So decide; quem roda e a central."""

    def __init__(self, ultima_completa=None):
        self.proxima_completa = (ultima_completa + ENTRE_COMPLETAS
                                 if ultima_completa else None)
        self.proximo_ao_vivo = None

    def tarefa(self, agora):
        if self.proxima_completa is None or agora >= self.proxima_completa:
            return "completa"
        if self.proximo_ao_vivo is None or agora >= self.proximo_ao_vivo:
            return "ao_vivo"
        return None

    def terminou(self, tarefa, deu_certo, agora):
        # A completa tambem monta os bilhetes ao vivo.
        self.proximo_ao_vivo = agora + ENTRE_AO_VIVO
        if tarefa == "completa":
            self.proxima_completa = agora + (ENTRE_COMPLETAS if deu_certo
                                             else DEPOIS_DE_FALHAR)


def rodar_script(nome, arquivo_do_log):
    """Um script do back num processo a parte, com a saida no log. Deu certo?"""
    ambiente = {**os.environ, "PYTHONIOENCODING": "utf-8",
                "REQUESTS_PER_MINUTE": PEDIDOS_DA_COLETA}
    with open(arquivo_do_log, "w", encoding="utf-8") as saida:
        try:
            codigo = subprocess.run(
                [sys.executable, str(opcoes.BACK / nome)], cwd=opcoes.RAIZ,
                env=ambiente, stdout=saida, stderr=subprocess.STDOUT,
                timeout=TEMPO_MAXIMO, check=False).returncode
        except subprocess.TimeoutExpired:
            codigo = "passou de 1 hora"
        if codigo != 0:
            saida.write(f"\nEXECUÇÃO FALHOU ({codigo})\n")
    return codigo == 0


def fazer_backup(banco, pasta_dados, destino, dia):
    """A copia do dia (o banco e os arquivos das abas). Devolve o .zip, ou None."""
    arquivo = Path(destino) / f"banco-{dia}.zip"
    if arquivo.exists() or not Path(banco).exists():
        return None
    arquivo.parent.mkdir(parents=True, exist_ok=True)
    # A copia do proprio SQLite: inteira mesmo com alguem lendo o banco.
    copia = arquivo.with_suffix(".db")
    de, para = sqlite3.connect(banco), sqlite3.connect(copia)
    try:
        de.backup(para)
    finally:
        de.close()
        para.close()
    parcial = arquivo.with_suffix(".parcial")
    with zipfile.ZipFile(parcial, "w", zipfile.ZIP_DEFLATED) as pacote:
        pacote.write(copia, "historico.db")
        for dado in sorted(Path(pasta_dados).glob("*.json")):
            pacote.write(dado, f"dados/{dado.name}")
        ajuste = opcoes.ARQUIVO_CALIBRACAO
        if ajuste.exists():
            pacote.write(ajuste, ajuste.name)
    copia.unlink()
    parcial.replace(arquivo)
    for velho in sorted(arquivo.parent.glob("banco-*.zip"))[:-BACKUPS_GUARDADOS]:
        velho.unlink()
    return arquivo


def _conferir_com_o_vigia(antes):
    """Roda o vigia sobre o que ficou e guarda o relatorio em logs/vigia.md."""
    guardado = opcoes.RAIZ / "logs" / "bilhetes_antes.json"
    if antes is not None:
        guardado.write_bytes(antes)
    vigia = opcoes.RAIZ / "logs" / "vigia.md"
    rodar_script_com(["ferramentas/vigia.py", str(opcoes.RAIZ), "--fontes",
                      "--antes", str(guardado)], vigia)
    alertas = [linha for linha in vigia.read_text(encoding="utf-8").splitlines()
               if linha.startswith("- 🔴")]
    for alerta in alertas:
        log.warning(f"  {alerta[2:]}")
    if alertas:
        log.warning(f"  O relatório inteiro: {vigia}")


def rodar_script_com(argumentos, saida):
    script, *resto = argumentos
    with open(saida, "w", encoding="utf-8") as arquivo:
        subprocess.run([sys.executable, str(opcoes.BACK / script), *resto],
                       cwd=opcoes.RAIZ, stdout=arquivo, stderr=subprocess.STDOUT,
                       env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                       timeout=600, check=False)


def executar(tarefa):
    """Roda uma tarefa e conta no terminal o que houve. Deu certo?"""
    hora = datetime.now(opcoes.BRASILIA)
    (opcoes.RAIZ / "logs").mkdir(exist_ok=True)
    if tarefa == "ao_vivo":
        certo = rodar_script("atualizar_ao_vivo.py",
                             opcoes.RAIZ / "logs" / "ao_vivo.txt")
        log.info(f"{hora:%d/%m %H:%M}  ao vivo: {'ok' if certo else 'falhou'}")
        return certo
    # Antes de mexer no banco: se a atualizacao estragar algo, ha para onde voltar.
    if copia := fazer_backup(opcoes.BANCO, opcoes.PASTA_DADOS,
                             opcoes.RAIZ / "backups", f"{hora:%Y-%m-%d}"):
        log.info(f"{hora:%d/%m %H:%M}  backup: {copia.name}")
    try:
        copias.levar(opcoes.RAIZ, opcoes.OUTRO_DISCO)
    except Exception:
        # As copias a mais nunca seguram a atualizacao.
        log.exception("  as cópias do backup falharam")
    bilhetes = Path(opcoes.PASTA_DADOS) / "bilhetes.json"
    antes = bilhetes.read_bytes() if bilhetes.exists() else None
    log.info(f"{hora:%d/%m %H:%M}  atualizando (alguns minutos)...")
    certo = rodar_script("atualizar.py", opcoes.RAIZ / "log_atualizar.txt")
    agora = datetime.now(opcoes.BRASILIA)
    log.info(f"{agora:%d/%m %H:%M}  atualização: "
             + ("ok" if certo else "falhou, tenta de novo em 20 min "
                                   "(o motivo está no fim de log_atualizar.txt)"))
    try:
        _conferir_com_o_vigia(antes)
    except (OSError, subprocess.SubprocessError):
        # A atualizacao ja terminou: o vigia nao muda se ela deu certo.
        log.exception("  o vigia falhou")
    return certo


def rodar_para_sempre(agenda, parar):
    while not parar.is_set():
        tarefa = agenda.tarefa(datetime.now(UTC))
        if tarefa is None:
            parar.wait(20)
            continue
        try:
            certo = executar(tarefa)
        except Exception:
            # Disco cheio, arquivo preso: a central segue de pe e tenta depois.
            log.exception(f"  {tarefa} falhou")
            certo = False
        agenda.terminou(tarefa, certo, datetime.now(UTC))


def acompanhar_sozinho(ler, parar):
    """
    Chama `ler` (o retrato do ao vivo do servidor) sem ninguem na tela. Ele
    mesmo sabe se ja e hora: sem jogo rolando, nao pede nada.
    """
    while not parar.wait(ENTRE_LEITURAS_SOZINHO):
        try:
            ler()
        except Exception:
            log.exception("  a leitura do ao vivo falhou")


def _porta_ocupada(endereco):
    with socket.socket() as conexao:
        conexao.settimeout(1)
        return conexao.connect_ex((endereco, PORTA)) == 0


def main():
    registro.configurar()
    if not opcoes.CHAVE_DA_API:
        raise SystemExit("Falta a FOOTBALL_DATA_API_KEY no arquivo .env.")
    # Duas centrais escreveriam o mesmo banco: a segunda nem comeca.
    if _porta_ocupada("127.0.0.1"):
        raise SystemExit(f"Já há um painel aberto em http://127.0.0.1:{PORTA}")
    # So esta maquina, a menos que haja senha: ai o celular na mesma rede entra.
    endereco = "0.0.0.0" if os.getenv("SENHA_DO_PAINEL") else "127.0.0.1"  # noqa: S104
    parar = threading.Event()
    agenda = Agenda(ultima_atualizacao(opcoes.PASTA_DADOS))
    threading.Thread(target=rodar_para_sempre, args=(agenda, parar),
                     name="agenda", daemon=True).start()
    # O mesmo objeto que o servidor usa: a aba aberta mostra o que ja foi lido.
    from servidor.app import ao_vivo_sob_demanda
    threading.Thread(target=acompanhar_sozinho,
                     args=(ao_vivo_sob_demanda.retrato, parar),
                     name="ao-vivo", daemon=True).start()
    log.info(f"Painel em http://127.0.0.1:{PORTA}. Para parar, feche esta janela.")
    try:
        uvicorn.run("servidor.app:app", host=endereco, port=PORTA, log_level="warning")
    finally:
        parar.set()
        time.sleep(0.1)


if __name__ == "__main__":
    main()
