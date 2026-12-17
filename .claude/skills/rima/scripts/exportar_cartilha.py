#!/usr/bin/env python3
"""Etapa 2 do GERAR: o HTML de acabamento (`RIMA-acabamento.html`) — a cartilha que vira o RIMA.

A cartilha e DETERMINISTICA: diagrama a forma, nao recompoe nem reescreve texto. Entra o TEXTO LIMPO
que o conversor tirou do `.docx` do engenheiro (`trabalho/acabamento/texto-limpo.md`, saida do
`converter_docx_texto.py`): sem citacoes, pendencias, sugestoes de imagem, avisos de mapa nem pagina
de instrucoes — a limpeza ja foi feita pela estrutura (decisoes-arquitetura 7.2). Aqui nao ha
faxina de marcador, nao ha credito de fonte de figura (sai na limpeza: 6.3, 7.1) e nao ha aviso de
rascunho fora da capa: o aviso sai impresso na capa SO se o engenheiro nao o apagou (6.6).
Nenhum LLM: pandoc + arvore em Python + CSS embutido.

O que faz (tudo forma, nada de conteudo):
  1. capa (design 10.1): a imagem que o engenheiro pos na capa ocupa a pagina inteira, com a faixa
     `#1f2328` a 85% no terco de baixo (solida, sem imagem), titulo, subtitulo, campos e aviso;
  2. pagina de identificacao e sumario (com numero de pagina e links: design 7.2);
  3. cada secao reconhecida pelo NUMERO do titulo de 1o nivel (design 4.5): cor, pagina nova,
     numero grande em Source Serif 4 Display negrito (design 8.1); titulo sem numero valido sai no
     neutro `#1f2328`, em pagina nova, sem o numero grande; tom de cada titulo de 2o nivel pela
     ordem (t = k/n), herdado abaixo (design 4.1); pre-textuais e glossario no neutro (4.2, 7.1);
  4. boxes (design 1.1–1.6): dado-chave de 22% a 35% da coluna, alargado so o necessario (medido),
     numero pelo comprimento da linha inteira; conceito medido sozinho a 33% e, se passar de 75% da
     altura util, alargado ate 40% ou convertido em texto corrido (a lista dos convertidos sai na
     saida); invólucro interno indivisivel (1.2); fila unica de lados com as imagens (9.1);
  5. tabelas: coluna inteiramente vazia suprimida; lacuna "nao informado no EIA" so em celula de
     corpo; canto e coluna sem nome com o fundo do cabecalho (design 2.1, 2.2); cascata medida
     10 pt -> 8 pt -> pagina deitada, e a etapa 2 FALHA dizendo qual tabela se nem assim couber (2.3);
  6. imagens do engenheiro (design 9.1): 1/2 da coluna com texto em volta; legenda que comeca com
     "Mapa" (depois de "Figura <n> –") em largura toda; imagem e legenda indivisiveis. Ficam em
     `RIMA-acabamento-imagens/`, ao lado do HTML, nunca embutidas (5.2, complemento de 21/10);
  7. impacto residual: cada paragrafo um item, com o "!" e o selo IRREVERSIVEL so na Secao 7;
     nota de rodape no pe da pagina (design 11.1); glossario em duas colunas, por letra (7.1);
     os rotulos [IMPACTO IRREVERSIVEL] e [IRREVERSIVEL] como elemento proprio, com `hyphens:none`,
     em qualquer lugar (design 8.3 e complemento (b)): nunca hifenizados; o primeiro so quebra no
     espaco do meio;
  8. identificacao invisivel nos `<meta>` (2.2: a de origem, copiada do .docx; e rima-skill-versao-etapa2
     e rima-skill-impressao-etapa2, a skill que fez esta etapa, 13.4) e um `data-rima-id` em cada elemento, para o editor
     do HTML de acabamento guardar os ajustes como excecao no proprio documento (5.2, item 5).

O PDF nao sai daqui: e o `gerar_pdf.py` (8.3), chamado pelas etapas 2 e 3.

Uso:
    python exportar_cartilha.py --pasta-projeto projetos/<caso>
        le <pasta>/trabalho/acabamento/texto-limpo.md e conversao.json; grava <pasta>/RIMA-acabamento.html
        e <pasta>/RIMA-acabamento-imagens/. Saida 1 = tabela que nao cabe, numero de dado-chave que nao
        cabe (a geracao para, dizendo qual).
    python exportar_cartilha.py --autoteste
"""
from __future__ import annotations

import argparse
import datetime
import html as htmllib
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True   # nada gravado fora da pasta do projeto (2.9)
SCRIPTS_DIR = Path(__file__).resolve().parent
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))
import pasta_projeto  # noqa: E402
from verificar_paleta import carregar_paleta, tons_de_subsecao  # noqa: E402

LACUNA = "∅LACUNA∅"
NEUTRO = "#1f2328"

# --- geometria (design 3.1; design 2.3 e 6.1, complemento de 21/10) --------------------------
PAG_L_MM, PAG_A_MM = 210, 297
MARGENS = (22, 35, 24, 35)                 # cima, direita, baixo, esquerda — pagina de corpo
MARGENS_DEITADA = (22, 20, 24, 20)         # A4 deitada (297 x 210)
COLUNA_MM = PAG_L_MM - MARGENS[1] - MARGENS[3]                    # 140
COLUNA_DEITADA_MM = PAG_A_MM - MARGENS_DEITADA[1] - MARGENS_DEITADA[3]   # 257
FAIXA_MM = 7
PT_POR_MM = 72 / 25.4
ALTURA_UTIL_PT = (PAG_A_MM - MARGENS[0] - MARGENS[2]) * PT_POR_MM  # 711,5
LIMITE_CONCEITO_PT = 0.75 * ALTURA_UTIL_PT                         # 533,6 (design 1.3)
DC_MIN, DC_MAX = 22.0, 35.0                # design 1.4
# fundo do conceito: a cor clareada a 6% (era 7%; decisao do autor de 21/10, no bloco 3 da onda de forma:
# a 7%, o "O que e isso?" na cor principal das Secoes 4 e 8 ficava abaixo de 3:1 — 8.2). Neutro: #f2f2f2.
CLARO_CONCEITO = 0.06
CONC_MIN, CONC_MAX = 33, 40                # design 1.3


