---
tipo: Mudado
---
- CHANGELOG por fragmentos: cada mudança escreve a sua linha em `changelog.d/` (`python scripts/fragmentos.py
  novo`) em vez de editar o CHANGELOG, e o corte da versão junta tudo (`python scripts/fragmentos.py juntar
  <x.y.z>`). O teste `tests/test_fragmentos.py` e o `pre-push` barram linha escrita direto em `[Não lançado]`.
