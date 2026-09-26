r"""
Grava o contrato dos dados (saida/contrato.py) como JSON Schema para a tela,
em painel/src/api/contrato.schema.json. De la o `npm run contrato` gera os
tipos TypeScript (painel/src/api/contrato.ts).

Mudou algum modelo em saida/contrato.py? Rode os dois:
    .venv\Scripts\python.exe ferramentas\contrato.py
    cd painel && npm run contrato

Com --conferir, so confere se o arquivo gravado esta em dia (e o que o
GitHub roda a cada envio) e sai com erro se nao estiver.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pydantic.json_schema import models_json_schema

from saida.contrato import PARA_A_TELA

RAIZ = Path(__file__).resolve().parent.parent
DESTINO = RAIZ / "painel" / "src" / "api" / "contrato.schema.json"


def _limpar(no, e_modelo=False):
    """
    Duas limpezas para o gerador de TypeScript (json-schema-to-typescript):

      * sem "title" nos campos (so nos modelos): com ele, cada campo vira um
        tipo com nome proprio (Placar1, Jogos3...);
      * par de numeros (tuple[int, int]) em "items" + tamanho fixo: o
        "prefixItems" do pydantic vira [unknown, unknown] do outro lado.
    """
    if isinstance(no, list):
        return [_limpar(x) for x in no]
    if not isinstance(no, dict):
        return no
    no = dict(no)
    if not e_modelo:
        no.pop("title", None)
    if "prefixItems" in no:
        itens = no.pop("prefixItems")
        no.update(items=itens[0], minItems=len(itens), maxItems=len(itens))
    for chave, valor in list(no.items()):
        if chave == "properties":
            no[chave] = {nome: _limpar(campo) for nome, campo in valor.items()}
        elif chave == "$defs":
            no[chave] = {nome: _limpar(d, e_modelo=True) for nome, d in valor.items()}
        else:
            no[chave] = _limpar(valor)
    return no


def esquema():
    """Um esquema so, com um campo por tipo da tela e as definicoes em $defs."""
    referencias, raiz = models_json_schema(
        [(modelo, "validation") for modelo in PARA_A_TELA],
        ref_template="#/$defs/{model}",
    )
    return {
        "title": "Contrato",
        "description": (
            "Gerado por ferramentas/contrato.py a partir de saida/contrato.py. "
            "Nao edite."
        ),
        "type": "object",
        "properties": {
            modelo.__name__: referencias[(modelo, "validation")]
            for modelo in PARA_A_TELA
        },
        "required": [modelo.__name__ for modelo in PARA_A_TELA],
        "additionalProperties": False,
        "$defs": _limpar({"$defs": raiz["$defs"]})["$defs"],
    }


def texto():
    return json.dumps(esquema(), ensure_ascii=False, indent=2, sort_keys=True) + "\n"


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    novo = texto()
    if "--conferir" in argv:
        atual = DESTINO.read_text(encoding="utf-8") if DESTINO.exists() else ""
        if atual != novo:
            print(
                "painel/src/api/contrato.schema.json esta desatualizado: rode "
                "ferramentas/contrato.py e, em painel/, npm run contrato."
            )
            return 1
        print("contrato em dia")
        return 0
    DESTINO.write_text(novo, encoding="utf-8")
    print(f"gravado: {DESTINO}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
