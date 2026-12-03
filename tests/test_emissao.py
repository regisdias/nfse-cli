import gzip
from decimal import Decimal

import pytest

from nfse import HOMOLOGACAO, DadosInvalidos, Rejeicao, emitir, id_dps, verificar
from nfse.sefin import Resposta, Sefin, _erros, compactar, descompactar

NFSE_XML = b'<NFSe xmlns="http://www.sped.fazenda.gov.br/nfse"><infNFSe><nNFSe>7</nNFSe></infNFSe></NFSe>'


class SefinFalsa(Sefin):
    """Sefin em memória: guarda as DPS recebidas e responde como a API real."""

    def __init__(self, ja_existe: str | None = None, rejeitar: dict | None = None):
        self.ambiente = HOMOLOGACAO
        self.recebidas: list[bytes] = []
        self.ja_existe = ja_existe
        self.rejeitar = rejeitar

    def _requisicao(self, metodo, caminho, corpo=None):
        if metodo == "GET" and caminho.startswith("/dps/"):
            identificador = caminho.removeprefix("/dps/")
            if not (len(identificador) == 42 and identificador.isdigit()):  # como a Sefin: E2400
                return Resposta(400, {"erros": [{"Codigo": "E2400", "Descricao": "O ID da DPS deve conter 42 números."}]})
            return Resposta(200, {"chaveAcesso": self.ja_existe}) if self.ja_existe else Resposta(404, {})
        if metodo == "GET" and caminho.startswith("/nfse/"):
            return Resposta(200, {"nfseXmlGZipB64": compactar(NFSE_XML)})
        if metodo == "POST" and caminho == "/nfse":
            self.recebidas.append(descompactar(corpo["dpsXmlGZipB64"]))
            if self.rejeitar:
                return Resposta(400, self.rejeitar)
            return Resposta(201, {"chaveAcesso": "4" * 50, "nfseXmlGZipB64": compactar(NFSE_XML), "alertas": None})
        raise AssertionError(f"chamada inesperada {metodo} {caminho}")


def _emitir(cfg, cert, tomador, sefin):
    return emitir(cfg, cert, HOMOLOGACAO, "1", 5, Decimal("9000"), "Consultoria.", tomador, sefin=sefin)


def test_emite_e_envia_os_bytes_assinados(cfg, cert, tomador):
    sefin = SefinFalsa()
    r = _emitir(cfg, cert, tomador, sefin)
    assert r.chave_acesso == "4" * 50
    assert r.numero_nfse == "7"
    assert not r.ja_existia
    assert sefin.recebidas == [r.xml_dps]
    verificar(sefin.recebidas[0])


def test_dps_que_ja_virou_nota_nao_e_reenviada(cfg, cert, tomador):
    sefin = SefinFalsa(ja_existe="5" * 50)
    r = _emitir(cfg, cert, tomador, sefin)
    assert r.ja_existia
    assert r.chave_acesso == "5" * 50
    assert sefin.recebidas == []


def test_rejeicao_traz_os_codigos(cfg, cert, tomador):
    corpo = {"erros": [{"Codigo": "E0160", "Descricao": "Simples Nacional divergente", "Complemento": None}]}
    with pytest.raises(Rejeicao) as e:
        _emitir(cfg, cert, tomador, SefinFalsa(rejeitar=corpo))
    assert [x.codigo for x in e.value.erros] == ["E0160"]


def test_erros_em_minusculas_e_objeto_unico():
    assert _erros({"erro": {"codigo": "E1235", "descricao": "esquema"}})[0].codigo == "E1235"


def test_compactacao_e_gzip_base64():
    assert gzip.decompress(__import__("base64").b64decode(compactar(b"<a/>"))) == b"<a/>"


class SefinGravaCaminho(Sefin):
    """Guarda o caminho pedido e responde como a Sefin real: ID com prefixo na URL é HTTP 400 E2400."""

    def __init__(self):
        self.ambiente = HOMOLOGACAO
        self.caminhos: list[str] = []

    def _requisicao(self, metodo, caminho, corpo=None):
        self.caminhos.append(caminho)
        identificador = caminho.removeprefix("/dps/")
        if not (len(identificador) == 42 and identificador.isdigit()):
            return Resposta(400, {"erros": [{"Codigo": "E2400", "Descricao": "O ID da DPS deve conter 42 números."}]})
        return Resposta(404, {})


def test_consulta_da_dps_manda_so_os_42_digitos():
    """A Sefin recusa 'DPS' + 42 dígitos na URL (E2400, homologação em 03/12/2026); o Id do XML mantém o prefixo."""
    id_xml = id_dps("3550308", "11222333000181", "1", 5)
    assert id_xml.startswith("DPS") and len(id_xml) == 45
    sefin = SefinGravaCaminho()
    assert sefin.consultar_dps(id_xml) is None
    assert sefin.consultar_dps(id_xml[3:]) is None
    assert sefin.caminhos == ["/dps/" + id_xml[3:]] * 2


def test_consulta_da_dps_recusa_identificador_mal_formado():
    sefin = SefinGravaCaminho()
    for ruim in ("DPS123", "", "X" * 42, "DPS" + "1" * 43):
        with pytest.raises(DadosInvalidos):
            sefin.consultar_dps(ruim)
    assert sefin.caminhos == []


def test_emissao_consulta_sem_prefixo_e_assina_com_prefixo(cfg, cert, tomador):
    sefin = SefinFalsa()
    caminhos = []
    original = sefin._requisicao
    sefin._requisicao = lambda metodo, caminho, corpo=None: (caminhos.append(caminho), original(metodo, caminho, corpo))[1]
    r = _emitir(cfg, cert, tomador, sefin)
    assert r.id_dps.startswith("DPS") and len(r.id_dps) == 45
    assert caminhos[0] == "/dps/" + r.id_dps[3:]
    assert b'Id="' + r.id_dps.encode() + b'"' in sefin.recebidas[0]
