#!/usr/bin/env python3
"""ANALISAR: converte o RIMA DA SKILL em .docx para PDF, so para fixar as paginas — SEM aplicar o
design (decisao 11.2, complemento de 08/10; engenharia 7: pandoc -> HTML com CSS minimo ->
WeasyPrint, com o ambiente fixado). O PDF fica ao lado da analise, com nome correspondente
(analise-<nome>-<data-hora>.pdf), para as paginas citadas ([RIMA p. N]) fazerem sentido depois.
O REESCREVER acha cada trecho no .docx pelo TEXTO, nunca por esta paginacao.

Recusa (11.11): .docx com alteracoes propostas pendentes (controle de alteracoes do Word) NAO e
convertido — o pandoc as aceitaria sem avisar, e o ANALISAR analisaria como texto do RIMA propostas
que ninguem aprovou. A contagem e a mesma da etapa 2 (converter_docx_texto.analisar_xml); a recusa
vem antes de qualquer gravacao, e a mensagem e a da etapa 2, palavra por palavra.

Uso:
    python converter_docx_pdf.py <rima.docx> --pasta-projeto projetos/<caso> --saida analise-<nome>-<carimbo>.pdf
    python converter_docx_pdf.py --autoteste
Saidas: 0 = PDF gravado; 2 = recusa (alteracoes propostas pendentes); outra = falha.
"""
import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

FONTES = Path(__file__).resolve().parent.parent / "assets" / "fontes" / "fonts.conf"
CSS = """@page { size: A4; margin: 20mm; }
body { font-family: "Source Serif 4", serif; font-size: 11pt; line-height: 1.35; }
img { max-width: 100%; } table { border-collapse: collapse; } td, th { border: 1px solid #999; padding: 2px 4px; }"""


def converter(docx: Path, pp, nome_saida: str) -> int:
    saida = pp.dentro(nome_saida)
    from converter_docx_texto import analisar_xml
    if analisar_xml(docx)["alteracoes"]:              # 11.11: antes de qualquer gravacao
        print("RECUSA — Aceite ou rejeite todas as alterações no Word antes de devolver.")
        return 2
    if not shutil.which("pandoc"):
        sys.exit("pandoc nao encontrado no PATH")
    pp.tmp.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=pp.tmp) as td:
        css = Path(td) / "minimo.css"
        css.write_text(CSS, encoding="utf-8")
        html = Path(td) / "rima.html"
        r = subprocess.run(["pandoc", str(docx), "-t", "html5", "--standalone", "--embed-resources",
                            "--css", str(css), "--metadata", "pagetitle=RIMA", "-o", str(html)],
                           capture_output=True, text=True)
        if r.returncode != 0:
            sys.exit(f"pandoc falhou:\n{r.stderr}")
        env = dict(os.environ, FONTCONFIG_FILE=str(FONTES), PYTHONUTF8="1")
        r = subprocess.run([sys.executable, "-m", "weasyprint", str(html), str(saida)],
                           capture_output=True, text=True, env=env)
        if r.returncode != 0 or not saida.exists():
            sys.exit(f"FALHOU — o PDF não foi gerado (WeasyPrint):\n{r.stderr[-2000:]}")
    import pymupdf
    n = pymupdf.open(saida).page_count
    print(f"OK PDF sem design: {pp.relativo(saida)} ({n} páginas)")
    return 0


# --------------------------------------------------------------------------- #
def autoteste() -> int:
    import contextlib
    import io
    from docx import Document
    import escrever_alteracoes_docx as ead
    import pymupdf
    ok = True

    def caso(n, c, extra=""):
        nonlocal ok
        ok &= bool(c)
        print(f"[{'PASS' if c else 'FAIL'}] {n}" + (f" — {extra}" if not c and extra else ""))

    def rodar(docx, pp, nome):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            rc = converter(docx, pp, nome)
        return rc, out.getvalue()

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)

        def documento(nome, tipo=None):
            doc = Document()
            p = doc.add_paragraph("O empreendimento ocupará 2.722 hectares de área diretamente afetada.")._p
            if tipo:
                _, i, f = ead.localizar([p], "2.722 hectares")[0]
                ead.aplicar(p, i, f, tipo, "2.721,60 hectares [EIA Vol I-A p. 458]", ead.Ids(doc.element),
                            "2026-10-27T10:00:00Z")
            doc.save(str(td / nome))
            return td / nome

        for tipo, rotulo in (("substituir", "inserção e exclusão"), ("remover", "só exclusão"),
                             ("acrescentar", "só inserção")):
            pp = pasta_projeto.PastaProjeto(td / f"proj-{tipo}")
            pp.raiz.mkdir()
            rc, out = rodar(documento(f"{tipo}.docx", tipo), pp, "analise-x.pdf")
            caso(f"alteração pendente ({rotulo}): saída 2", rc == 2, f"saída {rc}")
            caso(f"alteração pendente ({rotulo}): a mensagem da etapa 2, palavra por palavra",
                 out.strip() == "RECUSA — Aceite ou rejeite todas as alterações no Word antes de devolver.",
                 out.strip()[:120])
            caso(f"alteração pendente ({rotulo}): nada gravado (nem PDF, nem temporário)",
                 not any(pp.raiz.iterdir()), str(list(pp.raiz.rglob("*"))[:3]))
        pp = pasta_projeto.PastaProjeto(td / "proj-limpo")
        pp.raiz.mkdir()
        rc, out = rodar(documento("limpo.docx"), pp, "analise-x.pdf")
        pdf = pp.raiz / "analise-x.pdf"
        texto = " ".join(pymupdf.open(pdf).load_page(0).get_text().split()) if pdf.exists() else ""
        caso("sem alteração: saída 0 e o PDF com o texto", rc == 0 and "ocupará 2.722 hectares" in texto,
             f"saída {rc}; {texto[:80]}")
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("docx", nargs="?")
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--saida", help="nome do PDF, na raiz da pasta do projeto")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    if not args.docx or not args.saida:
        ap.error("informe o .docx e --saida")
    return converter(Path(args.docx), pasta_projeto.abrir(args.pasta_projeto), args.saida)


if __name__ == "__main__":
    sys.exit(main())
