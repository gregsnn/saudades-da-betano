"""
O ensaio com os dados de producao: o codigo novo rodando sobre uma copia do
banco e das abas de agora, sem internet, antes de valer.

    python ferramentas/ensaio.py <pasta com historico.db e dados/>

Por que existe (01/10/2026): os testes conferem cada peca com dados feitos a
mao, e os bugs daquele dia estavam entre as pecas e nos dados de verdade - o
roteiro da multipla que o banco nao guardava (nenhum bilhete de teste tinha
roteiro) e o estado do ao vivo que sumia quando o bilhete era conferido. Aqui
cada etapa roda sobre o que a producao tem:

  banco      as migracoes que faltam e a integridade do arquivo
  leituras   o que o desempenho e o modal do jogo leem do banco
  abas       cada arquivo de dados/ de agora cumpre o contrato da tela
  bilhetes   os bilhetes do dia montados de novo, gravados e lidos iguais
  arquivo    o bilhetes.json montado de novo (banca, selos), no contrato
  odd final  os bilhetes com odd comparados com a do apito
  servidor   cada rota que a tela chama, com resposta no contrato
  odds       a media das odds vira a previsao dos proximos jogos de verdade
  vigia      as regras do vigia rodam sobre o resultado

Etapa que quebra reprova o envio (sai com 1). O que o vigia acha nos dados
e informacao: problema de dado nao e problema de codigo.
"""

import json
import logging
import os
import shutil
import sqlite3
import sys
import tempfile
import traceback
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

AQUI = Path(__file__).resolve().parents[1]


def _preparar(origem):
    """Copia o ramo dados para uma pasta de trabalho e aponta as opcoes para ela."""
    pasta = Path(tempfile.mkdtemp(prefix="ensaio-"))
    shutil.copy2(origem / "historico.db", pasta / "historico.db")
    shutil.copytree(origem / "dados", pasta / "dados")
    for arquivo in ("log_atualizar.txt", "calibracao_ajustada.json"):
        if (origem / arquivo).exists():
            shutil.copy2(origem / arquivo, pasta / arquivo)
    os.environ.update(HISTORICO_DB=str(pasta / "historico.db"),
                      PASTA_DADOS=str(pasta / "dados"),
                      CACHE_DIR=str(pasta / "cache" / "football_data"),
                      FOOTBALL_DATA_API_KEY="")
    # Vazia, e nao ausente: o .env nao volta a preencher.
    os.environ["SENHA_DO_PAINEL"] = ""
    sys.path.insert(0, str(AQUI))
    return pasta


def _validar(modelo, dado):
    from pydantic import TypeAdapter
    TypeAdapter(modelo).validate_python(dado)


# --------------------------------------------------------------------------
# As etapas: cada uma devolve uma linha do que conferiu, ou levanta erro.
# --------------------------------------------------------------------------

def banco_em_dia(_pasta):
    import banco
    from banco import migracoes
    from nucleo import opcoes
    conn = banco._abrir(opcoes.BANCO)
    try:
        versao = migracoes.versao(conn)
        integridade = conn.execute("PRAGMA quick_check").fetchone()[0]
    finally:
        conn.close()
    assert versao == migracoes.MIGRACOES[-1][0], f"banco na versao {versao}"
    assert integridade == "ok", f"integridade: {integridade}"
    return f"versao {versao}, integridade ok"


def _conferidos_recentes(quantos=40):
    import banco
    from nucleo import opcoes
    conn = banco._abrir(opcoes.BANCO)
    try:
        return [fid for (fid,) in conn.execute(
            "SELECT fixture_id FROM previsoes WHERE gols_casa IS NOT NULL "
            "ORDER BY data_jogo DESC LIMIT ?", (quantos,))]
    finally:
        conn.close()


