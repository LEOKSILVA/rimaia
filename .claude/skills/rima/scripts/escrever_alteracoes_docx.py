#!/usr/bin/env python3
"""REESCREVER, RIMA da skill: as correcoes viram ALTERACOES PROPOSTAS do Word (controle de
alteracoes, w:ins / w:del) no proprio RIMA-rascunho.docx (decisoes 12.1, complemento de 08/10,
c; 11.2, complemento de 08/10, item 2; 11.6; 2.2 e 2.4, complementos de 14 e 19/10).

  - cada trecho e achado no .docx PELO TEXTO transcrito no achado, nunca pela pagina (as paginas
    do PDF convertido e as do Word nao batem). A comparacao usa a normalizacao da conferencia dos
    achados (so o que o PDF estraga). O trecho tem de estar inteiro num paragrafo e aparecer UMA
    vez; senao, a correcao vai para os achados nao corrigidos com o motivo
    "trecho não encontrado no documento; pode já ter sido editado" (ou "aparece em mais de um
    lugar");
  - substituir = w:del do trecho + w:ins do texto novo; remover = w:del; acrescentar = w:ins
    depois do trecho. As marcacoes do texto novo ([EIA ...], [PENDÊNCIA: ...] ...) entram com o
    estilo de caractere do tipo (7.2). Autor das alteracoes: "Skill RIMA (IA)";
  - o .docx recebido fica copiado em trabalho/reescrever-<carimbo>/RIMA-recebido.docx antes;
  - grava achados-nao-corrigidos-<carimbo>.md na raiz da pasta do projeto (trecho, pagina e
    motivo de cada um — inclusive a lacuna declarada pelo proprio RIMA, que nao e tocada);
  - para a copia intocada desta passagem, grava na pasta da passagem: RIMA-rascunho-IA.md
    (conversao CRUA pelo pandoc, com as alteracoes visiveis como marcacao, --track-changes=all,
    sem limpeza), trechos-da-IA.md (o que a IA escreveu nesta passagem, com a versao e a impressao
    digital da skill no cabecalho, 13.4) e, depois de atualizar a identificacao do .docx com o
    SHA-256 desse .md (rima-sha256-texto-ia) e com a skill desta passagem
    (rima-skill-versao-reescrever, rima-skill-impressao-reescrever), RIMA-rascunho-IA.docx
    (copia do .docx entregue). Depois: guardar_versao_ia.py --reescrever com os tres.

Alteracao proposta pendente de uma passagem anterior: o texto dentro dela nao conta como texto do
paragrafo (aceite ou rejeite antes).

Uso:
    python escrever_alteracoes_docx.py --pasta-projeto projetos/<caso> --carimbo <da passagem>
    python escrever_alteracoes_docx.py --autoteste
"""
from __future__ import annotations

import argparse
import copy
import datetime
import hashlib
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402
import marcacoes  # noqa: E402
import preparar_reescrita as pr  # noqa: E402
from conferir_achados import ASPAS, TRACOS, normalizar  # noqa: E402

AUTOR = "Skill RIMA (IA)"
W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
XML_SPACE = "{http://www.w3.org/XML/1998/namespace}space"


def q(tag):
    return f"{{{W}}}{tag}"


# --- texto do paragrafo, com o mapa de volta para a posicao original ----------------------- #
def mapear(s: str):
    """Normaliza como a conferencia dos achados, char a char, guardando a posicao original."""
    out, idx = [], []
    for i, c in enumerate(s):
        if c == "\xad":
            continue
        for x in unicodedata.normalize("NFKC", c):
            x = ASPAS.get(x, TRACOS.get(x, x))
            if x.isspace():
                if not out or out[-1] == " ":
                    continue
                x = " "
            out.append(x)
            idx.append(i)
    while out and out[-1] == " ":
        out.pop()
        idx.pop()
    return "".join(out), idx


def variantes(trecho: str):
    """O trecho veio do texto do PDF: a quebra de linha com hifen pode ser hifenizacao (junta) ou
    hifen de verdade (fica)."""
    vs = [normalizar(trecho, True), normalizar(trecho, False),
          normalizar(trecho.replace("-\n", "-"), False)]
    return [v for i, v in enumerate(vs) if v and v not in vs[:i]]


def runs_diretos(p):
    return [r for r in p if r.tag == q("r")]


def texto_run(r) -> str:
    return "".join(t.text or "" for t in r if t.tag == q("t"))


