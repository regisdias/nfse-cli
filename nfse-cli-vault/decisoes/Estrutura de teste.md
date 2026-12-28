---
tipo: decisao
data: 2026-12-28
---
# Estrutura de teste: `scripts/validar.sh`

**Pedido do Regis, 28/12/2026**, junto com o [[Fluxo de branches]].

O comando de validação é `sh scripts/validar.sh` (o projeto é Python: não há `npm test`; o equivalente é este
script). Ele:

1. recusa arquivo versionado com certificado, chave privada, `config.toml` ou `.env` (projeto público);
2. roda a bateria `pytest` inteira com `PYTHONPATH=src`, sem rede e sem certificado real.

As partes principais têm teste próprio: montagem da DPS nos dois leiautes contra o XSD (`tests/test_dps.py`),
assinatura XMLDSig isolada — perfil da Sefin, adulteração, chave trocada, reformatação (`tests/test_assinatura.py`)
—, cliente HTTP da Sefin com `urlopen` simulado — método, URL, corpo compactado, mTLS, Rejeicao × FalhaComunicacao,
401/403 em HTML (`tests/test_sefin.py`) — e o fluxo de emissão com uma Sefin em memória (`tests/test_emissao.py`).

Quem roda:
- o **testador do painel**, pelo `.claude/testador.json` (`base: develop`, `validar`, `preparar`);
- o **pre-push** (`.githooks/pre-push`, ligado com `git config core.hooksPath .githooks`), que antes confere os
  fragmentos do CHANGELOG e pula a bateria quando só mudou documentação;
- o **CI** (`.github/workflows/ci.yml`, em push na `main` e na `develop` e em pull request).

Sem `.venv` no checkout, o script usa o da pasta principal; `sh scripts/validar.sh --preparar` cria um.
