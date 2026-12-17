#!/usr/bin/env python3
"""Conferencias sobre o DOCUMENTO REAL (a cartilha renderizada, o PDF, o HTML e o `.docx` limpo).

Os autotestes de exemplos fixos passam sempre e nao dizem nada do documento gerado (8.1). Aqui se
confere o que chega ao leitor, pelo CONTEUDO: o layout que o WeasyPrint paginou (o mesmo que virou
PDF, devolvido pelo `gerar_pdf.py`), o texto e os pixels do PDF, o texto do HTML e do limpo.

As conferencias (decisoes-arquitetura 7.3, 7.4, 8.1, 8.2; design 1.2, 2.3, 4.3, 4.4, 7.1, 8.2, 9.1,
10.1 item 6):
  pendencias     o texto de cada pendencia do `.docx` de entrada (sem as citacoes de dentro), em
                 pedacos de 4 palavras, nao pode aparecer no PDF, no HTML nem no limpo; nao conta o
                 pedaco que esta no que a cartilha deve imprimir (7.5, regra 1: o texto de entrada
                 fora das marcacoes MAIS os textos fixos dela — "nao informado no EIA" na lacuna,
                 "O que e isso?" no conceito —, no lugar e na ordem de leitura; a lista dos textos
                 fixos e lida do codigo da cartilha). Os pedacos da saida sao montados DENTRO de cada
                 bloco (7.5, regra 2: celula, paragrafo, titulo, legenda): no HTML e no limpo pelas
                 etiquetas; no PDF pelas fronteiras reconstruidas pela posicao (CAMINHO_PDF, escolhido
                 uma vez pelos autotestes 1 a 4);
  colchetes      todo colchete da saida e da lista branca ([IMPACTO IRREVERSIVEL], [IRREVERSIVEL])
                 ou estava no `.docx` de entrada fora de marcacao (contado: dois "[sic]" na entrada
                 permitem dois na saida); colchete solto e marcacao cortada falham; o mesmo para
                 `{`, `}` e `custom-style`; e "Fonte: EIA" alem do que a entrada tinha (credito).
                 No PDF (7.6), o documento e lido corrido: saem as faixas de cima e de baixo de
                 cada pagina (folio e cabecalho, pela posicao, com a medida da cartilha) e as
                 paginas se emendam; o [IMPACTO IRREVERSIVEL] vale dividido no espaco do meio, no
                 fim da linha ou da pagina; com hifen dentro, falha (o rotulo nunca leva hifen);
  lacuna         a sentinela `∅LACUNA∅` (ou "LACUNA" com qualquer glifo em volta) nao pode sair;
  box partido    dado-chave, conceito e imagem + legenda inteiros numa pagina; box que passa da
                 pagina (seria cortado) tambem;
  contraste      texto de todo box, cabecalho de tabela, selo e "!" contra o fundo EFETIVAMENTE
                 aplicado (a cadeia de fundos do layout, sobre o branco do papel) >= 3:1; a capa,
                 no pior caso (imagem branca sob a faixa), >= 4,5:1 (texto pequeno) e 3:1 (grande);
  cor            a cor aplicada (estilo computado no layout) de faixas, titulos, fundo e barra de
                 box, cabecalho, zebra, selo e "!" = a que a paleta, a funcao dos tons e o neutro
                 mandam para aquele lugar — calculada pela ORDEM DE LEITURA dos titulos (secao pelo
                 numero; tom t = k/n de cada titulo de 2o nivel), nunca pelas variaveis do CSS;
                 confirmada no PDF (pixel do fundo e da faixa, cor do texto dos titulos), com
                 tolerancia de 1 unidade por canal; elemento sem cor = falha;
  paleta         as conferencias do `verificar_paleta.py` (estrutura, 20 cores, 450 tons, piso);
  glossario      duas colunas (duas posicoes de x) e faixa neutra `#1f2328`;
  fonte          nenhuma fonte fora de Source Serif 4, Source Serif 4 Display e Source Sans 3
                 embutida no PDF, nenhuma caixa de texto com outra familia no layout (a monoespacada
                 cairia, sem aviso, numa fonte do diretorio hermetico) e nenhum <code>, <pre>, <kbd>,
                 <samp> ou <tt> no HTML;
  tabela         nenhuma tabela mais larga que a coluna (ou que a pagina deitada).

A regua (5.3, complemento de 21/10): na ETAPA 2 todo defeito FALHA (o HTML ainda nao tem ajuste);
na ETAPA 3 e na PREVIA, o defeito vem dos ajustes do engenheiro e so AVISA — menos a tabela que nao
cabe na escolha do menu e a paleta, que falham sempre (a falha do PDF, a fonte e a ancora falham
sempre no `gerar_pdf.py`).

Uso:
    python conferir_documento.py --pasta-projeto projetos/<caso> [--modo etapa2|etapa3|previa]
        renderiza o RIMA-acabamento.html (gerar_pdf) em trabalho/acabamento/conferencia.pdf e confere;
        le trabalho/acabamento/conversao.json (pendencias e colchetes da entrada) e, se existir, o
        RIMA-rascunho-limpo.docx.
    python conferir_documento.py --autoteste
Saida: 0 = nada falhou (avisos podem ter saido); 1 = alguma conferencia falhou.
"""
from __future__ import annotations

import argparse
import html as htmllib
import io
import json
import re
import sys
import tempfile
import unicodedata
import zipfile
from collections import Counter, defaultdict
from html.parser import HTMLParser
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import gerar_pdf  # noqa: E402  (poe o FONTCONFIG_FILE antes de qualquer import do weasyprint)
import marcacoes  # noqa: E402
import pasta_projeto  # noqa: E402
from verificar_paleta import carregar_paleta, razao_de_contraste, tons_de_subsecao  # noqa: E402

NEUTRO = "#1f2328"
PX = 0.75                                   # 1 px CSS = 0,75 pt
FAIXA_PT = 7 * 72 / 25.4
LISTA_BRANCA = {"[IMPACTO IRREVERSÍVEL]", "[IRREVERSÍVEL]"}
FAMILIAS = ("Source Serif 4", "Source Serif 4 Display", "Source Sans 3")
FONTES_PDF = ("SourceSerif4", "SourceSans3")          # prefixos do nome embutido, sem hifens
TAGS_CODIGO = ("code", "pre", "kbd", "samp", "tt")
JANELA = 4                                   # palavras por pedaco de pendencia (engenharia 18)
SEMPRE = {"tabela-menu", "paleta"}           # falham ate na etapa 3 (5.3, item 3)
CLARO_CONCEITO = 0.06   # fundo do conceito = a cor clareada a 6% (decisao do autor de 21/10; era 7%)


def tinta_sobre_branco(hexcor, fracao):
    h = hexcor.lstrip("#")
    c = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(round(255 * (1 - fracao) + v * fracao) for v in c)


def hx(rgb):
    return "#%02x%02x%02x" % tuple(int(round(v)) for v in rgb[:3])


def rgb(hexcor):
    h = hexcor.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def perto(a, b, tol=1):
    return all(abs(x - y) <= tol for x, y in zip(rgb(a) if isinstance(a, str) else a,
                                                   rgb(b) if isinstance(b, str) else b))


def norm(s):
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", s).strip()


class Defeito:
    def __init__(self, conferencia, onde, mensagem, chave=None):
        self.conferencia, self.onde, self.mensagem = conferencia, onde, mensagem
        self.chave = chave or conferencia

    def __str__(self):
        return f"[{self.conferencia}] {self.onde}: {self.mensagem}"


# =========================================================================== #
# textos de saida
# =========================================================================== #
def desifenizar(s: str) -> str:
    """Junta a palavra partida no fim da linha (hifen do motor) e tira o hifen opcional."""
    s = s.replace("­", "")
    return re.sub(r"(\w)[-‐‑]\n(\w)", r"\1\2", s)     # hifen-menos, U+2010 e U+2011 (o extrator varia)


def textos_pdf(pdf: Path) -> list:
    import pymupdf
    with pymupdf.open(str(pdf)) as d:
        return [desifenizar(p.get_text()) for p in d]


# --------------------------------------------------------------------------- PDF: posicao do texto
# A faixa de cima e a de baixo de cada pagina (onde a cartilha imprime sozinha o folio e, se houver,
# o texto do cabecalho), com a medida LIDA DO CODIGO DA CARTILHA (7.6, item 3): FAIXA_MM, na altura
# de cada pagina (em pe ou deitada). O corpo nunca chega la: a margem e de 22 mm em cima e 24 embaixo.
def faixa_pt() -> float:
    import exportar_cartilha
    return exportar_cartilha.FAIXA_MM * exportar_cartilha.PT_POR_MM


def linhas_pdf(pdf: Path) -> list:
    """Por pagina, as linhas de texto do PDF na ordem do fluxo, com a caixa: [{"texto", "bbox"}].
    Sai o que esta nas faixas (centro da linha dentro dos 7 mm de cima ou de baixo): o folio e o
    cabecalho, que a cartilha imprime sozinha."""
    import pymupdf
    fx = faixa_pt()
    out = []
    with pymupdf.open(str(pdf)) as d:
        for p in d:
            alt = p.rect.height
            linhas = []
            for b in p.get_text("dict")["blocks"]:
                for ln in b.get("lines", []):
                    t = "".join(s["text"] for s in ln["spans"])
                    if not t.strip():
                        continue
                    y = (ln["bbox"][1] + ln["bbox"][3]) / 2
                    if y < fx or y > alt - fx:
                        continue
                    linhas.append({"texto": t, "bbox": tuple(ln["bbox"])})
            out.append(linhas)
    return out


# 7.5, item 4: o CAMINHO DO PDF na conferencia de pendencias, escolhido UMA VEZ, na implementacao
# (leva 4.3, 08/11/2026), pelo resultado dos autotestes 1 a 4: a reconstrucao das fronteiras pela
# posicao passou nos quatro, entao o PDF usa as regras 1 e 2 (pedacos de 4 palavras dentro de cada
# bloco reconstruido). O programa NAO troca de caminho sozinho: se o autoteste 4 falhar um dia, e
# defeito a corrigir. O caminho alternativo (so a regra 1: a pagina inteira corrida) fica no codigo
# so como registro, em `pendencias_pdf`.
REGRAS_1_E_2, SO_REGRA_1 = "regras 1 e 2", "so a regra 1"
CAMINHO_PDF = REGRAS_1_E_2
FENDA_MAX_PT = 5.0     # fenda vertical maxima entre duas linhas do mesmo bloco (medida: ver blocos_da_pagina)


