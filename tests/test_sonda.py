from datetime import datetime, timezone

import pytest
from lxml import etree

import nfse
from nfse import HOMOLOGACAO, LEIAUTE_NT009, sondar
from nfse.dps import NS, VARIAVEL_LEIAUTE
from nfse.sefin import FalhaComunicacao
from nfse.sonda import FORMATO, INDISPONIVEL, OK, SERIE_SONDA, eh_recusa_de_formato

from .test_emissao import SefinFalsa

AGORA = datetime(2026, 12, 15, 12, tzinfo=timezone.utc)
E1235 = {"erros": [{"Codigo": "E1235", "Descricao": "Falha no esquema XML do DF-e.",
                    "Complemento": "The value '1.01' is invalid according to its datatype 'TVerNFSe'"}]}
E0008 = {"erros": [{"Codigo": "E0008", "Descricao": "Data de emissão posterior à data de processamento."}]}


@pytest.fixture(autouse=True)
def sem_leiaute_forcado(monkeypatch):
    monkeypatch.delenv(VARIAVEL_LEIAUTE, raising=False)


def test_recusa_de_regra_quer_dizer_que_o_leiaute_passou(cfg, cert):
    sefin = SefinFalsa(rejeitar=E0008)
    r = sondar(cfg, cert, sefin=sefin, agora=AGORA)
    assert (r.situacao, r.codigos, r.leiaute, r.versao) == (OK, ["E0008"], LEIAUTE_NT009, "1.02")
    assert r.chave_acesso is None


def test_a_dps_da_sonda_nao_vira_nota(cfg, cert):
    """dhEmi dois dias no futuro, série própria, sem tomador e na homologação."""
    sefin = SefinFalsa(rejeitar=E0008)
    sondar(cfg, cert, sefin=sefin, agora=AGORA)
    [xml] = sefin.recebidas
    inf = etree.fromstring(xml).find("n:infDPS", {"n": NS})
    assert inf.findtext("n:tpAmb", namespaces={"n": NS}) == str(HOMOLOGACAO)
    assert inf.findtext("n:serie", namespaces={"n": NS}) == SERIE_SONDA
    assert inf.findtext("n:dhEmi", namespaces={"n": NS}).startswith("2026-12-17")
    assert inf.find("n:toma", {"n": NS}) is None


def test_recusa_de_esquema_avisa(cfg, cert):
    r = sondar(cfg, cert, sefin=SefinFalsa(rejeitar=E1235), agora=AGORA)
    assert r.situacao == FORMATO and r.codigos == ["E1235"]
    assert "TVerNFSe" in r.mensagens[0]


def test_aceita_conta_como_ok_e_devolve_a_chave(cfg, cert):
    r = sondar(cfg, cert, sefin=SefinFalsa(), agora=AGORA)
    assert r.situacao == OK and r.chave_acesso == "4" * 50


def test_sem_resposta_nao_diz_nada_do_leiaute(cfg, cert):
    class Fora(SefinFalsa):
        def enviar_dps(self, xml):
            raise FalhaComunicacao("POST /nfse: HTTP 503", 503)

    r = sondar(cfg, cert, sefin=Fora(), agora=AGORA)
    assert (r.situacao, r.status) == (INDISPONIVEL, 503)


@pytest.mark.parametrize("codigo, texto, formato", [
    ("E1235", "", True),
    ("E1228", "", True),
    ("E1299", "Falha no schema", True),
    ("E1299", "outra coisa", False),
    ("E0008", "esquema", False),
    ("E0714", "assinatura", False),
])
def test_codigos_de_formato(codigo, texto, formato):
    assert eh_recusa_de_formato(codigo, texto) is formato


def test_resultado_em_dict_leva_os_leiautes_conhecidos(cfg, cert):
    d = sondar(cfg, cert, sefin=SefinFalsa(rejeitar=E0008), agora=AGORA).como_dict()
    assert d["leiautes_conhecidos"] == list(nfse.LEIAUTES) and d["situacao"] == OK
