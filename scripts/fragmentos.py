"""Fragmentos do CHANGELOG: cada mudança escreve a sua linha num arquivo próprio em ``changelog.d/``.

Duas branches escrevendo em ``## [Não lançado]`` davam conflito a cada merge. Agora cada uma cria o seu
fragmento e, no corte da versão, ``juntar`` leva todos para a seção da versão, agrupados por tipo, e apaga os
arquivos. Decisão de 28/12/2026 (Regis), a mesma do Eternity; ver ``changelog.d/README.md``.

Uso (da raiz do repositório, só biblioteca padrão)::

    python scripts/fragmentos.py novo [--tipo Corrigido] [--nome assunto]   cria o fragmento da branch atual
    python scripts/fragmentos.py listar                                    os que esperam o corte
    python scripts/fragmentos.py conferir                                  formato e [Não lançado] vazio
    python scripts/fragmentos.py juntar <x.y.z> [--data AAAA-MM-DD]        no corte: seção da versão
"""

from __future__ import annotations

import argparse
import datetime as dt
import re
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
TIPOS = ("Adicionado", "Mudado", "Corrigido", "Removido", "Segurança")
NAO_LANCADO = "## [Não lançado]"
EXPLICACAO = (
    "<!-- Não escreva aqui: cada mudança vai num fragmento em changelog.d/ "
    "(python scripts/fragmentos.py novo). O corte da versão junta os fragmentos. -->"
)
MODELO = "---\ntipo: {tipo}\n---\n- O que mudou, para quem usa, e por quê.\n"


@dataclass
class Fragmento:
    arquivo: Path
    tipo: str
    corpo: str


def caminhos(raiz: Path = RAIZ) -> tuple[Path, Path]:
    return raiz / "CHANGELOG.md", raiz / "changelog.d"


def listar(pasta: Path) -> list[Path]:
    if not pasta.is_dir():
        return []
    return sorted(p for p in pasta.glob("*.md") if p.name != "README.md")


def ler_fragmento(texto: str) -> tuple[str, str]:
    """(tipo, corpo) de um fragmento; ``ValueError`` com o motivo se o formato não serve."""
    m = re.match(r"^---[ \t]*\n(.*?)\n---[ \t]*\n?(.*)$", texto, re.S)
    if not m:
        raise ValueError("falta o cabeçalho (---, tipo: …, ---)")
    achado = re.search(r"^tipo:\s*(.+?)\s*$", m.group(1), re.M)
    tipo = achado.group(1) if achado else ""
    if tipo not in TIPOS:
        raise ValueError(f'tipo "{tipo}" inválido (use {", ".join(TIPOS)})')
    corpo = m.group(2).strip()
    if not corpo:
        raise ValueError("sem texto")
    if not corpo.startswith("- "):
        raise ValueError('o texto começa com "- ", como uma linha do CHANGELOG')
    if "\n## " in f"\n{corpo}" or "\n### " in f"\n{corpo}":
        raise ValueError("o texto não traz título (## ou ###): o tipo vai no cabeçalho")
    return tipo, corpo


def ler_todos(pasta: Path) -> list[Fragmento]:
    return [Fragmento(p, *ler_fragmento(p.read_text(encoding="utf-8"))) for p in listar(pasta)]


def secao_nao_lancado(texto: str) -> tuple[int, int] | None:
    """[início, fim) da seção ``## [Não lançado]`` no texto, ou None."""
    ini = texto.find(NAO_LANCADO)
    if ini < 0:
        return None
    prox = texto.find("\n## ", ini + len(NAO_LANCADO))
    return ini, len(texto) if prox < 0 else prox + 1


def itens_nao_lancados(texto: str) -> list[str]:
    """Linhas com conteúdo em ``## [Não lançado]``, fora o título e o comentário que explica a seção."""
    faixa = secao_nao_lancado(texto)
    if faixa is None:
        return []
    corpo = re.sub(r"<!--.*?-->", "", texto[faixa[0] + len(NAO_LANCADO) : faixa[1]], flags=re.S)
    return [linha for linha in corpo.splitlines() if linha.strip()]


def conferir(raiz: Path = RAIZ) -> list[str]:
    """Problemas: fragmento mal formado, ou linha escrita direto em ``## [Não lançado]``."""
    changelog, pasta = caminhos(raiz)
    problemas = []
    for p in listar(pasta):
        try:
            ler_fragmento(p.read_text(encoding="utf-8"))
        except ValueError as e:
            problemas.append(f"changelog.d/{p.name}: {e}")
    texto = changelog.read_text(encoding="utf-8")
    if secao_nao_lancado(texto) is None:
        problemas.append(f'CHANGELOG.md: falta a seção "{NAO_LANCADO}" no topo')
    elif itens := itens_nao_lancados(texto):
        problemas.append(
            f"CHANGELOG.md: {len(itens)} linha(s) escrita(s) direto em {NAO_LANCADO}; "
            "mova para um fragmento (python scripts/fragmentos.py novo), que não dá conflito"
        )
    return problemas