def grupos_da_pagina(linhas: list) -> list:
    """7.5, item 3: as fronteiras de celula e de paragrafo RECONSTRUIDAS pela posicao do texto.
    Duas linhas sao do mesmo bloco se a fenda vertical entre as caixas e de ate FENDA_MAX_PT (5 pt)
    e, alem disso:
      (a) a segunda vem logo depois da primeira no fluxo do PDF e esta ABAIXO dela (nao ao lado) —
          a linha seguinte do mesmo paragrafo, inclusive quando ele contorna um box ou uma imagem
          flutuante e a linha de baixo comeca em outro x (o WeasyPrint desenha os flutuantes num
          grupo a parte, e as linhas de um paragrafo, seguidas; medido no S11D, p. 33); ou
      (b) as duas se sobrepoem na horizontal.
    Celulas da mesma linha da tabela ficam LADO A LADO (nem (a) nem (b)); celulas de linhas
    seguidas ficam a 7,5 pt ou mais (padding de 5 px em cima e embaixo, mais a borda). Dentro de
    um paragrafo ou de uma celula a fenda e de 0,2 pt a 2,3 pt (medido no S11D, contra o layout).
    O erro possivel e JUNTAR blocos (dois paragrafos seguidos ficam a 3,8 pt e juntam): isso so pode
    dar alarme falso, que e barulhento; o erro silencioso seria PARTIR um bloco por linha, e e esse
    que o autoteste 4 procura. Devolve o texto de cada bloco (linhas na ordem do fluxo, com a
    palavra partida no fim da linha emendada)."""
    n = len(linhas)
    pai = list(range(n))

    def raiz(i):
        while pai[i] != i:
            pai[i] = pai[pai[i]]
            i = pai[i]
        return i
    for i in range(n - 1):                       # (a) a linha seguinte no fluxo, abaixo
        y1, v0 = linhas[i]["bbox"][3], linhas[i + 1]["bbox"][1]
        if v0 >= y1 - 2 and v0 - y1 <= FENDA_MAX_PT:
            pai[raiz(i + 1)] = raiz(i)
    ordem = sorted(range(n), key=lambda i: linhas[i]["bbox"][1])     # (b) sobreposicao horizontal
    for a, i in enumerate(ordem):
        x0, y0, x1, y1 = linhas[i]["bbox"]
        for j in ordem[a + 1:]:
            u0, v0, u1, v1 = linhas[j]["bbox"]
            if v0 - y1 > FENDA_MAX_PT:
                break
            if min(x1, u1) - max(x0, u0) > 0 and max(v0 - y1, y0 - v1) <= FENDA_MAX_PT:
                pai[raiz(j)] = raiz(i)
    grupos = defaultdict(list)
    for i in range(n):
        grupos[raiz(i)].append(i)
    return [sorted(g) for g in sorted(grupos.values(), key=min)]


def blocos_da_pagina(linhas: list) -> list:
    return [desifenizar("\n".join(linhas[k]["texto"] for k in g)) for g in grupos_da_pagina(linhas)]


def blocos_pdf(pdf: Path) -> list:
    return [blocos_da_pagina(ls) for ls in linhas_pdf(pdf)]


HIFEN = ""       # marca do hifen de fim de linha emendado (7.6: dentro do rotulo, e defeito)


class Corrido:
    """O PDF inteiro como um texto so, para o detector de colchetes (7.6): de cada pagina saem as
    faixas (folio e cabecalho, pela posicao, com a medida lida da cartilha) e o fim de uma pagina
    se emenda no comeco da seguinte; a palavra partida no fim da linha (inclusive na virada de
    pagina) e emendada com a marca HIFEN no lugar do hifen. `pagina_de[i]` = pagina do caractere i."""

    def __init__(self, paginas_de_linhas: list):
        partes, pags = [], []
        for n, ls in enumerate(paginas_de_linhas, 1):
            t = "\n".join(l["texto"] for l in ls).replace("­", "") + "\n"
            partes.append(t)
            pags.extend([n] * len(t))
        bruto = "".join(partes)
        out, pg, i = [], [], 0
        for m in re.finditer(r"(?<=\w)[-‐‑]\n(?=\w)", bruto):
            out.append(bruto[i:m.start()])
            pg.extend(pags[i:m.start()])
            out.append(HIFEN)
            pg.append(pags[m.start()])
            i = m.end()
        out.append(bruto[i:])
        pg.extend(pags[i:])
        self.texto, self.pagina_de = "".join(out), pg


def corrido_pdf(pdf: Path) -> Corrido:
    return Corrido(linhas_pdf(pdf))


def pendencias_pdf(pdf: Path) -> list:
    """O que a conferencia de pendencias le do PDF, pelo CAMINHO_PDF fixado acima."""
    return blocos_pdf(pdf) if CAMINHO_PDF == REGRAS_1_E_2 else textos_pdf(pdf)


class _Texto(HTMLParser):
    # spans que a cartilha imprime separados do texto em volta: a nota sai no pe da pagina (bloco
    # proprio); o numero e a legenda do dado-chave saem em linhas proprias; o selo, com margem.
    # Sem o separador, as palavras de um e do outro se colam ("hectaresÁrea") e perdem a fronteira.
    SEPARA = {"nota-rodape": "\n", "dc-num": " ", "dc-leg": " ", "selo": " "}

    def __init__(self):
        super().__init__()
        self.partes, self.fora = [], 0
        self.tags = Counter()
        self.spans = []

    def handle_starttag(self, tag, attrs):
        self.tags[tag] += 1
        if tag == "span":
            cl = (dict(attrs).get("class") or "").split()
            sep = next((self.SEPARA[c] for c in cl if c in self.SEPARA), "")
            self.spans.append(sep)
            self.partes.append(sep)
        if tag in ("style", "script", "head", "title"):
            self.fora += 1
        # fronteira de bloco (7.5, regra 2): paragrafo, item, celula, titulo, div, legenda — uma por
        # linha. O <br> e a quebra de linha do codigo-fonte ficam DENTRO do bloco (viram espaco):
        # partir ali enfraqueceria a conferencia de pendencias em silencio
        if tag in ("p", "li", "td", "th", "h1", "h2", "h3", "h4", "h5", "h6", "div", "figcaption"):
            self.partes.append("\n")
        elif tag == "br":
            self.partes.append(" ")

    def handle_endtag(self, tag):
        if tag == "span" and self.spans:
            self.partes.append(self.spans.pop())
        if tag in ("style", "script", "head", "title"):
            self.fora = max(0, self.fora - 1)

    def handle_data(self, data):
        if not self.fora:
            self.partes.append(data.replace("\r", " ").replace("\n", " "))


def texto_html(html: Path) -> tuple:
    p = _Texto()
    p.feed(html.read_text(encoding="utf-8"))
    return "".join(p.partes), p.tags


def blocos_de(texto: str) -> list:
    """O texto do HTML ou do `.docx` limpo (um bloco por linha) em blocos (7.5, regra 2)."""
    return [b for b in texto.split("\n") if b.strip()]