def leituras(_pasta):
    import banco
    from nucleo import opcoes
    from saida.contrato import JogoDetalhado
    from servidor import jogo as jogo_encerrado
    mercados = banco.acerto_dos_mercados(opcoes.BANCO)
    banco.calibracao_medida(opcoes.BANCO)
    banco.acerto_do_modelo(opcoes.BANCO)
    gravados = banco.bilhetes_gravados(opcoes.BANCO)
    ids = _conferidos_recentes()
    for fid in ids:
        detalhado = jogo_encerrado.jogo(opcoes.BANCO, fid)
        assert detalhado is not None, f"jogo {fid} sumiu do banco"
        _validar(JogoDetalhado, json.loads(json.dumps(detalhado)))
    return (f"{len((mercados or {}).get('mercados') or [])} mercados, "
            f"{len(gravados)} bilhetes, {len(ids)} jogos encerrados no contrato")


def abas_no_contrato(pasta):
    from saida.contrato import ARQUIVOS
    from servidor.app import bilhetes_de_antes_completos
    for aba, modelo in ARQUIVOS.items():
        bruto = (pasta / "dados" / f"{aba}.json").read_bytes()
        if aba == "bilhetes":
            # Como o servidor entrega: o gravado antes do campo novo e completado.
            bruto = bilhetes_de_antes_completos(bruto)
        _validar(modelo, json.loads(bruto))
    return f"{len(ARQUIVOS)} arquivos"


def _agora_para_montar():
    """Agora, ou as 6h05 de hoje se ainda for madrugada em Brasilia."""
    from modelo import bilhetes_automaticos as automaticos
    agora = datetime.now(UTC)
    local = agora.astimezone(automaticos.BRASILIA)
    if local.hour < automaticos.HORA_DE_MONTAR:
        local = local.replace(hour=automaticos.HORA_DE_MONTAR, minute=5)
    return local.astimezone(UTC)


def bilhetes_do_dia(pasta):
    import banco
    from casos import bilhetes_automaticos as casos_automaticos
    from modelo import bilhetes_automaticos as automaticos
    from nucleo import opcoes
    agora = _agora_para_montar()
    hoje = agora.astimezone(automaticos.BRASILIA).date()
    dias = [hoje.isoformat(), (hoje + timedelta(days=1)).isoformat()]
    # Os de antes do jogo de hoje e de amanha saem, para o gerador montar de novo.
    conn = banco._abrir(opcoes.BANCO)
    with conn:
        apagar = conn.execute("SELECT dia, ordem FROM bilhetes WHERE dia IN (?, ?) "
                              "AND tipo != 'ao_vivo'", dias).fetchall()
        for tabela, coluna in (("bilhetes", "ordem"), ("bilhete_selecoes", "bilhete"),
                               ("bilhete_partes", "bilhete")):
            conn.executemany(f"DELETE FROM {tabela} WHERE dia = ? AND {coluna} = ?",
                             apagar)
    antes = {d: len(banco.bilhetes_gravados(opcoes.BANCO, d)) for d in dias}
    conn.close()
    previsoes = json.loads((pasta / "dados" / "jogos.json").read_text(encoding="utf-8"))
    novos = casos_automaticos.montar_se_for_a_hora(
        previsoes, opcoes.BANCO, agora, pasta=pasta / "sem_bilhetes_a_mao")
    lidos = [b for d in dias
             for _, b in banco.bilhetes_gravados(opcoes.BANCO, d)[antes[d]:]]
    assert json.dumps(lidos, ensure_ascii=False, sort_keys=True) == json.dumps(
        novos, ensure_ascii=False, sort_keys=True), (
            "o bilhete lido do banco nao e o que o gerador montou")
    roteiros = sum(1 for b in novos for s in b["selecoes"] if s.get("roteiro"))
    return f"{len(novos)} montados e lidos iguais ({roteiros} selecoes com roteiro)"