def juntar_changelog(texto: str, versao: str, data: str, fragmentos: list[Fragmento]) -> str:
    """O CHANGELOG com a seção ``## [versao] - data`` feita dos fragmentos, logo abaixo de [Não lançado]."""
    if not re.fullmatch(r"\d+\.\d+\.\d+", versao):
        raise ValueError(f'versão "{versao}" não é x.y.z')
    if f"## [{versao}]" in texto:
        raise ValueError(f"o CHANGELOG já tem a versão {versao}")
    faixa = secao_nao_lancado(texto)
    if faixa is None:
        raise ValueError(f'o CHANGELOG não tem a seção "{NAO_LANCADO}"')
    if itens_nao_lancados(texto):
        raise ValueError(f"há linha escrita direto em {NAO_LANCADO}: passe para um fragmento antes do corte")
    if not fragmentos:
        raise ValueError("nada a lançar: nenhum fragmento em changelog.d/")
    por_tipo: dict[str, list[str]] = {}
    for f in fragmentos:
        por_tipo.setdefault(f.tipo, []).append(f.corpo)
    blocos = [f"### {t}\n" + "\n".join(por_tipo[t]) + "\n" for t in TIPOS if t in por_tipo]
    secao = f"## [{versao}] - {data}\n\n" + "\n".join(blocos) + "\n"
    cabeca = f"{NAO_LANCADO}\n\n{EXPLICACAO}\n\n"
    return texto[: faixa[0]] + cabeca + secao + texto[faixa[1] :]


def _branch() -> str:
    try:
        nome = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=RAIZ, capture_output=True, text=True, check=True
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return "sem-branch"
    nome = re.sub(r"^(feature|feat|fix|chore|docs|hotfix)/", "", nome)
    return re.sub(r"[^\w.-]+", "-", nome)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="fragmentos.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="acao", required=True)
    novo = sub.add_parser("novo", help="cria o fragmento da branch atual")
    novo.add_argument("--tipo", default="Adicionado", choices=TIPOS)
    novo.add_argument("--nome", help="nome do arquivo (padrão: a branch sem o prefixo)")
    sub.add_parser("listar", help="fragmentos que esperam o corte")
    sub.add_parser("conferir", help="formato dos fragmentos e [Não lançado] vazio")
    juntar = sub.add_parser("juntar", help="no corte: cria a seção da versão e apaga os fragmentos")
    juntar.add_argument("versao")
    juntar.add_argument("--data", default=dt.date.today().isoformat())
    args = ap.parse_args(argv)
    changelog, pasta = caminhos()

    if args.acao == "novo":
        nome = re.sub(r"[^\w.-]+", "-", args.nome) if args.nome else _branch()
        alvo = pasta / f"{nome}.md"
        if alvo.exists():
            print(f"✖ já existe: {alvo.relative_to(RAIZ)} (edite-o ou use --nome)", file=sys.stderr)
            return 1
        pasta.mkdir(exist_ok=True)
        alvo.write_text(MODELO.format(tipo=args.tipo), encoding="utf-8")
        print(f"✓ {alvo.relative_to(RAIZ)}: escreva a linha do CHANGELOG no lugar do modelo")
        return 0
    if args.acao == "listar":
        for p in listar(pasta):
            print(p.relative_to(RAIZ))
        return 0
    if args.acao == "conferir":
        if problemas := conferir():
            print("✖ changelog:\n  " + "\n  ".join(problemas), file=sys.stderr)
            return 1
        print(f"✓ changelog: {len(listar(pasta))} fragmento(s) esperando o corte")
        return 0
    # juntar
    try:
        fragmentos = ler_todos(pasta)
        novo_texto = juntar_changelog(changelog.read_text(encoding="utf-8"), args.versao, args.data, fragmentos)
    except ValueError as e:
        print(f"✖ {e}", file=sys.stderr)
        return 1
    changelog.write_text(novo_texto, encoding="utf-8")
    for f in fragmentos:
        f.arquivo.unlink()
    print(f"✓ CHANGELOG: ## [{args.versao}] - {args.data} com {len(fragmentos)} fragmento(s), apagados")
    return 0


if __name__ == "__main__":
    sys.exit(main())
