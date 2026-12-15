"""Linha de comando: consumidor da biblioteca `nfse`.

Diferente da biblioteca, a CLI guarda estado local: a configuração (TOML) e
o último número de DPS usado por (CNPJ, ambiente, série).
"""

from __future__ import annotations

import argparse
import getpass
import hashlib
import json
import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

import nfse
from nfse import (
    HOMOLOGACAO,
    PRODUCAO,
    Certificado,
    Config,
    Emissao,
    Tomador,
    config_de_dict,
    tomador_de_dict,
)

PASTA_CONFIG = Path(os.environ.get("NFSE_HOME", Path.home() / ".config" / "nfse-cli"))
SERVICO_KEYCHAIN = "nfse-cli"
NOMES_AMBIENTE = {PRODUCAO: "producao", HOMOLOGACAO: "homologacao"}


class ErroCli(Exception):
    pass


# --- configuração ----------------------------------------------------------

@dataclass
class Ajustes:
    cfg: Config
    arquivo_certificado: Path
    pasta_notas: Path
    serie: str
    tomadores: dict[str, Tomador]
    bruto: dict  # o TOML como está: as seções de recorrência e entrega são lidas por quem usa

    def extra_do_tomador(self, apelido: str, secao: str) -> dict:
        return dict(self.bruto.get("tomadores", {}).get(apelido, {}).get(secao, {}))


def carregar_ajustes(caminho: Path) -> Ajustes:
    if not caminho.exists():
        raise ErroCli(f"configuração não encontrada: {caminho} (rode `nfse configurar`)")
    with caminho.open("rb") as f:
        d = tomllib.load(f)
    try:
        cfg = config_de_dict(d)
        tomadores = {k: tomador_de_dict(v) for k, v in d.get("tomadores", {}).items()}
    except nfse.DadosInvalidos as e:
        raise ErroCli(f"{caminho}: {e}") from e
    base = caminho.parent
    return Ajustes(
        cfg=cfg,
        arquivo_certificado=(base / Path(d["certificado"]["arquivo"]).expanduser()),
        pasta_notas=(base / Path(d.get("pasta_notas", "notas")).expanduser()),
        serie=str(d.get("serie", "1")),
        tomadores=tomadores,
        bruto=d,
    )


def senha_certificado(cnpj: str) -> str:
    """NFSE_CERT_SENHA, depois o Keychain do macOS, por último pergunta."""
    if senha := os.environ.get("NFSE_CERT_SENHA"):
        return senha
    try:
        r = subprocess.run(
            ["security", "find-generic-password", "-s", SERVICO_KEYCHAIN, "-a", cnpj, "-w"],
            capture_output=True, text=True, check=False,
        )
        if r.returncode == 0 and r.stdout.strip():
            return r.stdout.rstrip("\n")
    except FileNotFoundError:
        pass
    if not sys.stdin.isatty():
        raise ErroCli(
            "senha do certificado não encontrada: defina NFSE_CERT_SENHA ou guarde no Keychain com\n"
            f"  security add-generic-password -s {SERVICO_KEYCHAIN} -a {cnpj} -w"
        )
    return getpass.getpass("Senha do certificado: ")


def abrir_certificado(arquivo: Path, cnpj: str) -> Certificado:
    if not arquivo.exists():
        raise ErroCli(f"certificado não encontrado: {arquivo}")
    dados, senha = arquivo.read_bytes(), senha_certificado(cnpj)
    try:
        cert = Certificado.de_pfx(dados, senha)
    except nfse.CertificadoInvalido as erro:
        # O Keychain devolve em hexadecimal a senha que não é ASCII puro (com acento, por exemplo).
        try:
            em_hex = bytes.fromhex(senha)
        except ValueError:
            raise erro from None
        cert = Certificado.de_pfx(dados, em_hex)
    cert.validar(cnpj)
    return cert


def carregar_certificado(aj: Ajustes) -> Certificado:
    return abrir_certificado(aj.arquivo_certificado, aj.cfg.prestador.cnpj)


# --- numeração local ---------------------------------------------------------

def _arquivo_numeracao() -> Path:
    return PASTA_CONFIG / "numeracao.json"


def _chave_numeracao(cnpj: str, ambiente: int, serie: str) -> str:
    return f"{cnpj}:{NOMES_AMBIENTE[ambiente]}:{int(serie)}"


def ultimo_numero(cnpj: str, ambiente: int, serie: str) -> int:
    arq = _arquivo_numeracao()
    dados = json.loads(arq.read_text()) if arq.exists() else {}
    return int(dados.get(_chave_numeracao(cnpj, ambiente, serie), 0))