def arquivo_dos_bilhetes(pasta):
    from casos import bilhetes
    from nucleo import opcoes
    from saida import dados_json
    arquivo = bilhetes.montar_arquivo(opcoes.BANCO, pasta / "sem_bilhetes_a_mao")
    # O mesmo caminho do pipeline: _escrever confere o contrato antes de gravar.
    dados_json._escrever(pasta / "dados", "bilhetes.json", arquivo)
    for b in arquivo["bilhetes"]:
        esperado = {"bateu": "bateu", "nao_bateu": "caiu", "anulado": "anulado"}
        if b["situacao"] in esperado:
            assert b["estado"]["resultado"] == esperado[b["situacao"]], b["nome"]
    return f"{len(arquivo['bilhetes'])} bilhetes, banca {arquivo['banca']['atual']:.2f}"


def odd_final_dos_bilhetes(pasta):
    """
    As odds de agora como se fossem as finais (na copia, desfeito no fim): os
    bilhetes que as tem ganham a comparacao, e o arquivo segue no contrato.
    """
    import banco
    from banco.odds import FECHAMENTO, PRECOS
    from casos import bilhetes
    from nucleo import opcoes
    from saida.contrato import Bilhetes
    copia = pasta / "com_odds_finais.db"
    with (closing(sqlite3.connect(opcoes.BANCO)) as de,
          closing(sqlite3.connect(copia)) as para):
        de.backup(para)
        with para:
            para.execute("UPDATE odds_do_mercado SET " + ", ".join(
                f"{f} = {p}" for f, p in zip(FECHAMENTO, PRECOS, strict=True)))
    arquivo = Bilhetes.model_validate(
        bilhetes.montar_arquivo(copia, pasta / "sem_bilhetes_a_mao"))
    com = [b for b in arquivo.bilhetes if b.odd_final]
    finais = banco.odds_finais(copia)
    for b in com:
        assert b.odd_final and b.odd_final.com_odd == sum(
            s.odd_final is not None for s in b.selecoes), b.nome
    return f"{len(finais)} jogos com odd final, {len(com)} bilhetes comparados"


def _montar_e_apagar_um(cliente, lista):
    """O bilhete do dono pela rota de verdade: conta, guarda, aparece e some."""
    agora = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    palpites = []
    for jogo in [j for j in lista if j["utc_date"] > agora][:3]:
        grupos = cliente.get(f"/api/palpites/{jogo['fixture_id']}").json()["grupos"]
        palpites.append({"fixture_id": jogo["fixture_id"],
                         "chave": grupos[1]["opcoes"][0]["chave"]})
    if len(palpites) < 3:
        return "sem jogo para montar um bilhete"
    pedido = {"nome": "Ensaio", "palpites": palpites}
    previa = cliente.post("/api/bilhetes/previa", json=pedido).json()
    guardado = cliente.post("/api/bilhetes", json=pedido)
    assert guardado.status_code == 201, guardado.text

    def na_tela():
        return next((b for b in cliente.get("/api/bilhetes").json()["bilhetes"]
                     if b["id"] == guardado.json()["id"]), None)
    bilhete = na_tela()
    assert bilhete and bilhete["origem"] == "manual", "o bilhete nao foi para a tela"
    assert abs(bilhete["chance"] - previa["chance"]) < 1e-3
    fora = cliente.delete(f"/api/bilhetes/{bilhete['id']}")
    assert fora.status_code == 204 and na_tela() is None, "o bilhete nao foi apagado"
    return f"bilhete de {len(palpites)} palpites montado e apagado"


