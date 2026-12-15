# Como a emissão funciona

O que a biblioteca faz entre receber os dados e devolver a nota, e os erros da API que já custaram uma tarde cada.

## Passo a passo

1. Monta a DPS e assina o `infDPS` (RSA-SHA256, C14N 1.0 inclusiva, enveloped, `<Signature>` sem prefixo).
2. Confere a assinatura e o XSD sobre os **bytes finais**, antes de qualquer envio.
3. Consulta `GET /dps/{id}`: se a DPS já virou nota (envio anterior que deu timeout), baixa a nota existente
   em vez de reenviar.
4. Envia `POST /nfse` com `{"dpsXmlGZipB64": ...}` e devolve chave de acesso, número e XML da NFS-e.

Erros da Sefin (`E0xxx`) viram `nfse.Rejeicao` e não adianta tentar de novo; rede, timeout e 5xx viram
`nfse.FalhaComunicacao`, que pode ser repetida, sempre consultando a DPS antes.

## Armadilhas já resolvidas

- **C14N do libxml2 com namespace padrão aninhado.** O `<Signature>` redefine o namespace padrão da `<DPS>`, e o
  C14N de subárvore do lxml emite `xmlns=""` falso nos netos. A assinatura sairia sobre bytes que a Sefin nunca
  calcula (E0714). `assinatura._c14n` canonicaliza uma cópia do elemento como raiz, e
  `test_c14n_confere_com_implementacao_independente` confere contra o `canonicalize` em Python puro da stdlib.
- **Prefixo de namespace é rejeitado** (E1228): `Signature`, nunca `ds:Signature`.
- **Leiautes 1.01 e 1.02.** A NT 009 primeiro mudou o conteúdo sem mudar a versão (`finNFSe` logo depois de
  `tpEmit`, `cNBS` antes de `xDescServ`, `CST` e `cClassTrib` fora do `gIBSCBS`, `indDest` no `infDPS` logo
  depois de `toma`, obrigatório em toda DPS) e, com o release 3 (07/12/2026 na produção restrita, 08/12 na
  produção), virou o leiaute **1.02**: `versao="1.02"`, pacote oficial de 08/12/2026, também com `emitRepres`
  opcional e a série da DPS na chave da NFS-e (que passa a ter 4 posições alfanuméricas). Cada pacote oficial fica
  em `src/nfse/esquemas/<data>/`: `20260209` (1.01) e `20261208` (1.02). A homologação só aceita a 1.02 desde
  07/12/2026 (com a 1.01, `E1235` "The value '1.01' is invalid according to its datatype TVerNFSe"). A produção
  tem dois endpoints em paralelo: o atual (`/SefinNacional`) só com a 1.01 e o `/v2` só com a 1.02, até a 1.01
  ser descontinuada em nota técnica própria. `nfse.leiaute_padrao(ambiente)` escolhe a 1.02 na homologação e a
  1.01 na produção; `NFSE_LEIAUTE=20261208` leva a produção para a 1.02 e para o `/v2` (`sefin.url_base`).
  O campo `Emissao.leiaute` vale sobre a variável. Sinal de leiaute errado: `E1235` falando de `versao`,
  `finNFSe` ou `indDest`.
- **Próximos releases da NT 009, ainda sem XSD publicado:** o 3 (07/12/2026: condomínios, série da DPS na chave
  da NFS-e, NT 009 v1.02) e o 4 (24/12/2026: Simples Nacional, `opSimpNac` 4, `regApIBSCBSSN` e `cAtvSN`, item
  2.4). Pelo texto da NT, os campos novos do Simples são opcionais; conferir quando o pacote sair.
- **XSD de 09/02/2026 com `^...$` na série.** Em regex de XSD, `^` e `$` são literais; o libxml2 recusaria toda
  série. A cópia em `esquemas/20260209/` tira os dois (comentado no arquivo). O pacote de 20/10/2026 já corrigiu
  e está sem alteração.
- **Texto só até U+00FF.** Travessão (—) e aspas curvas reprovam no esquema; a biblioteca recusa antes, com a
  lista dos caracteres.
- **Série de aplicativo próprio: 1 a 49999** (E0010). O Emissor Web usa 70000+, então a numeração daqui não
  colide com a de lá.
- **ME/EPP no Simples, sem retenção:** não informa `pAliq` (E0625) e não pode usar `indTotTrib` (E0712).
- **Prestador emitente não informa nome nem endereço** (E0121): vêm do cadastro nacional.

## Referências oficiais

- Documentação atual (XSD, Anexo I com leiaute e regras): <https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual>
- Produção restrita (XSD e Anexo I da NT 009 em teste): <https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/producao-restrita>
- Cronograma dos releases da NT 009: <https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/atualizacoes-e-implantacoes/cronograma-das-releases-da-nota-tecnica-009>
- APIs e swaggers: <https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/apis-prod-restrita-e-producao>
