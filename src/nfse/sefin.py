"""Cliente HTTP da Sefin Nacional (mTLS com o certificado A1), só com stdlib.

Separa os dois tipos de falha, porque o tratamento é oposto:
- `Rejeicao`: a Sefin recusou a DPS (códigos E...). Tentar de novo não adianta.
- `FalhaComunicacao`: rede, timeout, 5xx. Pode tentar de novo, mas antes de
  reenviar consulte a DPS: o envio anterior pode ter gerado a nota.
"""

from __future__ import annotations

import base64
import gzip
import json
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from .certificado import Certificado
from .dps import HOMOLOGACAO, LEIAUTE_NT009, PRODUCAO, DadosInvalidos, leiaute_padrao

URLS = {
    HOMOLOGACAO: "https://sefin.producaorestrita.nfse.gov.br/SefinNacional",
    PRODUCAO: "https://sefin.nfse.gov.br/SefinNacional",
}
"""Endpoint atual. Na homologação ele já recebe a 1.02 (NT 009); na produção, só a 1.01."""

URL_PRODUCAO_V2 = "https://sefin.nfse.gov.br/v2"
"""Produção da 1.02 (NT 009), em paralelo com o atual desde 08/12/2026: só aceita a 1.02.
A homologação não tem /v2 (404 em 15/12/2026)."""


def url_base(ambiente: int, leiaute: str | None = None) -> str:
    """Endpoint da Sefin para o ambiente e o pacote (None: o do ambiente, leiaute_padrao)."""
    if ambiente not in URLS:
        raise ValueError(f"ambiente inválido: {ambiente}")
    if ambiente == PRODUCAO and (leiaute or leiaute_padrao(ambiente)) == LEIAUTE_NT009:
        return URL_PRODUCAO_V2
    return URLS[ambiente]


@dataclass(frozen=True)
class Erro:
    codigo: str
    descricao: str
    complemento: str | None = None

    def __str__(self) -> str:
        return f"{self.codigo}: {self.descricao}" + (f" ({self.complemento})" if self.complemento else "")


class Rejeicao(Exception):
    def __init__(self, erros: list[Erro], status: int, corpo: dict | str):
        self.erros = erros
        self.status = status
        self.corpo = corpo
        super().__init__("; ".join(map(str, erros)) or f"HTTP {status}")


class FalhaComunicacao(Exception):
    def __init__(self, mensagem: str, status: int | None = None):
        self.status = status
        super().__init__(mensagem)


@dataclass
class Resposta:
    status: int
    corpo: dict = field(default_factory=dict)


def compactar(xml: bytes) -> str:
    return base64.b64encode(gzip.compress(xml)).decode()


def descompactar(valor: str) -> bytes:
    return gzip.decompress(base64.b64decode(valor))


def _numeros_id_dps(id_dps: str) -> str:
    """Os 42 dígitos do identificador da DPS, sem o literal "DPS" do atributo Id."""
    numeros = id_dps.strip().removeprefix("DPS")
    if len(numeros) != 42 or not (numeros.isascii() and numeros.isdigit()):
        raise DadosInvalidos(f"identificador da DPS inválido: {id_dps!r} (esperado 'DPS' + 42 dígitos ou só os 42)")
    return numeros


def _erros(corpo: dict) -> list[Erro]:
    lista = corpo.get("erros") or corpo.get("erro") or []
    if isinstance(lista, dict):
        lista = [lista]
    erros = []
    for item in lista:
        if not isinstance(item, dict):
            erros.append(Erro("?", str(item)))
            continue
        def pega(*chaves):
            return next((item[k] for k in chaves if item.get(k)), None)
        erros.append(Erro(
            codigo=str(pega("Codigo", "codigo") or "?"),
            descricao=str(pega("Descricao", "descricao", "mensagem") or ""),
            complemento=pega("Complemento", "complemento"),
        ))
    return erros


class Sefin:
    def __init__(self, cert: Certificado, ambiente: int, timeout: float = 60, leiaute: str | None = None):
        self.base = url_base(ambiente, leiaute)
        self.ambiente = ambiente
        self.timeout = timeout
        self._ctx = cert.contexto_tls()

    def _abrir(self, url: str, metodo: str = "GET", dados: bytes | None = None, accept: str = "application/json") -> tuple[int, bytes]:
        req = urllib.request.Request(
            url,
            data=dados,
            method=metodo,
            headers={"Content-Type": "application/json", "Accept": accept},
        )
        try:
            with urllib.request.urlopen(req, context=self._ctx, timeout=self.timeout) as r:
                return r.status, r.read()
        except urllib.error.HTTPError as e:
            return e.code, e.read()
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            raise FalhaComunicacao(f"{metodo} {url}: {e}") from e

    def _requisicao(self, metodo: str, caminho: str, corpo: dict | None = None) -> Resposta:
        dados = json.dumps(corpo).encode() if corpo is not None else None
        status, bruto = self._abrir(self.base + caminho, metodo, dados)

        try:
            json_corpo = json.loads(bruto) if bruto.strip() else {}
        except ValueError:
            json_corpo = None
        if status >= 500 or (json_corpo is None and status >= 400):
            texto = bruto[:500].decode("utf-8", "replace")
            raise FalhaComunicacao(f"{metodo} {caminho}: HTTP {status} {texto}", status)
        return Resposta(status, json_corpo if isinstance(json_corpo, dict) else {"dados": json_corpo})

    def enviar_dps(self, xml_assinado: bytes) -> dict:
        """POST /nfse. Devolve o JSON de sucesso (chaveAcesso, nfseXmlGZipB64...)."""
        r = self._requisicao("POST", "/nfse", {"dpsXmlGZipB64": compactar(xml_assinado)})
        if r.status >= 400 or not r.corpo.get("chaveAcesso"):
            raise Rejeicao(_erros(r.corpo), r.status, r.corpo)
        return r.corpo

    def consultar_dps(self, id_dps: str) -> str | None:
        """GET /dps/{id}: chave de acesso da NFS-e gerada pela DPS, ou None se não existe.

        Aceita o Id do XML ("DPS" + 42 dígitos) ou só os 42 dígitos. A URL leva só os dígitos: com o prefixo,
        a Sefin responde HTTP 400 E2400 "O ID da DPS deve conter 42 números".
        """
        r = self._requisicao("GET", f"/dps/{_numeros_id_dps(id_dps)}")
        if r.status == 404:
            return None
        if r.status >= 400:
            raise Rejeicao(_erros(r.corpo), r.status, r.corpo)
        return r.corpo.get("chaveAcesso")

    def baixar_nfse(self, chave: str) -> bytes:
        """GET /nfse/{chave}: XML da NFS-e."""
        r = self._requisicao("GET", f"/nfse/{chave}")
        if r.status >= 400 or not r.corpo.get("nfseXmlGZipB64"):
            raise Rejeicao(_erros(r.corpo), r.status, r.corpo)
        return descompactar(r.corpo["nfseXmlGZipB64"])