def texto_docx(docx: Path) -> str:
    with zipfile.ZipFile(docx) as z:
        xml = z.read("word/document.xml").decode("utf-8")
    pars = re.findall(r"<w:p[ >].*?</w:p>", xml, re.S)
    return "\n".join(htmllib.unescape("".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", p))) for p in pars)


# =========================================================================== #
# 7.3 (a) pendencias por pedacos; (c) colchetes; 7.4 lacuna
# =========================================================================== #
def palavras(s):
    return re.findall(r"\w+", norm(s))


def janelas(tokens, n=JANELA):
    if len(tokens) < n:
        return {tuple(tokens)} if len(tokens) >= 2 else set()
    return {tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1)}


def texto_da_pendencia(p: str) -> str:
    """Sem os colchetes de fora, sem a palavra PENDENCIA e sem as citacoes de dentro."""
    s = p.strip()
    if s.startswith("[") and s.endswith("]"):
        s = s[1:-1]
    for a, b in reversed(marcacoes.colchetes(s)):
        s = s[:a] + " " + s[b:]
    return re.sub(r"^\s*PEND[EÊ]NCIA\s*:?", "", s, flags=re.I)


def conferir_pendencias(pendencias: list, saidas: dict, entrada: str, referencia: str | None = None) -> list:
    """`saidas`: {nome: [pagina, ...]}; cada pagina e a lista dos seus BLOCOS (celula, paragrafo,
    titulo, legenda) ou um texto so (um bloco). HTML e limpo tem uma pagina so.
    Regra 2 (7.5): os pedacos de 4 palavras da saida sao montados DENTRO de cada bloco, nunca
    juntando dois. Regra 1: o texto legitimo e `referencia`, o que a cartilha deve imprimir (o Word
    fora das marcacoes mais os textos fixos dela, no lugar e na ordem de leitura —
    `converter_docx_texto.texto_a_imprimir`); sem ela, o Word fora das marcacoes (`entrada`). Os
    pedacos da referencia atravessam as linhas dela, como antes: so tiram alarme, nunca escondem
    pedaco de pendencia que nao esteja no que a cartilha deve imprimir."""
    livres = janelas(palavras(entrada if referencia is None else referencia))
    indice = {}
    for nome, pags in saidas.items():
        for n, pg in enumerate(pags, 1):
            for bloco in ([pg] if isinstance(pg, str) else pg):
                for j in janelas(palavras(bloco)):
                    indice.setdefault(j, []).append((nome, n))
    out = []
    for p in pendencias:
        achados = defaultdict(set)
        exemplo = {}
        for j in janelas(palavras(texto_da_pendencia(p))) - livres:
            for nome, n in indice.get(j, ()):
                achados[nome].add(n)
                exemplo.setdefault(nome, " ".join(j))
        for nome, pags in achados.items():
            onde = (f"PDF, p. {', '.join(map(str, sorted(pags)))}" if nome == "PDF" else nome)
            out.append(Defeito("pendencias", onde, f"pedaço da pendência '{p[:70]}…' impresso: "
                               f"'…{exemplo[nome]}…'", chave=f"pendencias:{nome}:{p[:40]}"))
    for nome, pags in saidas.items():
        for n, pg in enumerate(pags, 1):
            t = pg if isinstance(pg, str) else "\n".join(pg)
            if re.search(r"PEND[EÊ]NCIA", t) and not re.search(r"PEND[EÊ]NCIA", entrada):
                out.append(Defeito("pendencias", f"{nome}" + (f", p. {n}" if nome == "PDF" else ""),
                                   "a palavra PENDÊNCIA saiu impressa", chave=f"pendencias:{nome}:palavra"))
    return out


def expressoes_de_colchete(t: str, com_posicao: bool = False):
    """Colchetes da saida: os pares balanceados (com o que ha dentro, espacos normalizados — espaco
    e quebra de linha contam como um espaco so, 7.6 item 2) e os colchetes soltos (o fim de uma
    marcacao cortada). Com `com_posicao`, cada um vem como (posicao no texto original, texto)."""
    t1, orig, esp = [], [], False
    for i, ch in enumerate(t):
        if ch.isspace():
            if not esp:
                t1.append(" ")
                orig.append(i)
            esp = True
        else:
            t1.append(ch)
            orig.append(i)
            esp = False
    t1 = "".join(t1)
    pares, pilha, soltos = [], [], []
    for i, ch in enumerate(t1):
        if ch == "[":
            pilha.append(i)
        elif ch == "]":
            if pilha:
                a = pilha.pop()
                if not pilha:
                    pares.append((orig[a], t1[a:i + 1]))
            else:
                soltos.append((orig[i], t1[max(0, i - 50):i + 1]))
    soltos += [(orig[a], t1[a:a + 50]) for a in pilha]
    if com_posicao:
        return pares, soltos
    return [e for _p, e in pares], [s for _p, s in soltos]


def conferir_colchetes(saidas: dict, colchetes_entrada: dict, entrada: str) -> list:
    """`saidas`: {nome: [texto por pagina]} ou, para o PDF, um `Corrido` (o documento inteiro, com
    as faixas tiradas e as paginas emendadas: 7.6). O rotulo da lista branca vale inteiro ou
    dividido no espaco do meio — no fim da linha ou no fim da pagina, com nada entre as metades
    alem de espaco, quebra de linha ou a faixa (folio e cabecalho) que saiu. Rotulo com hifen
    dentro (a marca HIFEN) e defeito; a metade sozinha fica sem par; palavra entre as metades
    forma outro colchete, que nao esta na lista branca nem na entrada."""
    permitido = Counter()
    for expr, n in (colchetes_entrada or {}).items():
        e = re.sub(r"\s+", " ", expr)
        if marcacoes.classificar(e[1:-1]) in ("citacao", "pendencia", "sugestao_imagem", "aviso_mapa") \
                or norm(e).startswith("[inserir aqui"):
            continue               # marcacao redigitada nao e colchete do engenheiro (3.2, item 3)
        permitido[e] += n
    chaves_ent = {s: entrada.count(s) for s in ("{", "}", "custom-style")}
    fonte_ent = len(re.findall(r"Fonte\s*:\s*EIA", entrada))
    out = []
    for nome, pags in saidas.items():
        vistos, soltos_tot, hifen = Counter(), [], []
        lugar = defaultdict(list)
        chaves = Counter()
        fonte = 0
        if isinstance(pags, Corrido):
            unidades = [(pags.texto, lambda i, c=pags: c.pagina_de[min(i, len(c.pagina_de) - 1)])]
        else:
            unidades = [(t, lambda i, n=n: n) for n, t in enumerate(pags, 1)]
        for t, pagina in unidades:
            pares, soltos = expressoes_de_colchete(t, com_posicao=True)
            for pos, e in pares:
                n = pagina(pos)
                if HIFEN in e:
                    sem = e.replace(HIFEN, "")
                    if sem in LISTA_BRANCA:
                        hifen.append((n, sem))
                        continue
                    e = sem
                vistos[e] += 1
                lugar[e].append(n)
            soltos_tot += [(pagina(pos), s.replace(HIFEN, "‐")) for pos, s in soltos]
            t = t.replace(HIFEN, "")
            for s in chaves_ent:
                chaves[s] += t.count(s)
            fonte += len(re.findall(r"Fonte\s*:\s*EIA", t))
        for n, e in hifen:
            out.append(Defeito("colchetes", nome + (f", p. {n}" if nome == "PDF" else ""),
                               f"rótulo '{e}' partido com hífen no fim da linha (o rótulo nunca leva hífen: "
                               "design 8.3)", chave=f"colchetes:{nome}:hifen"))
        for e, n in vistos.items():
            if e in LISTA_BRANCA:
                continue
            if n > permitido.get(e, 0):
                pg = f", p. {', '.join(map(str, sorted(set(lugar[e]))[:6]))}" if nome == "PDF" else ""
                out.append(Defeito("colchetes", nome + pg, f"'{e[:90]}' aparece {n} vez(es); o .docx de entrada "
                                   f"tinha {permitido.get(e, 0)} fora de marcação", chave=f"colchetes:{nome}:{e[:40]}"))
        for n, s in soltos_tot:
            out.append(Defeito("colchetes", nome + (f", p. {n}" if nome == "PDF" else ""),
                               f"colchete sem par (marcação cortada?): '…{s.strip()}'", chave=f"colchetes:{nome}:solto"))
        for s, n in chaves.items():
            if n > chaves_ent[s]:
                out.append(Defeito("colchetes", nome, f"'{s}' aparece {n} vez(es); a entrada tinha {chaves_ent[s]}",
                                   chave=f"colchetes:{nome}:{s}"))
        if fonte > fonte_ent:
            out.append(Defeito("colchetes", nome, f"'Fonte: EIA' (crédito) aparece {fonte} vez(es); a entrada "
                               f"tinha {fonte_ent} fora de marcação", chave=f"colchetes:{nome}:fonte"))
    return out


def conferir_lacuna(saidas: dict, entrada: str) -> list:
    ent = len(re.findall(r"LACUNA", entrada))
    out = []
    for nome, pags in saidas.items():
        pg = [n for n, t in enumerate(pags, 1) for _ in re.findall(r"LACUNA|∅", t)]
        if len(pg) > ent:
            onde = nome + (f", p. {', '.join(map(str, sorted(set(pg))))}" if nome == "PDF" else "")
            out.append(Defeito("lacuna", onde, f"a sentinela de lacuna saiu impressa {len(pg)} vez(es)",
                               chave=f"lacuna:{nome}"))
    return out


# =========================================================================== #
# layout: percorrer o documento renderizado em ordem de leitura
# =========================================================================== #
def classes(el):
    return (el.get("class") or "").split() if el is not None else []


def cor_de(style, chave):
    from weasyprint.draw.color import get_color
    c = get_color(style, chave)
    if c is None:
        return None, 0.0
    r, g, b = c.to("srgb").coordinates
    return (r * 255, g * 255, b * 255), float(c.alpha)


def texto_el(el):
    return " ".join("".join(el.itertext()).split())


class Leitura:
    """O documento renderizado em ordem de leitura: cada caixa com a pagina, a cadeia de
    ancestrais (caixas) e a ordem da primeira aparicao de cada elemento."""

    def __init__(self, doc):
        self.doc = doc
        self.caixas = []              # (pagina, caixa, ancestrais)
        self.ordem = {}               # id(el) -> (indice, el)
        self.paginas_de = defaultdict(set)
        self.primeira_da_pagina = {}
        for n, pg in enumerate(doc.pages, 1):
            self._andar(n, pg._page_box, [])

    def _andar(self, n, caixa, anc):
        el = getattr(caixa, "element", None)
        self.caixas.append((n, caixa, anc))
        tag = getattr(caixa, "element_tag", "") or ""
        if el is not None and tag and "::" not in tag and not tag.startswith("@"):
            if id(el) not in self.ordem:
                self.ordem[id(el)] = (len(self.ordem), el)
            self.paginas_de[id(el)].add(n)
        # a regiao da pagina e a do PRIMEIRO TEXTO do documento nela (nao a do invólucro <section>,
        # que vem antes do proprio titulo na ordem; nem a do folio, que esta fora do documento)
        if (type(caixa).__name__ == "TextBox" and caixa.text.strip() and n not in self.primeira_da_pagina
                and el is not None and id(el) in self.ordem
                and any(getattr(a, "element_tag", "") == "html" for a in anc)):
            self.primeira_da_pagina[n] = self.ordem[id(el)][0]
        for c in getattr(caixa, "children", None) or []:
            self._andar(n, c, anc + [caixa])


def regioes(lt: Leitura, paleta: dict):
    """Para cada elemento (pela ordem de leitura): a regiao e a cor que a paleta manda.
    Secao pelo NUMERO do titulo de 1o nivel depois dos pre-textuais (design 4.5); tom t = k/n de
    cada titulo de 2o nivel (design 4.1, complemento de 09/10); neutro nos pre-textuais, no
    glossario e nos titulos sem numero valido (4.2, 4.5, 7.1). Devolve (marcos, fn) com
    fn(indice) -> {"regiao", "principal", "sub", "abertura"}."""
    eventos = []                   # (indice, tipo, dados)
    itens =sorted(lt.ordem.values(), key=lambda x: x[0])
    anc_de = {}
    for _n, cx, anc in lt.caixas:
        el = getattr(cx, "element", None)
        if el is not None and id(el) not in anc_de:
            anc_de[id(el)] = [getattr(a, "element", None) for a in anc]
    vistos = set()
    for idx, el in itens:
        if el.tag not in ("h2", "h3"):
            continue
        ancs = anc_de.get(id(el), [])
        pre = any("capa" in classes(a) or "pretextual" in classes(a) or (a is not None and a.get("id") == "TOC")
                  for a in ancs)
        if pre:
            continue
        t = texto_el(el)
        if el.tag == "h2":
            m = re.match(r"^\s*(\d+)\.?\s+\S", t)
            n = int(m.group(1)) if m else None
            if n is not None and 1 <= n <= 10 and n not in vistos and n in paleta and norm(t) != "glossario":
                vistos.add(n)
                eventos.append((idx, "secao", n))
            else:
                eventos.append((idx, "neutra", t))
        else:
            eventos.append((idx, "sub", t))
    # n de cada secao = quantos titulos de 2o nivel ate o proximo de 1o nivel
    tons = {}
    for j, (idx, tipo, dado) in enumerate(eventos):
        if tipo == "secao":
            subs = []
            for idx2, tipo2, _d in eventos[j + 1:]:
                if tipo2 in ("secao", "neutra"):
                    break
                subs.append(idx2)
            p = paleta[dado]
            ts = tons_de_subsecao(p["principal"], p["limite"], len(subs)) if subs else []
            tons[idx] = (p["principal"], dict(zip(subs, ts)))
    corpo_ini = eventos[0][0] if eventos else None

    def em(idx, el=None):
        ancs = anc_de.get(id(el), []) if el is not None else []
        if any("capa" in classes(a) for a in ancs) or (el is not None and "capa" in classes(el)):
            return {"regiao": "capa", "principal": None, "sub": None}
        if corpo_ini is None or idx < corpo_ini or any("pretextual" in classes(a) or (a is not None and a.get("id") == "TOC")
                                                       for a in ancs):
            return {"regiao": "pre", "principal": NEUTRO, "sub": NEUTRO}
        sec = None
        for e in eventos:
            if e[0] > idx:
                break
            if e[1] in ("secao", "neutra"):
                sec = e
        if sec is None or sec[1] == "neutra":
            return {"regiao": "neutra", "principal": NEUTRO, "sub": NEUTRO}
        principal, subs = tons[sec[0]]
        sub = principal
        for k, t in subs.items():
            if k <= idx:
                sub = t
        return {"regiao": f"sec{sec[2]}", "principal": principal, "sub": sub, "secao": sec[2], "abre": sec[0]}
    return eventos, em


# =========================================================================== #
# 8.1 / design 1.2, 9.1: box partido; caixa que passa da pagina
# =========================================================================== #
def local_de(lt: Leitura, idx: int) -> str:
    tit = ""
    for i, el in sorted(lt.ordem.values(), key=lambda x: x[0]):
        if i > idx:
            break
        if el.tag in ("h2", "h3", "h4"):
            tit = texto_el(el)
    return tit[:70] or "início do documento"


def nome_box(el):
    cl = classes(el)
    if "DadoChave" in cl:
        return "dado-chave"
    if "Conceito" in cl:
        return "conceito"
    return "imagem + legenda"


def conferir_boxes(lt: Leitura) -> tuple:
    out, n = [], 0
    alvos = {}
    for pg, cx, _anc in lt.caixas:
        el = getattr(cx, "element", None)
        if el is None or getattr(cx, "element_tag", "") != "div":
            continue
        cl = classes(el)
        if not ({"DadoChave", "Conceito", "figura"} & set(cl)):
            continue
        alvos.setdefault(id(el), (el, []))[1].append((pg, cx))
    for k, (el, pedacos) in alvos.items():
        n += 1
        pags = sorted({p for p, _ in pedacos})
        idx = lt.ordem[k][0]
        onde = f"{local_de(lt, idx)} — {nome_box(el)} '{texto_el(el)[:50]}'"
        if len(pags) > 1:
            out.append(Defeito("box partido", onde, f"partido entre as páginas {pags[0]} e {pags[-1]}",
                               chave=f"partido:{el.get('data-rima-id') or el.get('id') or idx}"))
            continue
        pg, cx = pedacos[0]
        pagina = lt.doc.pages[pg - 1]
        base = (cx.border_box_y() + cx.border_height()) * PX
        if base > pagina.height * PX - FAIXA_PT:
            out.append(Defeito("box partido", onde, f"passa da área da página {pg} ({base:.0f} pt de "
                               f"{pagina.height * PX:.0f}): seria cortado",
                               chave=f"cortado:{el.get('data-rima-id') or el.get('id') or idx}"))
    return out, n


# =========================================================================== #
# 8.2 contraste no fundo efetivo; design 10.1 item 6 (capa)
# =========================================================================== #
def fundo_efetivo(cadeia) -> tuple:
    """A cor de fundo que o leitor ve atras de uma caixa: os fundos da cadeia, de fora para
    dentro, compostos sobre o branco do papel (a imagem sob a faixa da capa conta como branca —
    o pior caso para texto claro, design 10.1 item 6)."""
    r = (255.0, 255.0, 255.0)
    for cx in cadeia:
        st = getattr(cx, "style", None)
        if st is None:
            continue
        c, a = cor_de(st, "background_color")
        if c is not None and a > 0:
            r = tuple(a * x + (1 - a) * y for x, y in zip(c, r))
    return r


def _alvo_contraste(el):
    cl = classes(el)
    if el.tag == "th":
        return "cabeçalho de tabela", 3.0
    for c, nome in (("DadoChave", "dado-chave"), ("Conceito", "conceito"), ("selo", "selo IRREVERSÍVEL"),
                    ("capa-faixa", "capa")):
        if c in cl:
            return nome, None if c == "capa-faixa" else 3.0
    return None, None


def conferir_contraste(lt: Leitura) -> tuple:
    out, vistos = [], {}
    for pg, cx, anc in lt.caixas:
        if type(cx).__name__ != "TextBox" or not cx.text.strip():
            continue
        cadeia = anc + [cx]
        alvo, el_alvo, regua = None, None, None
        for a in reversed(cadeia):
            el = getattr(a, "element", None)
            if el is None:
                continue
            tag = getattr(a, "element_tag", "") or ""
            if tag.endswith("::before") and any("ImpactoResidual" in classes(getattr(y, "element", None)) for y in anc):
                alvo, el_alvo, regua = "marcador '!' do impacto residual", el, 3.0
                break
            nome, r = _alvo_contraste(el)
            if nome:
                alvo, el_alvo, regua = nome, el, r
                if el.tag == "th":            # uma linha por tabela, nao por celula
                    tab = next((getattr(y, "element", None) for y in reversed(anc)
                                if getattr(y, "element_tag", "") == "table"), None)
                    el_alvo = tab if tab is not None else el
                break
        if alvo is None:
            continue
        cor, _a = cor_de(cx.style, "color")
        fundo = fundo_efetivo(cadeia)
        razao = razao_de_contraste(hx(cor), hx(fundo))
        if regua is None:                       # capa: 3:1 texto grande, 4,5:1 texto pequeno
            tam = cx.style["font_size"] * PX
            negrito = cx.style["font_weight"] >= 700
            regua = 3.0 if tam >= 18 or (tam >= 14 and negrito) else 4.5
        k = (id(el_alvo), pg)
        v = vistos.setdefault(id(el_alvo), {"el": el_alvo, "alvo": alvo, "pior": None, "pg": pg})
        if v["pior"] is None or razao / regua < v["pior"][0] / v["pior"][1]:
            v["pior"] = (razao, regua, hx(cor), hx(fundo), pg, cx.text.strip()[:30])
    for k, v in vistos.items():
        razao, regua, c, f, pg, txt = v["pior"]
        if razao + 1e-9 < regua:
            idx = lt.ordem[k][0] if k in lt.ordem else 0
            sem_fundo = " (texto sem fundo de cor)" if f == "#ffffff" else ""
            out.append(Defeito("contraste", f"p. {pg}, {local_de(lt, idx)} — {v['alvo']}",
                               f"texto {c} sobre {f}{sem_fundo}: {razao:.2f}:1, abaixo de {regua:g}:1 ('{txt}')",
                               chave=f"contraste:{v['el'].get('data-rima-id') or idx}"))
    return out, len(vistos)


# =========================================================================== #
# design 4.3: cor aplicada x cor que a paleta manda; confirmada no PDF
# =========================================================================== #
class Pixels:
    def __init__(self, pdf: Path, zoom=2):
        import pymupdf
        self.d, self.zoom, self.cache, self._spans = pymupdf.open(str(pdf)), zoom, {}, {}

    def em(self, pg, x_pt, y_pt):
        import pymupdf
        if pg not in self.cache:
            self.cache = {pg: self.d[pg - 1].get_pixmap(matrix=pymupdf.Matrix(self.zoom, self.zoom), alpha=False)}
        pm = self.cache[pg]
        x, y = int(x_pt * self.zoom), int(y_pt * self.zoom)
        x, y = min(max(x, 0), pm.width - 1), min(max(y, 0), pm.height - 1)
        return pm.pixel(x, y)[:3]

    def spans(self, pg):
        if pg not in self._spans:
            self._spans[pg] = [s for b in self.d[pg - 1].get_text("dict")["blocks"] for ln in b.get("lines", [])
                               for s in ln["spans"] if s["text"].strip()]
        return self._spans[pg]


def esperado_de(el, tag, reg) -> list:
    """[(o que, propriedade do estilo, cor esperada, ponto do pixel ou None)]"""
    cl = classes(el)
    p, s = reg["principal"], reg["sub"]
    if "::" in tag:
        if tag.endswith("::before") and el.tag == "p" and reg["regiao"].startswith("sec"):
            return [("marcador '!'", "background_color", s, None)]
        return []
    if el.tag == "h2" and reg["regiao"] in ("neutra",) or el.tag == "h2" and reg["regiao"].startswith("sec"):
        return [("título da seção", "color", p, "texto")]
    if el.tag in ("h3", "h4") and reg["regiao"] != "capa":
        return [("título", "color", s, "texto")]
    if "Conceito" in cl:
        return [("barra do conceito", "border_left_color", s, "barra"),
                ("fundo do conceito", "background_color", tinta_sobre_branco(s, CLARO_CONCEITO), "fundo-conceito")]
    if "DadoChave" in cl:
        return [("fundo do dado-chave", "background_color", s, "fundo-dc")]
    if el.tag == "th":
        return [("cabeçalho de tabela", "background_color", s, "canto")]
    if "selo" in cl:
        return [("selo IRREVERSÍVEL", "background_color", s, None)]
    return []


def ponto_do_pixel(cx, tipo):
    x, y = cx.border_box_x() * PX, cx.border_box_y() * PX
    h = cx.border_height() * PX
    if tipo == "barra":
        return x + cx.border_left_width * PX / 2, y + h / 2
    if tipo == "fundo-conceito":
        return x + (cx.border_left_width + cx.padding_left / 2) * PX, y + h / 2
    if tipo == "fundo-dc":
        return x + cx.padding_left * PX / 2, y + h / 2
    if tipo == "canto":
        return x + 2, y + 2
    if tipo == "zebra":
        return x + 2, y + 2
    return None


def conferir_cor(lt: Leitura, pdf: Path, paleta: dict) -> tuple:
    _eventos, em = regioes(lt, paleta)
    px = Pixels(pdf)
    out, n = [], 0
    feitos = set()
    for pg, cx, anc in lt.caixas:
        el = getattr(cx, "element", None)
        if el is None:
            continue
        tag = getattr(cx, "element_tag", "")
        idx = lt.ordem.get(id(el), (0,))[0]
        reg = em(idx, el)
        if reg["regiao"] == "capa":
            continue
        itens = esperado_de(el, tag, reg)
        # zebra: linha par do corpo de tabela.zebra
        if el.tag == "tr" and anc and any("zebra" in classes(getattr(a, "element", None)) for a in anc):
            corpo = [a for a in anc if getattr(a, "element_tag", "") == "tbody"]
            if corpo and getattr(corpo[-1], "element", None) is not None:
                # posicao no DOM (nth-child), nao na pagina: a tabela partida recomeca o grupo
                linhas = [c for c in corpo[-1].element if c.tag == "tr"]
                pos = next((i for i, c in enumerate(linhas) if c is el), None)
                if pos is not None and pos % 2 == 1:
                    itens = [("zebra da tabela", "background_color", tinta_sobre_branco(reg["sub"], 0.08), "zebra")]
        for oque, prop, esp, ponto in itens:
            if esp is None:
                continue
            chave = (id(el), tag, prop, pg)
            if chave in feitos:
                continue
            feitos.add(chave)
            n += 1
            onde = f"p. {pg}, {local_de(lt, idx)} — {oque}"
            ch = f"cor:{el.get('data-rima-id') or idx}:{prop}"
            if ponto == "texto":
                for t in _textos(cx):
                    c, a = cor_de(t.style, "color")
                    if c is None or a == 0 or not perto(hx(c), esp, 0):
                        out.append(Defeito("cor", onde, f"aplicada {hx(c) if c else 'nenhuma'}, a paleta manda {esp}", chave=ch))
                        break
                    if not _texto_no_pdf(px, pg, t, esp):
                        out.append(Defeito("cor", onde, f"no PDF o texto '{t.text.strip()[:20]}' não sai em {esp}", chave=ch))
                        break
                continue
            c, a = cor_de(cx.style, prop)
            if prop == "border_left_color" and cx.border_left_width == 0:
                c, a = None, 0
            if c is None or a < 0.999:
                out.append(Defeito("cor", onde, f"sem cor aplicada (a paleta manda {esp})", chave=ch))
                continue
            if not perto(hx(c), esp, 0):
                out.append(Defeito("cor", onde, f"aplicada {hx(c)}, a paleta manda {esp}", chave=ch))
                continue
            pt = ponto_do_pixel(cx, ponto) if ponto else None
            if pt:
                pix = px.em(pg, *pt)
                if not perto(pix, esp):
                    out.append(Defeito("cor", onde, f"no PDF o pixel é {hx(pix)}, a paleta manda {esp}", chave=ch))
    # faixas: em cima e embaixo de cada pagina; a de cima some na abertura de secao (acervo,
    # "Cabecalho e rodape"); sem faixa na capa e nos pre-textuais
    aberturas = {min(lt.paginas_de[id(el)]) for _i, el in lt.ordem.values()
                 if el.tag == "h2" and em(lt.ordem[id(el)][0], el)["regiao"].startswith("sec")
                 and em(lt.ordem[id(el)][0], el).get("abre") == lt.ordem[id(el)][0]}
    for npg, pagina in enumerate(lt.doc.pages, 1):
        idx = lt.primeira_da_pagina.get(npg)
        el0 = next((el for i, el in lt.ordem.values() if i == idx), None)
        reg = em(idx, el0) if idx is not None else {"regiao": "pre"}
        w, h = pagina.width * PX, pagina.height * PX
        if reg["regiao"] in ("capa", "pre"):
            esperado = (None, None)
        else:
            cor = reg["principal"]
            esperado = (None if npg in aberturas else cor, cor)
        for lado, y, esp in (("de cima", FAIXA_PT / 2, esperado[0]), ("de baixo", h - FAIXA_PT / 2, esperado[1])):
            if reg["regiao"] == "capa":
                continue
            n += 1
            pix = px.em(npg, w / 2, y)
            alvo = esp or "#ffffff"
            if not perto(pix, alvo):
                o = f"faixa {lado}" if esp else f"sem faixa {lado}"
                out.append(Defeito("cor", f"p. {npg}", f"{o}: o pixel é {hx(pix)}, a paleta manda {alvo}"
                                   + (" (abertura de seção: a faixa de cima some)" if lado == "de cima" and npg in aberturas else ""),
                                   chave=f"faixa:{npg}:{lado}"))
    return out, n


def _textos(cx):
    """O texto de um titulo, sem o que tem fundo proprio (o selo IRREVERSIVEL dentro do titulo)."""
    pilha = [cx]
    while pilha:
        b = pilha.pop()
        if b is not cx and "selo" in classes(getattr(b, "element", None)):
            continue
        if type(b).__name__ == "TextBox" and b.text.strip():
            yield b
        pilha.extend(getattr(b, "children", None) or [])


def _texto_no_pdf(px: Pixels, pg, t, esp) -> bool:
    """O span do PDF com o MESMO texto, dentro da caixa (a caixa de linha do numero de 88 pt e mais
    alta que o glifo e alcanca o paragrafo de baixo: casar so pela posicao pega o span errado)."""
    x0, y0 = t.position_x * PX, t.position_y * PX
    x1, y1 = x0 + t.width * PX, y0 + t.height * PX
    alvo = re.sub(r"\s+", "", t.text)[:6]
    for s in px.spans(pg):
        bx = s["bbox"]
        cxm, cym = (bx[0] + bx[2]) / 2, (bx[1] + bx[3]) / 2
        txt = re.sub(r"\s+", "", s["text"])
        if x0 - 2 <= cxm <= x1 + 2 and y0 - 2 <= cym <= y1 + 2 and alvo and (txt.startswith(alvo) or alvo.startswith(txt[:6])):
            c = s["color"]
            return perto(((c >> 16) & 255, (c >> 8) & 255, c & 255), esp)
    return True        # sem span correspondente (glifo so de espaco): nada a comparar


# =========================================================================== #
# design 4.4 paleta; 7.1 glossario; 8.2 fonte; 2.3 tabela
# =========================================================================== #
def conferir_paleta(caminho=None) -> list:
    """Design 4.4: as mesmas quatro conferencias do `verificar_paleta.py`, chamadas pela geracao."""
    import verificar_paleta as vp
    falhas = []
    calado = lambda *_a: None   # noqa: E731
    args = vp.construir_parser().parse_args([] if caminho is None else ["--paleta", str(caminho)])
    try:
        secoes = vp.carregar_paleta(args.paleta)
    except (IOError, ValueError) as e:
        return [Defeito("paleta", "paleta oficial", f"não consegui ler a paleta: {e}", chave="paleta")]
    vp.verificar_estrutura(secoes, args.paleta, falhas, calado)
    razoes = vp.verificar_20_cores(secoes, falhas, calado)
    vp.verificar_funcao_geradora(secoes, args.max_subsecoes, falhas, calado)
    vp.verificar_piso(razoes, falhas, calado)
    return [Defeito("paleta", "paleta oficial", str(f), chave="paleta") for f in falhas]


def conferir_glossario(lt: Leitura) -> tuple:
    """Design 7.1, item 3: o glossario sai em duas colunas. A faixa neutra das paginas dele e
    conferida com as outras faixas (conferir_cor)."""
    xs, n_verb, cols = set(), 0, None
    tem_titulo = any(el.tag == "h2" and norm(texto_el(el)) == "glossario" for _i, el in lt.ordem.values())
    for pg, cx, _anc in lt.caixas:
        el = getattr(cx, "element", None)
        if el is None or getattr(cx, "element_tag", "") != "div":
            continue
        cl = classes(el)
        if "verbetes" in cl and cols != 2:      # o multicoluna gera mais de uma caixa do elemento
            cols = cx.style["column_count"]
        if "verbete" in cl and id(el) not in xs:
            n_verb += 1
            xs.add(id(el))
            xs.add(("x", round(cx.border_box_x() * PX)))
    if not tem_titulo and n_verb == 0:
        return [], 0
    xs = {x[1] for x in xs if isinstance(x, tuple)}
    out = []
    if n_verb == 0:
        out.append(Defeito("glossario", "glossário", "o título 'Glossário' existe, mas os verbetes não saíram "
                           "no layout do glossário (duas colunas, por letra)"))
    elif cols != 2:
        out.append(Defeito("glossario", "glossário", f"não sai em duas colunas (column-count {cols})"))
    elif n_verb >= 2 and len({round(x / 20) for x in xs}) < 2:
        out.append(Defeito("glossario", "glossário", f"os {n_verb} verbetes saem numa coluna só (x = {sorted(xs)})"))
    return out, n_verb


def conferir_fontes(lt: Leitura, pdf: Path, tags_html: Counter) -> tuple:
    import pymupdf
    out = []
    with pymupdf.open(str(pdf)) as d:
        for n, p in enumerate(d, 1):
            for f in p.get_fonts():
                nome = f[3].split("+")[-1].replace("-", "").replace(",", "")
                if not nome.startswith(FONTES_PDF):
                    out.append(Defeito("fonte", f"PDF, p. {n}", f"fonte embutida fora do desenho: {f[3]}",
                                       chave=f"fonte:{f[3]}"))
    vistos = set()
    for pg, cx, _anc in lt.caixas:
        if type(cx).__name__ != "TextBox" or not cx.text.strip():
            continue
        fam = cx.style["font_family"]
        if not fam or fam[0] not in FAMILIAS:
            k = (fam[0] if fam else "", pg)
            if k not in vistos:
                vistos.add(k)
                out.append(Defeito("fonte", f"p. {pg}", f"texto '{cx.text.strip()[:30]}' na família "
                                   f"'{fam[0] if fam else '?'}' (monoespaçada ou fora do desenho)",
                                   chave=f"fonte-layout:{k[0]}"))
    for t in TAGS_CODIGO:
        if tags_html.get(t):
            out.append(Defeito("fonte", "HTML", f"{tags_html[t]} elemento(s) <{t}> (fonte de código)", chave=f"tag:{t}"))
    return out, sum(1 for _p, cx, _a in lt.caixas if type(cx).__name__ == "TextBox")


def conferir_tabelas(lt: Leitura) -> tuple:
    """Uma linha por tabela (com as paginas em que ela passa da largura), nao uma por pagina."""
    out, n, por_tabela = [], 0, {}
    for pg, cx, anc in lt.caixas:
        el = getattr(cx, "element", None)
        if el is None or el.tag != "table" or type(cx).__name__ != "TableBox":
            continue
        n += 1
        pagina = lt.doc.pages[pg - 1]
        limite = (pagina.width - pagina._page_box.margin_right) * PX
        direita = (cx.border_box_x() + cx.border_width()) * PX
        cont = next((a for a in reversed(anc) if type(a).__name__ in ("BlockBox",)), None)
        larg_cont = (cont.width * PX) if cont is not None else None
        if direita > limite + 0.5 or (larg_cont and cx.border_width() * PX > larg_cont + 0.5):
            if id(el) in por_tabela:
                por_tabela[id(el)][0].append(pg)
                continue
            idx = lt.ordem[id(el)][0]
            menu = any(a.get("data-ajuste-tabela") for a in [getattr(x, "element", None) for x in anc] + [el] if a is not None)
            por_tabela[id(el)] = ([pg], el, idx, menu, cx.border_width() * PX)
    for pags, el, idx, menu, larg in por_tabela.values():
        cab = [texto_el(c) for c in el.iter("th")][:2]
        onde = f"p. {pags[0]}" if len(pags) == 1 else f"pp. {pags[0]}–{pags[-1]}"
        out.append(Defeito("tabela-menu" if menu else "tabela", f"{onde}, {local_de(lt, idx)}",
                           f"a tabela que começa com '{' | '.join(cab)}' não cabe na largura "
                           f"({larg:.0f} pt){' no tamanho escolhido no menu' if menu else ''}",
                           chave=f"tabela:{el.get('id') or idx}"))
    return out, n


# =========================================================================== #
# tudo
# =========================================================================== #
def paleta_dict():
    return {s.numero: {"principal": s.principal, "limite": s.limite} for s in carregar_paleta()}


def conferir(doc, pdf: Path, html: Path, conv: dict | None = None, limpo: Path | None = None,
             modo: str = "etapa2", pendencias=None, entrada=None, colchetes_entrada=None,
             referencia=None) -> dict:
    """Todas as conferencias. Devolve {"falhas": [...], "avisos": [...], "contagens": {...}}."""
    conv = conv or {}
    pendencias = conv.get("pendencias_texto", []) if pendencias is None else pendencias
    entrada = conv.get("texto_entrada_fora_de_marcacao", "") if entrada is None else entrada
    referencia = conv.get("texto_a_imprimir") if referencia is None else referencia
    colchetes_entrada = conv.get("colchetes_entrada", {}) if colchetes_entrada is None else colchetes_entrada
    th, tags = texto_html(html)
    saidas = {"PDF": textos_pdf(pdf), "HTML": [th]}
    blocos = {"PDF": pendencias_pdf(pdf), "HTML": [blocos_de(th)]}
    if limpo is not None and Path(limpo).exists():
        saidas["limpo"] = [texto_docx(Path(limpo))]
        blocos["limpo"] = [blocos_de(saidas["limpo"][0])]
    defeitos, cont = [], {}
    d = conferir_pendencias(pendencias, blocos, entrada, referencia)
    defeitos += d
    cont["pendencias"] = (len(pendencias), len(d))
    colch = dict(saidas, PDF=corrido_pdf(pdf))         # 7.6: o PDF corrido, sem as faixas
    d = conferir_colchetes(colch, colchetes_entrada, entrada)
    defeitos += d
    cont["colchetes"] = (sum(len(expressoes_de_colchete(t)[0]) for p in colch.values()
                             for t in ([p.texto] if isinstance(p, Corrido) else p)), len(d))
    d = conferir_lacuna(saidas, entrada)
    defeitos += d
    cont["lacuna"] = (len(saidas), len(d))
    d = conferir_paleta()
    defeitos += d
    cont["paleta"] = (20, len(d))
    lt = Leitura(doc)
    pal = paleta_dict()
    for nome, fn in (("box partido", lambda: conferir_boxes(lt)), ("contraste", lambda: conferir_contraste(lt)),
                     ("cor", lambda: conferir_cor(lt, pdf, pal)), ("glossario", lambda: conferir_glossario(lt)),
                     ("fonte", lambda: conferir_fontes(lt, pdf, tags)), ("tabela", lambda: conferir_tabelas(lt))):
        d, n = fn()
        defeitos += d
        cont[nome] = (n, len(d))
    falhas, avisos = [], []
    for df in defeitos:
        (falhas if modo == "etapa2" or df.conferencia in SEMPRE else avisos).append(df)
    return {"falhas": falhas, "avisos": avisos, "contagens": cont}


def resumo(r: dict) -> list:
    out = []
    for nome, (n, d) in r["contagens"].items():
        out.append(f"    {nome}: {n} conferido(s), {d} defeito(s)")
    out += [f"FALHOU — {f}" for f in r["falhas"]]
    out += [f"AVISO (ajuste do engenheiro; o PDF sai) — {a}" for a in r["avisos"]]
    return out


# =========================================================================== #
# autoteste
# =========================================================================== #
# 7.5, autoteste 1: o caso real da p. 50 do PDF de conferencia do S11D (etapa 2, skill 4.2, 08/11),
# trazido para dentro do autoteste (o PDF fica fora do Git): cada trecho com a posicao (x e linha de
# base, em pt), o tamanho e a fonte lidos daquele PDF; o folio "50" vai na faixa de baixo.
P50_PDF = [
    ("O tamanho da ADA aparece com valores diferentes em partes diferentes", 134.65, 268.07, 11, "serif"),
    ("do EIA:", 99.21, 283.69, 11, "serif"),
    ("Área total da ADA", 105.96, 318.9, 14, "sans-b"), ("Dentro da", 264.6, 318.9, 14, "sans-b"),
    ("Flona", 264.6, 338.78, 14, "sans-b"), ("Fora da", 354.09, 318.9, 14, "sans-b"),
    ("Flona", 354.09, 338.78, 14, "sans-b"),
    ("aproximadamente 2.722 ha", 105.96, 362.72, 10, "sans"), ("não informado no", 264.6, 362.72, 9, "sans-i"),
    ("EIA", 264.6, 376.92, 9, "sans-i"), ("não informado", 354.09, 362.72, 9, "sans-i"),
    ("no EIA", 354.09, 376.92, 9, "sans-i"),
    ("2.722 ha (Tabela 5.4.1.2)", 105.96, 399.37, 10, "sans"), ("2.557 ha", 264.6, 399.37, 10, "sans"),
    ("165 ha", 354.09, 399.37, 10, "sans"),
    ("2.721,60 ha", 105.96, 421.82, 10, "sans"), ("não informado no", 264.6, 421.82, 9, "sans-i"),
    ("EIA", 264.6, 436.02, 9, "sans-i"), ("não informado", 354.09, 421.82, 9, "sans-i"),
    ("no EIA", 354.09, 436.02, 9, "sans-i"),
    ("2.721,60 ha (Tabela 8.4.2.1)", 105.96, 458.47, 10, "sans"), ("2.559,80 ha", 264.6, 458.47, 10, "sans"),
    ("161,80 ha", 354.09, 458.47, 10, "sans"),
    ("Ao tratar das áreas de preservação permanente, o EIA usa ainda uma", 134.65, 490.47, 11, "serif"),
    ("“área total de ocupação” de 2.856 hectares. Cada área de preservação permanen‐", 99.21, 506.09, 11, "serif"),
    ("te é a área protegida, coberta ou não por vegetação nativa, que tem a função de", 99.21, 521.71, 11, "serif"),
    ("preservar os recursos hídricos, a paisagem, a estabilidade geológica, a biodiversi‐", 99.21, 537.33, 11, "serif"),
    ("dade e o fluxo gênico da fauna e da flora, proteger o solo e garantir o bem‐estar", 99.21, 552.95, 11, "serif"),
    ("das populações humanas.", 99.21, 568.57, 11, "serif"),
    ("50", 481.3, 835.0, 14, "sans-b"),
]
# o mesmo trecho no Word (celula vazia = lacuna) e as duas pendencias reais do S11D sobre a area da ADA
P50_ANTES = "O tamanho da ADA aparece com valores diferentes em partes diferentes do EIA:"
P50_TABELA = [["Área total da ADA", "Dentro da Flona", "Fora da Flona"], ["aproximadamente 2.722 ha", "", ""],
              ["2.722 ha (Tabela 5.4.1.2)", "2.557 ha", "165 ha"], ["2.721,60 ha", "", ""],
              ["2.721,60 ha (Tabela 8.4.2.1)", "2.559,80 ha", "161,80 ha"]]
P50_DEPOIS = ("Ao tratar das áreas de preservação permanente, o EIA usa ainda uma “área total de ocupação” de "
              "2.856 hectares. Cada área de preservação permanente é a área protegida, coberta ou não por "
              "vegetação nativa, que tem a função de preservar os recursos hídricos, a paisagem, a estabilidade "
              "geológica, a biodiversidade e o fluxo gênico da fauna e da flora, proteger o solo e garantir o "
              "bem-estar das populações humanas.")
P50_PENDENCIAS = [
    "[PENDÊNCIA: área total do empreendimento divergente no EIA (2.721,6 ha; cerca de 2.722 ha; 2.856 ha; "
    "2.721,5 ha) e partição dentro/fora da Flona divergente (2.557 × 2.559,8 ha; 165 × 161,8 ha); confirmar]",
    "[PENDÊNCIA: o EIA traz valores diferentes para a área da ADA (aproximadamente 2.722 ha, 2.721,60 ha e uma "
    "“área total de ocupação” de 2.856 ha) e para a divisão dentro e fora da Flona (2.557 ha e 165 ha; 2.559,80 ha "
    "e 161,80 ha); o RIMA não escolhe entre eles. Conferir com o empreendedor qual valor vale antes do protocolo.]"]


def pdf_de_trechos(destino: Path, paginas: list):
    """Um PDF A4 com cada trecho (texto, x, y da linha de base, tamanho, fonte) na posicao dada,
    nas fontes da cartilha (para os casos reais trazidos de um PDF que fica fora do Git)."""
    import pymupdf
    fontes = AQUI.parent / "assets" / "fontes"
    arq = {"serif": "SourceSerif4-Regular.ttf", "sans": "SourceSans3-Regular.ttf",
           "sans-b": "SourceSans3-Bold.ttf", "sans-i": "SourceSans3-It.ttf"}
    d = pymupdf.open()
    for trechos in paginas:
        pg = d.new_page(width=595.28, height=841.89)
        for t, x, y, tam, f in trechos:
            pg.insert_text((x, y), t, fontsize=tam, fontname=f.replace("-", ""), fontfile=str(fontes / arq[f]))
    d.save(str(destino))
    d.close()


def docx_de(destino: Path, antes: str, tabela: list, depois: str):
    import docx
    doc = docx.Document()
    doc.add_paragraph(antes)
    t = doc.add_table(rows=len(tabela), cols=len(tabela[0]))
    for i, linha in enumerate(tabela):
        for j, v in enumerate(linha):
            if v:
                t.cell(i, j).text = v
    doc.add_paragraph(depois)
    doc.save(str(destino))


def autoteste_pendencias(caso, ec, raiz: Path, html: Path, base: str):
    """7.5: os autotestes 1 a 4, nos dois caminhos do PDF (o fixado em CAMINHO_PDF e o alternativo),
    e o da lista dos textos fixos."""
    import converter_docx_texto as cv
    caminhos = ((REGRAS_1_E_2, blocos_pdf), (SO_REGRA_1, textos_pdf))
    lacuna = ec.textos_fixos()[ec.ONDE_LACUNA]

    def render(h_txt, nome):
        html.write_text(h_txt, encoding="utf-8", newline="\n")
        g = gerar_pdf.gerar(html, raiz / nome, ambiente=False)
        return g, raiz / nome

    def achou(defeitos, pend, onde="PDF"):
        return any(d.conferencia == "pendencias" and d.onde.startswith(onde) and pend[:60] in d.mensagem
                   for d in defeitos)

    # --- a lista dos textos fixos (regra 1): lida do codigo; nada fixo impresso fora dela ---
    fixos = ec.textos_fixos()
    caso("7.5: a lista dos textos fixos é lida do código da cartilha e tem a lacuna e o conceito",
         fixos.get(ec.ONDE_LACUNA) == "não informado no EIA" and ec.ONDE_CONCEITO in fixos, fixos)
    g, _pdf = render(base, "lista.pdf")
    lt = Leitura(g["documento"])
    valores = {norm(v) for v in fixos.values()}
    fora = set()
    for _n, cx, anc in lt.caixas:
        if type(cx).__name__ != "TextBox" or not re.search(r"[^\W\d_]", cx.text):
            continue
        tags = [getattr(a, "element_tag", "") or "" for a in anc + [cx]]
        if any("::" in t for t in tags) and norm(cx.text) not in valores:
            fora.add(cx.text.strip())
    sem_toc = re.sub(r'<nav id="TOC".*?</nav>|<div class="letra".*?</div>', "", base, flags=re.S)
    impresso = Counter(palavras(texto_html_de(sem_toc)))
    excesso = impresso - Counter(palavras(ec.FIXTURE))
    permitidas = {w for v in fixos.values() for w in palavras(v)}
    fora |= {w for w in excesso if w not in permitidas}
    caso("7.5: a cartilha não imprime texto fixo fora da lista (CSS content e texto posto no HTML)", not fora,
         f"fora da lista: {sorted(fora)}")

    # --- autoteste 1: o caso real da p. 50 passa sem alarme ---
    dx = raiz / "p50.docx"
    docx_de(dx, P50_ANTES, P50_TABELA, P50_DEPOIS)
    ref, ent = cv.texto_a_imprimir(dx), cv.texto_fora_de_marcacao(dx)
    caso("7.5 (1): a referência põe a lacuna no lugar, na ordem de leitura",
         f"2.721,60 ha\n{lacuna}\n{lacuna}\n2.721,60 ha (Tabela 8.4.2.1)" in ref, ref)
    pdf50 = raiz / "p50.pdf"
    pdf_de_trechos(pdf50, [P50_PDF])
    d = conferir_pendencias(P50_PENDENCIAS, {"PDF": textos_pdf(pdf50)}, ent)
    caso("7.5 (1): o caso real reproduz o alarme de antes (página corrida, só o Word)",
         any("no eia 2 721" in x.mensagem for x in d), d)
    for nome, ler in caminhos:
        d = conferir_pendencias(P50_PENDENCIAS, {"PDF": ler(pdf50)}, ent, ref)
        caso(f"7.5 (1): o caso real da p. 50 passa sem alarme — {nome}", not d, d)
    # o mesmo caso renderizado pela cartilha (a tabela real do HTML do S11D)
    tab = ("<p>" + P50_ANTES + "</p>\n<div class=\"tabela\"><table class=\"zebra t-10\" style=\"width:82%;\">"
           "<colgroup><col style=\"width: 39%\" /><col style=\"width: 22%\" /><col style=\"width: 19%\" /></colgroup>"
           "<thead><tr>" + "".join(f"<th>{c}</th>" for c in P50_TABELA[0]) + "</tr></thead><tbody>"
           + "".join("<tr>" + "".join(f"<td>{c}</td>" if c else "<td class=\"lacuna\"></td>" for c in r) + "</tr>"
                     for r in P50_TABELA[1:]) + "</tbody></table></div>\n<p>" + P50_DEPOIS + "</p>")
    h50 = base.replace("Texto de abertura da seção, que usa a cor principal.</p>",
                       "Texto de abertura da seção, que usa a cor principal.</p>\n" + tab, 1)
    g, pdf = render(h50, "p50r.pdf")
    ref_fix = ec.FIXTURE.replace("∅LACUNA∅", lacuna) + "\n" + ref
    ent_fix = ec.FIXTURE.replace("∅LACUNA∅", "") + "\n" + ent
    d = conferir_pendencias(P50_PENDENCIAS, {"PDF": textos_pdf(pdf)}, ent_fix)
    caso("7.5 (1): renderizado pela cartilha, reproduz o alarme de antes", any("no eia 2 721" in x.mensagem for x in d), d)
    th = texto_html(html)[0]
    for nome, ler in caminhos:
        d = conferir_pendencias(P50_PENDENCIAS, {"PDF": ler(pdf), "HTML": [blocos_de(th)]}, ent_fix, ref_fix)
        caso(f"7.5 (1): renderizado pela cartilha, passa sem alarme no PDF e no HTML — {nome}", not d, d)

    # --- autotestes 2 e 3: pedaco plantado numa celula e num paragrafo ---
    p_cel = "[PENDÊNCIA: a vazão média do córrego não foi medida na campanha seca]"
    p_par = "[PENDÊNCIA: o número de famílias reassentadas diverge entre os volumes do EIA]"
    h23 = base.replace(">Ruído<", ">Ruído; vazão média do córrego<", 1).replace(
        "Texto de abertura da seção, que usa a cor principal.",
        "Texto de abertura da seção, com famílias reassentadas diverge entre nós.", 1)
    g, pdf = render(h23, "p23.pdf")
    th = texto_html(html)[0]
    ent23 = ec.FIXTURE.replace("∅LACUNA∅", "")
    for nome, ler in caminhos:
        d = conferir_pendencias([p_cel, p_par], {"PDF": ler(pdf), "HTML": [blocos_de(th)]}, ent23,
                                ec.FIXTURE.replace("∅LACUNA∅", lacuna))
        caso(f"7.5 (2): pedaço plantado numa célula de tabela é pego (PDF e HTML) — {nome}",
             achou(d, p_cel) and achou(d, p_cel, "HTML"), d)
        caso(f"7.5 (3): pedaço plantado num parágrafo é pego (PDF e HTML) — {nome}",
             achou(d, p_par) and achou(d, p_par, "HTML"), d)

    # --- autoteste 4: longo, quebra de linha no meio das 4 palavras, num paragrafo e numa celula ---
    pars = "".join(f"<p>Texto comum {'lá ' * k}zpa{k} zpb{k} zpc{k} zpd{k} e o fim do parágrafo comum.</p>\n"
                   for k in range(28))
    cels = "".join(f"<tr><td>Linha {k}</td><td>Texto {'lá ' * k}zca{k} zcb{k} zcc{k} zcd{k} e o fim.</td></tr>"
                   for k in range(16))
    h4 = base.replace("Texto de abertura da seção, que usa a cor principal.</p>",
                      "Texto de abertura da seção, que usa a cor principal.</p>\n" + pars
                      + "<div class=\"tabela\"><table class=\"t-10\"><colgroup><col style=\"width: 60%\" />"
                      "<col style=\"width: 40%\" /></colgroup><thead><tr><th>Item</th><th>Texto</th></tr></thead>"
                      "<tbody>" + cels + "</tbody></table></div>\n", 1)
    g, pdf = render(h4, "p4.pdf")
    linhas = [l["texto"] for pg in linhas_pdf(pdf) for l in pg]

    def quebra(ws):
        """Depois de qual das 4 palavras a linha quebra (0 = nao quebra)."""
        onde = [next((i for i, t in enumerate(linhas) if re.search(rf"\b{w}\b", t)), -1) for w in ws]
        return next((i + 1 for i in range(3) if onde[i] != onde[i + 1]), 0)
    variantes = [(f"[PENDÊNCIA: zpa{k} zpb{k} zpc{k} zpd{k}]", quebra([f"zpa{k}", f"zpb{k}", f"zpc{k}", f"zpd{k}"]), "parágrafo")
                 for k in range(28)]
    variantes += [(f"[PENDÊNCIA: zca{k} zcb{k} zcc{k} zcd{k}]", quebra([f"zca{k}", f"zcb{k}", f"zcc{k}", f"zcd{k}"]), "célula")
                  for k in range(16)]
    for lugar in ("parágrafo", "célula"):
        meio = [v for v in variantes if v[2] == lugar and v[1] == 2]
        caso(f"7.5 (4): o caso existe — {lugar} com a quebra de linha entre a 2ª e a 3ª das 4 palavras",
             bool(meio), [v[1] for v in variantes if v[2] == lugar])
    th = texto_html(html)[0]
    for nome, ler in caminhos:
        d = conferir_pendencias([v[0] for v in variantes], {"PDF": ler(pdf), "HTML": [blocos_de(th)]}, ent23,
                                ec.FIXTURE.replace("∅LACUNA∅", lacuna))
        for lugar in ("parágrafo", "célula"):
            partidas = [v for v in variantes if v[2] == lugar and v[1]]
            perdidas = [v[0] for v in partidas if not achou(d, v[0])]
            caso(f"7.5 (4): pedaço com a quebra de linha no meio, num {lugar}, é pego ({len(partidas)} casos) — {nome}",
                 partidas and not perdidas, perdidas[:3])
        caso(f"7.5 (4): todos os pedaços plantados, partidos ou não, são pegos — {nome}",
             all(achou(d, v[0]) for v in variantes))


# 7.6: o caso real do fim da p. 201 e do comeco da p. 202 do PDF de conferencia do S11D (08/11): o
# rotulo partido com hifen na virada de pagina, com o folio no meio
P201_FIM = [("rão totalmente suprimidas ao final da operação. Na implantação e na operação, o", 99.21, 737.77, 11, "serif"),
            ("EIA classifica o impacto, na mesma frase, como de duração temporária e irrever‐", 99.21, 753.39, 11, "serif"),
            ("sível, de abrangência local, alta magnitude e alta significância [IMPACTO IRRE‐", 99.21, 769.01, 11, "serif"),
            ("201", 473.89, 834.49, 14, "sans-b")]
P202_INICIO = [("VERSÍVEL]. No fechamento, a significância cai para média, e a medida indicada", 99.21, 74.03, 11, "serif"),
               ("é o Plano de Compensação Ambiental. A ele se aplica a declaração geral do EIA", 99.21, 89.65, 11, "serif"),
               ("202", 473.89, 834.49, 14, "sans-b")]


def autoteste_rotulos_divididos(caso, raiz: Path, html: Path | None = None, base: str = ""):
    """7.6: os seis autotestes, sobre PDFs com cada trecho na posicao de uma pagina da cartilha
    (linhas de base de 74 a 769 pt; folio na faixa de baixo; um texto de cabecalho na faixa de cima)."""
    linha1, ultima, passo = 74.03, 769.01, 15.62
    cab = ("Cabeçalho de teste", 99.21, 14.0, 9, "sans")

    def pagina(topo=(), fim=(), folio="7"):
        t = [cab] + [(s, 99.21, linha1 + k * passo, 11, "serif") for k, s in enumerate(topo)]
        t += [(s, 99.21, ultima - (len(fim) - 1 - k) * passo, 11, "serif") for k, s in enumerate(fim)]
        return t + [(folio, 473.89, 834.49, 14, "sans-b")]

    def rodar(nome, paginas):
        pdf = raiz / f"r76-{nome}.pdf"
        pdf_de_trechos(pdf, paginas)
        return conferir_colchetes({"PDF": corrido_pdf(pdf)}, {}, "")
    comum = "Texto comum de teste, de alta magnitude e alta significância"
    d = rodar("1", [pagina(topo=[f"{comum} [IMPACTO", "IRREVERSÍVEL]. Segue o texto comum da página."])])
    caso("7.6 (1): rótulo dividido no fim de linha passa", not d, d)
    d = rodar("2", [pagina(fim=[f"{comum} [IMPACTO"], folio="201"),
                    pagina(topo=["IRREVERSÍVEL]. No fechamento, a significância cai para média."], folio="202")])
    caso("7.6 (2): rótulo dividido entre duas páginas, com rodapé, fólio e cabeçalho no meio, passa", not d, d)
    d = rodar("2r", [[cab] + P201_FIM[:2] + [(P201_FIM[2][0].replace("IRRE‐", ""),) + P201_FIM[2][1:]] + P201_FIM[3:],
                     [cab, ("IRREVERSÍVEL]" + P202_INICIO[0][0][9:],) + P202_INICIO[0][1:]] + P202_INICIO[1:]])
    caso("7.6 (2): o fim da p. 201 e o começo da p. 202 do S11D, divididos no espaço, passam", not d, d)
    d = rodar("hr", [P201_FIM, P202_INICIO])
    caso("7.6: o caso real (p. 201/202, '[IMPACTO IRRE-' / 'VERSÍVEL]') continua falhando, como hífen no rótulo",
         any("hífen" in x.mensagem and x.onde == "PDF, p. 1" for x in d), [str(x) for x in d])
    d = rodar("3a", [pagina(topo=["Texto com o rótulo [IMPACTO sozinho, sem a outra metade.", "Mais texto."])])
    caso("7.6 (3): '[IMPACTO' sozinho falha", any("sem par" in x.mensagem for x in d), d)
    d = rodar("3b", [pagina(topo=["Texto com IRREVERSÍVEL] sozinho, sem a outra metade.", "Mais texto."])])
    caso("7.6 (3): 'IRREVERSÍVEL]' sozinho falha", any("sem par" in x.mensagem for x in d), d)
    for nome, a, b in (("4a", "[IMPAC‐", "TO IRREVERSÍVEL] partido com hífen."),
                       ("4b", "[IMPACTO IRREVERSÍ‐", "VEL] partido com hífen."),
                       ("4c", "[IRRE-", "VERSÍVEL] partido com hífen, na tabela.")):
        d = rodar(nome, [pagina(topo=[f"{comum} {a}", b])])
        caso(f"7.6 (4): rótulo com hífen dentro falha ('{a}' / '{b.split(']')[0]}]')",
             any("hífen" in x.mensagem for x in d), d)
    d = rodar("5", [pagina(topo=[f"{comum} [IMPACTO", "palavra IRREVERSÍVEL] segue."])])
    caso("7.6 (5): rótulo com uma palavra do texto entre as metades falha",
         any("[IMPACTO palavra IRREVERSÍVEL]" in x.mensagem for x in d), d)
    d = rodar("6a", [pagina(fim=[f"{comum} [IMPACTO"]), pagina(topo=["palavra", "IRREVERSÍVEL] segue o texto comum."])])
    caso("7.6 (6a): '[IMPACTO' no fim da página e, depois do cabeçalho, uma palavra antes de 'IRREVERSÍVEL]': falha",
         any("[IMPACTO palavra IRREVERSÍVEL]" in x.mensagem for x in d), d)
    d = rodar("6b", [pagina(fim=[f"{comum} [IMPACTO"]),
                     pagina(topo=["Texto comum que abre a página seguinte sem a outra metade do rótulo.", "Mais."])])
    caso("7.6 (6b): '[IMPACTO' no fim da página e a seguinte começando com texto comum: falha",
         any(x.conferencia == "colchetes" for x in d), d)
    d = rodar("6c", [pagina(fim=[f"{comum} [IMPACTO", "palavra"]), pagina(topo=["IRREVERSÍVEL] segue o texto comum."])])
    caso("7.6 (6c): '[IMPACTO', uma palavra na última linha antes do rodapé e 'IRREVERSÍVEL]' na seguinte: falha",
         any("[IMPACTO palavra IRREVERSÍVEL]" in x.mensagem for x in d), d)
    if html is None:
        return
    # o mesmo pelo motor de verdade (o hifen que o WeasyPrint grava e o U+2010): o rotulo posto em 30
    # posicoes da linha, com o elemento da cartilha (8.3: so quebra no espaco) e sem ele (hifeniza)
    def pars(com_elemento):
        r = '<span class="rotulo-irreversivel">[IMPACTO IRREVERSÍVEL]</span>' if com_elemento else "[IMPACTO IRREVERSÍVEL]"
        return "".join(f"<p>Num trecho de teste {'ab ' * k}{r} segue o texto e fecha a frase.</p>\n" for k in range(30))
    for com, nome in ((True, "com"), (False, "sem")):
        html.write_text(base.replace("Lista do engenheiro.</p>", "Lista do engenheiro.</p>\n" + pars(com), 1),
                        encoding="utf-8", newline="\n")
        g = gerar_pdf.gerar(html, raiz / f"r76-motor-{nome}.pdf", ambiente=False)
        c = corrido_pdf(raiz / f"r76-motor-{nome}.pdf")
        d = conferir_colchetes({"PDF": c}, {}, "")
        no_espaco = len(re.findall(r"\[IMPACTO\s*\n\s*IRREVERSÍVEL\]", c.texto))
        import pymupdf
        with pymupdf.open(str(raiz / f"r76-motor-{nome}.pdf")) as dd:   # contagem independente, no texto bruto
            bruto = re.sub(r"\s+", " ", " ".join(p.get_text() for p in dd))
        partidos = 31 - bruto.count("[IMPACTO IRREVERSÍVEL]")             # 30 aqui + 1 na cartilha de exemplo
        if com:
            caso("7.6 (1): no PDF do motor, o rótulo dividido no fim de linha passa", g["ok"] and no_espaco >= 1 and not d,
                 f"{no_espaco} divididos no espaço; {[str(x) for x in d][:2]}")
        else:
            caso("7.6 (4): no PDF do motor (hífen U+2010), cada rótulo hifenizado falha",
                 g["ok"] and partidos >= 1 and sum("hífen" in x.mensagem for x in d) == partidos,
                 f"{partidos} hifenizados; {[str(x) for x in d][:3]}")


def texto_html_de(h: str) -> str:
    p = _Texto()
    p.feed(h)
    return "".join(p.partes)


def autoteste() -> int:
    ok_total = True

    def caso(nome, cond, det=""):
        nonlocal ok_total
        ok_total &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {nome}" + ("" if cond else f"  {det}"))

    # --- texto: pendencia, colchetes, lacuna (sem render) ---
    pend = ["[PENDÊNCIA: o EIA cita o volume [EIA Vol II p. 3] cujo conteúdo não foi recuperado de forma confiável]"]
    ent = "Texto do engenheiro com [sic] uma vez.\nOutro parágrafo."
    d = conferir_pendencias(pend, {"PDF": ["nada", "…minério\". , cujo conteúdo não foi recu-\nperado de forma confiável]"]}, ent)
    caso("pendência: só o fim impresso (partido no fim da linha) é achado, com a página", d and "p. 2" in d[0].onde, d)
    d = conferir_pendencias(pend, {"HTML": ["o EIA cita o volume cujo conteúdo não foi recuperado de forma confiável"]}, ent)
    caso("pendência inteira (sem a citação) é achada", bool(d))
    d = conferir_pendencias(pend, {"PDF": ["Texto do engenheiro sem nada da pendência."]}, ent)
    caso("texto do engenheiro não é pendência", not d, d)
    d = conferir_pendencias(["[PENDÊNCIA: cujo conteúdo não foi recuperado]"],
                            {"PDF": ["o texto diz cujo conteúdo não foi recuperado, pelo engenheiro"]},
                            "o texto diz cujo conteúdo não foi recuperado, pelo engenheiro")
    caso("pedaço que está no texto de entrada fora das marcações não conta", not d, d)
    cent = {"[sic]": 1, "[IMPACTO IRREVERSÍVEL]": 2, "[PENDÊNCIA: x]": 1}
    d = conferir_colchetes({"PDF": ["um [sic] e [IMPACTO\nIRREVERSÍVEL] e [IRREVERSÍVEL]"]}, cent, ent)
    caso("colchetes: [sic] da entrada e a lista branca passam", not d, d)
    d = conferir_colchetes({"PDF": ["[sic] [sic]"]}, cent, ent)
    caso("colchetes: dois [sic] com um na entrada falha", len(d) == 1, d)
    d = conferir_colchetes({"PDF": ["um [ALGO] novo"]}, cent, ent)
    caso("colchetes: '[ALGO]' que não estava na entrada falha", len(d) == 1 and "[ALGO]" in d[0].mensagem, d)
    d = conferir_colchetes({"PDF": ["fim cortado de forma confiável]"]}, cent, ent)
    caso("colchetes: ']' solto (marcação cortada) falha", len(d) == 1 and "sem par" in d[0].mensagem, d)
    d = conferir_colchetes({"HTML": ["[PENDÊNCIA: x]"]}, cent, ent)
    caso("colchetes: marcação redigitada na entrada não vira permissão", len(d) == 1, d)
    d = conferir_colchetes({"limpo": ['{custom-style="Pendencia"}']}, cent, ent)
    caso("colchetes: '{' e custom-style falham", len(d) >= 2, d)
    d = conferir_lacuna({"PDF": ["célula □LACUNA□ aqui"]}, ent)
    caso("lacuna: sentinela impressa (com o ∅ trocado por □) falha", len(d) == 1, d)
    caso("pendência sem as citações de dentro", "EIA Vol" not in texto_da_pendencia(pend[0]))

    # --- documento: cartilha de exemplo do exportar_cartilha, renderizada ---
    import exportar_cartilha as ec
    from PIL import Image
    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td) / "proj"
        trab = raiz / "trabalho" / "acabamento"
        (trab / "midia").mkdir(parents=True)
        for nome, cor in (("capa.png", (90, 120, 60)), ("mapa.png", (20, 60, 140)), ("foto.png", (140, 90, 40))):
            Image.new("RGB", (60, 40), cor).save(trab / "midia" / nome)
        (trab / "texto-limpo.md").write_text(ec.FIXTURE, encoding="utf-8")
        (trab / "conversao.json").write_text(json.dumps({"props": {}}), encoding="utf-8")
        pp = pasta_projeto.PastaProjeto(raiz)
        r = ec.construir(pp)
        html = r["saida"]
        base = html.read_text(encoding="utf-8")
        conv = {"pendencias_texto": [], "texto_entrada_fora_de_marcacao": ec.FIXTURE.replace("∅LACUNA∅", ""),
                "colchetes_entrada": {"[IMPACTO IRREVERSÍVEL]": 1}}

        def rodar(h_txt, modo="etapa2"):
            html.write_text(h_txt, encoding="utf-8")
            g = gerar_pdf.gerar(html, raiz / "x.pdf", ambiente=False)
            if not g["ok"]:
                return {"falhas": [Defeito("pdf", "pdf", "; ".join(g["falhas"]))], "avisos": [], "contagens": {}}
            return conferir(g["documento"], raiz / "x.pdf", html, conv, modo=modo)

        r0 = rodar(base)
        caso("a cartilha de exemplo passa em todas as conferências", not r0["falhas"], "\n".join(map(str, r0["falhas"])))
        caso("as conferências contaram elementos (não passaram vazias)",
             all(r0["contagens"][k][0] > 0 for k in ("box partido", "contraste", "cor", "glossario", "fonte", "tabela")),
             r0["contagens"])
        autoteste_pendencias(caso, ec, raiz, html, base)
        autoteste_rotulos_divididos(caso, raiz, html, base)
        # tom trocado num titulo de 2o nivel
        m = re.search(r'(id="segunda" class="level3 subsecao"\s+style="--cor-sub:)(#[0-9a-f]{6})', base)
        r1 = rodar(base[:m.start(2)] + "#123456" + base[m.end(2):])
        caso("tom trocado: a conferência de cor falha dizendo onde", any(f.conferencia == "cor" and "Segunda" in f.onde
                                                                        for f in r1["falhas"]), r1["falhas"])
        # box tirado da secao (sem as variaveis de cor): texto branco sem fundo
        h2 = base.replace('class="DadoChave', 'style="background:none" class="DadoChave', 1)
        r2 = rodar(h2)
        caso("dado-chave sem fundo: contraste falha (texto branco sem fundo)",
             any(f.conferencia == "contraste" and "sem fundo" in f.mensagem for f in r2["falhas"]), r2["falhas"])
        r2b = rodar(h2, modo="etapa3")
        caso("na etapa 3 o mesmo defeito só avisa (5.3)", not any(f.conferencia == "contraste" for f in r2b["falhas"])
             and any(a.conferencia == "contraste" for a in r2b["avisos"]))
        # <code> injetado
        r3 = rodar(base.replace("Alteração da paisagem.", "Alteração da <code>paisagem</code>.", 1))
        caso("<code> injetado: a conferência de fonte falha", any(f.conferencia == "fonte" for f in r3["falhas"]), r3["falhas"])
        # box mais alto que a pagina
        longo = "<p>" + "texto longo do engenheiro " * 400 + "</p>"
        r4 = rodar(base.replace('<div class="caixa">', '<div class="caixa">' + longo, 1))
        caso("box mais alto que a página: falha dizendo a página", any(f.conferencia == "box partido" for f in r4["falhas"]),
             r4["falhas"])
        # sentinela no cabecalho e pendencia impressa
        r5 = rodar(base.replace("<th", "<th>∅LACUNA∅</th><th", 1).replace(
            "Lista do engenheiro.", "Lista do engenheiro. [PENDÊNCIA: órgão não informado]", 1))
        caso("sentinela no cabeçalho e marcação impressa: falham", any(f.conferencia == "lacuna" for f in r5["falhas"])
             and any(f.conferencia in ("colchetes", "pendencias") for f in r5["falhas"]), r5["falhas"])
        # glossario sem colunas
        r6 = rodar(base.replace("column-count:2", "column-count:1"))
        caso("glossário numa coluna: falha", any(f.conferencia == "glossario" for f in r6["falhas"]), r6["falhas"])
        # tabela larga demais, escolhida no menu
        larga = ("<div class=\"tabela\"><table class=\"t-10\" data-ajuste-tabela=\"10pt\"><thead><tr>"
                 + "".join(f"<th>Cabecalholongo{i}</th>" for i in range(14)) + "</tr></thead></table></div>")
        r7 = rodar(re.sub(r"(<p[^>]*>Lista do engenheiro\.</p>)", lambda m: m.group(1) + larga, base, count=1),
                   modo="etapa3")
        caso("tabela que não cabe na escolha do menu: falha até na etapa 3",
             any(f.conferencia == "tabela-menu" for f in r7["falhas"]), r7["falhas"] + r7["avisos"])
    # paleta com uma cor trocada (copia de teste): a geracao falha (design 4.4)
    import verificar_paleta as vp
    with tempfile.TemporaryDirectory() as td:
        orig = Path(vp.CAMINHO_PADRAO).read_text(encoding="utf-8")
        cor = re.search(r"principal\s+(#[0-9a-fA-F]{6})", orig).group(1)
        (Path(td) / "paleta.txt").write_text(orig.replace(cor, "#f0f0f0", 1), encoding="utf-8")
        caso("paleta oficial: passa", not conferir_paleta())
        d = conferir_paleta(Path(td) / "paleta.txt")
        caso("paleta com uma cor trocada por uma clara demais: falha", bool(d), d)
    print("AUTOTESTE: TODOS PASS" if ok_total else "AUTOTESTE: HA FALHAS")
    return 0 if ok_total else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--modo", choices=("etapa2", "etapa3", "previa"), default="etapa2")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        sys.exit(autoteste())
    if not args.pasta_projeto:
        ap.error("informe --pasta-projeto")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    html = pp.raiz / "RIMA-acabamento.html"
    pdf = pp.trabalho / "acabamento" / "conferencia.pdf"
    g = gerar_pdf.gerar(html, pdf)
    for linha in gerar_pdf.resumo(g, pp.relativo):
        print(linha)
    if not g["ok"]:
        sys.exit(1)
    cj = pp.trabalho / "acabamento" / "conversao.json"
    conv = json.loads(cj.read_text(encoding="utf-8")) if cj.exists() else {}
    r = conferir(g["documento"], pdf, html, conv, pp.raiz / "RIMA-rascunho-limpo.docx", modo=args.modo)
    for linha in resumo(r):
        print(linha)
    sys.exit(1 if r["falhas"] else 0)


if __name__ == "__main__":
    main()
