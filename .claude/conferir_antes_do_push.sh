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

# Segredo nao entra no Git (07/10/2026): as linhas novas dos commits que vao
# subir, e o .env, nunca. Chaves e tokens moram nos secrets do GitHub, no
# Render e no cron-job.org.
cd "$raiz" || exit 2
base=$(git rev-parse --verify -q '@{u}' 2>/dev/null || echo origin/master)
if git diff --name-only "$base"...HEAD 2>/dev/null | grep -E -q '(^|/)\.env$'; then
  falhou "a busca por segredos" "Um arquivo .env esta nos commits que iam subir."
fi
suspeitas=$(git diff "$base"...HEAD 2>/dev/null | grep -E '^\+[^+]' | grep -E -i \
  'ghp_[A-Za-z0-9]{20,}|gho_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-ant-[A-Za-z0-9_-]{20,}|sk-[A-Za-z0-9]{32,}|AKIA[0-9A-Z]{16}|-----BEGIN [A-Z ]*PRIVATE KEY|discord(app)?\.com/api/webhooks/[0-9]+/|(API_KEY|TOKEN|SENHA|SECRET|PASSWORD)[A-Z_]*["'"'"']?[[:space:]]*[:=][[:space:]]*["'"'"']?[A-Za-z0-9_-]{16,}')
if [ -n "$suspeitas" ]; then
  falhou "a busca por segredos" "Linhas com cara de chave ou token (nao mostradas por inteiro):
$(echo "$suspeitas" | cut -c1-40 | sed 's/$/.../')"
fi

# Rotinas na nuvem (08/10/2026, ajustado 12/10): so gravam texto (.md) no ramo
# `relatorios` e o ambiente delas nao tem o .venv. So pula com as DUAS
# condicoes: sem .venv e um unico `git push` com destino exatamente
# `relatorios` (seguido de espaco, aspas, & ; | \ ou fim do comando). Os
# arquivos nao se conferem aqui: o hook roda ANTES do comando inteiro (que faz
# o commit numa worktree propria) e enxerga o HEAD do master; foi isso que
# barrou o relatorio de 12/10. A busca por segredos, acima, vale para todo push.
if [ ! -x "$python" ] \
   && [ "$(echo "$entrada" | grep -o 'git push' | wc -l)" -eq 1 ] \
   && echo "$entrada" | grep -E -q 'git push( +-[-a-z]+)* +origin +((HEAD|relatorios):)?(refs/heads/)?relatorios( |"|&|;|\||\\|$)'; then
  exit 0
fi

cd "$raiz/back" || exit 2
saida=$("$python" -m ruff check . 2>&1) || falhou "ruff (back)" "$saida"
saida=$("$python" -m mypy 2>&1) || falhou "mypy (back)" "$saida"
camadas="$raiz/.venv/Scripts/lint-imports.exe"
[ -x "$camadas" ] || camadas="$raiz/.venv/bin/lint-imports"
saida=$("$camadas" 2>&1) || falhou "camadas (lint-imports)" "$saida"
saida=$("$python" -m vulture 2>&1) || falhou "codigo sem uso (vulture)" "$saida"
saida=$("$python" -m pytest -q -x 2>&1) || falhou "testes do back (pytest)" "$saida"

cd "$raiz/front" || exit 2
saida=$(npx biome check src scripts e2e 2>&1) || falhou "biome (front)" "$saida"
saida=$(npm run orfaos 2>&1) || falhou "codigo ou CSS sem uso (knip)" "$saida"
saida=$(npm run limites 2>&1) || falhou "tamanho de arquivo ou duplicacao" "$saida"
saida=$(npx tsc -b --noEmit 2>&1) || falhou "tipos (front)" "$saida"
git checkout -- tsconfig.tsbuildinfo 2>/dev/null
saida=$(npx vitest run 2>&1) || falhou "testes do front (vitest)" "$saida"

# Mexeu na tela: o Lighthouse tambem (07/10/2026 - o tema claro subiu com
# contraste abaixo de 4,5 e so a CI pegou). Uns 2 minutos a mais.
if git diff --name-only "$base"...HEAD 2>/dev/null | grep -E -q '^front/(src/|index\.html)'; then
  saida=$(npm run build 2>&1) || falhou "build do front" "$saida"
  saida=$(npm run lighthouse 2>&1) || falhou "Lighthouse (front)" "$saida"
fi

exit 0
