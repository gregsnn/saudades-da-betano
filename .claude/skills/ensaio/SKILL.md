---
name: ensaio
description: Roda o ensaio do Futebol Gols — o código atual sobre uma cópia nova do banco e das abas de produção, sem internet. Use antes de subir mudança no back, depois de mexer em banco/bilhetes/servidor, ou quando pedirem para "testar com os dados de verdade".
---

# Ensaio com os dados de produção

1. Cópia nova do banco e das abas numa pasta temporária (o rascunho da sessão):
   `mkdir -p <pasta> && cp -r historico.db log_atualizar.txt dados <pasta>/`
   (da raiz, com a central parada ou entre duas atualizações)
2. De `back/`: `python ferramentas/ensaio.py <pasta>` (no Windows, o
   `.venv/Scripts/python.exe` da raiz; passe a pasta em formato Windows).
3. Relate as 7 etapas (banco, vigia, leituras, abas no contrato, bilhetes do
   dia, arquivo dos bilhetes, servidor). Etapa que falha é bug de código:
   investigue antes de subir. Avisos do vigia são dos dados de produção, não
   do código.
4. Coisa nova (aba, rota, arquivo, tabela) sem etapa no ensaio: acrescente
   a etapa em `back/ferramentas/ensaio.py` e a regra no vigia.
