"""
Paineis visuais dentro do proprio Excel, montados sobre a aba Times.

O eixo e o mando de campo: quanto o time faz e quanto leva em casa, quanto
faz e quanto leva fora, e como isso se compara com a media da liga no mesmo
mando. As barras mostram a DIFERENCA entre os dois mandos, nao a divisao
entre eles - divisao entre numeros parecidos vira sempre meio a meio e nao
informa nada.

Painel_Time e Confronto sao formula pura: troque o time no dropdown e a
planilha se refaz sozinha, sem rodar o script de novo.
"""

from openpyxl.chart import BarChart, Reference, ScatterChart, Series
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.chart.text import RichText
from openpyxl.drawing.line import LineProperties
from openpyxl.drawing.text import (
    CharacterProperties,
    Paragraph,
    ParagraphProperties,
)
from openpyxl.formatting.rule import ColorScaleRule, FormulaRule
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import column_index_from_string, get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

# --------------------------------------------------------------------------
# Paleta
# --------------------------------------------------------------------------

BG = "0B0B0F"        # fundo da aba
CARD = "16161F"      # faixa de titulo
ROW_A = "121219"     # linha par
ROW_B = "191922"     # linha impar
TEXT = "FFFFFF"
MUTED = "8C8C9E"
GREEN = "3BD16F"     # time da esquerda
BLUE = "6161F0"      # time da direita
AMBER = "F0B23B"     # destaques neutros
RED = "E0575B"       # abaixo da media da liga
LINE = "24242F"

FONT = "Segoe UI"
BLOCK = "█"     # caractere de bloco cheio, usado como barra
BAR_LEN = 18         # blocos na barra cheia

PCT = "0.0%"
NUM = "0.00"
INT = "0"


def _fill(color):
    return PatternFill("solid", fgColor=color)


def _paint(ws, last_row, last_col, color=BG):
    """Pinta o fundo da area util: sem isso sobra o branco do Excel."""
    for r in range(1, last_row + 1):
        for c in range(1, last_col + 1):
            ws.cell(row=r, column=c).fill = _fill(color)


def _headers(ws):
    """Mapa cabecalho -> letra da coluna."""
    return {
        c.value: get_column_letter(c.column)
        for c in ws[1]
        if c.value is not None
    }


def _title(ws, cell_range, text, size=16, color=TEXT, fill=CARD):
    ws.merge_cells(cell_range)
    first = cell_range.split(":")[0]
    ws[first] = text
    ws[first].font = Font(name=FONT, size=size, bold=True, color=color)
    ws[first].alignment = Alignment(horizontal="center", vertical="center")
    for row in ws[cell_range]:
        for cell in row:
            cell.fill = _fill(fill)


# --------------------------------------------------------------------------
# Aba Confronto: dois times, barra proporcional entre eles
# --------------------------------------------------------------------------

# (rotulo, coluna na aba Times, formato)
COMPARE_ROWS = [
    ("__secao__", "Visao geral", None),
    ("Jogos disputados", "games", INT),
    ("Gols marcados / jogo", "gf_per_game", NUM),
    ("Gols sofridos / jogo", "ga_per_game", NUM),
    ("Total de gols / jogo", "total_goals_per_game", NUM),
    ("Marcou (% dos jogos)", "scored_pct", PCT),
    ("Sofreu gol (% dos jogos)", "conceded_pct", PCT),
    ("__secao__", "Mercado de gols", None),
    ("Over 1.5", "over_1_5_pct", PCT),
    ("Over 2.5", "over_2_5_pct", PCT),
    ("Over 3.5", "over_3_5_pct", PCT),
    ("Ambos marcam (BTTS)", "btts_pct", PCT),
    ("__secao__", "Forma e forca (vs. media da liga)", None),
    ("Ultimos 5: gols feitos", "last5_gf", NUM),
    ("Ultimos 5: gols sofridos", "last5_ga", NUM),
    ("Forca de ataque", "attack_strength", NUM),
    ("Forca de defesa (menor e melhor)", "defense_strength", NUM),
    ("__secao__", "Scores (0-100, dentro da liga)", None),
    ("Ataque", "attack_score", NUM),
    ("Vulnerabilidade", "vulnerability_score", NUM),
    ("Ambiente de gols", "goal_environment_score", NUM),
    ("__secao__", "Se o time da esquerda for o mandante", None),
    ("Gols marcados / jogo", ("home_gf_per_game", "away_gf_per_game"), NUM),
    ("Gols sofridos / jogo", ("home_ga_per_game", "away_ga_per_game"), NUM),
    ("Over 2.5", ("home_over_2_5_pct", "away_over_2_5_pct"), PCT),
    ("Ambos marcam (BTTS)", ("home_btts_pct", "away_btts_pct"), PCT),
]


