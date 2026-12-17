#!/usr/bin/env python3
"""Etapa 3 do GERAR, inteira num comando (sem IA): o HTML de acabamento -> o PDF do RIMA (`RIMA.pdf`,
com o log em `RIMA.pdf.log`). Decisoes-arquitetura 2.1, 2.2, 5.1, 5.2, 5.3, 8.1, 8.3; design 4.4.

A etapa nao audita conteudo (1.1). Nesta ordem:
  1. anuncia a leitura (2.1, regra 3);
  2. o HTML tem de ter a identificacao da skill (as etiquetas <meta>, 2.2) e ser DESTE projeto;
  3. a guarda de estrutura (5.1, complemento de 21/10): os mesmos elementos, na mesma ordem, do HTML
     que a etapa 2 publicou (`trabalho/acabamento/RIMA-acabamento-etapa2.html`); se nao, RECUSA com o
     texto decidido — criar, apagar ou reordenar e no Word;
  4. a paleta (design 4.4; falha);
  5. as imagens: toda `<img>` do HTML tem o arquivo na pasta `RIMA-acabamento-imagens/` (a etapa 3 le
     o HTML e a pasta juntos, da pasta do projeto: 5.2, complemento de 21/10);
  6. o PDF (gerar_pdf.py: falha do motor, fonte fora da fixada e aviso de ancora FALHAM sempre, 8.3,
     8.1) e as conferencias sobre o documento real com a regua da etapa 3 (5.3, complemento de 21/10):
     o HTML da etapa 2 passou em todas, entao o defeito que aparece agora vem dos ajustes do
     engenheiro e so AVISA — menos a tabela que nao cabe na escolha do menu e a paleta, que falham;
  7. so entao grava `RIMA.pdf` e `RIMA.pdf.log` na raiz do projeto (de novo: sobrescreve — o PDF e
     derivado do HTML, que nao e tocado). A versao e a impressao digital da skill que fez a etapa 3
     (13.4) vao no log, nas propriedades do RIMA.pdf e na secao da etapa 3 do relatorio-execucao.md.

Uso:
    python gerar_etapa3.py --pasta-projeto projetos/<caso>
    python gerar_etapa3.py --autoteste
Saida: 0 = RIMA.pdf gravado (avisos podem ter saido); 1 = falha (PDF, conferencia que falha sempre,
imagem que falta); 2 = recusa (HTML sem a identificacao, de outro projeto ou mudado fora do editor).
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import gerar_pdf  # noqa: E402  (FONTCONFIG_FILE antes de qualquer import do weasyprint)
import pasta_projeto  # noqa: E402
import tempo  # noqa: E402

MODO_TEMPO = "gerar-etapa3"
ANUNCIO = "Recebi o HTML de acabamento. Vou gerar o PDF do RIMA."


class _Imagens(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.srcs = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            src = dict(attrs).get("src") or ""
            if src and not src.startswith(("data:", "http:", "https:")):
                self.srcs.append(unquote(urlsplit(src).path))


def imagens_que_faltam(html: Path) -> list:
    p = _Imagens()
    p.feed(html.read_text(encoding="utf-8"))
    p.close()
    return [s for s in p.srcs if not (html.parent / s).is_file()]


def rodar(pp) -> int:
    """A etapa 3 com o tempo de cada passo (2.12, E8): guarda de estrutura, PDF, conferencias; a
    tabela vai ao relatorio da execucao em qualquer saida."""
    reg = tempo.continuar_etapa(pp, MODO_TEMPO, False)
    rc = _rodar(pp)
    tempo.fechar(pp, reg)
    return rc


def _rodar(pp) -> int:
    import conferir_documento as cdoc
    import editor_acabamento as ed
    from ler_identificacao import ler_meta

    print(ANUNCIO)
    html = pp.acabamento_html
    if not html.exists():
        print(f"FALHOU — não há {pp.relativo(html)}: a etapa 2 gera o HTML de acabamento.")
        return 1
    meta = ler_meta(html)
    cod = meta.get("rima-codigo-projeto")
    if not cod:
        print(f"PARA — O arquivo {html.name} não tem a identificação da skill (as etiquetas <meta> que a etapa 2 "
              "grava). Para gerar o PDF, devolva o RIMA-acabamento.html que a skill entregou.")
        return 2
    arq = pp.versao_ia / "codigo-do-projeto.txt"
    meu = arq.read_text(encoding="utf-8").strip() if arq.exists() else None
    if meu and cod != meu:
        print(f"PARA — O arquivo {html.name} é de outro projeto (código {cod}); esta pasta é do projeto {meu}. "
              "Confira a pasta do projeto e o arquivo antes de seguir.")
        return 2
    if not pp.acabamento_intocado.exists():
        print("PARA — não achei o HTML que a etapa 2 publicou (trabalho/acabamento/RIMA-acabamento-etapa2.html), "
              "contra o qual a etapa 3 confere a estrutura: gere o HTML de novo pela etapa 2.")
        return 2
    dif = ed.comparar(pp.acabamento_intocado.read_text(encoding="utf-8"), html.read_text(encoding="utf-8"))
    if dif:
        print(f"PARA — {ed.mensagem_fora_do_editor(dif)}")
        return 2
    paleta = cdoc.conferir_paleta()
    if paleta:
        print("FALHOU — a paleta oficial não passa nas conferências (design 4.4):")
        for d in paleta:
            print(f"  — {d.mensagem}")
        return 1
    faltam = imagens_que_faltam(html)
    if faltam:
        print(f"FALHOU — {len(faltam)} imagem(ns) do HTML não está(ão) na pasta {pp.relativo(pp.acabamento_imagens)}/ "
              f"(o HTML e a pasta andam juntos): " + ", ".join(faltam[:5]))
        return 1

    # renderiza em trabalho/acabamento/ e so publica depois das conferencias
    tempo.anotar(pp, "fase", modo=MODO_TEMPO, nome="PDF")
    pdf = pp.acabamento / "RIMA.pdf"
    g = gerar_pdf.gerar(html, pdf, metadados_etapa3=True)
    if g["skill"]["aviso"]:
        print(g["skill"]["aviso"])
    if not g["ok"]:
        for linha in gerar_pdf.resumo(g, pp.relativo):
            print(linha)
        return 1
    tempo.anotar(pp, "fase", modo=MODO_TEMPO, nome="Conferências")
    cj = pp.conversao_publicada
    conv = json.loads(cj.read_text(encoding="utf-8")) if cj.exists() else {}
    cf = cdoc.conferir(g["documento"], pdf, html, conv, None, modo="etapa3")
    if cf["falhas"]:
        print("FALHOU — conferências que falham sempre (5.3, item 3):")
        for f in cf["falhas"]:
            print(f"  — {f}")
        for a in cf["avisos"]:
            print(f"AVISO (ajuste do engenheiro) — {a}")
        return 1
    log = pdf.with_name(pdf.name + ".log")
    shutil.copyfile(pdf, pp.rima_pdf)
    shutil.copyfile(log, pp.rima_pdf.with_name(pp.rima_pdf.name + ".log"))
    g["pdf"], g["log"] = pp.rima_pdf, pp.rima_pdf.with_name(pp.rima_pdf.name + ".log")
    linhas = gerar_pdf.resumo(g, pp.relativo)
    linhas.append(f"    skill que fez a etapa 3: versão {g['skill']['versao']}; impressão digital "
                  f"{g['skill']['impressao']} (no RIMA.pdf.log e nas propriedades do RIMA.pdf)")
    for a in cf["avisos"]:
        linhas.append(f"AVISO (ajuste do engenheiro; o PDF sai) — {a}")
    linhas.append("    conferências: " + "; ".join(f"{k} {n}" for k, (n, _d) in cf["contagens"].items()))
    for ln in linhas:
        print(ln)
    pasta_projeto.registrar_no_relatorio(pp, "Etapa 3 do GERAR (PDF do RIMA)",
                                         "\n".join(f"- {l.strip()}" for l in linhas))
    return 0


# =========================================================================== #
# autoteste: etapa 2 de ponta a ponta num .docx de exemplo, depois a etapa 3
# =========================================================================== #
def autoteste() -> int:
    import contextlib
    import io
    import converter_docx_texto as conv
    import editor_acabamento as ed
    import gerar_etapa2
    ok_total = True

    def caso(nome, cond, det=""):
        nonlocal ok_total
        ok_total &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {nome}" + ("" if cond else f"  {det}"))

    def calado(fn, *a):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = fn(*a)
        return rc, buf.getvalue()

    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td) / "proj"
        (raiz / "versao-da-IA").mkdir(parents=True)
        (raiz / "versao-da-IA" / "codigo-do-projeto.txt").write_text("x\n", encoding="utf-8")
        pp = pasta_projeto.PastaProjeto(raiz)
        docx = raiz / "RIMA-rascunho.docx"
        conv._exportar_fixture(conv.FIXTURE, docx)
        rc, out = calado(gerar_etapa2.rodar, pp, docx, set(conv.ORDEM_PERGUNTAS))
        caso("etapa 2 publicou o HTML", rc == 0, out[-800:])
        original = pp.acabamento_html.read_text(encoding="utf-8")

        rc, out = calado(rodar, pp)
        caso("HTML devolvido sem mexer: PDF direto, anúncio na 1a linha", rc == 0 and out.startswith(ANUNCIO)
             and pp.rima_pdf.exists() and pp.rima_pdf.with_name("RIMA.pdf.log").exists(), out[-800:])
        rel = pp.relatorio.read_text(encoding="utf-8") if pp.relatorio.exists() else ""
        tit = "## Tempo de cada fase — etapa 3 do GERAR"
        sec = rel.split(tit, 1)[1].split("\n## ", 1)[0] if tit in rel else ""
        caso("tempo (2.12): seção da etapa 3 no relatório, uma linha por passo",
             all(f"| {p} |" in sec for p in ("Guarda de estrutura", "PDF", "Conferências"))
             and "Esperas: nenhuma." in sec, sec[:900])
        ident = pasta_projeto.identificacao_skill()
        meta_pdf = gerar_pdf.ler_metadados_skill(pp.rima_pdf)
        log = pp.rima_pdf.with_name("RIMA.pdf.log").read_text(encoding="utf-8")
        caso("a skill da etapa 3 (13.4) nas propriedades do RIMA.pdf, lidas do arquivo",
             meta_pdf == {gerar_pdf.META_VERSAO_ETAPA3: ident["versao"],
                          gerar_pdf.META_IMPRESSAO_ETAPA3: ident["impressao"]}, meta_pdf)
        caso("... no RIMA.pdf.log e na seção da etapa 3 do relatorio-execucao.md",
             f"skill: versão {ident['versao']}; impressão digital da skill {ident['impressao']}" in log
             and f"skill que fez a etapa 3: versão {ident['versao']}; impressão digital {ident['impressao']}"
             in pp.relatorio.read_text(encoding="utf-8"), log[:600])
        caso("o HTML leva a skill que fez a etapa 2 no <meta> (13.4)",
             f'<meta name="rima-skill-versao-etapa2" content="{ident["versao"]}">' in original
             and f'<meta name="rima-skill-impressao-etapa2" content="{ident["impressao"]}">' in original)

        m = ed.mapa(original)["elementos"]
        tab = next(k for k, v in m.items() if v.get("menu") == "tabela")
        par = next(k for k, v in m.items() if v.get("menu") == "paragrafo")
        ajustado = ed.aplicar(original, [{"id": tab, "ajustes": {"tabela": "8pt"}}, {"id": par, "ajustes": {"quebra": "pagina-nova"}}])
        pp.acabamento_html.write_text(ajustado, encoding="utf-8", newline="\n")
        rc, out = calado(rodar, pp)
        caso("HTML com ajustes do menu: PDF sai", rc == 0, out[-800:])

        pp.acabamento_html.write_text(original.replace("</section>", "<p>colado fora do editor</p></section>", 1),
                                      encoding="utf-8", newline="\n")
        rc, out = calado(rodar, pp)
        caso("estrutura mudada fora do editor: recusa com o texto decidido", rc == 2
             and "O HTML de acabamento foi mudado fora do editor: criado <p>" in out
             and "faça a mudança no `RIMA-rascunho.docx` e gere o HTML de novo." in out, out[-800:])

        pp.acabamento_html.write_text(original.replace('name="rima-codigo-projeto" content="x"',
                                                       'name="rima-codigo-projeto" content="y"'), encoding="utf-8", newline="\n")
        rc, out = calado(rodar, pp)
        caso("HTML de outro projeto: para", rc == 2 and "outro projeto" in out, out[-400:])

        # publicado com uma imagem cujo arquivo saiu da pasta (o HTML anda sem a pasta)
        sem_img = original.replace("</section>", '<img src="RIMA-acabamento-imagens/sumiu.png" alt=""></section>', 1)
        pp.acabamento_html.write_text(sem_img, encoding="utf-8", newline="\n")
        pp.acabamento_intocado.write_text(sem_img, encoding="utf-8", newline="\n")
        rc, out = calado(rodar, pp)
        caso("imagem que falta na pasta: falha dizendo qual", rc == 1 and "não está(ão) na pasta" in out, out[-400:])
    print("AUTOTESTE: TODOS PASS" if ok_total else "AUTOTESTE: HA FALHAS")
    return 0 if ok_total else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        sys.exit(autoteste())
    if not args.pasta_projeto:
        ap.error("informe --pasta-projeto")
    sys.exit(rodar(pasta_projeto.abrir(args.pasta_projeto)))


if __name__ == "__main__":
    main()
