# changelog.d — uma linha do CHANGELOG por mudança

Cada branch escreve a sua linha do [CHANGELOG](../CHANGELOG.md) **aqui**, num arquivo próprio, e não em
`## [Não lançado]`: duas branches escrevendo no mesmo lugar do CHANGELOG davam conflito a cada merge
(decisão do Regis, 28/12/2026, a mesma do Eternity). No corte da versão, `python scripts/fragmentos.py juntar
<x.y.z>` leva todos para a seção da versão, agrupados por tipo, e apaga os arquivos.

Criar o da branch atual: `python scripts/fragmentos.py novo [--tipo Corrigido]`. O nome do arquivo é o da
branch sem o prefixo (`fix/consulta-dps-42` vira `consulta-dps-42.md`).

```markdown
---
tipo: Corrigido
---
- Consulta da DPS: o que mudou, para quem usa, e por quê (com a nota técnica ou o código de rejeição, se for
  regra fiscal).
```

`tipo`: Adicionado, Mudado, Corrigido, Removido ou Segurança. O texto começa com `- ` e pode seguir em linhas
recuadas, como no CHANGELOG; nada de título (`##`, `###`).

A seção `## [Não lançado]` do CHANGELOG fica vazia (só o comentário que explica a regra). O teste
`tests/test_fragmentos.py` (no `pytest` e no CI) e o `pre-push` (`.githooks/pre-push`) barram linha escrita
direto lá e fragmento mal formado.