def _lookup(col_letter, team_cell):
    """Valor do time escolhido, lido da aba Times."""
    return (
        f'IFERROR(INDEX(Times!${col_letter}:${col_letter},'
        f'MATCH({team_cell},Times!$TEAMCOL:$TEAMCOL,0)),"")'
    )


def build_confronto(wb, team_col, n_teams, default_a, default_b):
    ws = wb.create_sheet("Confronto")
    ws.sheet_properties.tabColor = GREEN
    ws.sheet_view.showGridLines = False

    cols = _headers(wb["Times"])
    widths = {"A": 2, "B": 11, "C": 22, "D": 34, "E": 22, "F": 11, "G": 2}
    for letter, w in widths.items():
        ws.column_dimensions[letter].width = w

    # Fundo bem alem da area util: com menos que isso sobra branco em volta.
    _paint(ws, 20 + len(COMPARE_ROWS), 24)

    _title(ws, "B2:F2", "COMPARATIVO DE TIMES", size=18)
    ws.row_dimensions[2].height = 34

    # Dropdowns. A lista sai da propria coluna de times.
    dv = DataValidation(
        type="list",
        formula1=f"=Times!${team_col}$2:${team_col}${n_teams + 1}",
        allow_blank=False,
    )
    ws.add_data_validation(dv)

    for cell, value, color in (("B4", default_a, GREEN), ("E4", default_b, BLUE)):
        target = "B4:C4" if cell == "B4" else "E4:F4"
        ws.merge_cells(target)
        ws[cell] = value
        ws[cell].font = Font(name=FONT, size=13, bold=True, color=color)
        ws[cell].alignment = Alignment(horizontal="center", vertical="center")
        ws[cell].fill = _fill(ROW_B)
        ws[cell].border = Border(bottom=Side(style="medium", color=color))
        dv.add(ws[cell])
    ws.row_dimensions[4].height = 26

    ws["D4"] = "x"
    ws["D4"].font = Font(name=FONT, size=13, bold=True, color=MUTED)
    ws["D4"].alignment = Alignment(horizontal="center", vertical="center")

    # Linha de contexto: liga e jogos de cada lado.
    league = cols["league"]
    games = cols["games"]
    for cell, team in (("B5", "$B$4"), ("E5", "$E$4")):
        target = "B5:C5" if cell == "B5" else "E5:F5"
        ws.merge_cells(target)
        ws[cell] = (
            f'=IFERROR(INDEX(Times!${league}:${league},'
            f"MATCH({team},Times!${team_col}:${team_col},0))"
            f'&"  -  "&INDEX(Times!${games}:${games},'
            f'MATCH({team},Times!${team_col}:${team_col},0))&" jogos","")'
        )
        ws[cell].font = Font(name=FONT, size=9, color=MUTED)
        ws[cell].alignment = Alignment(horizontal="center", vertical="center")

    ws["D6"] = (
        "As barras mostram a proporcao entre os dois times, "
        "nao a escala da liga."
    )
    ws["D6"].font = Font(name=FONT, size=8, italic=True, color=MUTED)
    ws["D6"].alignment = Alignment(horizontal="center", vertical="center")

    row = 8
    stripe = False
    for label, key, fmt in COMPARE_ROWS:
        if label == "__secao__":
            row += 1
            ws.merge_cells(f"B{row}:F{row}")
            ws[f"B{row}"] = key.upper()
            ws[f"B{row}"].font = Font(name=FONT, size=9, bold=True, color=AMBER)
            ws[f"B{row}"].alignment = Alignment(horizontal="center", vertical="center")
            for c in "BCDEF":
                ws[f"{c}{row}"].fill = _fill(CARD)
            ws.row_dimensions[row].height = 20
            row += 1
            stripe = False
            continue

        key_left, key_right = key if isinstance(key, tuple) else (key, key)
        col_left = cols.get(key_left)
        col_right = cols.get(key_right)
        if not col_left or not col_right:
            continue

        bg = ROW_B if stripe else ROW_A
        stripe = not stripe

        ws[f"B{row}"] = "=" + _lookup(col_left, "$B$4").replace(
            "TEAMCOL", team_col
        )
        ws[f"F{row}"] = "=" + _lookup(col_right, "$E$4").replace(
            "TEAMCOL", team_col
        )

        # Barra proporcional: cada lado recebe a sua fatia dos 18 blocos.
        ws[f"C{row}"] = (
            f'=IFERROR(REPT("{BLOCK}",ROUND({BAR_LEN}*$B{row}/($B{row}+$F{row}),0)),"")'
        )
        ws[f"E{row}"] = (
            f'=IFERROR(REPT("{BLOCK}",ROUND({BAR_LEN}*$F{row}/($B{row}+$F{row}),0)),"")'
        )
        ws[f"D{row}"] = label

        ws[f"B{row}"].font = Font(name=FONT, size=11, bold=True, color=TEXT)
        ws[f"B{row}"].alignment = Alignment(horizontal="left", vertical="center")
        ws[f"B{row}"].number_format = fmt

        ws[f"F{row}"].font = Font(name=FONT, size=11, bold=True, color=TEXT)
        ws[f"F{row}"].alignment = Alignment(horizontal="right", vertical="center")
        ws[f"F{row}"].number_format = fmt

        ws[f"C{row}"].font = Font(name=FONT, size=11, color=GREEN)
        ws[f"C{row}"].alignment = Alignment(horizontal="right", vertical="center")

        ws[f"E{row}"].font = Font(name=FONT, size=11, color=BLUE)
        ws[f"E{row}"].alignment = Alignment(horizontal="left", vertical="center")

        ws[f"D{row}"].font = Font(name=FONT, size=10, color=MUTED)
        ws[f"D{row}"].alignment = Alignment(horizontal="center", vertical="center")

        for c in "BCDEF":
            ws[f"{c}{row}"].fill = _fill(bg)
        ws.row_dimensions[row].height = 21
        row += 1

    return ws


