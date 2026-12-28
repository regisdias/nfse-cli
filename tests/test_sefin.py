"""Cliente HTTP da Sefin com a rede trocada por um urlopen falso: método, URL, corpo e a separação
Rejeicao (não adianta repetir) × FalhaComunicacao (pode repetir, consultando antes).

Nenhum teste aqui abre conexão. As respostas imitam o formato da API, com dados sintéticos.
"""

import io
import json
import urllib.error
import urllib.request

import pytest

from nfse import FalhaComunicacao, Rejeicao
from nfse.dps import HOMOLOGACAO, LEIAUTE_ANTERIOR, LEIAUTE_NT009, PRODUCAO
from nfse.sefin import URL_PRODUCAO_V2, URLS, Sefin, compactar, descompactar

ID_DPS = "DPS" + "3" * 42
CHAVE = "4" * 50
NFSE_XML = b'<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse"><infNFSe><nNFSe>7</nNFSe></infNFSe></NFSe>'


class _Corpo(io.BytesIO):
    def __init__(self, status: int, dados: bytes):
        super().__init__(dados)
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.close()


class RedeFalsa:
    """Responde em ordem às chamadas de urlopen e guarda o que foi pedido."""

    def __init__(self, *respostas):
        self.respostas = list(respostas)
        self.pedidos: list[urllib.request.Request] = []
        self.contextos = []
        self.timeouts = []

    def __call__(self, req, context=None, timeout=None):
        self.pedidos.append(req)
        self.contextos.append(context)
        self.timeouts.append(timeout)
        resposta = self.respostas.pop(0)
        if isinstance(resposta, BaseException):
            raise resposta
        status, corpo = resposta
        dados = corpo if isinstance(corpo, bytes) else json.dumps(corpo).encode()
        if status >= 400:
            raise urllib.error.HTTPError(req.full_url, status, "erro", {}, io.BytesIO(dados))
        return _Corpo(status, dados)


@pytest.fixture
def rede(monkeypatch):
    def montar(*respostas):
        falsa = RedeFalsa(*respostas)
        monkeypatch.setattr(urllib.request, "urlopen", falsa)
        return falsa

    return montar


@pytest.fixture
def sefin(cert):
    return Sefin(cert, HOMOLOGACAO, timeout=7)


def test_envio_manda_a_dps_compactada_por_post_com_mtls(rede, sefin):
    r = rede((201, {"chaveAcesso": CHAVE, "nfseXmlGZipB64": compactar(NFSE_XML)}))
    xml = b"<DPS>assinada</DPS>"
    corpo = sefin.enviar_dps(xml)

    assert corpo["chaveAcesso"] == CHAVE
    (pedido,) = r.pedidos
    assert pedido.get_method() == "POST"
    assert pedido.full_url == URLS[HOMOLOGACAO] + "/nfse"
    assert pedido.get_header("Content-type") == "application/json"
    assert descompactar(json.loads(pedido.data)["dpsXmlGZipB64"]) == xml
    assert r.contextos[0] is sefin._ctx and r.contextos[0] is not None
    assert r.timeouts == [7]


def test_rejeicao_da_sefin_traz_codigos_e_status(rede, sefin):
    rede((400, {"erros": [{"Codigo": "E0014", "Descricao": "DPS já existe", "Complemento": "x"}]}))
    with pytest.raises(Rejeicao) as e:
        sefin.enviar_dps(b"<DPS/>")
    assert e.value.status == 400
    assert [x.codigo for x in e.value.erros] == ["E0014"]
    assert "E0014: DPS já existe (x)" in str(e.value)


def test_sucesso_sem_chave_e_rejeicao(rede, sefin):
    rede((200, {"alertas": []}))
    with pytest.raises(Rejeicao):
        sefin.enviar_dps(b"<DPS/>")


@pytest.mark.parametrize("status", [500, 502, 503])
def test_5xx_e_falha_de_comunicacao(rede, sefin, status):
    rede((status, {"erros": []}))
    with pytest.raises(FalhaComunicacao) as e:
        sefin.enviar_dps(b"<DPS/>")
    assert e.value.status == status


@pytest.mark.parametrize("status", [401, 403])
def test_401_403_em_html_volta_com_o_status(rede, sefin, status):
    """O IIS da Sefin responde 'Access is denied' em HTML: quem chama decide pelo status (certificado recusado)."""
    rede((status, b"<html><body>Access is denied</body></html>"))
    with pytest.raises(FalhaComunicacao) as e:
        sefin.enviar_dps(b"<DPS/>")
    assert e.value.status == status
    assert "Access is denied" in str(e.value)


@pytest.mark.parametrize("erro", [urllib.error.URLError("sem rota"), TimeoutError("lento"), ConnectionResetError()])
def test_erro_de_rede_vira_falha_de_comunicacao(rede, sefin, erro):
    rede(erro)
    with pytest.raises(FalhaComunicacao) as e:
        sefin.enviar_dps(b"<DPS/>")
    assert e.value.status is None


def test_consulta_da_dps_existente_e_inexistente(rede, sefin):
    r = rede((200, {"chaveAcesso": CHAVE}), (404, {}))
    assert sefin.consultar_dps(ID_DPS) == CHAVE
    assert sefin.consultar_dps(ID_DPS) is None
    assert [p.full_url for p in r.pedidos] == [URLS[HOMOLOGACAO] + "/dps/" + ID_DPS[3:]] * 2
    assert all(p.get_method() == "GET" and p.data is None for p in r.pedidos)


def test_404_sem_corpo_na_consulta_e_dps_inexistente(rede, sefin):
    rede((404, b""))
    assert sefin.consultar_dps(ID_DPS) is None


def test_consulta_com_erro_e_rejeicao(rede, sefin):
    rede((400, {"erros": [{"codigo": "E2400", "descricao": "O ID da DPS deve conter 42 números."}]}))
    with pytest.raises(Rejeicao) as e:
        sefin.consultar_dps(ID_DPS)
    assert e.value.erros[0].codigo == "E2400"


def test_baixar_nfse_descompacta_o_xml(rede, sefin):
    r = rede((200, {"nfseXmlGZipB64": compactar(NFSE_XML)}))
    assert sefin.baixar_nfse(CHAVE) == NFSE_XML
    assert r.pedidos[0].full_url == URLS[HOMOLOGACAO] + "/nfse/" + CHAVE


def test_baixar_nfse_sem_xml_e_rejeicao(rede, sefin):
    rede((200, {}))
    with pytest.raises(Rejeicao):
        sefin.baixar_nfse(CHAVE)


def test_producao_usa_o_endpoint_do_leiaute(rede, cert):
    r = rede((404, {}), (404, {}))
    Sefin(cert, PRODUCAO, leiaute=LEIAUTE_NT009).consultar_dps(ID_DPS)
    Sefin(cert, PRODUCAO, leiaute=LEIAUTE_ANTERIOR).consultar_dps(ID_DPS)
    assert r.pedidos[0].full_url.startswith(URL_PRODUCAO_V2 + "/dps/")
    assert r.pedidos[1].full_url.startswith(URLS[PRODUCAO] + "/dps/")


def test_ambiente_invalido(cert):
    with pytest.raises(ValueError):
        Sefin(cert, 9)
