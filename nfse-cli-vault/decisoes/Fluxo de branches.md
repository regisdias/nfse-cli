---
tipo: decisao
data: 2026-12-28
---
# Fluxo de branches: branch → develop → main

**Decisão do Regis, 28/12/2026.** O projeto é público e passa a ter estrutura de teste: a `develop` nasce da
`main` (na 0.6.0) e todo trabalho segue `branch → develop → main`.

- Branch de trabalho sai da `develop` (`feat/`, `fix/`, `chore/`, `docs/`).
- Entra na `develop` com `sh scripts/validar.sh` passando (testador do painel, `--juntar`; ver [[Estrutura de teste]]).
- A `main` só recebe a `develop` no corte de versão, quando o Regis pede; tag anotada e release no GitHub saem da
  `main`. Pull request de fora aponta para `develop`.
- Só documentação (`.md`, `docs/`, este vault) pode ir direto para a `develop`.

Antes (até a 0.6.0) tudo ia direto para a `main`, com uma branch por mudança.
