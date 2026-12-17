#!/usr/bin/env python3
"""Etapa 2 do GERAR, inteira num comando (sem IA): o `.docx` editado pelo engenheiro -> o HTML de
acabamento (`RIMA-acabamento.html` + `RIMA-acabamento-imagens/`) e o `.docx` limpo
(`RIMA-rascunho-limpo.docx`). Decisoes-arquitetura 2.1, 2.3, 2.5, 3.1–3.4, 5.3, 7.2, 8.1;
design 4.4.

A etapa nao audita nem julga o conteudo do engenheiro (1.1): so confere se a transformacao saiu
tecnicamente integra, pergunta onde a decisao manda perguntar e recusa onde manda recusar. Nesta
ordem:
  1. anuncia a leitura (2.1, regra 3);
  2. o `.docx` tem de ter a identificacao da skill e ser DESTE projeto (2.2; 2.1, regra 2); o
     `.docx` limpo devolvido e recusado (2.3, complemento de 21/10);
  3. a paleta (design 4.4: as conferencias do verificar_paleta.py; falha a geracao);
  4. o conversor (converter_docx_texto.py): recusas, perguntas (uma por vez; "continuar" =
     `--continuar <chave>`), limpeza pela estrutura e integridade (3.1);
  5. o HTML (exportar_cartilha.py) e o limpo (exportar_docx.exportar_limpo), gravados primeiro em
     trabalho/acabamento/;
  6. o PDF de conferencia (gerar_pdf.py) e as conferencias sobre o documento real
     (conferir_documento.py), com a regua da etapa 2: TODO defeito de forma falha (5.3, item 1);
  7. so entao publica na raiz do projeto: se ja havia um HTML de acabamento, a rodada anterior
     (HTML, pasta de imagens, RIMA.pdf e o log, o limpo) vai para rodadas-anteriores/<data-hora>/,
     sem perguntar, e a saida diz o que moveu (2.1, complemento de 21/10). O HTML publicado fica
     tambem INTOCADO em trabalho/acabamento/RIMA-acabamento-etapa2.html (a guarda de estrutura do
     editor e da etapa 3, 5.1), com o conversao-etapa2.json (pendencias e colchetes da entrada).

Uso:
    python gerar_etapa2.py --pasta-projeto projetos/<caso> [--docx <arquivo>] [--continuar a,b]
        chaves de --continuar: comentarios, imagens-sem-legenda, capa-imagens, pendencias,
        colunas-sem-nome, secoes
    python gerar_etapa2.py --autoteste
Saida: 0 = HTML e limpo publicados; 1 = falha (perda tecnica, defeito de forma, PDF); 2 = recusa
(ou .docx que nao e deste projeto); 3 = pergunta pendente (o texto impresso e a pergunta, palavra
por palavra).
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import gerar_pdf  # noqa: E402  (FONTCONFIG_FILE antes de qualquer import do weasyprint)
import pasta_projeto  # noqa: E402
import tempo  # noqa: E402

MODO_TEMPO = "gerar-etapa2"
ANUNCIO = "Recebi o Word editado. Vou limpar e gerar o HTML, sem auditar o conteúdo."
AVISO_LIMPO = ("Para mudar conteúdo, edite sempre o `RIMA-rascunho.docx`. O `RIMA-rascunho-limpo.docx` "
               "é só para consulta: edições nele não voltam para a cartilha.")


def conferir_identificacao(pp, docx: Path) -> str | None:
    """A mensagem que para a etapa, ou None. O limpo devolvido e recusado pelo conversor (com o
    texto decidido); aqui, o .docx sem a identificacao da skill e o de outro projeto."""
    from exportar_docx import ler_propriedades
    from converter_docx_texto import MARCA_LIMPO
    props = ler_propriedades(docx)
    if props.get(MARCA_LIMPO) == "limpo":
        return None
    cod = props.get("rima-codigo-projeto")
    if not cod:
        return (f"O arquivo {docx.name} não tem a identificação da skill (as propriedades do documento "
                "que a etapa 1 grava). Para gerar o HTML, devolva o RIMA-rascunho.docx que a skill entregou, "
                "editado no Word.")
    arq = pp.versao_ia / "codigo-do-projeto.txt"
    meu = arq.read_text(encoding="utf-8").strip() if arq.exists() else None
    if meu and cod != meu:
        return (f"O arquivo {docx.name} é de outro projeto (código {cod}); esta pasta é do projeto "
                f"{meu}. Confira a pasta do projeto e o arquivo antes de seguir.")
    return None


def rodada_anterior(pp) -> list:
    """O que a etapa 2 de novo moveria (2.1, complemento de 21/10)."""
    if not pp.acabamento_html.exists():
        return []
    log = pp.rima_pdf.with_name(pp.rima_pdf.name + ".log")
    return [p for p in (pp.acabamento_html, pp.acabamento_imagens, pp.rima_pdf, log, pp.limpo_docx) if p.exists()]


def mover_rodada(pp, itens) -> Path | None:
    if not itens:
        return None
    destino = pp.rodadas_anteriores / pasta_projeto.carimbo()
    if destino.exists():
        raise SystemExit(f"já existe {pp.relativo(destino)}: espere um minuto e rode de novo (nada é sobrescrito)")
    destino.mkdir(parents=True)
    for p in itens:
        shutil.move(str(p), str(destino / p.name))
    return destino


class _Copia(io.StringIO):
    """Copia do que a etapa imprime (a pergunta vai a lista das esperas), sem calar a saida."""

    def __init__(self, destino):
        super().__init__()
        self.destino = destino

    def write(self, s):
        self.destino.write(s)
        return super().write(s)


def rodar(pp, docx: Path, continuar: set) -> int:
    """A etapa 2 com o tempo de cada passo (2.12, E8): a rodada com --continuar continua o registro
    que parou na pergunta (e marca o fim da espera); a pergunta (saida 3) abre a espera; qualquer
    outra saida fecha o registro e grava a tabela no relatorio da execucao."""
    reg = tempo.continuar_etapa(pp, MODO_TEMPO, bool(continuar))
    copia = _Copia(sys.stdout)
    with contextlib.redirect_stdout(copia):
        rc = _rodar(pp, docx, continuar)
    if rc == 3:
        texto = " ".join(copia.getvalue().rsplit("PERGUNTA [", 1)[-1].split("]", 1)[-1].split())
        tempo.anotar(pp, "espera", modo=MODO_TEMPO, texto=texto[:300] + ("…" if len(texto) > 300 else ""))
    else:
        tempo.fechar(pp, reg)
    return rc


def _rodar(pp, docx: Path, continuar: set) -> int:
    import converter_docx_texto as conv
    import conferir_documento as cdoc
    import exportar_cartilha
    import exportar_docx

    print(ANUNCIO)
    if not docx.exists():
        print(f"FALHOU — o arquivo {docx} não existe.")
        return 1
    msg = conferir_identificacao(pp, docx)
    if msg:
        print(f"PARA — {msg}")
        return 2
    paleta = cdoc.conferir_paleta()
    if paleta:
        print("FALHOU — a paleta oficial não passa nas conferências (design 4.4):")
        for d in paleta:
            print(f"  — {d.mensagem}")
        return 1

    rc = conv.rodar(pp, docx, continuar)
    if rc != 0:
        return rc

    tempo.anotar(pp, "fase", modo=MODO_TEMPO, nome="HTML de acabamento")
    # a skill que faz esta etapa 2 (13.4, complemento de 22/10, b): uma conta so, para o HTML e o limpo
    ident = pasta_projeto.identificacao_skill()
    if ident["aviso"]:
        print(ident["aviso"])
    acab = pp.acabamento
    html = acab / "RIMA-acabamento.html"
    r = exportar_cartilha.construir(pp, saida=html, skill=ident)
    if r["falhas"]:
        for f in r["falhas"]:
            print(f"FALHOU — {f}")
        return 1
    tempo.anotar(pp, "fase", modo=MODO_TEMPO, nome=".docx limpo")
    convj = json.loads((acab / "conversao.json").read_text(encoding="utf-8"))
    limpo = acab / "RIMA-rascunho-limpo.docx"
    falhas = exportar_docx.exportar_limpo((acab / "texto-limpo.md").read_text(encoding="utf-8"), limpo,
                                          convj.get("props", {}), acab, tmpdir=pp.tmp, skill=ident)
    if falhas:
        for f in falhas:
            print(f"FALHOU — .docx limpo: {f}")
        return 1

    tempo.anotar(pp, "fase", modo=MODO_TEMPO, nome="PDF de conferência")
    pdf = acab / "conferencia.pdf"
    g = gerar_pdf.gerar(html, pdf)
    for linha in gerar_pdf.resumo(g, pp.relativo):
        if not linha.startswith("OK PDF"):
            print(linha)
    if not g["ok"]:
        return 1
    tempo.anotar(pp, "fase", modo=MODO_TEMPO, nome="Conferências")
    cf = cdoc.conferir(g["documento"], pdf, html, convj, limpo, modo="etapa2")
    if cf["falhas"]:
        print("FALHOU — conferências sobre o documento (a etapa 2 falha em todo defeito de forma, 5.3):")
        for f in cf["falhas"]:
            print(f"  — {f}")
        return 1

    # publica: a rodada anterior vai para rodadas-anteriores/, sem perguntar
    movido = mover_rodada(pp, rodada_anterior(pp))
    shutil.copyfile(html, pp.acabamento_html)
    shutil.copytree(acab / "RIMA-acabamento-imagens", pp.acabamento_imagens)
    shutil.copyfile(limpo, pp.limpo_docx)
    # o publicado, intocado, para a guarda de estrutura do editor e da etapa 3 (5.1), e as pendencias
    # e colchetes desta entrada, para as conferencias delas: uma etapa 2 que para depois nao os troca
    shutil.copyfile(html, pp.acabamento_intocado)
    shutil.copyfile(acab / "conversao.json", pp.conversao_publicada)

    linhas = [f"OK HTML de acabamento: {pp.relativo(pp.acabamento_html)} ({r['imagens']} imagens, "
              f"em {pp.relativo(pp.acabamento_imagens)}/)",
              f"OK .docx limpo: {pp.relativo(pp.limpo_docx)}",
              f"    skill que fez a etapa 2: versão {ident['versao']}; impressão digital {ident['impressao']}"]
    if movido:
        linhas.append(f"    a rodada anterior foi movida para {pp.relativo(movido)}/: "
                      + ", ".join(p.name for p in sorted(movido.iterdir())))
    herdados = convj.get("texto_com_estilo_de_marcacao") or []
    if herdados:
        linhas.append(f"    {len(herdados)} trecho(s) com estilo de marcação, mas sem a forma dela (sem colchetes), "
                      "ficaram como texto — o Word dá ao texto digitado o estilo do que estava ali: "
                      + "; ".join(f"{loc}: '{t[:40]}'" for loc, t in herdados))
    if r["conceitos_convertidos"]:
        linhas.append("    conceitos que viraram texto (design 1.3): " + "; ".join(r["conceitos_convertidos"]))
    for loc, cab, tam in r["tabelas"]:
        if tam != "t-10":
            linhas.append(f"    tabela em {'página deitada' if tam == 't-deitada' else 'letra de 8 pt'}: {loc} — '{cab}'")
    linhas.append(f"    conferências: " + "; ".join(f"{k} {n}" for k, (n, _d) in cf["contagens"].items())
                  + f"; render de conferência com {g['paginas']} páginas")
    for a in g["avisos_ambiente"]:
        linhas.append(f"    AVISO de ambiente (não bloqueia): {a}")
    linhas.append(AVISO_LIMPO)
    for ln in linhas:
        print(ln)
    pasta_projeto.registrar_no_relatorio(pp, "Etapa 2 do GERAR (HTML de acabamento)",
                                         f"Entrada: {docx.name}.\n\n" + "\n".join(f"- {l.strip()}" for l in linhas))
    return 0


# =========================================================================== #
# autoteste: a etapa 2 de ponta a ponta sobre um .docx feito pelo caminho da etapa 1
# =========================================================================== #
def autoteste() -> int:
    import contextlib
    import io
    import converter_docx_texto as conv
    import exportar_docx
    ok_total = True

    def caso(nome, cond, det=""):
        nonlocal ok_total
        ok_total &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {nome}" + ("" if cond else f"  {det}"))

    def calado(pp, docx, cont):
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = rodar(pp, docx, cont)
        return rc, buf.getvalue()

    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td) / "proj"
        (raiz / "versao-da-IA").mkdir(parents=True)
        (raiz / "versao-da-IA" / "codigo-do-projeto.txt").write_text("x\n", encoding="utf-8")
        pp = pasta_projeto.PastaProjeto(raiz)
        docx = raiz / "RIMA-rascunho.docx"
        conv._exportar_fixture(conv.FIXTURE, docx)
        rc, out = calado(pp, docx, set())
        caso("anuncia a leitura na primeira linha", out.startswith(ANUNCIO), out[:120])
        caso("pergunta pendente: saída 3, com a pergunta", rc == 3 and "PERGUNTA [" in out, out[-300:])
        todas = set(conv.ORDEM_PERGUNTAS)
        rc, out = calado(pp, docx, todas)
        caso("respondidas as perguntas: HTML, imagens e limpo publicados", rc == 0 and pp.acabamento_html.exists()
             and pp.acabamento_imagens.is_dir() and pp.limpo_docx.exists(), out[-1500:])
        rel = pp.relatorio.read_text(encoding="utf-8") if pp.relatorio.exists() else ""
        tit = "## Tempo de cada fase — etapa 2 do GERAR"
        sec = rel.split(tit, 1)[1].split("\n## ", 1)[0] if tit in rel else ""
        caso("tempo (2.12): seção da etapa 2 no relatório, uma linha por passo, e a pergunta na lista das esperas",
             all(f"| {p} |" in sec for p in ("Conversão do Word", "HTML de acabamento", ".docx limpo",
                                             "PDF de conferência", "Conferências"))
             and sec.count("\n- Conversão do Word, ") == 1 and "fim marcado" not in sec, sec[:900])
        caso("HTML publicado guardado intocado em trabalho/acabamento/ (guarda do editor e da etapa 3)",
             pp.acabamento_intocado.read_bytes() == pp.acabamento_html.read_bytes()
             and pp.conversao_publicada.read_bytes() == (pp.acabamento / "conversao.json").read_bytes())
        caso("mensagem final com o aviso do limpo (2.3, item 3.1)", AVISO_LIMPO in out)
        props = exportar_docx.ler_propriedades(pp.limpo_docx)
        caso("o limpo leva a identificação e a marca de limpo", props.get("rima-codigo-projeto") == "x"
             and props.get(conv.MARCA_LIMPO) == "limpo", props)
        rc, out = calado(pp, pp.limpo_docx, todas)
        caso("o limpo devolvido é recusado com o texto decidido", rc == 2
             and "Este é o `.docx` limpo. As edições vão no `RIMA-rascunho.docx`." in out, out[-300:])
        rc, out = calado(pp, docx, todas)
        ant = list(pp.rodadas_anteriores.iterdir()) if pp.rodadas_anteriores.exists() else []
        caso("etapa 2 de novo: a rodada anterior vai para rodadas-anteriores/ e a saída diz",
             rc == 0 and len(ant) == 1 and (ant[0] / "RIMA-acabamento.html").exists()
             and "a rodada anterior foi movida" in out, out[-600:])
        sem = raiz / "sem-identificacao.docx"
        shutil.copyfile(docx, sem)
        exportar_docx.gravar_propriedades(sem, {})
        rc, out = calado(pp, sem, todas)
        caso(".docx sem a identificação da skill: para e diz", rc == 2 and "identificação da skill" in out, out[-300:])
        outro = raiz / "outro.docx"
        shutil.copyfile(docx, outro)
        exportar_docx.gravar_propriedades(outro, {"rima-codigo-projeto": "y"})
        rc, out = calado(pp, outro, todas)
        caso(".docx de outro projeto: para e diz", rc == 2 and "outro projeto" in out, out[-300:])
    print("AUTOTESTE: TODOS PASS" if ok_total else "AUTOTESTE: HA FALHAS")
    return 0 if ok_total else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--docx", help="o .docx editado (padrão: <pasta>/RIMA-rascunho.docx)")
    ap.add_argument("--continuar", default="", help="perguntas já respondidas com 'continuar', separadas por vírgula")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        sys.exit(autoteste())
    if not shutil.which("pandoc"):
        sys.exit("pandoc nao encontrado no PATH.")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    docx = Path(args.docx) if args.docx else pp.rascunho_docx
    continuar = {c.strip() for c in args.continuar.split(",") if c.strip()}
    sys.exit(rodar(pp, docx, continuar))


if __name__ == "__main__":
    main()