# --------------------------------------------------------------------------
# Aba Painel_Time: um time contra a media da propria liga
# --------------------------------------------------------------------------

# (rotulo, coluna em casa, coluna fora, formato, menor_e_melhor)
VENUE_ROWS = [
    ("__secao__", "Volume de gols", None, None, False),
    ("Jogos disputados", "home_games", "away_games", INT, False),
    ("Gols marcados / jogo", "home_gf_per_game", "away_gf_per_game", NUM, False),
    ("Gols sofridos / jogo", "home_ga_per_game", "away_ga_per_game", NUM, True),
    ("Total de gols / jogo", "home_total_goals_per_game",
     "away_total_goals_per_game", NUM, False),
    ("__secao__", "Com que frequencia acontece", None, None, False),
    ("Marcou (% dos jogos)", "home_scored_pct", "away_scored_pct", PCT, False),
    ("Sofreu gol (% dos jogos)", "home_conceded_pct", "away_conceded_pct",
     PCT, True),
    ("Over 1.5", "home_over_1_5_pct", "away_over_1_5_pct", PCT, False),
    ("Over 2.5", "home_over_2_5_pct", "away_over_2_5_pct", PCT, False),
    ("Over 3.5", "home_over_3_5_pct", "away_over_3_5_pct", PCT, False),
    ("Ambos marcam (BTTS)", "home_btts_pct", "away_btts_pct", PCT, False),
    ("__secao__", "Forca relativa a liga (1.00 = media)", None, None, False),
    ("Forca de ataque", "home_attack_strength", "away_attack_strength",
     NUM, False),
    ("Forca de defesa (menor e melhor)", "home_defense_strength",
     "away_defense_strength", NUM, True),
]


