# Como contribuir

Obrigado pelo interesse. É um projeto pequeno, com algumas regras firmes por lidar com certificado digital e
documento fiscal.

## Regras

1. **Nenhum dado real.** Nada de CNPJ, CPF, nome, endereço, telefone, e-mail, chave de acesso ou XML de nota de
   verdade em teste, exemplo, issue ou commit. Use os dados sintéticos de `tests/conftest.py` (CNPJ
   11.222.333/0001-81, Praça da Sé em São Paulo) e o certificado autoassinado que os testes geram.
2. **Nenhuma dependência nova no núcleo.** `src/nfse` usa só `lxml`, `cryptography` e a biblioteca padrão. O que
   for opcional entra como extra (como o `danfse`), importado só dentro da função que usa.
3. **A biblioteca não guarda estado.** Numeração, cadastro e arquivos são de quem chama (a CLI, a Lambda, o seu
   sistema). Nada de ler ou gravar em disco dentro de `src/nfse`.
4. **Os dois leiautes.** Enquanto a produção e a homologação usarem esquemas diferentes, toda DPS é testada nos
   dois (a fixture `emissao` já faz isso).
5. **Logs sem XML, sem dado do cliente e sem senha.**
6. **Mudança de regra fiscal cita a fonte:** nota técnica, anexo ou código de rejeição da Sefin.

## Ambiente

```bash
python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
.venv/bin/pytest
```

Os testes rodam sem internet e sem certificado real. Os que falam com a Sefin de homologação são marcados e só
rodam quando pedidos, com certificado configurado: `.venv/bin/pytest -m homologacao`.

## CHANGELOG: uma linha por mudança, num fragmento

Ninguém escreve direto no `CHANGELOG.md`. Cada branch cria o seu arquivo em `changelog.d/`, no mesmo commit da
mudança, e o corte da versão junta todos (duas branches escrevendo em `## [Não lançado]` davam conflito a cada
merge):

```bash
python scripts/fragmentos.py novo --tipo Corrigido   # changelog.d/<branch sem o prefixo>.md; escreva a linha nele
python scripts/fragmentos.py conferir                # o que o pre-push e o teste conferem
```

Formato e tipos em [changelog.d/README.md](changelog.d/README.md). O `tests/test_fragmentos.py` (no `pytest` e
no CI) barra linha escrita direto em `## [Não lançado]` e fragmento mal formado; o mesmo vale no `pre-push`,
ativado uma vez por clone com `git config core.hooksPath .githooks`.

## Versão nova (quem mantém)

1. Na `main` atualizada, a versão nova (SemVer) em `pyproject.toml` e em `src/nfse/__init__.py` (`__version__`).
2. `python scripts/fragmentos.py juntar <x.y.z>` cria `## [x.y.z] - AAAA-MM-DD` com os fragmentos, por tipo, e
   apaga os arquivos (`--data` muda a data). Sem fragmento, ele recusa: o que mudou precisa estar escrito antes.
3. `pytest`, commit `x.y.z: <resumo>`, tag anotada `vx.y.z` e push da `main` e da tag.
4. Release no GitHub com o texto da seção da versão: `gh release create vx.y.z --title x.y.z --notes "<seção>"`.
   O `nfse atualizar` de quem usa procura a última release.

## Pull requests

- Um assunto por PR, com teste que falha sem a mudança e o fragmento do CHANGELOG em `changelog.d/`.
- Texto, mensagens e nomes em português, como o resto do código.
- Descreva como testou. Se emitiu em homologação, diga; nunca cole o XML.
