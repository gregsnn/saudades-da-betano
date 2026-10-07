#!/usr/bin/env bash
# A trava do push (hook PreToolUse do Claude Code, .claude/settings.json):
# antes de qualquer comando com "git push", roda as checagens do back e do
# front. Falhou uma, o push nao sai (codigo 2: o Claude Code bloqueia e mostra
# o motivo). Os outros comandos passam direto.
#
# Desde 07/10/2026: em 30/09 um push saiu com 5 testes falhando, porque o
# "pytest | tail" escondeu a falha. Aqui vale o codigo de saida de verdade.

entrada="$(cat)"
case "$entrada" in
  *"git push"*) ;;
  *) exit 0 ;;
esac

raiz="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel)}"
python="$raiz/.venv/Scripts/python.exe"
[ -x "$python" ] || python="$raiz/.venv/bin/python"
# O node pelo nvm, quando o PATH do hook nao tem.
for d in "$HOME"/.nvm/versions/node/*/bin; do
  [ -d "$d" ] && PATH="$d:$PATH"
done

falhou() {
  echo "Push barrado: $1 falhou. Rode de novo, corrija e tente o push outra vez." >&2
  echo "$2" | tail -25 >&2
  exit 2
}

cd "$raiz/back" || exit 2
saida=$("$python" -m ruff check . 2>&1) || falhou "ruff (back)" "$saida"
saida=$("$python" -m mypy 2>&1) || falhou "mypy (back)" "$saida"
camadas="$raiz/.venv/Scripts/lint-imports.exe"
[ -x "$camadas" ] || camadas="$raiz/.venv/bin/lint-imports"
saida=$("$camadas" 2>&1) || falhou "camadas (lint-imports)" "$saida"
saida=$("$python" -m pytest -q -x 2>&1) || falhou "testes do back (pytest)" "$saida"

cd "$raiz/front" || exit 2
saida=$(npx biome check src scripts e2e 2>&1) || falhou "biome (front)" "$saida"
saida=$(npx tsc -b --noEmit 2>&1) || falhou "tipos (front)" "$saida"
git checkout -- tsconfig.tsbuildinfo 2>/dev/null
saida=$(npx vitest run 2>&1) || falhou "testes do front (vitest)" "$saida"

exit 0
