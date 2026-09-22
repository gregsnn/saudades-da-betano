"""
A planilha: escrever as abas e deixa-las legiveis.

Tudo que toca openpyxl esta aqui. As abas visuais - Painel_Time, Mando,
Graficos, Confronto - sao montadas em `paineis_do_excel.py`; este arquivo
cuida das abas de dados e da formatacao.

A planilha e o produto mais antigo do projeto e continua sendo o lugar onde
da para olhar numero a numero. O painel HTML responde "o que apostar hoje";
a planilha responde "por que".
"""

from datetime import datetime

import pandas as pd
from openpyxl import load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from modelo import modelo_de_gols as previsao
from nucleo import opcoes
from saida import paineis_do_excel

# --------------------------------------------------------------------------


def _formatar(caminho):
    """
    Formata as abas de dados e monta os paineis visuais.

    Sem isto a planilha abre com colunas de largura padrao e numeros com
    quinze casas decimais - tecnicamente correta e ilegivel.
    """
    wb = load_workbook(caminho)

    for ws in wb.worksheets:
        if ws.max_row < 1:
            continue

        headers = [c.value for c in ws[1]]

        # Congela o cabecalho e as colunas de identificacao.
        freeze_col = 1
        for name in ("team", "league"):
            if name in headers:
                freeze_col = max(freeze_col, headers.index(name) + 2)
        ws.freeze_panes = f"{get_column_letter(freeze_col)}2"
        ws.auto_filter.ref = ws.dimensions

        for cell in ws[1]:
            cell.font = Font(bold=True, name="Arial")
            cell.fill = PatternFill("solid", fgColor="D9EAF7")
            cell.alignment = Alignment(horizontal="center", vertical="center")

        for idx, header in enumerate(headers, start=1):
            letter = get_column_letter(idx)

            if isinstance(header, str) and header.endswith("_pct"):
                fmt = "0.0%"          # valores guardados como fracao
            elif isinstance(header, str) and header.endswith("_strength"):
                fmt = "0.00"
            else:
                fmt = "0.00"

            # A largura se resolve com as primeiras linhas, mas o formato
            # precisa ir em todas: sem isso, da linha 301 em diante o
            # percentual aparece como 0,60 em vez de 60,0%.
            width = len(str(header)) if header is not None else 0
            for r, (cell,) in enumerate(
                ws.iter_rows(min_col=idx, max_col=idx), start=1
            ):
                v = cell.value
                if r <= 300 and v is not None:
                    width = max(width, len(str(v)))
                if r > 1 and isinstance(v, float):
                    cell.number_format = fmt

            ws.column_dimensions[letter].width = min(width + 2, 30)

    # Abas Confronto, Painel_Time e Graficos, montadas sobre a aba Times.
    paineis_do_excel.build(wb)

    wb.save(caminho)


COLUNAS_DE_IDENTIFICACAO = ["league", "country", "season", "team", "games"]
# Identificadores internos: servem para juntar tabelas, nao para ler.
COLUNAS_ESCONDIDAS = {"league_id", "team_id"}


def _com_identificacao_na_frente(df, primeiras=COLUNAS_DE_IDENTIFICACAO):
    """Liga, país, time e jogos primeiro; o resto na ordem em que veio."""
    colunas = [c for c in primeiras if c in df.columns]
    colunas += [
        c for c in df.columns
        if c not in colunas and c not in COLUNAS_ESCONDIDAS
    ]
    return df[colunas]


