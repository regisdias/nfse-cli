"""Fragmentos do CHANGELOG (scripts/fragmentos.py) e a trava contra linha escrita direto em [Não lançado]."""

import importlib.util
import sys
from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("fragmentos", RAIZ / "scripts" / "fragmentos.py")
fragmentos = sys.modules["fragmentos"] = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(fragmentos)

CABECA = f"# Mudanças\n\n{fragmentos.NAO_LANCADO}\n\n{fragmentos.EXPLICACAO}\n\n"
ANTIGA = "## [0.1.0] - 2026-01-01\n\n### Adicionado\n- Primeira.\n"


def test_o_changelog_do_repositorio_nao_tem_linha_direto_em_nao_lancado():
    # A trava: quem escreve direto no CHANGELOG em vez de num fragmento em changelog.d/ cai aqui (e no CI).
    assert fragmentos.conferir(RAIZ) == []


def test_le_fragmento_valido_com_linha_de_continuacao():
    tipo, corpo = fragmentos.ler_fragmento("---\ntipo: Corrigido\n---\n- Uma coisa\n  que continua.\n")
    assert (tipo, corpo) == ("Corrigido", "- Uma coisa\n  que continua.")


@pytest.mark.parametrize(
    ("texto", "motivo"),
    [
        ("- sem cabeçalho\n", "cabeçalho"),
        ("---\ntipo: Novo\n---\n- x\n", "inválido"),
        ("---\ntipo: Mudado\n---\n\n", "sem texto"),
        ("---\ntipo: Mudado\n---\nsem traço\n", 'começa com "- "'),
        ("---\ntipo: Mudado\n---\n- x\n### Corrigido\n- y\n", "título"),
    ],
)
def test_recusa_fragmento_mal_formado(texto, motivo):
    with pytest.raises(ValueError, match=motivo):
        fragmentos.ler_fragmento(texto)


def test_conferir_acusa_linha_direto_em_nao_lancado_e_fragmento_ruim(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text(CABECA.replace("-->\n", "-->\n\n### Corrigido\n- direto.\n") + ANTIGA)
    (tmp_path / "changelog.d").mkdir()
    (tmp_path / "changelog.d" / "README.md").write_text("explica, não é fragmento")
    (tmp_path / "changelog.d" / "ruim.md").write_text("- sem cabeçalho\n")
    problemas = fragmentos.conferir(tmp_path)
    assert len(problemas) == 2
    assert problemas[0].startswith("changelog.d/ruim.md")
    assert "2 linha(s) escrita(s) direto" in problemas[1]


def test_conferir_exige_a_secao_nao_lancado(tmp_path):
    (tmp_path / "CHANGELOG.md").write_text("# Mudanças\n\n" + ANTIGA)
    assert "falta a seção" in fragmentos.conferir(tmp_path)[0]


def test_juntar_cria_a_versao_por_tipo_e_deixa_nao_lancado_vazio(tmp_path):
    frags = [
        fragmentos.Fragmento(tmp_path / "a.md", "Corrigido", "- Conserto A."),
        fragmentos.Fragmento(tmp_path / "b.md", "Adicionado", "- Novidade B\n  em duas linhas."),
        fragmentos.Fragmento(tmp_path / "c.md", "Corrigido", "- Conserto C."),
    ]
    novo = fragmentos.juntar_changelog(CABECA + ANTIGA, "0.2.0", "2026-12-28", frags)
    assert novo == (
        CABECA
        + "## [0.2.0] - 2026-12-28\n\n"
        + "### Adicionado\n- Novidade B\n  em duas linhas.\n\n"
        + "### Corrigido\n- Conserto A.\n- Conserto C.\n\n"
        + ANTIGA
    )
    assert fragmentos.itens_nao_lancados(novo) == []


@pytest.mark.parametrize(
    ("versao", "texto", "motivo"),
    [
        ("0.1.0", CABECA + ANTIGA, "já tem a versão"),
        ("v0.2", CABECA + ANTIGA, "não é x.y.z"),
        ("0.2.0", "# Mudanças\n\n" + ANTIGA, "não tem a seção"),
        ("0.2.0", CABECA.replace("-->\n", "-->\n- direto.\n") + ANTIGA, "direto"),
    ],
)
def test_juntar_recusa(versao, texto, motivo):
    frag = fragmentos.Fragmento(Path("a.md"), "Mudado", "- x")
    with pytest.raises(ValueError, match=motivo):
        fragmentos.juntar_changelog(texto, versao, "2026-12-28", [frag])


def test_juntar_sem_fragmento_nao_lanca_nada():
    with pytest.raises(ValueError, match="nada a lançar"):
        fragmentos.juntar_changelog(CABECA + ANTIGA, "0.2.0", "2026-12-28", [])


def test_comando_juntar_apaga_os_fragmentos(tmp_path, monkeypatch):
    (tmp_path / "CHANGELOG.md").write_text(CABECA + ANTIGA)
    pasta = tmp_path / "changelog.d"
    pasta.mkdir()
    (pasta / "README.md").write_text("fica")
    (pasta / "x.md").write_text("---\ntipo: Segurança\n---\n- Trava nova.\n")
    monkeypatch.setattr(fragmentos, "RAIZ", tmp_path)
    monkeypatch.setattr(fragmentos, "caminhos", lambda raiz=tmp_path: (tmp_path / "CHANGELOG.md", pasta))
    assert fragmentos.main(["juntar", "0.2.0", "--data", "2026-12-28"]) == 0
    assert "## [0.2.0] - 2026-12-28\n\n### Segurança\n- Trava nova.\n" in (tmp_path / "CHANGELOG.md").read_text()
    assert [p.name for p in pasta.iterdir()] == ["README.md"]
    assert fragmentos.conferir(tmp_path) == []
