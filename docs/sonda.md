# Sonda de leiaute

A Receita muda o leiaute da NFS-e nacional primeiro na **homologação** (produção restrita) e depois na
produção. Em 07/12/2026 a homologação passou a recusar a versão 1.01 (`E1235`, "TVerNFSe") e só se percebeu
quando uma nota falhou. A sonda existe para isso não voltar a acontecer de surpresa.

## Como funciona

`nfse.sondar(cfg, cert)` (comando `nfse sondar`, ação `sondar` da Lambda):

1. Monta a DPS com a **configuração real** do prestador, no leiaute que esta versão usa na homologação, na
   série 49999 (fora da numeração de quem emite), sem tomador, com `dhEmi` **dois dias no futuro**.
2. Valida no esquema local e manda à Sefin de homologação, sem consultar antes nem repetir.
3. A Sefin valida o esquema antes das regras. A resposta esperada é uma recusa **de regra** (`E0008`, data de
   emissão posterior ao processamento): o leiaute passou, e nenhuma nota é gerada.

| Situação | Quando | O que fazer |
|---|---|---|
| `ok` | recusa de regra (qualquer código fora dos de formato) ou, raro, a Sefin aceitou (nota de homologação, sem valor fiscal) | nada |
| `formato` | `E1235`/`E1228`, ou código `E12xx` falando de esquema/versão | a Sefin mudou o leiaute: versão nova do nfse-cli antes de a produção mudar |
| `indisponivel` | rede, 5xx, acesso recusado | nada diz do leiaute; tentar depois |

Saída do comando: 0 (`ok`), 2 (`formato`), 3 (`indisponivel`).

## O que a sonda não cobre

- **A produção.** Não há como mandar uma DPS à produção sem risco de nota. A produção costuma receber o leiaute
  depois da homologação (a NT 009: release 1 em 20/10/2026 na homologação, 08/12 na produção), e a data de corte
  sai em nota técnica, no portal da NFS-e. Quem usa a sonda deve vigiar também a página de documentação técnica
  (gov.br/nfse › Documentação atual) e as notícias de releases.
- **Regra de negócio nova** (campo que passou a ser obrigatório só para um tipo de serviço, por exemplo): a sonda
  monta a DPS com o serviço da configuração; outro serviço pode ter outra regra.
