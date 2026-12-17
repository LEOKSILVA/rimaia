#!/usr/bin/env python3
"""Le a identificacao invisivel de um .docx ou de um HTML de acabamento (decisoes-arquitetura 2.2)
e acha a pasta do projeto.

No .docx, a identificacao fica nas propriedades personalizadas do documento (o Word as preserva ao
salvar); no HTML de acabamento, nas etiquetas `<meta>` que a etapa 2 copia delas: rima-skill-versao,
rima-codigo-projeto, rima-sha256-texto-ia e rima-data-geracao; desde a 4.1, tambem a impressao digital
da skill (rima-skill-impressao) e, no HTML e no limpo, a skill que fez a etapa 2 (13.4). A impressao
digital nao e obrigatoria: um arquivo da 4.0 nao a tem e continua sendo da skill. Um arquivo sem a
identificacao NAO e da skill: serve para o despacho (GERAR etapa 2; ANALISAR aceita .docx
so se for da skill; formato de entrega do REESCREVER), nunca para escolher o modo.

A pasta do projeto de um .docx da skill e achada pelo CODIGO, procurado em
projetos/*/versao-da-IA/codigo-do-projeto.txt — nunca pelo nome da pasta, que pode ter sido
renomeada (2.9, complemento de 14/10, c; engenharia 4). So le: nao grava nada.

Uso:
    python ler_identificacao.py <arquivo.docx | RIMA-acabamento.html> [--projetos projetos]
Saidas: 0 = e da skill (imprime a identificacao e a pasta proposta); 2 = nao e da skill.
"""
import argparse
import sys
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from exportar_docx import ler_propriedades  # noqa: E402

CHAVES = ("rima-skill-versao", "rima-codigo-projeto", "rima-sha256-texto-ia")


class _Meta(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.props = {}

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if tag == "meta" and (d.get("name") or "").startswith("rima-"):
            self.props[d["name"]] = d.get("content") or ""


def ler_meta(html: Path) -> dict:
    """A identificacao das etiquetas <meta> de um HTML de acabamento (2.2)."""
    p = _Meta()
    p.feed(Path(html).read_text(encoding="utf-8", errors="replace"))
    p.close()
    return p.props


def ler(arquivo: Path) -> dict:
    return ler_meta(arquivo) if Path(arquivo).suffix.lower() in (".html", ".htm") else ler_propriedades(Path(arquivo))


def pasta_pelo_codigo(codigo: str, projetos: Path):
    for p in sorted(projetos.glob("*/versao-da-IA/codigo-do-projeto.txt")):
        if p.read_text(encoding="utf-8").strip() == codigo:
            return p.parent.parent
    return None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("arquivo", help=".docx ou HTML de acabamento")
    ap.add_argument("--projetos", default="projetos")
    args = ap.parse_args()
    props = ler(Path(args.arquivo))
    if not all(props.get(k) for k in CHAVES):
        print(f"não é da skill: {args.arquivo} não tem a identificação ({', '.join(CHAVES)})")
        return 2
    for k, v in props.items():
        if k.startswith("rima-"):
            print(f"{k}: {v}")
    if not props.get("rima-skill-impressao"):
        print("rima-skill-impressao: não gravada (arquivo anterior à 4.1)")
    pasta = pasta_pelo_codigo(props["rima-codigo-projeto"], Path(args.projetos))
    print(f"pasta do projeto proposta: {pasta.as_posix() if pasta else '(nenhuma pasta com esse código)'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