def registrar_numero(cnpj: str, ambiente: int, serie: str, numero: int) -> None:
    arq = _arquivo_numeracao()
    dados = json.loads(arq.read_text()) if arq.exists() else {}
    chave = _chave_numeracao(cnpj, ambiente, serie)
    dados[chave] = max(numero, int(dados.get(chave, 0)))
    arq.parent.mkdir(parents=True, exist_ok=True)
    temporario = arq.with_suffix(".tmp")
    temporario.write_text(json.dumps(dados, indent=2) + "\n")
    temporario.replace(arq)


# --- comandos ----------------------------------------------------------------

def _ambiente(args) -> int:
    return PRODUCAO if args.producao else HOMOLOGACAO


def _valor(texto: str) -> Decimal:
    texto = texto.strip()
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", texto):
        # "9.000" é nove mil ou nove reais? Não adivinha com dinheiro.
        raise ErroCli(f"valor ambíguo: {texto} (use 9000 ou 9.000,00)")
    try:
        v = Decimal(texto)
    except InvalidOperation as e:
        raise ErroCli(f"valor inválido: {texto}") from e
    if v <= 0:
        raise ErroCli("valor precisa ser maior que zero")
    return v


def _tomador_dos_args(aj: Ajustes, args) -> Tomador | None:
    if args.tomador:
        if args.tomador not in aj.tomadores:
            raise ErroCli(f"tomador '{args.tomador}' não está na configuração (tem: {', '.join(aj.tomadores) or 'nenhum'})")
        return aj.tomadores[args.tomador]
    if args.tomador_doc:
        if not args.tomador_nome:
            raise ErroCli("--tomador-doc exige --tomador-nome")
        return Tomador(documento=args.tomador_doc, nome=args.tomador_nome, email=args.tomador_email)
    return None


MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto",
         "setembro", "outubro", "novembro", "dezembro"]


def campos_do_mes(competencia: date) -> dict:
    """{mes} Outubro, {mes_min} outubro, {ano} 2026, {mes_num} 10: para descrição, nome de arquivo e e-mail."""
    nome = MESES[competencia.month - 1]
    return {"mes": nome.capitalize(), "mes_min": nome, "ano": competencia.year, "mes_num": f"{competencia.month:02d}"}


def _descricao(aj: Ajustes, args, competencia: date) -> str:
    if args.descricao_arquivo:
        return Path(args.descricao_arquivo).read_text(encoding="utf-8").strip()
    if args.descricao:
        return args.descricao
    padrao = aj.extra_do_tomador(args.tomador, "recorrente").get("descricao") if args.tomador else None
    if padrao:
        return padrao.strip().format(**campos_do_mes(competencia))
    raise ErroCli("informe --descricao ou --descricao-arquivo (ou a descrição em [tomadores.<apelido>.recorrente])")


def _resumo(aj: Ajustes, ambiente: int, serie: str, numero: int, valor: Decimal, tomador, descricao: str, competencia) -> str:
    p, s = aj.cfg.prestador, aj.cfg.servico
    linhas = [
        f"Ambiente:    {NOMES_AMBIENTE[ambiente].upper()} (esquemas {nfse.leiaute_padrao(ambiente)})",
        f"Prestador:   {p.cnpj} (município {p.cod_municipio})",
        f"Tomador:     {f'{tomador.nome} ({tomador.documento})' if tomador else '(sem tomador)'}",
        f"Serviço:     {s.c_trib_nac}" + (f" / NBS {s.c_nbs}" if s.c_nbs else ""),
        f"Valor:       R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."),
        f"DPS:         série {int(serie)}, número {numero}",
        f"Competência: {(competencia or date.today()).strftime('%d/%m/%Y')}",
        "Descrição:",
        *("  " + linha for linha in descricao.splitlines()),
    ]
    return "\n".join(linhas)


def _proximo_numero(aj: Ajustes, ambiente: int, args, sefin: nfse.Sefin | None = None) -> int:
    """Último número guardado + 1, conferido na Sefin: se esse número já virou nota (numeração local perdida,
    outra máquina), avança. Sem isso a Sefin devolveria a nota antiga como se fosse a nova."""
    if args.numero:
        return args.numero
    cnpj, municipio = aj.cfg.prestador.cnpj, aj.cfg.prestador.cod_municipio
    numero = ultimo_numero(cnpj, ambiente, aj.serie) + 1
    if sefin is None:
        return numero
    for _ in range(1000):
        if not sefin.consultar_dps(nfse.id_dps(municipio, cnpj, aj.serie, numero)):
            return numero
        registrar_numero(cnpj, ambiente, aj.serie, numero)
        numero += 1
    raise ErroCli("mais de mil números de DPS seguidos já usados; confira a série na configuração")