def build_painel(wb, team_col, n_teams, default_team):
    """Um time por vez, aberto em casa x fora, com a liga como referencia."""
    ws = wb.create_sheet("Painel_Time")
    ws.sheet_properties.tabColor = GREEN
    ws.sheet_view.showGridLines = False

    cols = _headers(wb["Times"])
    widths = {"A": 2, "B": 30, "C": 11, "D": 17, "E": 17, "F": 11,
              "G": 14, "H": 14, "I": 2}
    for letter, w in widths.items():
        ws.column_dimensions[letter].width = w

    _paint(ws, 20 + len(VENUE_ROWS), 24)

    _title(ws, "B2:H2", "PERFIL DO TIME - CASA x FORA", size=18)
    ws.row_dimensions[2].height = 34

    dv = DataValidation(
        type="list",
        formula1=f"=Times!${team_col}$2:${team_col}${n_teams + 1}",
        allow_blank=False,
    )
    ws.add_data_validation(dv)

    ws.merge_cells("B4:C4")
    ws["B4"] = default_team
    ws["B4"].font = Font(name=FONT, size=14, bold=True, color=TEXT)
    ws["B4"].alignment = Alignment(horizontal="center", vertical="center")
    ws["B4"].fill = _fill(ROW_B)
    ws["B4"].border = Border(bottom=Side(style="medium", color=GREEN))
    dv.add(ws["B4"])
    ws.row_dimensions[4].height = 28

    league = cols["league"]
    games = cols["games"]
    # A liga do time escolhido: toda media da planilha sai dela.
    ws.merge_cells("D4:E4")
    ws["D4"] = (
        f'=IFERROR(INDEX(Times!${league}:${league},'
        f'MATCH($B$4,Times!${team_col}:${team_col},0)),"")'
    )
    ws["D4"].font = Font(name=FONT, size=11, color=TEXT)
    ws["D4"].alignment = Alignment(horizontal="center", vertical="center")

    ws.merge_cells("F4:H4")
    ws["F4"] = (
        f'=IFERROR(INDEX(Times!${games}:${games},'
        f'MATCH($B$4,Times!${team_col}:${team_col},0))&" jogos na temporada","")'
    )
    ws["F4"].font = Font(name=FONT, size=11, color=MUTED)
    ws["F4"].alignment = Alignment(horizontal="center", vertical="center")

    # Duas faixas de resumo: a resposta rapida antes da tabela.
    def _card(row, rotulo, prefix, color):
        ws.merge_cells(f"B{row}:H{row}")
        gf = cols[f"{prefix}_gf_per_game"]
        ga = cols[f"{prefix}_ga_per_game"]
        jogos = cols[f"{prefix}_games"]
        pick = f"MATCH($B$4,Times!${team_col}:${team_col},0)"
        ws[f"B{row}"] = (
            f'=IFERROR("{rotulo}:   "'
            f'&TEXT(INDEX(Times!${gf}:${gf},{pick}),"0.00")&" gols feitos"'
            f'&"   |   "'
            f'&TEXT(INDEX(Times!${ga}:${ga},{pick}),"0.00")&" sofridos"'
            f'&"   |   saldo "'
            f'&TEXT(INDEX(Times!${gf}:${gf},{pick})'
            f'-INDEX(Times!${ga}:${ga},{pick}),"+0.00;-0.00")'
            f'&"   |   "&INDEX(Times!${jogos}:${jogos},{pick})&" jogos","")'
        )
        ws[f"B{row}"].font = Font(name=FONT, size=12, bold=True, color=color)
        ws[f"B{row}"].alignment = Alignment(horizontal="left", vertical="center")
        for c in "BCDEFGH":
            ws[f"{c}{row}"].fill = _fill(CARD)
        ws.row_dimensions[row].height = 26

    _card(6, "EM CASA", "home", GREEN)
    _card(7, "FORA", "away", BLUE)

    headers = (
        ("B", "Indicador", MUTED),
        ("C", "Em casa", GREEN),
        ("D", "mais em casa", MUTED),
        ("E", "mais fora", MUTED),
        ("F", "Fora", BLUE),
        ("G", "Media da liga (casa)", MUTED),
        ("H", "Media da liga (fora)", MUTED),
    )
    for letter, text, color in headers:
        cell = ws[f"{letter}9"]
        cell.value = text
        cell.font = Font(name=FONT, size=9, bold=True, color=color)
        cell.alignment = Alignment(
            horizontal="left" if letter == "B" else "center", vertical="center"
        )
        cell.fill = _fill(CARD)
    ws["D9"].alignment = Alignment(horizontal="right", vertical="center")
    ws["E9"].alignment = Alignment(horizontal="left", vertical="center")
    ws.row_dimensions[9].height = 22

    row = 10
    stripe = False
    for label, key_home, key_away, fmt, lower_better in VENUE_ROWS:
        if label == "__secao__":
            row += 1
            ws.merge_cells(f"B{row}:H{row}")
            ws[f"B{row}"] = key_home.upper()
            ws[f"B{row}"].font = Font(name=FONT, size=9, bold=True, color=AMBER)
            ws[f"B{row}"].alignment = Alignment(
                horizontal="left", vertical="center"
            )
            for c in "BCDEFGH":
                ws[f"{c}{row}"].fill = _fill(CARD)
            ws.row_dimensions[row].height = 20
            row += 1
            stripe = False
            continue

        col_home = cols.get(key_home)
        col_away = cols.get(key_away)
        if not col_home or not col_away:
            continue

        bg = ROW_B if stripe else ROW_A
        stripe = not stripe
        pick = f"MATCH($B$4,Times!${team_col}:${team_col},0)"

        ws[f"B{row}"] = label
        ws[f"C{row}"] = (
            f'=IFERROR(INDEX(Times!${col_home}:${col_home},{pick}),"")'
        )
        ws[f"F{row}"] = (
            f'=IFERROR(INDEX(Times!${col_away}:${col_away},{pick}),"")'
        )
        # Barra da diferenca entre os mandos, nao da divisao entre eles: com
        # a divisao 1.71 contra 1.21 vira 5 blocos contra 4 e nao diz nada.
        # Aqui a barra cresce para o lado do mando maior, na proporcao da
        # distancia entre os dois.
        ws[f"D{row}"] = (
            f'=IFERROR(IF($C{row}>$F{row},REPT("{BLOCK}",'
            f'ROUND({BAR_LEN}*($C{row}-$F{row})/MAX($C{row},$F{row}),0)),""),"")'
        )
        ws[f"E{row}"] = (
            f'=IFERROR(IF($F{row}>$C{row},REPT("{BLOCK}",'
            f'ROUND({BAR_LEN}*($F{row}-$C{row})/MAX($C{row},$F{row}),0)),""),"")'
        )

        # Verde quando o time esta melhor que a media da liga naquele mando,
        # vermelho quando esta pior. Nas linhas de defesa a leitura inverte.
        for value_cell, avg_cell in ((f"C{row}", f"G{row}"), (f"F{row}", f"H{row}")):
            good = "<" if lower_better else ">"
            bad = ">" if lower_better else "<"
            ws.conditional_formatting.add(
                value_cell,
                FormulaRule(
                    formula=[f"AND(ISNUMBER({value_cell}),{value_cell}{good}{avg_cell})"],
                    font=Font(name=FONT, size=11, bold=True, color=GREEN),
                ),
            )
            ws.conditional_formatting.add(
                value_cell,
                FormulaRule(
                    formula=[f"AND(ISNUMBER({value_cell}),{value_cell}{bad}{avg_cell})"],
                    font=Font(name=FONT, size=11, bold=True, color=RED),
                ),
            )
        ws[f"G{row}"] = (
            f"=IFERROR(AVERAGEIF(Times!${league}:${league},$D$4,"
            f'Times!${col_home}:${col_home}),"")'
        )
        ws[f"H{row}"] = (
            f"=IFERROR(AVERAGEIF(Times!${league}:${league},$D$4,"
            f'Times!${col_away}:${col_away}),"")'
        )

        ws[f"B{row}"].font = Font(name=FONT, size=10, color=TEXT)
        ws[f"B{row}"].alignment = Alignment(horizontal="left", vertical="center")

        ws[f"C{row}"].font = Font(name=FONT, size=11, bold=True, color=TEXT)
        ws[f"F{row}"].font = Font(name=FONT, size=11, bold=True, color=TEXT)
        ws[f"D{row}"].font = Font(name=FONT, size=11, color=GREEN)
        ws[f"E{row}"].font = Font(name=FONT, size=11, color=BLUE)
        ws[f"G{row}"].font = Font(name=FONT, size=10, color=MUTED)
        ws[f"H{row}"].font = Font(name=FONT, size=10, color=MUTED)

        for letter in "CFGH":
            ws[f"{letter}{row}"].number_format = fmt
            ws[f"{letter}{row}"].alignment = Alignment(
                horizontal="center", vertical="center"
            )
        ws[f"D{row}"].alignment = Alignment(horizontal="right", vertical="center")
        ws[f"E{row}"].alignment = Alignment(horizontal="left", vertical="center")

        for c in "BCDEFGH":
            ws[f"{c}{row}"].fill = _fill(bg)
        ws.row_dimensions[row].height = 21
        row += 1

    row += 1
    ws.merge_cells(f"B{row}:H{row}")
    ws[f"B{row}"] = (
        "As duas ultimas colunas sao a media da liga no mesmo mando: e contra "
        "elas que o numero do time significa alguma coisa."
    )
    ws[f"B{row}"].font = Font(name=FONT, size=8, italic=True, color=MUTED)
    ws[f"B{row}"].alignment = Alignment(horizontal="left", vertical="center")

    return ws