def servidor(pasta):
    from fastapi.testclient import TestClient

    from modelo import bilhetes_automaticos as automaticos
    from saida.contrato import AoVivo, CotacaoDaCasa
    from servidor.app import app
    # O servidor liga o registro ao ser importado: um pedido por linha e ruido.
    logging.getLogger("httpx2").setLevel(logging.WARNING)
    cliente = TestClient(app)
    conferidas = []

    def pedir(caminho):
        resposta = cliente.get(caminho)
        assert resposta.status_code == 200, f"{caminho}: {resposta.status_code}"
        conferidas.append(caminho)
        return resposta.json()

    pedir("/saude")
    for aba in ("meta", "resultados", "revisao", "desempenho", "bilhetes"):
        pedir(f"/api/{aba}")
    lista = pedir("/api/jogos")
    for jogo in lista[:5]:
        pedir(f"/api/jogos/{jogo['fixture_id']}")
    for fid in _conferidos_recentes(5):
        pedir(f"/api/jogo/{fid}")
    # O escudo pelo servidor (a foto do bilhete): sem rede aqui, so a porta -
    # endereco fora dos sites de escudo e recusado.
    fora = cliente.get("/api/escudo", params={"url": "https://exemplo.com/x.png"})
    assert fora.status_code == 400, f"/api/escudo aceitou outro site: {fora}"
    ao_vivo = pedir("/api/ao-vivo")
    _validar(AoVivo, ao_vivo)
    # Todo bilhete de ontem e de hoje tem o estado de agora (01/10/2026).
    hoje = datetime.now(UTC).astimezone(automaticos.BRASILIA).date()
    desde = (hoje - timedelta(days=1)).isoformat()
    arquivo = json.loads((pasta / "dados" / "bilhetes.json")
                         .read_text(encoding="utf-8"))
    recentes = {b["id"] for b in arquivo["bilhetes"] if b["dia"] >= desde}
    faltando = recentes - set(ao_vivo.get("bilhetes") or {})
    assert not faltando, f"{len(faltando)} bilhetes recentes sem estado no ao vivo"
    # A cotacao da casa: os que aguardam (ou o mais novo, se nenhum aguarda).
    abertos = [b for b in arquivo["bilhetes"] if b["situacao"] == "aguardando"]
    comparaveis = 0
    for b in abertos or arquivo["bilhetes"][:1]:
        comparado = pedir(f"/api/cotacao/{b['id']}?cotacao=1.85")
        _validar(CotacaoDaCasa, comparado)
        comparaveis += comparado["comparavel"]
    feito = _montar_e_apagar_um(cliente, lista)
    return (f"{len(conferidas)} pedidos, {feito}, "
            f"{len(recentes)} bilhetes recentes com estado, "
            f"{comparaveis} comparaveis com a casa")


def vigia(pasta):
    from ferramentas import vigia as o_vigia
    achados = o_vigia.conferir(pasta, datetime.now(UTC), tem_backup=True)
    contagem = {}
    for a in achados:
        contagem[a.nivel] = contagem.get(a.nivel, 0) + 1
    for a in achados:
        if a.nivel != o_vigia.OK:
            print(f"      {o_vigia.ICONE[a.nivel]} {a.titulo}")
    return ", ".join(f"{n} {nivel}" for nivel, n in sorted(contagem.items()))


def identidade_do_jogo(_pasta):
    """
    O mesmo jogo em varias fontes (casos/identidade.py) sobre as previsoes de
    verdade: junta, grava e junta de novo sem mudar nada (idempotente), sem
    internet e sem resultados novos.
    """
    import banco
    from casos import identidade
    from nucleo import opcoes

    def tabela():
        conn = banco._abrir(opcoes.BANCO)
        try:
            return conn.execute(
                "SELECT fonte, id_na_fonte, jogo_id, gols_casa, gols_fora "
                "FROM jogos_fontes ORDER BY fonte, id_na_fonte").fetchall()
        finally:
            conn.close()

    _, resumo = identidade.unificar(opcoes.BANCO, [])
    primeira = tabela()
    _, resumo = identidade.unificar(opcoes.BANCO, [])
    assert tabela() == primeira, "juntar duas vezes mudou a tabela"
    jogos = {}
    for fonte, _id, jogo, _gc, _gf in primeira:
        jogos.setdefault(jogo, set()).add(fonte)
    ligados = sum(len(f) > 1 for f in jogos.values())
    por_fonte: dict = {}
    for fonte, *_ in primeira:
        por_fonte[fonte] = por_fonte.get(fonte, 0) + 1
    return (f"{len(primeira)} observacoes ({por_fonte}), {len(jogos)} jogos, "
            f"{ligados} em mais de uma fonte, {len(resumo['de_outra_fonte'])} "
            f"previsoes abertas com placar de outra fonte")