def _emissao_dos_args(aj: Ajustes, args, sefin: nfse.Sefin | None = None):
    ambiente = _ambiente(args)
    numero = _proximo_numero(aj, ambiente, args, sefin)
    competencia = date.fromisoformat(args.competencia) if args.competencia else None
    valor = args.valor
    if valor is None and args.tomador:
        valor = aj.extra_do_tomador(args.tomador, "recorrente").get("valor")
    if valor is None:
        raise ErroCli("informe --valor (ou o valor em [tomadores.<apelido>.recorrente])")
    emissao = Emissao(
        ambiente=ambiente,
        serie=aj.serie,
        numero=numero,
        valor=_valor(str(valor)),
        descricao=_descricao(aj, args, competencia or date.today()),
        competencia=competencia,
        info_complementar=args.info,
    )
    return emissao, _tomador_dos_args(aj, args)


def codigo_confirmacao(aj: Ajustes, emissao: Emissao, tomador: Tomador | None) -> str:
    """Seis caracteres que mudam se qualquer dado da nota mudar. `nfse dps --producao` mostra; `nfse emitir
    --producao --confirmacao` só envia se o código bater. É como um agente prova que a pessoa viu esta nota."""
    p, s = aj.cfg.prestador, aj.cfg.servico
    partes = [p.cnpj, emissao.ambiente, emissao.serie, emissao.numero, f"{emissao.valor:.2f}", emissao.descricao,
              (emissao.competencia or date.today()).isoformat(), emissao.info_complementar or "",
              tomador.documento if tomador else "", tomador.nome if tomador else "", s.c_trib_nac, s.c_nbs or ""]
    return hashlib.sha256("\x1f".join(map(str, partes)).encode()).hexdigest()[:6].upper()


def cmd_certificado(aj: Ajustes, args) -> None:
    cert = abrir_certificado(aj.arquivo_certificado, aj.cfg.prestador.cnpj)
    print(f"Titular:  {cert.titular}")
    print(f"CNPJ:     {cert.cnpj}")
    print(f"Validade: {cert.valido_de:%d/%m/%Y} a {cert.valido_ate:%d/%m/%Y} ({cert.dias_para_vencer()} dias)")
    cert.validar(aj.cfg.prestador.cnpj)
    print("OK: válido e do mesmo CNPJ do prestador.")


def cmd_dps(aj: Ajustes, args) -> None:
    cert = carregar_certificado(aj)
    emissao, tomador = _emissao_dos_args(aj, args, nfse.Sefin(cert, _ambiente(args)))
    dps = nfse.gerar_dps(aj.cfg, cert, emissao, tomador)
    destino = Path(args.saida or f"{dps.id}.xml")
    destino.write_bytes(dps.xml)
    print(_resumo(aj, emissao.ambiente, emissao.serie, emissao.numero, emissao.valor, tomador, emissao.descricao, emissao.competencia))
    print(f"\nDPS assinada e validada no XSD (não enviada): {destino}")
    if emissao.ambiente == PRODUCAO:
        print(f"Código de confirmação: {codigo_confirmacao(aj, emissao, tomador)}"
              " (para emitir sem terminal: nfse emitir --producao ... --confirmacao <código>)")


