#!/bin/sh
# Validação do nfse-cli: o que o pre-push e o testador rodam antes de a branch entrar na develop.
#
#   sh scripts/validar.sh             guarda de segredos + toda a bateria pytest (sem rede, sem certificado real)
#   sh scripts/validar.sh --preparar  cria o .venv deste checkout com as dependências de desenvolvimento
#
# Usa o .venv deste checkout ou, num worktree, o da pasta principal. PYTHONPATH=src faz os testes rodarem o código
# deste checkout, e não o instalado no .venv.
set -eu
raiz=$(git rev-parse --show-toplevel)
cd "$raiz"

if [ "${1:-}" = "--preparar" ]; then
  [ -x .venv/bin/python ] || python3 -m venv .venv
  .venv/bin/pip install -q -e '.[dev]'
  exit 0
fi

principal=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")
if [ -n "${NFSE_PYTHON:-}" ]; then py=$NFSE_PYTHON
elif [ -x .venv/bin/python ]; then py=.venv/bin/python
elif [ -x "$principal/.venv/bin/python" ]; then py=$principal/.venv/bin/python
else
  echo "validar: sem .venv; rode antes: sh scripts/validar.sh --preparar" >&2
  exit 2
fi

# Projeto público: nenhum certificado, chave ou configuração local versionada (CONTRIBUTING, regra 1)
proibidos=$(git ls-files | grep -Ei '\.(pfx|p12|pem|key)$|(^|/)config\.toml$|(^|/)\.env$' || true)
chaves=$(git grep -lE -- '-----BEGIN ([A-Z]+ )?PRIVATE KEY-----' -- . ':!scripts/validar.sh' || true)
if [ -n "$proibidos$chaves" ]; then
  echo "validar: arquivo com certificado, chave ou configuração local no repositório:" >&2
  printf "%s\n" $proibidos $chaves | sort -u >&2
  exit 1
fi

PYTHONPATH=src exec "$py" -m pytest -q -p no:cacheprovider "$@"