# --------------------------------------------------------------------------
# Aba Mando: a liga inteira, casa e fora lado a lado
# --------------------------------------------------------------------------

MANDO_COLS = [
    # (letra, cabecalho, coluna na aba Times, formato, largura)
    ("B", "Liga", "league", None, 24),
    ("C", "Time", "team", None, 26),
    ("D", "J", "home_games", INT, 6),
    ("E", "Gols feitos", "home_gf_per_game", NUM, 11),
    ("F", "Gols sofridos", "home_ga_per_game", NUM, 12),
    ("G", "Over 2.5", "home_over_2_5_pct", PCT, 9),
    ("H", "", None, None, 2),
    ("I", "J", "away_games", INT, 6),
    ("J", "Gols feitos", "away_gf_per_game", NUM, 11),
    ("K", "Gols sofridos", "away_ga_per_game", NUM, 12),
    ("L", "Over 2.5", "away_over_2_5_pct", PCT, 9),
    ("M", "Feitos", None, NUM, 10),
    ("N", "Sofridos", None, NUM, 10),
]


def build_mando(wb):
    """Tabela unica para varrer a liga: quem produz fora, quem so joga em casa."""
    times = wb["Times"]
    cols = _headers(times)
    needed = [c[2] for c in MANDO_COLS if c[2]]
    if any(key not in cols for key in needed):
        return None

    ws = wb.create_sheet("Mando")
    ws.sheet_properties.tabColor = AMBER
    ws.sheet_view.showGridLines = False

    n_rows = times.max_row - 1
    _paint(ws, n_rows + 12, 20)

    for letter, _, _, _, width in MANDO_COLS:
        ws.column_dimensions[letter].width = width

    _title(ws, "B2:N2", "CASA x FORA - TODOS OS TIMES", size=18)
    ws.row_dimensions[2].height = 34

    for span, text, color in (
        ("D4:G4", "EM CASA", GREEN),
        ("I4:L4", "FORA", BLUE),
        ("M4:N4", "CASA - FORA", AMBER),
    ):
        ws.merge_cells(span)
        first = span.split(":")[0]
        ws[first] = text
        ws[first].font = Font(name=FONT, size=10, bold=True, color=color)
        ws[first].alignment = Alignment(horizontal="center", vertical="center")
        for row in ws[span]:
            for cell in row:
                cell.fill = _fill(CARD)
    ws.row_dimensions[4].height = 20

    for letter, header, _, _, _ in MANDO_COLS:
        cell = ws[f"{letter}5"]
        cell.value = header
        cell.font = Font(name=FONT, size=9, bold=True, color=MUTED)
        cell.alignment = Alignment(
            horizontal="left" if letter in "BC" else "center",
            vertical="center",
        )
        cell.fill = _fill(CARD)
        cell.border = Border(bottom=Side(style="thin", color=LINE))
    ws.row_dimensions[5].height = 20

    first_data = 6
    for i, src in enumerate(range(2, times.max_row + 1)):
        row = first_data + i
        bg = ROW_B if i % 2 else ROW_A

        for letter, _, key, fmt, _ in MANDO_COLS:
            cell = ws[f"{letter}{row}"]
            if key:
                cell.value = times[f"{cols[key]}{src}"].value
            cell.fill = _fill(bg)
            cell.font = Font(
                name=FONT, size=10,
                color=TEXT if letter in "BC" else TEXT,
                bold=letter == "C",
            )
            cell.alignment = Alignment(
                horizontal="left" if letter in "BC" else "center",
                vertical="center",
            )
            if fmt:
                cell.number_format = fmt

        # Diferenca de mando: o numero que responde "ele cai fora de casa?"
        ws[f"M{row}"] = f"=IFERROR(E{row}-J{row},\"\")"
        ws[f"N{row}"] = f"=IFERROR(F{row}-K{row},\"\")"
        for letter in "MN":
            ws[f"{letter}{row}"].number_format = "+0.00;-0.00;0.00"

        ws.row_dimensions[row].height = 19

    last = first_data + n_rows - 1
    ws.auto_filter.ref = f"B5:N{last}"
    ws.freeze_panes = "D6"

    # Escala de cor: verde onde e bom, vermelho onde e ruim. Gols sofridos
    # e diferenca de gols sofridos invertem a escala.
    good, bad = "1E5C36", "6B2230"
    scales = [
        ("E", good, bad),
        ("J", good, bad),
        ("F", bad, good),
        ("K", bad, good),
        ("M", good, bad),
        ("N", bad, good),
    ]
    for letter, high, low in scales:
        ws.conditional_formatting.add(
            f"{letter}{first_data}:{letter}{last}",
            ColorScaleRule(
                start_type="min", start_color=low,
                mid_type="percentile", mid_value=50, mid_color=ROW_B,
                end_type="max", end_color=high,
            ),
        )

    note = last + 2
    ws.merge_cells(f"B{note}:N{note}")
    ws[f"B{note}"] = (
        "As duas ultimas colunas sao casa menos fora. Verde em 'Feitos' = "
        "produz mais em casa. Verde em 'Sofridos' = leva mais gol fora. "
        "Use o filtro do cabecalho para ordenar."
    )
    ws[f"B{note}"].font = Font(name=FONT, size=8, italic=True, color=MUTED)
    ws[f"B{note}"].alignment = Alignment(horizontal="left", vertical="center")

    return ws