def cmd_emitir(aj: Ajustes, args) -> None:
    cert = carregar_certificado(aj)
    sefin = nfse.Sefin(cert, _ambiente(args))
    emissao, tomador = _emissao_dos_args(aj, args, sefin)
    print(_resumo(aj, emissao.ambiente, emissao.serie, emissao.numero, emissao.valor, tomador, emissao.descricao, emissao.competencia))
    # Assina e valida antes de perguntar: se tem erro local, nem chega a pedir confirmação.
    nfse.gerar_dps(aj.cfg, cert, emissao, tomador)

    if emissao.ambiente == PRODUCAO:
        codigo = codigo_confirmacao(aj, emissao, tomador)
        if args.confirmacao:
            if args.confirmacao.strip().upper() != codigo:
                raise ErroCli("o código de confirmação não bate com esta nota (algo mudou desde o `nfse dps`); "
                              "nada foi enviado. Gere o resumo de novo e confirme outra vez.")
        elif not sys.stdin.isatty():
            raise ErroCli("produção exige confirmação: no terminal (digitando EMITIR) ou com --confirmacao, "
                          "o código que `nfse dps --producao` mostra")
        else:
            print("\nIsto emite uma nota fiscal DE VERDADE.")
            if input("Digite EMITIR para confirmar: ").strip() != "EMITIR":
                raise ErroCli("cancelado, nada foi enviado")

    try:
        r = nfse.emitir(
            aj.cfg, cert, emissao.ambiente, emissao.serie, emissao.numero, emissao.valor,
            emissao.descricao, tomador, emissao.competencia, emissao.info_complementar, sefin=sefin,
        )
    except nfse.Rejeicao as e:
        print("\nRejeitada pela Sefin:", file=sys.stderr)
        for erro in e.erros:
            print(f"  {erro}", file=sys.stderr)
        if not e.erros:
            print(f"  HTTP {e.status}: {json.dumps(e.corpo, ensure_ascii=False)[:1000]}", file=sys.stderr)
        raise SystemExit(2)

    registrar_numero(aj.cfg.prestador.cnpj, emissao.ambiente, emissao.serie, emissao.numero)
    pasta = aj.pasta_notas / NOMES_AMBIENTE[emissao.ambiente]
    pasta.mkdir(parents=True, exist_ok=True)
    (pasta / f"{r.chave_acesso}-dps.xml").write_bytes(r.xml_dps)
    (pasta / f"{r.chave_acesso}-nfse.xml").write_bytes(r.xml_nfse)

    print("\n" + ("Essa DPS já tinha virado nota antes; baixei a existente." if r.ja_existia else "NFS-e emitida."))
    print(f"Número:          {r.numero_nfse}")
    print(f"Chave de acesso: {r.chave_acesso}")
    print(f"XML:             {pasta / f'{r.chave_acesso}-nfse.xml'}")
    if r.alertas:
        print("Alertas da Sefin:", json.dumps(r.alertas, ensure_ascii=False))
    if emissao.ambiente == PRODUCAO:
        print(f"\nPróximos passos: nfse arquivar {r.chave_acesso}   e   nfse email {r.chave_acesso}")


def cmd_consultar(aj: Ajustes, args) -> None:
    cert = carregar_certificado(aj)
    ambiente = _ambiente(args)
    serie = args.serie or aj.serie
    id_dps = args.id or nfse.id_dps(aj.cfg.prestador.cod_municipio, aj.cfg.prestador.cnpj, serie, args.numero)
    chave = nfse.Sefin(cert, ambiente).consultar_dps(id_dps)
    print(f"{id_dps}: " + (f"virou a NFS-e {chave}" if chave else "não gerou nota"))


SAIDA_SONDA = {nfse.sonda.OK: 0, nfse.sonda.FORMATO: 2, nfse.sonda.INDISPONIVEL: 3}


def cmd_sondar(aj: Ajustes, args) -> None:
    """A Sefin de homologação ainda aceita a DPS desta versão? Sem gerar nota (nfse.sonda)."""
    r = nfse.sondar(aj.cfg, carregar_certificado(aj))
    codigos = ", ".join(r.codigos) or "-"
    if r.situacao == nfse.sonda.FORMATO:
        print(f"ATENÇÃO: a homologação recusou o leiaute {r.versao} ({r.leiaute}): {codigos}")
        for m in r.mensagens:
            print(f"  {m}")
        print("A Sefin mudou o leiaute: a emissão vai falhar quando a produção mudar também. Atualize: nfse atualizar")
    elif r.situacao == nfse.sonda.INDISPONIVEL:
        print(f"Sem resposta da homologação (HTTP {r.status or '-'}): a sonda não diz nada do leiaute. Tente depois.")
    else:
        print(f"ok: a homologação aceita o leiaute {r.versao} ({r.leiaute}); resposta {codigos}, nenhuma nota gerada"
              + (f" (aceitou: nota de homologação {r.chave_acesso})" if r.chave_acesso else ""))
    if r.situacao != nfse.sonda.OK:
        raise SystemExit(SAIDA_SONDA[r.situacao])


def cmd_baixar(aj: Ajustes, args) -> None:
    cert = carregar_certificado(aj)
    xml = nfse.Sefin(cert, _ambiente(args)).baixar_nfse(args.chave)
    destino = Path(args.saida or f"{args.chave}-nfse.xml")
    destino.write_bytes(xml)
    print(f"Salvo em {destino}")


def cmd_danfse(aj: Ajustes, args) -> None:
    """DANFSe gerado aqui a partir do XML (a API do ADN foi suspensa em 03/08/2026, NT 008)."""
    from nfse.danfse import gerar_danfse

    if args.xml:
        xml = Path(args.xml).read_bytes()
    else:
        xml = nfse.Sefin(carregar_certificado(aj), _ambiente(args)).baixar_nfse(args.chave)
    destino = Path(args.saida or f"{args.chave or Path(args.xml).stem}-danfse.pdf")
    destino.write_bytes(gerar_danfse(xml))
    print(f"Salvo em {destino}")


