"""Emissão de NFS-e pela API da Sefin Nacional.

Biblioteca sem estado: numeração, série e configuração entram como parâmetro;
quem guarda é quem chama (a CLI, o painel).
"""

from .assinatura import AssinaturaInvalida, assinar, verificar
from .certificado import Certificado, CertificadoInvalido
from .dps import (
    HOMOLOGACAO,
    LEIAUTE_ANTERIOR,
    LEIAUTE_NT009,
    LEIAUTES,
    PRODUCAO,
    VERSOES,
    DadosInvalidos,
    Emissao,
    Endereco,
    IbsCbs,
    Irrf,
    PisCofins,
    Prestador,
    Servico,
    Tomador,
    TotTrib,
    id_dps,
    leiaute_padrao,
    montar_dps,
)
from .configuracao import config_de_dict, tomador_de_dict
from .danfse import DanfseIndisponivel, gerar_danfse
from .emissao import Config, DpsAssinada, Resultado, emitir, gerar_dps
from .esquema import EsquemaInvalido, validar_dps
from .sefin import Erro, FalhaComunicacao, Rejeicao, Sefin
from .sonda import ResultadoSonda, sondar

__version__ = "0.6.0"

__all__ = [
    "HOMOLOGACAO", "PRODUCAO",
    "LEIAUTES", "LEIAUTE_ANTERIOR", "LEIAUTE_NT009", "VERSOES", "leiaute_padrao",
    "AssinaturaInvalida", "CertificadoInvalido", "DanfseIndisponivel", "DadosInvalidos", "EsquemaInvalido",
    "FalhaComunicacao", "Rejeicao", "Erro",
    "Certificado", "Config", "DpsAssinada", "Emissao", "Endereco", "IbsCbs", "Irrf", "PisCofins", "Prestador",
    "Resultado", "ResultadoSonda", "Sefin", "Servico", "Tomador", "TotTrib",
    "assinar", "config_de_dict", "emitir", "gerar_danfse", "gerar_dps", "id_dps", "montar_dps", "sondar", "tomador_de_dict", "validar_dps", "verificar",
]