def texto_paragrafo(p) -> str:
    return "".join(texto_run(r) for r in runs_diretos(p))


def localizar(paragrafos, trecho: str):
    """[(paragrafo, ini, fim)] — posicoes no texto dos runs diretos do paragrafo."""
    achados = []
    for p in paragrafos:
        txt = texto_paragrafo(p)
        if not txt.strip():
            continue
        n, idx = mapear(txt)
        for v in variantes(trecho):
            k = n.find(v)
            if k >= 0:
                achados.append((p, idx[k], idx[k + len(v) - 1] + 1))
                if n.find(v, k + 1) >= 0:
                    achados.append((p, -1, -1))     # duas vezes no mesmo paragrafo
                break
    return achados


# --- partir runs ---------------------------------------------------------------------------- #
def partir(r, k):
    """Divide o run na posicao k do seu texto: devolve (r1, r2), r2 inserido logo depois."""
    r2 = copy.deepcopy(r)
    r.addnext(r2)
    for alvo, manter_ini in ((r, True), (r2, False)):
        pos = 0
        for el in list(alvo):
            if el.tag == q("rPr"):
                continue
            ln = len(el.text or "") if el.tag == q("t") else 0
            ini, fim = pos, pos + ln
            pos = fim
            if manter_ini:
                if ini >= k and not (ln == 0 and ini < k):
                    alvo.remove(el)
                elif fim > k:
                    el.text = el.text[:k - ini]
                    el.set(XML_SPACE, "preserve")
            else:
                if fim <= k and not (ln == 0 and ini >= k):
                    alvo.remove(el)
                elif ini < k:
                    el.text = el.text[k - ini:]
                    el.set(XML_SPACE, "preserve")
    return r, r2


def isolar(p, ini, fim):
    """Parte os runs nas fronteiras e devolve os runs que cobrem exatamente [ini, fim)."""
    for borda in (ini, fim):
        pos = 0
        for r in runs_diretos(p):
            ln = len(texto_run(r))
            if pos < borda < pos + ln:
                partir(r, borda - pos)
                break
            pos += ln
    dentro, pos = [], 0
    for r in runs_diretos(p):
        ln = len(texto_run(r))
        if ln and ini <= pos and pos + ln <= fim:
            dentro.append(r)
        pos += ln
    return dentro


class Ids:
    def __init__(self, raiz):
        self.n = max([int(e.get(q("id"))) for e in raiz.iter() if e.get(q("id"), "").isdigit()] or [0]) + 1

    def __call__(self):
        self.n += 1
        return str(self.n)


def marca(tag, ids, quando):
    from lxml import etree
    e = etree.Element(q(tag))
    e.set(q("id"), ids())
    e.set(q("author"), AUTOR)
    e.set(q("date"), quando)
    return e


def runs_novos(texto: str, rpr_base):
    """Runs do texto novo: as marcacoes com o estilo de caractere do tipo (7.2)."""
    from lxml import etree
    pedacos, pos = [], 0
    for i, f, tipo, _ in marcacoes.marcacoes(texto):
        if i > pos:
            pedacos.append((texto[pos:i], None))
        pedacos.append((texto[i:f], marcacoes.ESTILO.get(tipo) if tipo else None))
        pos = f
    if pos < len(texto):
        pedacos.append((texto[pos:], None))
    out = []
    for txt, estilo in pedacos:
        r = etree.Element(q("r"))
        rpr = copy.deepcopy(rpr_base) if rpr_base is not None else etree.Element(q("rPr"))
        for velho in rpr.findall(q("rStyle")):
            rpr.remove(velho)
        if estilo:
            st = etree.Element(q("rStyle"))
            st.set(q("val"), estilo)
            rpr.insert(0, st)
        r.append(rpr)
        t = etree.SubElement(r, q("t"))
        t.text = txt
        t.set(XML_SPACE, "preserve")
        out.append(r)
    return out


def aplicar(p, ini, fim, tipo, novo, ids, quando):
    alvo = isolar(p, ini, fim)
    if not alvo:
        return False
    rpr = alvo[0].find(q("rPr"))
    ultimo = alvo[-1]
    if tipo in ("substituir", "remover"):
        d = marca("del", ids, quando)
        alvo[0].addprevious(d)
        for r in alvo:
            for t in r.findall(q("t")):
                t.tag = q("delText")
                t.set(XML_SPACE, "preserve")
            d.append(r)
        ultimo = d
    if tipo in ("substituir", "acrescentar") and novo:
        texto = novo if tipo == "substituir" else " " + novo.lstrip()
        ins = marca("ins", ids, quando)
        for r in runs_novos(texto, rpr):
            ins.append(r)
        ultimo.addnext(ins)
    return True