# --------------------------------------------------------------------------
# Aba Graficos
# --------------------------------------------------------------------------


def _dark_chart(chart, title):
    """Grafico legivel sobre fundo escuro: sem isso o texto sai preto."""
    white = CharacterProperties(solidFill=TEXT, sz=900, latin=None)
    text = RichText(
        p=[Paragraph(pPr=ParagraphProperties(defRPr=white), endParaRPr=white)]
    )

    chart.title = title
    chart.graphical_properties = GraphicalProperties(solidFill=CARD)
    chart.plot_area.graphicalProperties = GraphicalProperties(solidFill=BG)
    chart.style = 2

    for axis in (chart.x_axis, chart.y_axis):
        axis.txPr = text
        axis.majorGridlines = None
        axis.graphicalProperties = GraphicalProperties(
            ln=LineProperties(solidFill=LINE)
        )

    chart.title.tx.rich.p[0].pPr = ParagraphProperties(
        defRPr=CharacterProperties(solidFill=TEXT, sz=1200, b=True)
    )
    return chart


def _league_blocks(ws, league_col):
    """Faixas de linhas de cada liga na aba Times (ela ja vem agrupada)."""
    blocks = []
    current, start = None, None
    for row in range(2, ws.max_row + 1):
        value = ws[f"{league_col}{row}"].value
        if value != current:
            if current is not None:
                blocks.append((current, start, row - 1))
            current, start = value, row
    if current is not None:
        blocks.append((current, start, ws.max_row))
    return blocks