def montar_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="nfse", description="Emissão de NFS-e pela API da Sefin Nacional.")
    ap.add_argument("--config", type=Path, default=Path(os.environ.get("NFSE_CONFIG", PASTA_CONFIG / "config.toml")))
    ap.add_argument("--versao", action="version", version=f"nfse-cli {nfse.__version__}")
    sub = ap.add_subparsers(dest="comando", required=True)

    def ambiente(p):
        p.add_argument("--producao", action="store_true", help="usar produção (padrão: homologação)")

    def dados_nota(p):
        ambiente(p)
        p.add_argument("--valor", help="ex.: 9000 ou 9.000,00 (padrão: o valor recorrente do tomador)")
        p.add_argument("--descricao")
        p.add_argument("--descricao-arquivo", help="arquivo texto com a descrição (aceita várias linhas)")
        p.add_argument("--tomador", help="apelido de um tomador da configuração")
        p.add_argument("--tomador-doc")
        p.add_argument("--tomador-nome")
        p.add_argument("--tomador-email")
        p.add_argument("--competencia", help="AAAA-MM-DD (padrão: hoje)")
        p.add_argument("--info", help="informações complementares")
        p.add_argument("--numero", type=int, help="número da DPS (padrão: último usado + 1)")

    sub.add_parser("certificado", help="mostra e valida o certificado")
    p = sub.add_parser("dps", help="gera a DPS assinada sem enviar")
    dados_nota(p)
    p.add_argument("--saida")
    p = sub.add_parser("emitir", help="emite a NFS-e")
    dados_nota(p)
    p.add_argument("--confirmacao", help="em produção, o código que `nfse dps --producao` mostrou")
    p = sub.add_parser("consultar", help="consulta se uma DPS virou nota")
    ambiente(p)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--id")
    g.add_argument("--numero", type=int)
    p.add_argument("--serie", help="série da DPS (padrão: a da configuração; o Emissor Web usa 70000)")
    sub.add_parser("sondar", help="confere se a homologação da Sefin ainda aceita o leiaute desta versão (sem gerar nota)")
    p = sub.add_parser("baixar", help="baixa o XML de uma NFS-e pela chave")
    ambiente(p)
    p.add_argument("chave")
    p.add_argument("--saida")
    p = sub.add_parser("danfse", help="gera o PDF (DANFSe) de uma NFS-e, pela chave ou de um XML")
    ambiente(p)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("chave", nargs="?", help="baixa o XML da Sefin e gera o PDF")
    g.add_argument("--xml", help="gera o PDF de um XML de NFS-e já salvo (sem rede)")
    p.add_argument("--saida")

    from . import atualizacao, configurar, entrega  # aqui dentro: os três importam este módulo

    COMANDOS.update(entrega.registrar(sub))
    ap.sem_config = {**configurar.registrar(sub), **atualizacao.registrar(sub)}
    return ap


COMANDOS = {
    "certificado": cmd_certificado,
    "dps": cmd_dps,
    "emitir": cmd_emitir,
    "consultar": cmd_consultar,
    "sondar": cmd_sondar,
    "baixar": cmd_baixar,
    "danfse": cmd_danfse,
}


def main(argv: list[str] | None = None) -> None:
    parser = montar_parser()
    args = parser.parse_args(argv)
    try:
        _executar(parser, args)
    finally:
        if args.comando not in ("atualizar", "skill"):
            from .atualizacao import aviso

            if texto := aviso():
                print(f"\n{texto}", file=sys.stderr)


def _executar(parser, args) -> None:
    try:
        if args.comando in parser.sem_config:
            parser.sem_config[args.comando](args)
        else:
            COMANDOS[args.comando](carregar_ajustes(args.config), args)
    except (ErroCli, nfse.DadosInvalidos, nfse.CertificadoInvalido, nfse.EsquemaInvalido, nfse.AssinaturaInvalida,
            nfse.DanfseIndisponivel) as e:
        print(f"erro: {e}", file=sys.stderr)
        raise SystemExit(1)
    except nfse.Rejeicao as e:
        print(f"a Sefin recusou: {e}", file=sys.stderr)
        raise SystemExit(1)
    except nfse.FalhaComunicacao as e:
        print(f"falha de comunicação com a Sefin: {e}", file=sys.stderr)
        if args.comando == "emitir":
            print("Antes de tentar de novo, rode `nfse consultar` com o mesmo número: a nota pode ter saído.", file=sys.stderr)
        raise SystemExit(3)