# --- a passagem inteira ---------------------------------------------------------------------- #
def escrever(pp, carimbo: str, docx: Path | None = None) -> dict:
    from docx import Document
    d = pr.dir_passagem(pp, carimbo)
    c = pr.carregar(pp, d)
    if c["dados"]["rima"] != "skill":
        raise SystemExit("RIMA de terceiros: a entrega é a lista de correções (lista_correcoes_docx.py)")
    docx = docx or pp.rascunho_docx
    shutil.copy2(docx, d / "RIMA-recebido.docx")
    doc = Document(str(docx))
    paragrafos = list(doc.element.body.iter(q("p")))
    ids, quando = Ids(doc.element), datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    feitas, nao = [], list(c["nao_corrigidos"])
    for x in c["correcoes"]:
        if "\n" in x["reescrito"].strip():
            nao.append(dict(x, motivo="o trecho reescrito tem mais de um parágrafo"))
            continue
        locs = localizar(paragrafos, x["trecho_original"])
        if not locs:
            nao.append(dict(x, trecho=x["trecho_original"], motivo=pr.MOTIVO_NAO_ENCONTRADO))
            continue
        if len(locs) > 1:
            nao.append(dict(x, trecho=x["trecho_original"],
                            motivo="o trecho aparece em mais de um lugar do documento"))
            continue
        p, ini, fim = locs[0]
        if aplicar(p, ini, fim, x["tipo"], x["reescrito"], ids, quando):
            feitas.append(x)
        else:
            nao.append(dict(x, trecho=x["trecho_original"], motivo=pr.MOTIVO_NAO_ENCONTRADO))
    tmp = docx.with_suffix(".tmp.docx")
    doc.save(str(tmp))
    tmp.replace(docx)

    # achados nao corrigidos (11.6, complemento de 14/10, c)
    L = [f"# Achados não corrigidos — {carimbo}", "",
         f"RIMA: {c['dados']['nome']} (RIMA da skill, `{docx.name}`). Análise de origem: "
         f"{c['dados']['analise']}. Cada achado abaixo não virou alteração proposta no Word.", ""]
    for x in nao:
        a = x["achado"]
        tr = x.get("trecho") or ((a.get("trechos_rima") or [{}])[0].get("texto")
                                  or a.get("busca_documentada") or "—")
        L += [f"- **{pr.motivo_achado(a)}**", f"  - trecho: \"{tr}\"", f"  - página: {pr.local(x)}",
              f"  - motivo: {x['motivo']}", ""]
    if not nao:
        L.append("Nenhum.")
    (pp.raiz / f"achados-nao-corrigidos-{carimbo}.md").write_text("\n".join(L) + "\n", encoding="utf-8",
                                                                  newline="\n")
    # trechos que a IA escreveu nesta passagem (2.4, complemento de 14/10, item 1), com a skill que os
    # escreveu (13.4, complemento de 22/10, b)
    ident = pasta_projeto.identificacao_skill()
    if ident["aviso"]:
        print(ident["aviso"])
    T = [f"# Trechos que a IA escreveu nesta passagem do REESCREVER — {carimbo}", "",
         f"- **Versão da skill:** {ident['versao']}",
         f"- **Impressão digital da skill:** `{ident['impressao']}`", "",
         "Só estes trechos foram auditados nesta passagem; o resto do documento é o que entrou.", ""]
    for x in feitas:
        T += [f"## Correção {x['n']} — {x['tipo']} — {pr.local(x)}", "",
              f"Trecho original: \"{x['trecho_original']}\"", "",
              "Trecho reescrito:" if x["reescrito"] else "(remoção)", "", x["reescrito"], ""]
    (d / "trechos-da-IA.md").write_text("\n".join(T) + "\n", encoding="utf-8", newline="\n")
    # copia intocada: .md cru, identificacao, .docx
    md = d / "RIMA-rascunho-IA.md"
    md_crua(docx, md)
    import exportar_docx
    props = exportar_docx.ler_propriedades(docx)
    props["rima-sha256-texto-ia"] = hashlib.sha256(md.read_bytes()).hexdigest()
    props["rima-skill-versao-reescrever"] = ident["versao"]
    props["rima-skill-impressao-reescrever"] = ident["impressao"]
    exportar_docx.gravar_propriedades(docx, props)
    shutil.copy2(docx, d / "RIMA-rascunho-IA.docx")
    conferencia = d / "tmp-conferencia.md"
    md_crua(d / "RIMA-rascunho-IA.docx", conferencia)
    igual = conferencia.read_bytes() == md.read_bytes()
    conferencia.unlink()
    if not igual:
        raise SystemExit("FALHOU: o .md cru da cópia do .docx não é igual ao gravado")
    print(f"OK alterações propostas em {pp.relativo(docx)}: {len(feitas)}; achados não corrigidos: "
          f"{len(nao)} (achados-nao-corrigidos-{carimbo}.md). Cópia para versao-da-IA em "
          f"{pp.relativo(d)}/: RIMA-rascunho-IA.md, RIMA-rascunho-IA.docx, trechos-da-IA.md")
    return {"feitas": feitas, "nao": nao}