def build_graficos(wb):
    ws = wb.create_sheet("Graficos")
    ws.sheet_properties.tabColor = AMBER
    ws.sheet_view.showGridLines = False
    _paint(ws, 106, 20)

    _title(ws, "B2:P2", "VISAO GERAL DA TEMPORADA", size=18)
    ws.row_dimensions[2].height = 34

    times = wb["Times"]
    cols = _headers(times)

    # 1 - Ambiente de gols: os 15 primeiros do ranking.
    rank = wb["Ranking_Gols"]
    rank_cols = _headers(rank)
    last = min(rank.max_row, 16)
    chart = BarChart()
    chart.type = "bar"
    chart.height, chart.width = 11, 17
    data = Reference(
        rank,
        min_col=column_index_from_string(rank_cols["goal_environment_score"]),
        min_row=1,
        max_row=last,
    )
    cats = Reference(
        rank,
        min_col=column_index_from_string(rank_cols["team"]),
        min_row=2,
        max_row=last,
    )
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(cats)
    chart.legend = None
    _dark_chart(chart, "Ambiente de gols - top 15")
    _series_color(chart, 0, GREEN)
    ws.add_chart(chart, "B4")

    # 2 - Media de gols por liga.
    ligas = wb["Ligas"]
    liga_cols = _headers(ligas)
    chart2 = BarChart()
    chart2.type = "col"
    chart2.height, chart2.width = 11, 17
    data2 = Reference(
        ligas,
        min_col=column_index_from_string(liga_cols["goals_per_game"]),
        min_row=1,
        max_row=ligas.max_row,
    )
    cats2 = Reference(
        ligas,
        min_col=column_index_from_string(liga_cols["league"]),
        min_row=2,
        max_row=ligas.max_row,
    )
    chart2.add_data(data2, titles_from_data=True)
    chart2.set_categories(cats2)
    chart2.legend = None
    _dark_chart(chart2, "Gols por partida - media da liga")
    _series_color(chart2, 0, AMBER)
    ws.add_chart(chart2, "L4")

    # 3 - Gols marcados: em casa contra fora de casa.
    chart3 = _scatter(
        times, cols, "home_gf_per_game", "away_gf_per_game",
        "Gols marcados: em casa x fora",
        "Gols marcados por jogo em casa",
        "Gols marcados por jogo fora",
    )
    ws.add_chart(chart3, "B27")

    ws["B50"] = (
        "Quanto mais a direita, mais o time produz em casa; quanto mais acima, "
        "mais produz fora. Quem fica embaixo e a direita depende do mando."
    )
    ws["B50"].font = Font(name=FONT, size=9, italic=True, color=MUTED)

    # 4 - Gols sofridos: em casa contra fora de casa.
    chart4 = _scatter(
        times, cols, "home_ga_per_game", "away_ga_per_game",
        "Gols sofridos: em casa x fora",
        "Gols sofridos por jogo em casa",
        "Gols sofridos por jogo fora",
    )
    ws.add_chart(chart4, "B53")

    ws["B76"] = (
        "Aqui o canto de baixo a esquerda e o bom: defesa solida nos dois "
        "mandos. Canto de cima a direita costuma ser jogo de over."
    )
    ws["B76"].font = Font(name=FONT, size=9, italic=True, color=MUTED)

    # 5 - Ataque x defesa geral, uma serie por liga.
    chart5 = _scatter(
        times, cols, "attack_strength", "defense_strength",
        "Ataque x defesa - cada ponto e um time",
        "Forca de ataque (maior = melhor)",
        "Forca de defesa (menor = melhor)",
    )
    ws.add_chart(chart5, "B79")

    ws["B102"] = (
        "Canto inferior direito: ataque forte e defesa solida. "
        "Canto superior direito: time de jogo aberto, o perfil que costuma "
        "puxar o over."
    )
    ws["B102"].font = Font(name=FONT, size=9, italic=True, color=MUTED)

    return ws