def tinta_sobre_branco(hexcor, fracao):
    """Clareia a cor sobre branco: fracao=0,08 -> listra de tabela (8%); CLARO_CONCEITO -> fundo de conceito."""
    h = hexcor.lstrip("#")
    canais = [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    return "#%02x%02x%02x" % tuple(round(255 * (1 - fracao) + c * fracao) for c in canais)


def vars_cor(principal, sub=None):
    sub = sub or principal
    return (f"--cor:{principal};--cor-sub:{sub};--cor-listra:{tinta_sobre_branco(principal, 0.08)};"
            f"--cor-listra-sub:{tinta_sobre_branco(sub, 0.08)};--cor-clara:{tinta_sobre_branco(sub, CLARO_CONCEITO)}")


def vars_sub(sub):
    return (f"--cor-sub:{sub};--cor-listra-sub:{tinta_sobre_branco(sub, 0.08)};"
            f"--cor-clara:{tinta_sobre_branco(sub, CLARO_CONCEITO)}")


# =========================================================================== #
# arvore do pandoc
# =========================================================================== #
def pandoc_json(md: str) -> dict:
    r = subprocess.run(["pandoc", "-f", "markdown-smart", "-t", "json"], input=md,
                       capture_output=True, text=True, encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"pandoc falhou ao ler o texto limpo:\n{r.stderr}")
    return json.loads(r.stdout)


def pandoc_html(blocos: list, extra=()) -> str:
    arv = {"pandoc-api-version": [1, 23, 1, 2], "meta": {}, "blocks": blocos}
    r = subprocess.run(["pandoc", "-f", "json", "-t", "html5", "--section-divs", "--wrap=none", *extra],
                       input=json.dumps(arv, ensure_ascii=False), capture_output=True, text=True,
                       encoding="utf-8")
    if r.returncode != 0:
        raise SystemExit(f"pandoc falhou ao escrever o HTML:\n{r.stderr}")
    return r.stdout


def texto(x) -> str:
    if isinstance(x, list):
        return "".join(texto(v) for v in x)
    if not isinstance(x, dict):
        return ""
    t = x.get("t")
    if t == "Str":
        return x["c"]
    if t in ("Space", "SoftBreak"):
        return " "
    if t == "LineBreak":
        return "\n"
    if t == "Note":
        return ""
    if t == "Header":
        return texto(x["c"][2])
    if t in ("Span", "Div"):
        return texto(x["c"][1])
    if t == "Link":
        return texto(x["c"][1])
    if t == "Image":
        return texto(x["c"][1])
    if t == "Quoted":
        return texto(x["c"][1])
    c = x.get("c")
    return texto(c) if isinstance(c, list) else ""


def attr(id_="", classes=(), kv=()):
    return [id_, list(classes), [list(p) for p in kv]]


def Div(classes, blocos, kv=(), id_=""):
    return {"t": "Div", "c": [attr(id_, classes, kv), blocos]}


def Span(classes, inl, kv=()):
    return {"t": "Span", "c": [attr("", classes, kv), inl]}


def Str(s):
    return {"t": "Str", "c": s}


def estilo(a) -> str | None:
    for k, v in a[2]:
        if k == "custom-style":
            return v
    return None


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", s).strip()


# =========================================================================== #
# 1. o texto limpo em partes
# =========================================================================== #
def separar(blocos):
    """(capa, identificacao, corpo): o texto limpo tem a forma do texto montado da etapa 1."""
    hrs = [i for i, b in enumerate(blocos) if b.get("t") == "HorizontalRule"]
    if len(hrs) < 3:
        raise SystemExit("texto limpo fora do formato do conversor (faltam as divisões da capa, "
                         "da identificação e do sumário)")
    capa = blocos[:hrs[0]]
    ident = blocos[hrs[0] + 1:hrs[1]]
    if ident and ident[0].get("t") == "Header":
        ident = ident[1:]                       # o título "Página de identificação" (marcador)
    corpo = blocos[hrs[2] + 1:]
    return capa, ident, corpo


def ler_capa(blocos) -> dict:
    capa = {"titulo": "", "subtitulo": "", "imagem": None, "campos": [], "outros": [], "aviso": False}
    from converter_docx_texto import AVISO_RASCUNHO
    for b in blocos:
        t = b.get("t")
        if t == "Header" and b["c"][0] == 1:
            capa["titulo"] = b["c"][2]
        elif t == "Header":
            capa["subtitulo"] = b["c"][2]
        elif t == "Para" and len(b["c"]) == 1 and b["c"][0].get("t") == "Image":
            capa["imagem"] = b["c"][0]["c"][2][0]
        elif t == "Figure":
            capa["imagem"] = b["c"][2][0]["c"][0]["c"][2][0]
        elif t == "BulletList":
            for it in b["c"]:
                inl = [x for blk in it if blk.get("t") in ("Plain", "Para") for x in blk["c"]]
                if inl and inl[0].get("t") == "Strong":
                    rot = texto(inl[0]).strip().rstrip(":").strip()
                    val = inl[1:]
                    while val and val[0].get("t") == "Space":
                        val = val[1:]
                    capa["campos"].append((rot, val))
                else:
                    capa["campos"].append(("", inl))
        elif t in ("Para", "Plain"):
            if norm(texto(b["c"])) == norm(AVISO_RASCUNHO):
                capa["aviso"] = True
            else:
                capa["outros"].append(b["c"])
    return capa


# =========================================================================== #
# 2. estrutura do corpo: secoes, cores, boxes, tabelas, imagens, notas
# =========================================================================== #
RE_NUM = re.compile(r"^\s*(\d+)\.?\s+(.*)$", re.S)
# design 9.1, complemento de 13/10: "Figura <numero> –" (ou hifen, ou dois-pontos) que o "Inserir
# legenda" do Word cria. O Word de verdade (teste W, 21/10) gravou "Figura 1 Mapa de ...", SEM
# separador: o separador e opcional.
RE_PREFIXO_FIG = re.compile(r"^\s*(?:legenda\s*:\s*)?(?:figura\s*\d+\s*[–—:-]?\s*)?", re.I)


class Estado:
    def __init__(self, paleta):
        self.paleta = paleta
        self.lado = 0                    # fila unica de lados (boxes e imagens, design 9.1 item 3)
        self.conceitos = []              # para medir
        self.dados = []
        self.tabelas = []
        self.figuras = []
        self.imagens = []                # (src original, destino relativo)
        self.secao_num = None            # numero da secao corrente (pagina deitada na cor dela)
        self.dir_midia = Path(".")       # trabalho/acabamento/ (os src das imagens sao relativos a ela)
        self.local = ""
        self.vistos = set()

    def proximo_lado(self):
        l = "flutua-dir" if self.lado % 2 == 0 else "flutua-esq"
        self.lado += 1
        return l


def numero_valido(tit: str, vistos: set):
    m = RE_NUM.match(tit)
    if not m or "." in tit.split()[0].rstrip("."):
        return None, tit
    n = int(m.group(1))
    if not 1 <= n <= 10 or n in vistos:
        return None, tit
    return n, m.group(2)


def estruturar_corpo(blocos, est: Estado):
    """Marca secoes (cor, pagina), tons, boxes, tabelas, imagens e notas na arvore."""
    out = []
    # primeiro passo: quantos titulos de 2o nivel (h3) tem cada secao — n da regra t = k/n
    contagem, sec = {}, None
    for b in blocos:
        if b.get("t") == "Header" and b["c"][0] == 2:
            sec = id(b)
            contagem[sec] = 0
        elif b.get("t") == "Header" and b["c"][0] == 3 and sec is not None:
            contagem[sec] += 1
    cor_secao, k, n_sub, neutra, sec_id = None, 0, 0, True, None
    for b in blocos:
        t = b.get("t")
        if t == "Header" and b["c"][0] == 2:
            tit = texto(b["c"][2]).strip()
            est.local = tit
            if norm(tit) in ("glossario",):
                b["c"][1] = attr("glossario", ["glossario", "postexto"], [("style", vars_cor(NEUTRO))])
                cor_secao, neutra, est.secao_num = None, True, None
                out.append(b)
                continue
            n, nome = numero_valido(tit, est.vistos)
            if n is not None and n in est.paleta:
                est.vistos.add(n)
                cor = est.paleta[n]["principal"]
                cor_secao, neutra, est.secao_num = n, False, n
                b["c"][1] = attr(f"secao-{n}", [f"sec-{n}"], [("style", vars_cor(cor)), ("data-sec", str(n))])
                b["c"][2] = [Span(["num"], [Str(str(n))]), {"t": "Space"}, Span(["tit"], inlines_sem_numero(b["c"][2]))]
            else:
                cor_secao, neutra, est.secao_num = None, True, None
                b["c"][1] = attr(b["c"][1][0], ["sec-neutra", "postexto"], [("style", vars_cor(NEUTRO))])
            k, n_sub = 0, contagem.get(id(b), 0)
            out.append(b)
            continue
        if t == "Header" and b["c"][0] == 3:
            est.local = texto(b["c"][2]).strip()
            if cor_secao is not None and n_sub:
                k += 1
                tons = tons_de_subsecao(est.paleta[cor_secao]["principal"], est.paleta[cor_secao]["limite"], n_sub)
                classes = list(b["c"][1][1]) + ["subsecao"]
                b["c"][1] = attr(b["c"][1][0], classes, [("style", vars_sub(tons[k - 1]))])
            out.append(b)
            continue
        if t == "Header":
            est.local = texto(b["c"][2]).strip()
            out.append(b)
            continue
        out.extend(transformar_bloco(b, est))
    return out


def inlines_sem_numero(inl):
    s = texto(inl)
    m = RE_NUM.match(s)
    if not m:
        return inl
    # tira o primeiro Str (o numero) e o espaco seguinte
    out = list(inl)
    while out and out[0].get("t") in ("Str",) and re.fullmatch(r"\d+\.?", out[0]["c"]):
        out.pop(0)
        while out and out[0].get("t") == "Space":
            out.pop(0)
        break
    return out


def notas_no_pe(x):
    """Note -> Span.nota-rodape (design 11.1: no pe da mesma pagina)."""
    if isinstance(x, list):
        return [notas_no_pe(v) for v in x]
    if isinstance(x, dict):
        if x.get("t") == "Note":
            inl = []
            for b in x["c"]:
                if b.get("t") in ("Para", "Plain"):
                    if inl:
                        inl.append({"t": "Space"})
                    inl.extend(b["c"])
            return Span(["nota-rodape"], notas_no_pe(inl))
        return {k: notas_no_pe(v) for k, v in x.items()}
    return x


def transformar_bloco(b, est: Estado) -> list:
    t = b.get("t")
    if t == "Div":
        st = estilo(b["c"][0])
        filhos = b["c"][1]
        if st == "DadoChave":
            return [dado_chave(filhos, est)]
        if st == "Conceito":
            return [conceito(filhos, est)]
        if st == "ImpactoResidual":
            return [Div(["ImpactoResidual"], filhos)]
        return [Div(list(b["c"][0][1]), [y for f in filhos for y in transformar_bloco(f, est)])]
    if t == "Table":
        return [tabela(b, est)]
    if t == "Figure":
        cap = texto(b["c"][1][1]).strip()
        img = b["c"][2][0]["c"][0]
        return [figura(img, b["c"][1][1], cap, est)]
    if t == "Para" and len(b["c"]) == 1 and b["c"][0].get("t") == "Image":
        return [figura(b["c"][0], [], "", est)]
    return [b]


def dado_chave(paras, est):
    pares = []
    for p in paras:
        inl = p["c"] if p.get("t") in ("Para", "Plain") else []
        if not inl:
            continue
        i = next((k for k, x in enumerate(inl) if x.get("t") == "LineBreak"), None)
        num, leg = (inl[:i], inl[i + 1:]) if i is not None else (inl, [])
        while num and num[-1].get("t") == "Space":
            num.pop()
        while leg and leg[0].get("t") == "Space":
            leg.pop(0)
        linha = texto(num).strip()
        cls = "dc-n1" if len(linha) <= 5 else ("dc-n2" if len(linha) <= 7 else "dc-n3")   # design 1.5
        pares.append({"num": num, "leg": leg, "cls": cls, "linha": linha, "legenda": texto(leg).strip()})
    i = len(est.dados)
    d = {"i": i, "pares": pares, "lado": est.proximo_lado(), "largura": DC_MIN, "local": est.local}
    est.dados.append(d)
    blocos = [{"t": "Plain", "c": [Span(["dc-num", p["cls"]], p["num"]), Span(["dc-leg"], p["leg"])]} for p in pares]
    no = Div(["DadoChave", d["lado"]], [Div(["caixa"], [Div(["dc-par"], [bl]) for bl in blocos])], id_=f"dc-{i}")
    d["no"] = no
    return no


def conceito(filhos, est):
    i = len(est.conceitos)
    c = {"i": i, "filhos": filhos, "lado": None, "largura": CONC_MIN, "local": est.local,
         "titulo": _titulo_conceito(filhos)}
    est.conceitos.append(c)
    no = {"t": "_CONCEITO", "c": c}
    c["no"] = no
    return no


def _titulo_conceito(filhos):
    if filhos and filhos[0].get("t") in ("Para", "Plain"):
        inl = [x for x in filhos[0]["c"] if x.get("t") != "Space"]
        if len(inl) == 1 and inl[0].get("t") == "Strong":
            return texto(inl[0]).strip()
    s = texto(filhos[:1]).strip()
    return s[:60]


def tabela(b, est):
    a, cap, colspecs, head, bodies, foot = b["c"]
    linhas_corpo = [r for bd in bodies for r in bd[2] + bd[3]]
    cab = head[1][0][1] if head[1] else []
    ncol = len(colspecs)
    ct = lambda cel: texto(cel[4]).strip()
    vazias = [j for j in range(ncol)
              if linhas_corpo and all(j >= len(r[1]) or ct(r[1][j]) in ("", LACUNA) for r in linhas_corpo)]
    if len(vazias) == ncol:
        vazias = []
    manter = [j for j in range(ncol) if j not in vazias]

    def filtra(rows):
        return [[r[0], [c for j, c in enumerate(r[1]) if j in manter]] for r in rows]
    head = [head[0], filtra(head[1])]
    bodies = [[bd[0], bd[1], filtra(bd[2]), filtra(bd[3])] for bd in bodies]
    colspecs = [c for j, c in enumerate(colspecs) if j in manter]
    i = len(est.tabelas)
    cabecalho = [texto(c[4]).strip() for c in (head[1][0][1] if head[1] else [])]
    classes = ["t-10"] + (["zebra"] if len(linhas_corpo) >= 4 else [])
    tab = {"t": "Table", "c": [attr(f"tab-{i}", classes), cap, colspecs, head, bodies, foot]}
    info = {"i": i, "local": est.local, "cabecalho": cabecalho, "no": tab, "tamanho": "t-10",
            "secao": est.secao_num, "suprimidas": len(vazias)}
    est.tabelas.append(info)
    envolt = Div(["tabela"], [tab], id_=f"tabela-{i}")
    info["envolt"] = envolt
    return envolt


def e_mapa(legenda: str) -> bool:
    """Design 9.1: legenda que comeca com "Mapa", depois de "Legenda:" e de "Figura <n> –"."""
    return norm(RE_PREFIXO_FIG.sub("", legenda)).startswith("mapa")


def figura(img, cap_blocos, legenda, est):
    src = img["c"][2][0]
    i = len(est.figuras)
    ext = Path(src).suffix.lower() or ".png"
    destino = f"RIMA-acabamento-imagens/imagem-{i + 1:03d}{ext}"
    est.imagens.append((src, destino))
    nova = {"t": "Image", "c": [attr(), [], [destino, ""]]}
    corpo = [{"t": "Plain", "c": [nova]}]
    fig = {"t": "Figure", "c": [attr(), [None, cap_blocos], corpo]}
    if e_mapa(legenda):
        classes, tamanho = ["figura", "fig-toda", "sozinha"], "largura-toda"
    else:
        classes, tamanho = ["figura", "fig-meia", est.proximo_lado()], "1/2"
    est.figuras.append({"i": i, "legenda": legenda, "tamanho": tamanho, "local": est.local})
    # proporcao da imagem: "pagina inteira" sai deitada se ela for mais larga que alta (design 6.1)
    orient = "em-pe"
    try:
        from PIL import Image
        with Image.open(est.dir_midia / src) as im:
            orient = "deitada" if im.width > im.height else "em-pe"
    except (OSError, ValueError):
        pass
    return Div(classes, [Div(["caixa"], [fig])], kv=[("data-orientacao", orient)], id_=f"figura-{i}")


def selo_residual(blocos):
    """Na Secao 7, o titulo que abre um bloco de impacto residual ganha o selo IRREVERSIVEL
    (acervo, "Destaques"): marcado aqui, desenhado no HTML (fora do sumario)."""
    dentro7, ultimo = False, None
    for b in blocos:
        if b.get("t") == "Header" and b["c"][0] == 2:
            dentro7 = "sec-7" in b["c"][1][1]
            ultimo = None
        elif b.get("t") == "Header" and dentro7:
            ultimo = b
        elif dentro7 and b.get("t") == "Div" and "ImpactoResidual" in b["c"][0][1] and ultimo is not None:
            if "abre-residual" not in ultimo["c"][1][1]:
                ultimo["c"][1][1].append("abre-residual")


def glossario(blocos):
    """Glossario em duas colunas, agrupado por letra (design 7.1): 'termo — definicao'."""
    out, i = [], 0
    while i < len(blocos):
        b = blocos[i]
        if b.get("t") == "Header" and "glossario" in b["c"][1][1]:
            out.append(b)
            j = i + 1
            intro, itens = [], []
            while j < len(blocos) and not (blocos[j].get("t") == "Header" and blocos[j]["c"][0] <= 2):
                x = blocos[j]
                if x.get("t") == "BulletList":
                    itens.extend(x["c"])
                else:
                    intro.append(x)
                j += 1
            grupos = {}
            for it in itens:
                inl = [y for blk in it if blk.get("t") in ("Plain", "Para") for y in blk["c"]]
                if inl and inl[0].get("t") == "Strong":
                    termo = inl[0]
                    resto = inl[1:]
                    if resto and resto[0].get("t") == "Str" and resto[0]["c"].startswith(":"):
                        resto = [Str(resto[0]["c"][1:])] + resto[1:] if resto[0]["c"][1:] else resto[1:]
                    while resto and resto[0].get("t") == "Space":
                        resto = resto[1:]
                    inl = [termo, {"t": "Space"}, Str("—"), {"t": "Space"}] + resto
                letra = norm(texto(inl)[:1]).upper() or "#"
                grupos.setdefault(letra, []).append({"t": "Para", "c": inl})
            verb = []
            for letra in sorted(grupos):
                verb.append(Div(["letra"], [{"t": "Plain", "c": [Str(letra)]}]))
                verb.extend(Div(["verbete"], [p]) for p in grupos[letra])
            out.extend(intro)
            out.append(Div(["verbetes"], verb))
            i = j
            continue
        out.append(b)
        i += 1
    return out


# =========================================================================== #
# 3. medicao isolada (design 1.3, 1.4, 2.3)
# =========================================================================== #
def medir_e_aplicar(est: Estado, css: str) -> list:
    """Larguras de dado-chave e conceito, conversao do conceito grande, cascata das tabelas.
    Devolve as FALHAS (a etapa 2 para, dizendo qual)."""
    import medir_layout
    itens, falhas = [], []
    # dado-chave: a palavra mais longa da linha do numero (inteira, nao quebra) e da legenda
    for d in est.dados:
        for k, p in enumerate(d["pares"]):
            itens.append((f"m-dn-{d['i']}-{k}", f'<span id="m-dn-{d["i"]}-{k}" class="dc-medida dc-num {p["cls"]}">'
                          f'{htmllib.escape(p["linha"])}</span>', 400))
            for w, pal in enumerate(p["legenda"].split()):
                itens.append((f"m-dl-{d['i']}-{k}-{w}", f'<span id="m-dl-{d["i"]}-{k}-{w}" class="dc-medida dc-leg">'
                              f'{htmllib.escape(pal)}</span>', 400))
    # conceito: a 33%..40% da coluna
    frags = {}
    if est.conceitos:
        blocos = []
        for c in est.conceitos:
            for w in range(CONC_MIN, CONC_MAX + 1):
                blocos.append(Div(["medida-conceito"], [Div(["Conceito"], [Div(["caixa"], c["filhos"])],
                                                            kv=[("style", f"width:{w}%")], id_=f"m-c-{c['i']}-{w}")]))
        frags["c"] = pandoc_html(blocos)
    if est.tabelas:
        blocos = []
        for tb in est.tabelas:
            for var, larg in (("t-10", COLUNA_MM), ("t-8", COLUNA_MM), ("t-8", COLUNA_DEITADA_MM)):
                cp = json.loads(json.dumps(tb["no"]))
                cp["c"][0] = attr(f"m-t-{tb['i']}-{var}-{larg}", [var])
                blocos.append(Div(["medida-tabela"], [cp], kv=[("style", f"width:{larg}mm")]))
        frags["t"] = pandoc_html(blocos)
    # a largura de cada tabela vem do style do proprio div (140 ou 257 mm); a caixa de fora e larga
    if frags.get("c"):
        itens.append(("", frags["c"], COLUNA_MM))
    if frags.get("t"):
        itens.append(("", frags["t"], COLUNA_DEITADA_MM + 40))
    med = medir_layout.medir([(f, w) for _i, f, w in itens], css) if itens else {}
    coluna_pt = COLUNA_MM * PT_POR_MM
    pad_pt = 0.0   # a largura do box (22% a 35%) e a do conteudo; o padding de 5 mm fica fora (design 1.4)
    for d in est.dados:
        nums = [med.get(f"m-dn-{d['i']}-{k}", {}).get("largura_pt", 0) for k in range(len(d["pares"]))] or [0]
        maior_num = max(nums)
        k_num = nums.index(maior_num)
        maior_leg, pal_leg = 0, None
        for k, p in enumerate(d["pares"]):
            for w, pal in enumerate(p["legenda"].split()):
                lg = med.get(f"m-dl-{d['i']}-{k}-{w}", {}).get("largura_pt", 0)
                if lg > maior_leg:
                    maior_leg, pal_leg = lg, (k, pal)
        precisa = (max(maior_num, maior_leg) + pad_pt) / coluna_pt * 100
        d["largura"] = min(max(math.ceil(precisa * 10) / 10, DC_MIN), DC_MAX)   # arredonda para cima: a palavra cabe
        if (maior_num + pad_pt) / coluna_pt * 100 > DC_MAX:
            falhas.append(f"{d['local']}: o número do dado-chave '{d['pares'][k_num]['linha']}' não cabe na largura "
                          f"máxima do box ({DC_MAX:.0f}% da coluna). Na linha do número fica só o número, com "
                          "o símbolo da unidade; a unidade por extenso vai para o começo da legenda.")
        if (maior_leg + pad_pt) / coluna_pt * 100 > DC_MAX and pal_leg:
            d["hifenizar"] = pal_leg                     # design 1.4: partida com hifen
        d["no"]["c"][0][2] = [["style", f"width:{d['largura']}%"]]
        if d.get("hifenizar"):
            _hifenizar(d)
    for c in est.conceitos:
        alturas = {w: med.get(f"m-c-{c['i']}-{w}", {}).get("altura_pt", 0) for w in range(CONC_MIN, CONC_MAX + 1)}
        cabe = [w for w in range(CONC_MIN, CONC_MAX + 1) if 0 < alturas[w] <= LIMITE_CONCEITO_PT]
        c["alturas"] = alturas
        if cabe:
            c["largura"] = cabe[0]
            c["convertido"] = False
        else:
            c["convertido"] = True
    for tb in est.tabelas:
        escolha = None
        for var, larg in (("t-10", COLUNA_MM), ("t-8", COLUNA_MM), ("t-8", COLUNA_DEITADA_MM)):
            m = med.get(f"m-t-{tb['i']}-{var}-{larg}")
            if m and m["largura_pt"] <= larg * PT_POR_MM + 0.5:
                escolha = (var, larg)
                break
        if escolha is None:
            falhas.append(f"{tb['local']}: tabela que começa com '{_comeco(tb['cabecalho'])}' não cabe nem em "
                          "página deitada com letra de 8 pt. Reorganize-a no Word.")
            continue
        tb["tamanho"] = "t-deitada" if escolha[1] == COLUNA_DEITADA_MM else escolha[0]
        a = tb["no"]["c"][0]
        a[1] = [c for c in a[1] if not c.startswith("t-")] + ["t-8" if escolha[0] == "t-8" else "t-10"]
        if tb["tamanho"] == "t-deitada":
            # a pagina deitada (na cor da secao) vem do CSS pela classe, nao de style no elemento:
            # a escolha do menu (data-ajuste-tabela) tem de poder desfaze-la (design 6.1)
            tb["envolt"]["c"][0][1] = ["tabela", "deitada"]
    return falhas


def _hifenizar(d):
    import pyphen
    dic = pyphen.Pyphen(lang="pt_BR")
    k, pal = d["hifenizar"]
    par = d["pares"][k]

    def troca(inl):
        out = []
        for x in inl:
            if x.get("t") == "Str" and pal in x["c"]:
                out.append(Str(x["c"].replace(pal, dic.inserted(pal, hyphen="­"))))
            elif x.get("t") in ("Strong", "Emph"):
                out.append({"t": x["t"], "c": troca(x["c"])})
            else:
                out.append(x)
        return out
    par["leg"][:] = troca(par["leg"])


def _comeco(cab):
    cels = [c.strip() for c in cab]
    return " | ".join(cels[:2]) + (" | …" if len(cels) > 2 else "")


def resolver_conceitos(blocos, est: Estado) -> list:
    """Troca o no provisorio de cada conceito pelo box (com a largura medida) ou pelo texto."""
    out = []
    for b in blocos:
        if b.get("t") == "_CONCEITO":
            c = b["c"]
            if c["convertido"]:
                out.extend(conceito_em_texto(c["filhos"]))
            else:
                c["lado"] = est.proximo_lado()
                out.append(Div(["Conceito", c["lado"]], [Div(["caixa"], c["filhos"])],
                               kv=[("style", f"width:{c['largura']}%")], id_=f"conceito-{c['i']}"))
            continue
        if b.get("t") == "Div":
            b["c"][1] = resolver_conceitos(b["c"][1], est)
        out.append(b)
    return out


def conceito_em_texto(filhos):
    """Design 1.3, complemento de 08/10, item 3: sem barra, fundo nem "O que e isso?"; o titulo abre
    o primeiro paragrafo, em negrito, seguido de ponto; os termos em negrito como vieram."""
    fs = list(filhos)
    if len(fs) >= 2 and fs[0].get("t") in ("Para", "Plain") and fs[1].get("t") in ("Para", "Plain"):
        inl = [x for x in fs[0]["c"] if x.get("t") != "Space"]
        if len(inl) == 1 and inl[0].get("t") == "Strong":
            tit = texto(inl[0]).strip()
            if not tit.endswith((".", "!", "?", ":")):
                tit += "."
            primeiro = {"t": "Para", "c": [{"t": "Strong", "c": [Str(tit)]}, {"t": "Space"}] + fs[1]["c"]}
            fs = [primeiro] + fs[2:]
    return [Div(["conceito-texto"], [p if p.get("t") != "Plain" else {"t": "Para", "c": p["c"]} for p in fs])]


# =========================================================================== #
# 4. CSS
# =========================================================================== #
def svg_faixas(cor, topo=True, rodape=True, largura=PAG_L_MM, altura=PAG_A_MM):
    """Faixa(s) de 7mm como data-URI SVG, para o fundo da @page.

    POR QUE SVG, e nao linear-gradient: medido no WeasyPrint 70.0 — `background: <cor solida>` no
    @page pinta; `linear-gradient` NAO pinta; `background` em margin box (@bottom-*) NAO pinta;
    `border` em margin box NAO pinta. O unico caminho que pinta e uma IMAGEM de fundo. E, para a
    faixa SANGRAR ate a borda do papel, a area de posicionamento do fundo da @page e a area de
    CONTEUDO (dentro das margens) — por isso o fundo e dimensionado na pagina inteira e deslocado
    pelas margens. `calc()` em background-size quebra o motor (AttributeError), entao as medidas sao
    fixas."""
    c = cor.replace("#", "%23")
    barras = []
    if topo:
        barras.append(f"%3Crect width='10' height='{FAIXA_MM}' y='0' fill='{c}'/%3E")
    if rodape:
        barras.append(f"%3Crect width='10' height='{FAIXA_MM}' y='{altura - FAIXA_MM}' fill='{c}'/%3E")
    return ("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' "
            f"width='10' height='{altura}' preserveAspectRatio='none'%3E" + "".join(barras) + "%3C/svg%3E")


def _fundo(cor, topo=True, rodape=True, deitada=False):
    if deitada:
        l, a, m = PAG_A_MM, PAG_L_MM, MARGENS_DEITADA
    else:
        l, a, m = PAG_L_MM, PAG_A_MM, MARGENS
    return (f'  background-image:url("{svg_faixas(cor, topo, rodape, l, a)}");\n'
            f'  background-repeat:no-repeat;\n'
            f'  background-size:{l}mm {a}mm;\n'
            f'  background-position:-{m[3]}mm -{m[0]}mm;\n')


FOLIO = ('  @bottom-right { content: counter(page); color:#fff;\n'
         '    font-family:"Source Sans 3"; font-weight:700; font-size:14pt; vertical-align:bottom;\n'
         '    padding-bottom:1.0mm; }\n')


DEITADA_TABELA = 'div.tabela.deitada:not([data-ajuste-tabela]), div.tabela[data-ajuste-tabela="deitada"]'
DEITADA_FIGURA = '.figura[data-ajuste-tamanho="pagina-inteira"][data-orientacao="deitada"]'


def montar_css(paleta) -> str:
    """CSS da cartilha. GERADO: cada secao tem @page nomeada (em pe e deitada) com a faixa na sua
    cor; o neutro serve aos pos-textuais e aos titulos sem numero de secao valido."""
    pag, sec = [], []
    md = MARGENS_DEITADA
    deitada = f"  size:A4 landscape; margin:{md[0]}mm {md[1]}mm {md[2]}mm {md[3]}mm;\n"
    for n, s in sorted(paleta.items()):
        c = s["principal"]
        pag.append(f"@page sec{n} {{\n{_fundo(c)}{FOLIO}}}\n"
                   f"@page sec{n}-deitada {{\n{deitada}{_fundo(c, deitada=True)}{FOLIO}}}\n")
        blocos = ", ".join(f"section.sec-{n} {b}" for b in
                           ("section", "p", "table", "figure", "ul", "ol", "dl", "h3", "h4", "h5",
                            "h6", "div", "blockquote"))
        sec.append(f"section.sec-{n}, {blocos} {{ page:sec{n}; }}")
        # pagina deitada na cor da secao: tabela da cascata ou do menu; imagem "pagina inteira"
        # mais larga que alta (design 2.3 e 6.1, complemento de 21/10)
        sec.append(f"section.sec-{n} {DEITADA_TABELA.replace(', ', f', section.sec-{n} ')}, "
                   f"section.sec-{n} {DEITADA_FIGURA} {{ page:sec{n}-deitada; }}")
    pag.append(f"@page postexto {{\n{_fundo(NEUTRO)}{FOLIO}}}\n"
               f"@page neutra-deitada {{\n{deitada}{_fundo(NEUTRO, deitada=True)}{FOLIO}}}\n"
               # pre-textual deitado: sem faixa e sem folio, como os outros pre-textuais
               f"@page pretextual-deitada {{\n{deitada}  @bottom-right {{ content:\"\"; }}\n}}\n")
    sec.append(f"section.pretextual {DEITADA_TABELA.replace(', ', ', section.pretextual ')}, "
               f"section.pretextual {DEITADA_FIGURA} {{ page:pretextual-deitada; }}")
    return CSS_BASE + "\n".join(pag) + "\n" + "\n".join(sec) + "\n"


# --------------------------------------------------------------------------- textos fixos (7.5)
SELO = "IRREVERSÍVEL"                         # o texto que pos_processar poe no HTML (span.selo)
ONDE_LACUNA = "td.lacuna::before"             # chaves de textos_fixos() que a referencia usa
ONDE_CONCEITO = ".Conceito > .caixa::before"
ONDE_SELO = "span.selo"


def textos_fixos() -> dict:
    """{onde: texto} — o texto que a cartilha imprime SOZINHA, sem vir do Word (decisoes-arquitetura
    7.5, regra 1): o `content` de cada pseudo-elemento do CSS da cartilha, LIDO DO CSS MONTADO (nao
    copiado a mao; `content` so de espaco, contador ou vazio nao e texto), mais o texto que o codigo
    poe no HTML (o selo). O autoteste do `conferir_documento.py` falha se a cartilha renderizada
    imprimir texto fixo que nao esteja aqui."""
    paleta = {s.numero: {"principal": s.principal, "limite": s.limite, "nome": s.nome} for s in carregar_paleta()}
    css = re.sub(r"/\*.*?\*/", "", montar_css(paleta), flags=re.S)
    out = {}
    for m in re.finditer(r'content\s*:\s*"((?:[^"\\]|\\.)*)"', css):
        if not m.group(1).strip():
            continue
        abre = css.rfind("{", 0, m.start())
        ini = max(css.rfind("}", 0, abre), css.rfind("{", 0, abre), css.rfind(";", 0, abre)) + 1
        out[" ".join(css[ini:abre].split())] = m.group(1)
    out[ONDE_SELO] = SELO
    return out


CSS_BASE = r"""
/* ===================== fontes ==========================================
   Source Serif 4 (corpo), Source Serif 4 Display (numero de secao, design 8.1) e Source Sans 3,
   lidas SO de assets/fontes/ pelo fonts.conf hermetico: sem fonte de reserva.            */
:root{
  --serif: "Source Serif 4";
  --display: "Source Serif 4 Display";
  --sans: "Source Sans 3";
  --tinta:#1f2328; --papel:#ffffff; --cinza:#8a9099; --borda:#dcdcd8;
}

/* ===================== pagina (design 3.1: coluna de 140 mm) ============ */
@page{ size:A4; margin:22mm 35mm 24mm 35mm;
  @footnote{ margin-top:4mm; padding-top:1.5mm;
    background-image:url("data:image/svg+xml;charset=utf-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='1'%3E%3Crect width='46.667' height='0.176' fill='%231f2328'/%3E%3C/svg%3E");
    background-repeat:no-repeat; background-size:140mm 1mm; background-position:0 0; } }
@page capa{ margin:0; @bottom-right{ content:""; } }
@page pretextual{ @bottom-right{ content:""; } }
section.capa, section.capa *{ page:capa; }
section.pretextual, section.pretextual *{ page:pretextual; }
section.postexto, section.postexto section, section.postexto p, section.postexto div,
section.postexto ul, section.postexto li, section.postexto table, section.postexto h3,
section.postexto h4, section.postexto figure{ page:postexto; }

/* ===================== corpo =========================================== */
html{ font-size:11pt; }
body{ font-family:var(--serif); font-size:11pt; line-height:1.42; color:var(--tinta);
  background:var(--papel); margin:0; padding:0; max-width:none; }
p{ text-align:justify; text-indent:1.25cm; margin:0 0 .30rem; hyphens:auto; }
h1+p, h2+p, h3+p, h4+p, h5+p, h6+p, li>p, td p, .DadoChave p, .Conceito p, .figura+p,
.conceito-texto p:first-child{ text-indent:0; }
strong{ font-weight:700; }
a{ color:inherit; text-decoration:none; }
/* hifenizacao herdada de html (especificidade baixa): `:lang(pt-BR){hyphens:auto}` vencia o
   `hyphens:none` de th/td e partia palavra dentro da tabela, que quebra so nos espacos (acervo,
   "Tabelas"; medido no E1: "Nature-za", "[IRREVERSI-VEL]") */
html{ hyphens:auto; }
th p, td p{ hyphens:none; }
/* rotulos de irreversibilidade (design 8.3, complemento (b) de 08/11): nunca hifenizados, em
   qualquer lugar; o [IMPACTO IRREVERSIVEL] so quebra no espaco do meio; sem white-space:nowrap */
.rotulo-irreversivel{ hyphens:none; }
p,li{ orphans:3; widows:3; }
/* nenhum trecho em fonte monoespacada (design 8.2) */
code, pre, kbd, samp, tt{ font-family:inherit; font-size:inherit; }

/* ===================== titulos ========================================= */
h2,h3,h4,h5,h6{ font-family:var(--sans); font-weight:700; line-height:1.15;
  break-after:avoid; page-break-after:avoid; }
section[class*="sec-"]{ break-before:page; page-break-before:always; }
section[class*="sec-"] > h2{ display:flex; align-items:center; gap:.5em; margin:0 0 1.2rem;
  border:0; padding:0; color:var(--cor); font-size:32pt; }
section[class*="sec-"] > h2 .num{ font-family:var(--display); font-weight:700;
  font-size:88pt; line-height:.82; color:var(--cor); }
section.sec-neutra > h2{ display:block; }
/* abertura de secao: a faixa de cima some, a de baixo continua (acervo, "Cabecalho e rodape").
   `@page secN:first` NAO pega no WeasyPrint 70 (medido: a leva 1 saiu com a faixa nas 10
   aberturas), e `:nth(1 of secN)` recomeca depois de uma pagina deitada (outro nome de pagina).
   O titulo de abertura esta sempre no topo da area util (secao em pagina nova, margem 0): um
   retangulo branco pintado a partir dele cobre so a faixa de cima daquela pagina. */
section[class*="sec-"]:not(.sec-neutra) > h2{ position:relative; }
section[class*="sec-"]:not(.sec-neutra) > h2::before{ content:""; position:absolute; top:-22mm;
  left:-35mm; width:210mm; height:7.5mm; background:#fff; }
h3{ font-size:22pt; color:var(--cor-sub); margin:1.5rem 0 .5rem; }
h4{ font-size:16pt; color:var(--cor-sub); margin:1.1rem 0 .4rem; }
h5, h6{ font-size:14pt; color:var(--tinta); margin:.9rem 0 .3rem; }

/* ===================== capa (design 10.1) ============================== */
section.capa{ position:relative; width:210mm; height:297mm; margin:0; padding:0;
  break-after:page; overflow:hidden; }
.capa-imagem{ position:absolute; left:0; top:0; width:210mm; height:297mm; object-fit:cover;
  object-position:center; }
.capa-faixa{ position:absolute; left:0; top:198mm; width:210mm; height:99mm;
  background:rgba(31,35,40,.85); box-sizing:border-box; padding:11mm 20mm 0 20mm; }
.capa-faixa.solida{ background:#1f2328; }
.capa-faixa p{ text-indent:0; text-align:left; margin:0; hyphens:manual; }
.capa-titulo{ font-family:var(--sans); font-weight:700; font-size:34pt; line-height:1.05;
  color:#fff; }
.capa-subtitulo{ font-family:var(--sans); font-size:15pt; color:#fff; margin:.15rem 0 .5rem !important; }
.capa-campo, .capa-outro{ font-family:var(--sans); font-size:11pt; color:#fff; line-height:1.3; }
.capa-campo strong{ font-weight:700; }
.capa-aviso{ font-family:var(--sans); font-style:italic; font-size:9.5pt; color:#e6e8ea;
  margin-top:.5rem !important; }

/* ===================== pre-textuais (design 4.2) ======================= */
section.pretextual{ break-before:page; }
section.pretextual h2{ font-size:25pt; color:var(--tinta); margin:0 0 1rem; }

/* ===================== sumario (design 7.2) ============================ */
nav#TOC{ break-before:page; page:pretextual; }
nav#TOC ul{ list-style:none; padding-left:0; }
nav#TOC ul ul{ padding-left:1.1rem; font-size:.94em; }
nav#TOC li{ font-family:var(--sans); margin:.18rem 0; }
nav#TOC .num::after{ content:" "; }
nav#TOC a::after{ content:leader('.') target-counter(attr(href url), page); font-family:var(--sans); }

/* ===================== tabelas (design 2.1-2.3) ======================== */
table{ width:100%; border-collapse:collapse; margin:1.1rem 0; font-family:var(--sans); }
table.t-10{ font-size:10pt; } table.t-10 th{ font-size:14pt; }
table.t-8{ font-size:8pt; } table.t-8 th{ font-size:11.2pt; }
thead{ display:table-header-group; }
tr{ break-inside:avoid; page-break-inside:avoid; }
th{ background:var(--cor-sub); color:#fff; font-weight:700; text-align:left; padding:6px 9px;
  hyphens:none; word-break:normal; overflow-wrap:normal;
  vertical-align:top; }
td{ padding:5px 9px; vertical-align:top; border-bottom:1px solid var(--borda);
  hyphens:none; word-break:normal; overflow-wrap:normal; }
table.zebra tbody tr:nth-child(even){ background:var(--cor-listra-sub); }
td.lacuna::before{ content:"não informado no EIA"; font-style:italic; color:var(--cinza);
  font-size:9pt; }
div.tabela.deitada:not([data-ajuste-tabela]){ break-before:page; break-after:page; page:neutra-deitada; }

/* ===================== imagens (design 9.1) ============================ */
.figura{ break-inside:avoid; clear:both; }
.figura > .caixa{ display:inline-block; width:100%; }
.figura figure{ margin:0; }
.figura img{ display:block; width:100%; height:auto; max-height:200mm; object-fit:contain; }
.figura figcaption{ font-family:var(--sans); font-size:9pt; color:#4a4f57; font-style:italic;
  margin-top:.35rem; text-indent:0; }
.fig-meia{ width:50%; } .fig-terco{ width:33.333%; } .fig-toda{ width:100%; float:none; margin:1.2rem 0; }
.figura.flutua-dir{ float:right; margin:.3rem 0 .9rem 1.2rem; }
.figura.flutua-esq{ float:left; margin:.3rem 1.2rem .9rem 0; }

/* ===================== boxes laterais (design 1.1-1.6) ================= */
.Conceito, .DadoChave{ clear:both; }
.Conceito > .caixa, .DadoChave > .caixa{ display:inline-block; width:100%; }
.Conceito{ background:var(--cor-clara); border-left:6px solid var(--cor-sub); border-radius:10px;
  padding:16px 20px; box-shadow:0 3px 10px rgba(0,0,0,.18); font-family:var(--sans);
  font-size:10pt; line-height:1.35; }
.Conceito > .caixa::before{ content:"O que é isso?"; display:block; font-weight:700;
  font-size:11pt; color:var(--cor-sub); margin-bottom:.35rem; }
.Conceito p{ margin:0 0 .4rem; text-align:left; font-family:var(--sans); text-indent:0; }
.DadoChave{ background:var(--cor-sub); color:#fff; border-radius:14px; padding:5mm;
  box-shadow:0 3px 10px rgba(0,0,0,.18); text-align:center; }
.DadoChave p{ text-align:center; }
.dc-num{ display:block; font-family:var(--serif); font-weight:700; white-space:nowrap;
  line-height:1.05; }
.dc-n1{ font-size:24pt; } .dc-n2{ font-size:20pt; } .dc-n3{ font-size:16pt; }
.dc-leg{ display:block; font-family:var(--sans); font-weight:700; font-size:14pt; line-height:1.2;
  margin-top:1.5mm; hyphens:manual; }
.dc-medida{ display:inline-block; white-space:nowrap; }
.flutua-dir{ float:right; margin:.3rem 0 1rem 1.3rem; }
.flutua-esq{ float:left; margin:.3rem 1.3rem 1rem 0; }

/* ===================== impacto residual ================================
   Enfase visual SO na secao 7. Cada paragrafo e um impacto, com o seu "!" (3.3).       */
.ImpactoResidual p{ text-indent:0; }
.sec-7 .ImpactoResidual p{ position:relative; padding-left:1.8em; }
.sec-7 .ImpactoResidual p::before{ content:"!"; position:absolute; left:0; top:.1em;
  display:inline-block; width:1.15em; height:1.15em; line-height:1.15em; text-align:center;
  border-radius:50%; background:var(--cor-sub); color:#fff; font-family:var(--sans);
  font-weight:700; font-size:9pt; }
.selo{ font-family:var(--sans); font-weight:700; font-size:10pt; background:var(--cor-sub);
  color:#fff; border-radius:4px; padding:2px 7px; margin-left:.5em; vertical-align:middle;
  letter-spacing:.04em; }

/* ===================== nota de rodape (design 11.1) ==================== */
.nota-rodape{ float:footnote; font-family:var(--sans); font-size:8.5pt; color:#1f2328;
  text-align:left; text-indent:0; line-height:1.25; }
::footnote-call{ font-size:.7em; vertical-align:super; line-height:0; }
::footnote-marker{ font-size:.9em; }

/* ===================== glossario / pos-texto (design 7.1) ============== */
section.postexto{ break-before:page; }
section.postexto > h2{ font-family:var(--sans); color:var(--tinta); font-size:25pt; margin:0 0 1rem; }
.verbetes{ column-count:2; column-gap:8mm; }
.verbete p{ font-family:var(--serif); font-size:9.5pt; text-indent:0; text-align:left; margin:0 0 .35rem; }
.verbete{ break-inside:avoid; page-break-inside:avoid; }
.letra{ font-family:var(--sans); font-weight:700; font-size:15pt; border-bottom:0.5pt solid #1f2328;
  margin:.8rem 0 .3rem; break-after:avoid; }
.letra p{ text-indent:0; margin:0; }

/* ===================== ajustes do editor (5.2, item 5; design 6.1) =====
   A excecao fica no proprio elemento, como atributo; o sistema de design atende aqui.     */
.figura[data-ajuste-tamanho="1/3"]{ width:33.333%; }
.figura[data-ajuste-tamanho="1/2"]{ width:50%; }
.figura[data-ajuste-tamanho="largura-toda"]{ width:100%; float:none; margin:1.2rem 0; }
/* pagina inteira: a imagem sozinha numa pagina, no maior tamanho que caiba com a legenda embaixo;
   mais larga que alta (data-orientacao, escrito pela etapa 2) -> A4 deitada (design 6.1,
   complemento de 21/10); a altura deixa ~5 linhas de legenda dentro da area util */
.figura[data-ajuste-tamanho="pagina-inteira"]{ width:100%; float:none; margin:0; break-before:page; break-after:page; }
.figura[data-ajuste-tamanho="pagina-inteira"] img{ max-height:225mm; }
.figura[data-ajuste-tamanho="pagina-inteira"][data-orientacao="deitada"]{ page:neutra-deitada; }
.figura[data-ajuste-tamanho="pagina-inteira"][data-orientacao="deitada"] img{ max-height:140mm; }
/* tamanho da tabela pelo menu: a escolha vale; se nao couber, a geracao falha (6.1, compl. 14/10).
   "pagina deitada" mantem a letra que a cascata deu */
div.tabela[data-ajuste-tabela="10pt"] table{ font-size:10pt; }
div.tabela[data-ajuste-tabela="10pt"] th{ font-size:14pt; }
div.tabela[data-ajuste-tabela="8pt"] table{ font-size:8pt; }
div.tabela[data-ajuste-tabela="8pt"] th{ font-size:11.2pt; }
div.tabela[data-ajuste-tabela="deitada"]{ break-before:page; break-after:page; page:neutra-deitada; }
div.tabela.deitada *, div.tabela[data-ajuste-tabela] *, .figura[data-ajuste-tamanho="pagina-inteira"] *{ page:auto; }
.figura[data-ajuste-posicao="esquerda"]{ float:left; margin:.3rem 1.2rem .9rem 0; }
.figura[data-ajuste-posicao="direita"]{ float:right; margin:.3rem 0 .9rem 1.2rem; }
.figura[data-ajuste-posicao="sozinha"]{ float:none; margin:1.2rem auto; }
.figura[data-ajuste-tamanho="largura-toda"], .figura[data-ajuste-tamanho="pagina-inteira"]{ float:none; }
[data-ajuste-lado="direita"]{ float:right; margin:.3rem 0 1rem 1.3rem; }
[data-ajuste-lado="esquerda"]{ float:left; margin:.3rem 1.3rem 1rem 0; }
[data-ajuste-quebra="pagina-nova"]{ break-before:page; }
[data-ajuste-quebra="junto-do-seguinte"]{ break-after:avoid; }
"""


# =========================================================================== #
# 5. montagem
# =========================================================================== #
def _esc(s):
    return htmllib.escape(s or "", quote=False)


def html_inline(inl) -> str:
    """Inlines -> HTML (pelo pandoc), sem o <p> de fora."""
    if not inl:
        return ""
    h = pandoc_html([{"t": "Plain", "c": inl}]).strip()
    return h


def montar_capa(capa: dict, img_rel: str | None) -> str:
    partes = ['<section class="capa">']
    if img_rel:
        partes.append(f'<img class="capa-imagem" src="{img_rel}" alt="">')
    partes.append(f'<div class="capa-faixa{"" if img_rel else " solida"}">')
    if capa["titulo"]:
        partes.append(f'<p class="capa-titulo">{html_inline(capa["titulo"])}</p>')
    if capa["subtitulo"]:
        partes.append(f'<p class="capa-subtitulo">{html_inline(capa["subtitulo"])}</p>')
    for rot, val in capa["campos"]:
        r = f"<strong>{_esc(rot)}:</strong> " if rot else ""
        partes.append(f'<p class="capa-campo">{r}{html_inline(val)}</p>')
    for o in capa["outros"]:
        partes.append(f'<p class="capa-outro">{html_inline(o)}</p>')
    if capa["aviso"]:
        from converter_docx_texto import AVISO_RASCUNHO
        partes.append(f'<p class="capa-aviso">{_esc(AVISO_RASCUNHO)}</p>')
    partes.append("</div></section>")
    return "\n".join(partes) + "\n"


BLOCO_ID = re.compile(r"<(p|li|h[2-6]|table|th|td|figure|figcaption|blockquote|"
                      r"div(?= [^>]*class=\"(?:DadoChave|Conceito|ImpactoResidual|figura|tabela|conceito-texto|dc-par)\b))"
                      r"(\s[^>]*)?>")


def identificadores(html: str) -> str:
    """Um `data-rima-id` em cada elemento que o editor pode ajustar ou corrigir (5.2, item 5).
    O sumario (gerado) fica de fora."""
    ini = html.find("<body")
    toc_a, toc_b = html.find('<nav id="TOC"'), html.find("</nav>")
    n = [0]

    def _sub(m):
        if toc_a <= ini + m.start() <= toc_b:          # m conta a partir do <body; toc_a/toc_b, do inicio
            return m.group(0)
        n[0] += 1
        a = m.group(2) or ""
        return f'<{m.group(1)}{a} data-rima-id="e{n[0]}">'
    return html[:ini] + BLOCO_ID.sub(_sub, html[ini:])


def pos_processar(html: str) -> str:
    # lacuna: sentinela -> <td class="lacuna"> (so em celula de corpo: o conversor nunca a poe no cabecalho)
    html = re.sub(r"<td([^>]*)>\s*" + re.escape(LACUNA) + r"\s*</td>", r'<td\1 class="lacuna"></td>', html)
    # selo IRREVERSIVEL no titulo que abre o bloco residual (fora do sumario)
    def _selo(m):
        return m.group(1) + m.group(2) + f'<span class="selo">{SELO}</span>' + m.group(3)
    html = re.sub(r'(<section[^>]*class="[^"]*abre-residual[^"]*"[^>]*>\s*<h[3-6][^>]*>)(.*?)(</h[3-6]>)', _selo, html, flags=re.S)
    return identificadores(rotulos(html))


ROTULO = re.compile(r"\[IMPACTO\s+IRREVERSÍVEL\]|\[IRREVERSÍVEL\]")


def rotulos(html: str) -> str:
    """Design 8.3 (com o complemento (b) de 08/11): os dois rotulos de irreversibilidade saem como
    elemento proprio, `<span class="rotulo-irreversivel">`, em QUALQUER lugar do corpo (texto corrido
    ou celula de tabela); o CSS do elemento tem `hyphens:none`. So o texto entre etiquetas e tocado
    (nunca atributo), e so depois do <body> (o <title> e os <meta> ficam como estao)."""
    ini = html.find("<body")
    if ini < 0:
        return html

    def _texto(m):
        return ">" + ROTULO.sub(lambda r: f'<span class="rotulo-irreversivel">{r.group(0)}</span>', m.group(1)) + "<"
    return html[:ini] + re.sub(r">([^<]+)<", _texto, html[ini:])


def construir(pp, saida: Path | None = None, texto_limpo: Path | None = None, skill: dict | None = None) -> dict:
    trabalho = pp.trabalho / "acabamento"
    texto_limpo = texto_limpo or (trabalho / "texto-limpo.md")
    conv = json.loads((trabalho / "conversao.json").read_text(encoding="utf-8")) \
        if (trabalho / "conversao.json").exists() else {"props": {}}
    saida = saida or (pp.raiz / "RIMA-acabamento.html")
    md = texto_limpo.read_text(encoding="utf-8")
    arv = pandoc_json(md)
    paleta = {s.numero: {"principal": s.principal, "limite": s.limite, "nome": s.nome} for s in carregar_paleta()}
    capa_b, ident_b, corpo_b = separar(arv["blocks"])
    capa = ler_capa(capa_b)
    est = Estado(paleta)
    est.dir_midia = trabalho
    css = montar_css(paleta)
    # pre-textuais no neutro (design 4.2)
    est.local = "Página de identificação"
    ident = [y for b in ident_b for y in transformar_bloco(notas_no_pe(b), est)]
    corpo = estruturar_corpo(notas_no_pe(corpo_b), est)
    selo_residual(corpo)
    corpo = glossario(corpo)
    falhas = medir_e_aplicar(est, css)
    ident = resolver_conceitos(ident, est)
    corpo = resolver_conceitos(corpo, est)
    # imagens ao lado do HTML, nunca embutidas (5.2, complemento de 21/10)
    pasta_img = saida.parent / "RIMA-acabamento-imagens"
    if pasta_img.exists():
        shutil.rmtree(pasta_img)
    pasta_img.mkdir(parents=True)
    img_capa = None
    if capa["imagem"]:
        ext = Path(capa["imagem"]).suffix.lower() or ".png"
        img_capa = f"RIMA-acabamento-imagens/capa{ext}"
        shutil.copyfile(trabalho / capa["imagem"], saida.parent / img_capa)
    for src, dest in est.imagens:
        shutil.copyfile(trabalho / src, saida.parent / dest)
    # html
    ident_html = pandoc_html(ident)
    antes = (montar_capa(capa, img_capa)
             + f'<section class="pretextual pagina-identificacao" style="{vars_cor(NEUTRO)}">\n'
             + "<h2>Identificação</h2>\n" + ident_html + "</section>\n")
    props = conv.get("props", {})
    # identificacao de origem, copiada do .docx de entrada (2.2), e a skill que fez esta etapa 2
    # (13.4, complemento de 22/10, b)
    meta = "".join(f'<meta name="{k}" content="{_esc(props.get(k, ""))}">\n'
                   for k in ("rima-skill-versao", "rima-skill-impressao", "rima-codigo-projeto",
                             "rima-sha256-texto-ia"))
    meta += f'<meta name="rima-data-geracao" content="{datetime.date.today().isoformat()}">\n'
    skill = skill or pasta_projeto.identificacao_skill()
    meta += (f'<meta name="rima-skill-versao-etapa2" content="{_esc(skill["versao"])}">\n'
             f'<meta name="rima-skill-impressao-etapa2" content="{skill["impressao"]}">\n')
    with tempfile.TemporaryDirectory() as td:
        cab = Path(td) / "cab.html"
        cab.write_text(meta + f"<style>\n{css}\n</style>\n", encoding="utf-8")
        ant = Path(td) / "antes.html"
        ant.write_text(antes, encoding="utf-8")
        titulo = texto(capa["subtitulo"] or capa["titulo"]) or "RIMA — Relatório de Impacto Ambiental"
        html = pandoc_html(corpo, extra=["--standalone", "--toc", "--toc-depth=3", "-M", "document-css=false",
                                         "--metadata", "lang=pt-BR", "--metadata", f"pagetitle={titulo}",
                                         "--metadata", "toc-title=Sumário",
                                         "--include-in-header", str(cab), "--include-before-body", str(ant)])
    html = pos_processar(html)
    saida.write_text(html, encoding="utf-8", newline="\n")
    convertidos = [c["titulo"] for c in est.conceitos if c.get("convertido")]
    return {"saida": saida, "falhas": falhas, "conceitos_convertidos": convertidos,
            "imagens": len(est.imagens) + (1 if img_capa else 0),
            "tabelas": [(t["local"], _comeco(t["cabecalho"]), t["tamanho"]) for t in est.tabelas],
            "dados_chave": [(d["local"], d["largura"]) for d in est.dados],
            "conceitos": [(c["titulo"], c.get("largura"), c.get("convertido"), round(max(c.get("alturas", {0: 0}).values()), 1))
                          for c in est.conceitos],
            "colunas_suprimidas": sum(t["suprimidas"] for t in est.tabelas)}


# =========================================================================== #
# 6. autoteste
# =========================================================================== #
FIXTURE = """# RIMA — Relatório de Impacto Ambiental

## Projeto Exemplo {.capa-subtitulo}

![](midia/capa.png){.capa}

- **Empreendedor:** Empresa Exemplo S.A.
- **Mês e ano:** outubro de 2026

Este documento é um rascunho e exige revisão e aprovação de profissional habilitado, com ART, antes de qualquer protocolo.

------------------------------------------------------------------------

## Página de identificação

Dados do empreendimento.

------------------------------------------------------------------------

## Sumário

- 1. Apresentação

------------------------------------------------------------------------

## 1. Apresentação

Texto de abertura da seção, que usa a cor principal.

### 1.1 Primeira

Parágrafo com nota.[^1]

::: {custom-style="DadoChave"}
2.722 hectares\\
Área diretamente afetada
:::

| Meio | Impacto | Fonte |
|----|----|----|
| Físico | Ruído | |
| Biótico | ∅LACUNA∅ | |
| Físico | Poeira | |
| Físico | Gases | |

### 1.2 Segunda

::: {custom-style="Conceito"}
**Canga**

A **canga** é uma crosta dura rica em ferro.
:::

![Figura 1 – Mapa de localização](midia/mapa.png)

![Vista da cava](midia/foto.png)

## 7. Medidas mitigadoras e compensatórias

### 7.1 Impactos que permanecem

::: {custom-style="ImpactoResidual"}
Perda de habitat \\[IMPACTO IRREVERSÍVEL\\].

Alteração da paisagem.
:::

## Referências

Lista do engenheiro.

## Glossário

- **canga**: crosta dura rica em ferro
- **área diretamente afetada**: o terreno da obra

[^1]: Nota do engenheiro.
"""


def autoteste() -> int:
    from PIL import Image
    ok_total = True

    def caso(nome, cond, det=""):
        nonlocal ok_total
        ok_total &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {nome}" + ("" if cond else f"  {det}"))

    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td) / "proj"
        trab = raiz / "trabalho" / "acabamento"
        (trab / "midia").mkdir(parents=True)
        for nome, cor in (("capa.png", (90, 120, 60)), ("mapa.png", (20, 60, 140)), ("foto.png", (140, 90, 40))):
            Image.new("RGB", (60, 40), cor).save(trab / "midia" / nome)
        (trab / "texto-limpo.md").write_text(FIXTURE, encoding="utf-8")
        (trab / "conversao.json").write_text(json.dumps({"props": {"rima-skill-versao": "4.0",
                                                                   "rima-codigo-projeto": "abc",
                                                                   "rima-sha256-texto-ia": "f00"}}), encoding="utf-8")
        pp = pasta_projeto.PastaProjeto(raiz)
        r = construir(pp)
        h = r["saida"].read_text(encoding="utf-8")
        caso("HTML gravado ao lado da pasta de imagens; nada embutido", "data:image/png" not in h
             and 'src="RIMA-acabamento-imagens/imagem-001.png"' in h and (raiz / "RIMA-acabamento-imagens" / "capa.png").exists())
        caso("identificação nos <meta> (2.2)", '<meta name="rima-codigo-projeto" content="abc">' in h)
        caso("capa: imagem, faixa, título, subtítulo, campos e aviso (design 10.1)",
             'class="capa-imagem"' in h and 'class="capa-faixa"' in h and "Projeto Exemplo" in h
             and "<strong>Empreendedor:</strong>" in h and 'class="capa-aviso"' in h)
        caso("seção pelo número, com a cor e o número grande", 'id="secao-1"' in h and 'class="num"' in h
             and "--cor:#ec1c84" in h)
        caso("título sem número válido: neutro, sem número grande", 'class="level2 sec-neutra postexto"' in h)
        caso("tom de subseção t=k/n: as duas subseções com cores diferentes",
             len(set(re.findall(r'id="(?:primeira|segunda)" class="level3 subsecao"\s+style="--cor-sub:(#[0-9a-f]{6})', h))) == 2)
        caso("sem cor de reserva no CSS (design 4.3)", "#f1f4f7" not in h and not re.search(r"var\(--cor[^,)]*,", h))
        caso("coluna inteiramente vazia suprimida; lacuna só no corpo", r["colunas_suprimidas"] == 1
             and h.count('class="lacuna"') == 1 and "LACUNA" not in h)
        caso("zebra a partir de 4 linhas de corpo", "zebra" in h)
        caso("dado-chave: largura medida entre 22% e 35%, número 24 pt", 'class="dc-num dc-n2"' in h or 'class="dc-num dc-n3"' in h
             or 'class="dc-num dc-n1"' in h and bool(re.search(r'class="DadoChave flutua-(?:dir|esq)" style="width:(2[2-9]|3[0-5])', h)), h[h.find("DadoChave"):h.find("DadoChave") + 200])
        caso("conceito como box, com largura e invólucro indivisível", re.search(r'class="Conceito flutua-(?:dir|esq)"[^>]*style="width:(3[3-9]|40)%"', h) is not None
             and '<div class="caixa">' in h)
        caso("'Mapa' depois do prefixo do Inserir legenda, com e sem separador (design 9.1)",
             e_mapa("Figura 1 Mapa de localização") and e_mapa("Figura 3 – Mapa de localização")
             and e_mapa("Legenda: Mapa das áreas") and not e_mapa("Figura 3 – Vista da cava"))
        caso("mapa em largura toda; foto em metade da coluna, na fila de lados",
             'class="figura fig-toda sozinha"' in h and re.search(r'class="figura fig-meia flutua-(?:dir|esq)"', h))
        caso("impacto residual na Seção 7 com o selo no título", '<span class="selo">IRREVERSÍVEL</span>' in h)
        caso("nota de rodapé no pé (span.nota-rodape)", '<span class="nota-rodape">Nota do engenheiro.</span>' in h)
        caso("glossário em duas colunas, por letra, termo — definição", 'class="verbetes"' in h and 'class="letra"' in h
             and "<strong>canga</strong> — crosta" in h)
        caso("sumário com links para os ids das seções", 'href="#secao-1"' in h)
        toc_a, toc_b = h.find('<nav id="TOC"'), h.find("</nav>")
        sem_id = [m.group(0)[:50] for m in BLOCO_ID.finditer(h[toc_b:]) if "data-rima-id" not in m.group(0)]
        caso("data-rima-id em todo bloco depois do sumário e em nenhum dentro dele",
             toc_a > 0 and not sem_id and "data-rima-id" not in h[toc_a:toc_b], sem_id[:3])
        # o cabecalho maior (CSS) nao pode deslocar a janela do sumario: o defeito de 21/10
        h2 = identificadores(h.replace("data-rima-id", "x-antigo").replace("<style>", "<style>" + " " * 5000, 1))
        a2, b2 = h2.find('<nav id="TOC"'), h2.find("</nav>")
        caso("identificadores: a janela do sumário não depende do tamanho do cabeçalho",
             "data-rima-id" not in h2[a2:b2] and all("data-rima-id" in m.group(0) for m in BLOCO_ID.finditer(h2[b2:])))
        caso("sem falhas de medida", not r["falhas"], str(r["falhas"]))
    _autoteste_rotulos(caso)
    print("AUTOTESTE: TODOS PASS" if ok_total else "AUTOTESTE: HA FALHAS")
    return 0 if ok_total else 1


