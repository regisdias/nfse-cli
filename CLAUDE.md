# nfse-cli — regras para agentes

Biblioteca e linha de comando de emissão de NFS-e pela API da Sefin Nacional. **Repositório público**: as regras
do [CONTRIBUTING](CONTRIBUTING.md) valem para todo commit (nenhum dado real, certificado, chave ou segredo em
código, teste, fixture, commit ou issue; dados sintéticos de `tests/conftest.py` e certificado autoassinado gerado
no teste).

## Branches

`branch → develop → main` ([decisão](nfse-cli-vault/decisoes/Fluxo%20de%20branches.md)).

- Trabalho novo sai da `develop` (`feat/`, `fix/`, `chore/`, `docs/`), num worktree; nunca direto na `develop` ou
  na `main`.
- Entra na `develop` pelo testador do painel (`agentes.mjs testar nfse-cli --juntar`), com a validação passando.
- `main` só recebe a `develop` no corte de versão, com pedido do Regis; o corte segue "Versão nova" do
  CONTRIBUTING (fragmentos, tag anotada, release no GitHub).
- Commit só de documentação (`.md`, `docs/`, o vault) pode ir direto para a `develop`.

## Validação

`sh scripts/validar.sh` ([decisão](nfse-cli-vault/decisoes/Estrutura%20de%20teste.md)): guarda de segredos e a
bateria `pytest` inteira, sem rede e sem certificado real. É o comando do testador (`.claude/testador.json`), do
`pre-push` (`.githooks/pre-push`, com `git config core.hooksPath .githooks`) e do CI. Num worktree sem `.venv`, ele
usa o da pasta principal; `--preparar` cria o `.venv`. Teste da Sefin de homologação (`-m homologacao`) só à mão.

## CHANGELOG

Cada mudança escreve a sua linha num fragmento em `changelog.d/` (`python scripts/fragmentos.py novo`), nunca
direto no `CHANGELOG.md`.

## Vault

`nfse-cli-vault/`: decisões, cards (`pendentes/`) e falhas corrigidas (`bugs-fixes/`). Público como o resto: nada
de cliente, valor de nota ou dado pessoal.