def odds_do_mercado(pasta):
    """
    Os proximos jogos do jogos.json com odds inventadas a partir da propria
    previsao: guarda, le do banco e refaz a comparacao, que tem de devolver as
    chances de onde as odds sairam.
    """
    import banco
    from modelo import mercado
    from nucleo import opcoes
    from nucleo.poisson import chance_de_passar
    # Sem os favoritos quase certos: a odd inventada deles cairia abaixo de 1.
    amanha = (datetime.now(UTC) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
    jogos = [{**j, "utc_date": amanha} for j in json.loads(
        (pasta / "dados" / "jogos.json").read_text(encoding="utf-8"))
        if max(j["home_win"], j["away_win"], j["over_2_5"], j["under_2_5"],
               j["over_1_5"], j["under_3_5"]) < 0.9]
    chances = {"casa": "home_win", "empate": "draw", "fora": "away_win",
               "mais_2_5": "over_2_5"}
    medias = {}
    for n, j in enumerate(jogos):
        gols = mercado.gols_esperados(*(j[c] for c in chances.values()))
        casa, empate, fora, mais = mercado.chances_da_grade(*gols)
        precos = {"casa": casa, "empate": empate, "fora": fora, "mais_2_5": mais,
                  "menos_2_5": 1 - mais}
        for nome, linha in mercado.LINHAS_DE_FORA.items():
            passa = chance_de_passar(sum(gols), linha)
            precos |= {f"mais_{nome}": passa, f"menos_{nome}": 1 - passa}
        medias[n] = {"casas": 10, "abertura": {}, "fechamento": {},
                     "atual": {k: 1 / (p * 1.05) for k, p in precos.items()}}
    ids = {j["fixture_id"]: n for n, j in enumerate(jogos)}
    banco.guardar_odds(opcoes.BANCO, jogos, medias, ids)
    guardadas = banco.odds_dos_proximos(opcoes.BANCO)
    for j in jogos:
        n = ids[j["fixture_id"]]
        comparado = mercado.comparar(guardadas[j["fixture_id"]],
                                     (j["lambda_home"], j["lambda_away"]))
        assert comparado, f"sem comparacao: {j['home']} x {j['away']}"
        esperado = 1 / medias[n]["atual"]["casa"] / 1.05
        assert abs(comparado["home_win"] - esperado) < 1e-6, j["home"]
        assert all(mercado.tem_odd(comparado, c)
                   for c in ("over_1_5", "under_3_5")), j["home"]
    return f"{len(jogos)} jogos com odds guardadas, lidas e comparadas"


# O vigia primeiro: ele julga a producao como esta, e bilhetes_do_dia apaga
# e remonta os de hoje na copia (de noite, sem jogo a montar, ele via "os
# bilhetes do dia nao sairam").
ETAPAS = [banco_em_dia, identidade_do_jogo, vigia, leituras, abas_no_contrato,
          odds_do_mercado, bilhetes_do_dia, arquivo_dos_bilhetes,
          odd_final_dos_bilhetes, servidor]


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    pasta = _preparar(Path(argv[1]).resolve())
    falhas = 0
    print(f"Ensaio com os dados de producao (copia em {pasta})")
    for etapa in ETAPAS:
        try:
            print(f"  ok    {etapa.__name__}: {etapa(pasta)}")
        except Exception:
            falhas += 1
            print(f"  FALHOU {etapa.__name__}:")
            erro = traceback.format_exc().strip()
            print("        " + erro.replace("\n", "\n        "))
    print(f"\n{len(ETAPAS) - falhas} de {len(ETAPAS)} etapas ok")
    return 1 if falhas else 0


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv))