def md_crua(docx: Path, saida: Path):
    """Conversao crua (2.4, complemento de 19/10): pandoc, alteracoes visiveis, sem limpeza."""
    r = subprocess.run(["pandoc", str(docx), "-f", "docx", "-t", "markdown", "--track-changes=all",
                        "--wrap=none", "--eol=lf", "-o", str(saida)], capture_output=True, text=True)
    if r.returncode != 0:
        raise SystemExit(f"pandoc falhou:\n{r.stderr}")


# --------------------------------------------------------------------------- #
def autoteste() -> int:
    from docx import Document
    ok = True

    def caso(n, c):
        nonlocal ok
        ok &= bool(c)
        print(f"[{'PASS' if c else 'FAIL'}] {n}")

    doc = Document()
    p = doc.add_paragraph()
    p.add_run("O empreendimento ocupará ")
    p.add_run("2.722 hectares").bold = True
    p.add_run(" de área diretamente afetada.")
    pe = p._p
    ids = Ids(doc.element)
    locs = localizar([pe], "ocupará 2.722 hec-\ntares")
    caso("acha o trecho atravessando runs (hífen de fim de linha do PDF juntado)", len(locs) == 1)
    _, i, f = locs[0]
    aplicar(pe, i, f, "substituir", "ocupará 2.721,60 hectares [EIA Vol I-A p. 458]", ids, "2026-10-21T10:00:00Z")
    dels = "".join(t.text for t in pe.iter(q("delText")))
    ins = [r for r in pe.iter(q("ins"))]
    estilos = [s.get(q("val")) for s in pe.iter(q("rStyle"))]
    caso("w:del com exatamente o trecho original", dels == "ocupará 2.722 hectares")
    caso("w:ins com o texto novo e a citação no estilo CitacaoEIA",
         len(ins) == 1 and "2.721,60" in "".join(t.text for t in ins[0].iter(q("t"))) and "CitacaoEIA" in estilos)
    caso("texto aceito = texto reescrito; o resto do parágrafo intocado",
         texto_paragrafo(pe) == "O empreendimento  de área diretamente afetada."
         and "".join(t.text for t in pe.iter(q("t"))) ==
         "O empreendimento ocupará 2.721,60 hectares [EIA Vol I-A p. 458] de área diretamente afetada.")
    caso("trecho que não existe não é achado", localizar([pe], "ocupará 3.000 hectares") == [])
    p2 = doc.add_paragraph("A obra dura 4 anos.")._p
    l2 = localizar([p2], "dura 4 anos")
    aplicar(p2, l2[0][1], l2[0][2], "acrescentar", "na fase de implantação [EIA Vol I-A p. 9]", ids, "x")
    caso("acrescentar: w:ins depois do trecho, sem w:del",
         not list(p2.iter(q("del"))) and "".join(t.text for t in p2.iter(q("t"))) ==
         "A obra dura 4 anos na fase de implantação [EIA Vol I-A p. 9].")
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "t.docx"
        doc.save(str(out))
        caso("o .docx com as alterações abre de novo", len(Document(str(out)).paragraphs) == 2)
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--carimbo")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    if not args.carimbo:
        ap.error("informe --carimbo")
    escrever(pasta_projeto.abrir(args.pasta_projeto), args.carimbo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