def _scatter(times, cols, x_key, y_key, title, x_title, y_title):
    """Dispersao com uma serie por liga, para as cores separarem os grupos."""
    chart = ScatterChart()
    chart.height, chart.width = 12, 34
    chart.x_axis.title = x_title
    chart.y_axis.title = y_title
    x_col = column_index_from_string(cols[x_key])
    y_col = column_index_from_string(cols[y_key])
    palette = [GREEN, BLUE, AMBER, "E0575B", "4FD1C5", "B583F0"]

    for i, (league, start, end) in enumerate(
        _league_blocks(times, cols["league"])
    ):
        xs = Reference(times, min_col=x_col, min_row=start, max_row=end)
        ys = Reference(times, min_col=y_col, min_row=start, max_row=end)
        color = palette[i % len(palette)]
        serie = Series(ys, xs, title=str(league))
        serie.marker.symbol = "circle"
        serie.marker.size = 7
        serie.marker.graphicalProperties = GraphicalProperties(
            solidFill=color, ln=LineProperties(solidFill=color)
        )
        # Sem isto o Excel liga os pontos e o grafico vira um rabisco.
        serie.graphicalProperties = GraphicalProperties(
            ln=LineProperties(noFill=True)
        )
        chart.series.append(serie)

    _dark_chart(chart, title)
    chart.x_axis.delete = False
    chart.y_axis.delete = False
    return chart


def _series_color(chart, index, color):
    chart.series[index].graphicalProperties = GraphicalProperties(
        solidFill=color, ln=LineProperties(solidFill=color)
    )


# --------------------------------------------------------------------------
# Montagem
# --------------------------------------------------------------------------


def build(wb):
    """Cria as abas visuais e coloca-as na frente das abas de dados."""
    if "Times" not in wb.sheetnames:
        return

    times = wb["Times"]
    cols = _headers(times)
    team_col = cols.get("team")
    if not team_col or times.max_row < 2:
        return

    n_teams = times.max_row - 1
    names = [times[f"{team_col}{r}"].value for r in range(2, times.max_row + 1)]

    # Abre no time com mais jogos: o recorte casa/fora ali ja diz alguma coisa.
    games_col = cols.get("games")
    if games_col:
        default_a = max(
            range(2, times.max_row + 1),
            key=lambda r: times[f"{games_col}{r}"].value or 0,
        )
        default_a = times[f"{team_col}{default_a}"].value
    else:
        default_a = names[0]
    # O segundo padrao sai da mesma liga, senao o confronto abre sem sentido.
    league_col = cols["league"]
    first_league = times[f"{league_col}2"].value
    default_b = next(
        (
            times[f"{team_col}{r}"].value
            for r in range(3, times.max_row + 1)
            if times[f"{league_col}{r}"].value == first_league
        ),
        names[-1],
    )

    for name in ("Confronto", "Painel_Time", "Mando", "Graficos"):
        if name in wb.sheetnames:
            del wb[name]

    build_painel(wb, team_col, n_teams, default_a)
    build_mando(wb)
    build_graficos(wb)
    build_confronto(wb, team_col, n_teams, default_a, default_b)

    order = ["README", "Painel_Time", "Mando", "Graficos", "Confronto"]
    front = [wb[n] for n in order if n in wb.sheetnames]
    wb._sheets = front + [s for s in wb._sheets if s not in front]
