"""Sonda de leiaute: a Sefin de homologação ainda aceita a DPS como esta versão a monta?

Em 07/12/2026 a homologação passou a recusar a versão 1.01 (E1235) e ninguém percebeu até uma nota
falhar. A sonda manda, todo dia, uma DPS montada com a configuração real, mas com `dhEmi` dois dias
no futuro: a Sefin valida o esquema antes das regras, então a resposta esperada é uma recusa de regra
(E0008, data de emissão posterior ao processamento) e nenhuma nota é gerada. Recusa por esquema ou
formato (E1235...) quer dizer que a Sefin mudou o leiaute e esta versão vai parar de emitir.

Só na homologação: a produção não tem como ser sondada sem gerar nota. Ela costuma receber o leiaute
depois da homologação; quem avisa da produção é o vigia da documentação (ver docs/sonda.md).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from .certificado import Certificado
from .dps import HOMOLOGACAO, LEIAUTES, VERSOES, Emissao
from .emissao import Config, gerar_dps
from .sefin import FalhaComunicacao, Rejeicao, Sefin

SERIE_SONDA = "49999"
"""Última série de aplicativo próprio: longe da numeração de quem emite."""
NUMERO_SONDA = 1
DIAS_NO_FUTURO = 2

CODIGOS_DE_FORMATO = frozenset({"E1235", "E1228"})
"""Falha no esquema XML do DF-e; prefixo de namespace. O leiaute que esta versão monta não vale mais."""
_TEXTO_DE_FORMATO = re.compile(r"esquema|schema|TVer|versao", re.IGNORECASE)

OK = "ok"
"""A Sefin passou do esquema e recusou por regra (o esperado), ou até aceitou."""
FORMATO = "formato"
"""A Sefin recusou o leiaute: a emissão vai falhar."""
INDISPONIVEL = "indisponivel"
"""Sem resposta útil (rede, 5xx, acesso): não diz nada do leiaute."""


@dataclass(frozen=True)
class ResultadoSonda:
    situacao: str
    leiaute: str
    versao: str
    status: int | None = None
    codigos: list[str] = field(default_factory=list)
    mensagens: list[str] = field(default_factory=list)
    chave_acesso: str | None = None
    """Só se a Sefin aceitou a DPS da sonda (nota de homologação, sem valor fiscal)."""

    def como_dict(self) -> dict:
        return {
            "situacao": self.situacao, "leiaute": self.leiaute, "versao": self.versao, "status": self.status,
            "codigos": self.codigos, "mensagens": self.mensagens, "chave_acesso": self.chave_acesso,
            "leiautes_conhecidos": list(LEIAUTES),
        }


def eh_recusa_de_formato(codigo: str, texto: str = "") -> bool:
    return codigo in CODIGOS_DE_FORMATO or bool(codigo.startswith("E12") and _TEXTO_DE_FORMATO.search(texto or ""))


def emissao_da_sonda(agora: datetime | None = None, leiaute: str | None = None) -> Emissao:
    futuro = (agora or datetime.now(timezone.utc)) + timedelta(days=DIAS_NO_FUTURO)
    return Emissao(ambiente=HOMOLOGACAO, leiaute=leiaute, serie=SERIE_SONDA, numero=NUMERO_SONDA,
                   valor=Decimal("1.00"), descricao="Sonda de leiaute do nfse-cli; não é nota.", emitida_em=futuro)


def sondar(cfg: Config, cert: Certificado, sefin: Sefin | None = None, agora: datetime | None = None,
           leiaute: str | None = None) -> ResultadoSonda:
    """Manda a DPS da sonda à homologação e diz se o leiaute ainda passa. Não consulta antes nem repete."""
    emissao = emissao_da_sonda(agora, leiaute)
    leiaute = emissao.leiaute_efetivo
    versao = VERSOES[leiaute]
    dps = gerar_dps(cfg, cert, emissao, None)  # valida no esquema local antes de mandar
    sefin = sefin or Sefin(cert, HOMOLOGACAO, leiaute=leiaute)
    try:
        r = sefin.enviar_dps(dps.xml)
    except Rejeicao as e:
        codigos = [x.codigo for x in e.erros]
        mensagens = [str(x)[:300] for x in e.erros]
        formato = any(eh_recusa_de_formato(x.codigo, f"{x.descricao} {x.complemento or ''}") for x in e.erros)
        return ResultadoSonda(FORMATO if formato else OK, leiaute, versao, e.status, codigos, mensagens)
    except FalhaComunicacao as e:
        return ResultadoSonda(INDISPONIVEL, leiaute, versao, e.status, [], [str(e)[:300]])
    return ResultadoSonda(OK, leiaute, versao, 200, [], [], r.get("chaveAcesso"))
