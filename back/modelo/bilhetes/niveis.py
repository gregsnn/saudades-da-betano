"""
A escada de nomes: barbada (60%+), equilibrada (40% a 60%), zebra (15% a
40%), bingo (menos de 15%), e o selo de cada bilhete (forma e nivel).
"""

# A escada de nivel pela chance do bilhete: barbada, equilibrada, zebra,
# bingo. E a forma: simples, multipla, ao vivo. A tela recebe os dois
# prontos (modelo/bilhetes/agora.selo).
NIVEIS = ((0.60, "barbada"), (0.40, "equilibrada"), (0.15, "zebra"), (0.0, "bingo"))
FORMAS = {"simples": "simples", "segura": "múltipla", "arriscada": "múltipla",
          "ao_vivo": "ao vivo"}


def nivel_de(chance):
    """O degrau da escada: "barbada", "equilibrada", "zebra" ou "bingo"."""
    return next(n for minimo, n in NIVEIS if chance >= minimo)


def forma_de(bilhete):
    """"simples", "múltipla" ou "ao vivo"."""
    return FORMAS.get(bilhete.get("tipo")) or (
        "múltipla" if len(bilhete["selecoes"]) > 1 else "simples")


def tag_de(bilhete):
    """O selo do bilhete: "simples · equilibrada", "ao vivo · barbada"..."""
    return f"{forma_de(bilhete)} · {nivel_de(bilhete.get('chance') or 0.0)}"