def escrever(teams, fixture_rows, arbitros, quantas_ligas, requisicoes):
    """
    Monta a planilha inteira: recortes, README e formatacao.

    Cada aba e um recorte diferente da mesma tabela de times - os melhores
    ataques, as defesas mais batidas, o ranking por gols, o desempenho
    separado por mando. Sao todos ordenacoes da mesma base; nenhum deles
    recalcula nada.
    """

    top_attack = teams.sort_values(
        ["attack_score", "gf_per_game"], ascending=False
    ).reset_index(drop=True)

    top_vulnerable = teams.sort_values(
        ["vulnerability_score", "ga_per_game"], ascending=False
    ).reset_index(drop=True)

    goal_rank = teams.sort_values(
        ["goal_environment_score", "over_2_5_pct"], ascending=False
    ).reset_index(drop=True)

    split_cols = [
        "league", "country", "season", "team",
        "home_games", "home_gf_per_game", "home_ga_per_game",
        "home_over_2_5_pct", "home_btts_pct",
        "home_attack_strength", "home_defense_strength",
        "away_games", "away_gf_per_game", "away_ga_per_game",
        "away_over_2_5_pct", "away_btts_pct",
        "away_attack_strength", "away_defense_strength",
    ]
    split = teams[[c for c in split_cols if c in teams.columns]].sort_values(
        ["league", "team"]
    )

    league_rank = (
        teams.groupby(["league", "country", "season"], as_index=False)
        .agg(
            teams=("team", "count"),
            goals_per_game=("league_goals_per_game", "first"),
            over_1_5_pct=("over_1_5_pct", "mean"),
            over_2_5_pct=("over_2_5_pct", "mean"),
            over_3_5_pct=("over_3_5_pct", "mean"),
            btts_pct=("btts_pct", "mean"),
        )
        .sort_values("over_2_5_pct", ascending=False)
    )

    # Ficha de cada arbitro, sempre contra a media do campeonato dele.
    arbitros = previsao.referee_stats(fixture_rows)

    arbitros_df = pd.DataFrame([
        {
            "arbitro": ficha["nome"],
            "liga": ficha["liga"],
            "jogos": ficha["jogos"],
            "gols_por_jogo": ficha["gols_por_jogo"],
            "media_da_liga": ficha["media_liga"],
            "diferenca": ficha["diferenca"],
            "margem_de_erro": ficha["erro_padrao"] * previsao.SIGMAS,
            "fora_do_normal": "sim" if ficha["fora_do_normal"] else "nao",
            "over_2_5_pct": ficha["over_2_5"],
            "over_2_5_da_liga_pct": ficha["over_2_5_liga"],
            "btts_pct": ficha["btts"],
        }
        for ficha in sorted(
            arbitros.values(), key=lambda f: (f["liga"], -f["diferenca"])
        )
    ])

    fixtures_df = pd.DataFrame(fixture_rows)
    fixtures_df["date"] = pd.to_datetime(
        fixtures_df["date"], utc=True, format="mixed"
    ).dt.strftime("%Y-%m-%d %H:%M")

    readme = pd.DataFrame({
        "item": [
            "Atualizacao",
            "Ligas consultadas",
            "Times no relatorio",
            "Minimo de jogos por time",
            "Minimo de jogos casa/fora",
            "Requisições usadas nesta execução",
            "",
            "attack_score",
            "vulnerability_score",
            "goal_environment_score",
            "attack_strength / defense_strength",
            "",
            "Leitura dos scores",
            "Limite importante",
        ],
        "valor": [
            datetime.now().astimezone().strftime("%Y-%m-%d %H:%M:%S %z"),
            quantas_ligas,
            len(teams),
            opcoes.JOGOS_MINIMOS,
            opcoes.JOGOS_MINIMOS_POR_MANDO,
            requisicoes,
            "",
            "GF/jogo, forma recente e % de jogos em que marcou.",
            "GA/jogo, forma recente e % de jogos em que sofreu.",
            "Media de gols, O1.5, O2.5, O3.5 e BTTS dos jogos do time.",
            "Razao sobre a media da propria liga. 1.00 = media, 1.30 = 30% acima.",
            "",
            "Escala 0-100 normalizada DENTRO de cada liga. Comparar times de "
            "ligas diferentes so faz sentido pelas colunas *_strength.",
            "Sao indices descritivos do passado. Nao sao probabilidades e nao "
            "consideram odds, margem da casa, escalacoes, lesoes ou contexto.",
        ],
    })

    with pd.ExcelWriter(opcoes.PLANILHA, engine="openpyxl") as writer:
        readme.to_excel(writer, sheet_name="README", index=False)
        _com_identificacao_na_frente(teams.sort_values(["league", "attack_score"],
                                  ascending=[True, False])).to_excel(
            writer, sheet_name="Times", index=False)
        _com_identificacao_na_frente(top_attack.head(150)).to_excel(
            writer, sheet_name="Top_Ataques", index=False)
        _com_identificacao_na_frente(top_vulnerable.head(150)).to_excel(
            writer, sheet_name="Mais_Sofrem", index=False)
        _com_identificacao_na_frente(goal_rank.head(150)).to_excel(
            writer, sheet_name="Ranking_Gols", index=False)
        split.to_excel(writer, sheet_name="Casa_Fora", index=False)
        league_rank.to_excel(writer, sheet_name="Ligas", index=False)
        if not arbitros_df.empty:
            arbitros_df.to_excel(writer, sheet_name="Arbitros", index=False)
        fixtures_df.sort_values("date", ascending=False).to_excel(
            writer, sheet_name="Resultados", index=False)

    _formatar(opcoes.PLANILHA)
    print(f"\nPlanilha pronta: {opcoes.PLANILHA.resolve()}")
    print("  abas visuais: Painel_Time, Mando, Graficos e Confronto")