def _autoteste_rotulos(caso):
    """Design 8.3: os dois rotulos de irreversibilidade saem como elemento proprio com
    `hyphens:none`, no texto corrido e na tabela; renderizados, nunca levam hifen, e o
    [IMPACTO IRREVERSIVEL] pode quebrar no espaco do meio (sem `white-space:nowrap`). O rotulo e
    posto em 30 posicoes da linha (prefixo crescente de 3 em 3 letras), para cair no fim dela."""
    from PIL import Image
    import gerar_pdf
    import pymupdf
    pars = "\n\n".join("Num trecho de teste " + "ab " * k + "[IMPACTO IRREVERSÍVEL] segue o texto e "
                       + "cd " * (k % 7) + "[IRREVERSÍVEL] fecha a frase com mais algumas palavras comuns."
                       for k in range(30))
    md = FIXTURE.replace("Parágrafo com nota.[^1]", "Parágrafo com nota.[^1]\n\n" + pars, 1).replace(
        "| Físico | Gases | |", "| Físico | Gases [IRREVERSÍVEL] | |", 1)
    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td) / "proj"
        trab = raiz / "trabalho" / "acabamento"
        (trab / "midia").mkdir(parents=True)
        for nome in ("capa.png", "mapa.png", "foto.png"):
            Image.new("RGB", (60, 40), (90, 120, 60)).save(trab / "midia" / nome)
        (trab / "texto-limpo.md").write_text(md, encoding="utf-8", newline="\n")
        (trab / "conversao.json").write_text(json.dumps({"props": {}}), encoding="utf-8", newline="\n")
        r = construir(pasta_projeto.PastaProjeto(raiz))
        h = r["saida"].read_text(encoding="utf-8")
        corpo = h[h.find("<body"):]
        n_rot = len(re.findall(r"\[IMPACTO\s+IRREVERSÍVEL\]|\[IRREVERSÍVEL\]", corpo))
        n_span = len(re.findall(r'<span class="rotulo-irreversivel">(?:\[IMPACTO\s+IRREVERSÍVEL\]|\[IRREVERSÍVEL\])</span>', corpo))
        caso("8.3: todo rótulo de irreversibilidade é elemento próprio (texto corrido e tabela)",
             n_rot == 62 and n_span == n_rot, f"{n_span} de {n_rot} rótulos com o elemento")
        caso("8.3: o elemento do rótulo tem hyphens:none, sem white-space:nowrap",
             re.search(r"\.rotulo-irreversivel\{\s*hyphens:none;\s*\}", h) is not None
             and not re.search(r"\.rotulo-irreversivel\{[^}]*nowrap", h))
        g = gerar_pdf.gerar(r["saida"], raiz / "rotulos.pdf", ambiente=False)
        caso("8.3: o PDF dos rótulos sai", g["ok"], g.get("falhas"))
        if not g["ok"]:
            return
        with pymupdf.open(str(raiz / "rotulos.pdf")) as d:
            bruto = "\n".join(p.get_text() for p in d)
        inteiros = len(re.findall(r"\[IMPACTO IRREVERSÍVEL\]|\[IRREVERSÍVEL\]", re.sub(r"\s+", " ", bruto)))
        hifen = re.findall(r"\[(?:IMPACTO\s+)?[A-ZÍ]*[-‐]\n\s*[A-ZÍ]*\]?", bruto)
        no_espaco = len(re.findall(r"\[IMPACTO\s*\n\s*IRREVERSÍVEL\]", bruto))
        caso("8.3: no PDF, nenhum rótulo partido com hífen; todos inteiros", not hifen and inteiros == 62,
             f"{inteiros} inteiros de 62; com hífen: {hifen[:4]}")
        caso("8.3: o [IMPACTO IRREVERSÍVEL] quebra no espaço do meio no fim da linha (não é nowrap)",
             no_espaco >= 1, f"{no_espaco} quebras no espaço")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        sys.exit(autoteste())
    if not shutil.which("pandoc"):
        sys.exit("pandoc nao encontrado no PATH.")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    r = construir(pp)
    for f in r["falhas"]:
        print(f"FALHOU — {f}")
    if r["falhas"]:
        sys.exit(1)
    print(f"OK HTML de acabamento: {pp.relativo(r['saida'])} ({r['imagens']} imagens; "
          f"{r['colunas_suprimidas']} colunas vazias suprimidas)")
    if r["conceitos_convertidos"]:
        print("    conceitos que viraram texto (design 1.3): " + "; ".join(r["conceitos_convertidos"]))
    deit = [t for t in r["tabelas"] if t[2] != "t-10"]
    for loc, cab, tam in deit:
        print(f"    tabela em {'página deitada' if tam == 't-deitada' else 'letra de 8 pt'}: {loc} — '{cab}'")


if __name__ == "__main__":
    main()
