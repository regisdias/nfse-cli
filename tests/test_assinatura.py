"""Assinatura XMLDSig isolada da DPS: o perfil que a Sefin exige e o que o verificador recusa.

Tudo com o certificado autoassinado que os testes geram; nenhum certificado ou XML real.
"""

import base64

import pytest
from cryptography.hazmat.primitives.serialization import Encoding
from lxml import etree

from nfse import Certificado
from nfse.assinatura import ALGORITMOS, C14N, DSIG, ENVELOPED, AssinaturaInvalida, assinar, verificar

from .conftest import SENHA, gerar_pfx

NS = "http://www.sped.fazenda.gov.br/nfse"


def _documento() -> etree._Element:
    raiz = etree.Element(f"{{{NS}}}DPS", nsmap={None: NS}, versao="1.01")
    inf = etree.SubElement(raiz, f"{{{NS}}}infDPS", Id="DPS" + "1" * 42)
    etree.SubElement(inf, f"{{{NS}}}xDescServ").text = "Serviço de teste — com acento"
    return raiz


def _assinado(cert, algoritmo="sha256") -> bytes:
    return etree.tostring(assinar(_documento(), cert, algoritmo), xml_declaration=True, encoding="UTF-8")


@pytest.mark.parametrize("algoritmo", sorted(ALGORITMOS))
def test_assina_e_verifica_nos_dois_algoritmos(cert, algoritmo):
    xml = _assinado(cert, algoritmo)
    usado = verificar(xml)
    assert usado.public_bytes(Encoding.DER) == cert.cert_der()
    metodo = etree.fromstring(xml).find(f".//{{{DSIG}}}SignatureMethod").get("Algorithm")
    assert metodo == ALGORITMOS[algoritmo][0]


def test_perfil_exigido_pela_sefin(cert):
    """Signature com xmlns padrão (sem 'ds:', E1228), último filho, Reference no Id, enveloped + C14N inclusiva."""
    xml = _assinado(cert)
    raiz = etree.fromstring(xml)
    assinatura = raiz[-1]
    assert assinatura.tag == f"{{{DSIG}}}Signature"
    assert b"<Signature xmlns=\"http://www.w3.org/2000/09/xmldsig#\">" in xml
    assert b"ds:" not in xml
    assert assinatura.find(f".//{{{DSIG}}}Reference").get("URI") == "#DPS" + "1" * 42
    transforms = [t.get("Algorithm") for t in assinatura.iterfind(f".//{{{DSIG}}}Transform")]
    assert transforms == [ENVELOPED, C14N]
    assert assinatura.find(f".//{{{DSIG}}}CanonicalizationMethod").get("Algorithm") == C14N
    der = base64.b64decode(assinatura.findtext(f".//{{{DSIG}}}X509Certificate"))
    assert der == cert.cert_der()


def test_sem_elemento_com_id_nao_assina(cert):
    raiz = etree.Element(f"{{{NS}}}DPS", nsmap={None: NS})
    etree.SubElement(raiz, f"{{{NS}}}infDPS")
    with pytest.raises(AssinaturaInvalida, match="Id"):
        assinar(raiz, cert)


def test_nao_assina_duas_vezes(cert):
    raiz = assinar(_documento(), cert)
    with pytest.raises(AssinaturaInvalida, match="já está assinado"):
        assinar(raiz, cert)


def test_xml_sem_assinatura_e_recusado():
    with pytest.raises(AssinaturaInvalida, match="sem <Signature>"):
        verificar(etree.tostring(_documento()))


def test_conteudo_alterado_quebra_o_digest(cert):
    xml = _assinado(cert).replace("teste".encode(), "TESTE".encode())
    with pytest.raises(AssinaturaInvalida, match="digest"):
        verificar(xml)


def test_signature_value_de_outra_chave_e_recusado(cert):
    """Troca só o certificado do KeyInfo: o digest confere, a assinatura não."""
    outro = Certificado.de_pfx(gerar_pfx(), SENHA)
    raiz = etree.fromstring(_assinado(cert))
    no = raiz.find(f".//{{{DSIG}}}X509Certificate")
    no.text = base64.b64encode(outro.cert_der()).decode()
    with pytest.raises(AssinaturaInvalida, match="SignatureValue"):
        verificar(etree.tostring(raiz))


def test_reference_para_id_inexistente(cert):
    raiz = etree.fromstring(_assinado(cert))
    raiz.find(f".//{{{DSIG}}}Reference").set("URI", "#DPS" + "9" * 42)
    with pytest.raises(AssinaturaInvalida, match="Id inexistente"):
        verificar(etree.tostring(raiz))


def test_algoritmo_desconhecido(cert):
    raiz = etree.fromstring(_assinado(cert))
    raiz.find(f".//{{{DSIG}}}SignatureMethod").set("Algorithm", "http://exemplo.invalido/md5")
    with pytest.raises(AssinaturaInvalida, match="não suportado"):
        verificar(etree.tostring(raiz))


def test_reformatar_depois_de_assinar_quebra(cert):
    """O XML assinado vai em bytes, sem reformatar: pretty_print muda o conteúdo canonicalizado."""
    raiz = etree.fromstring(_assinado(cert))
    reformatado = etree.tostring(raiz, pretty_print=True)
    with pytest.raises(AssinaturaInvalida):
        verificar(reformatado)
