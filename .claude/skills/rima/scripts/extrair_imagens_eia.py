#!/usr/bin/env python3
"""Pasta de imagens do EIA (decisoes-arquitetura 6.3): TODAS as imagens do EIA, por script.

A IA nao escolhe nem inventaria imagem (6.1; 6.3, item 2). Este script le os PDFs do EIA
(so leitura) e grava, dentro da pasta do projeto:

    imagens-do-EIA/<TIPO>_<numero>.<ext>     cada figura com legenda (FOTO_6.2.1.2.11.jpg)
    imagens-do-EIA/SEM-LEGENDA_<...>.png     imagem sem legenda reconhecida
    imagens-do-EIA/FOLHA_<...>.png           folha de mapa sem legenda (folha inteira)
    imagens-do-EIA/miniaturas/*.jpg          miniaturas (as unicas reduzidas)
    imagens-do-EIA/indice.html               indice navegavel (caminhos relativos, "/")
    imagens-do-EIA/indice.json               o mesmo, para programas
    trabalho/indice_figuras.json             <numero> -> [{arquivo, pagina}] (Fase 1.5)

Como acha a figura (6.3, itens 3 a 5): procura a LEGENDA pelo tipo + numero no comeco de uma
linha da camada de texto ("FOTO 6.2.1.2.11 – ...", "Figura 5.2.4 - ..."), com as coordenadas,
e pega o bloco de imagem (ou o grupo de desenho vetorial) mais perto dela. So conta como
extraida se houver imagem ou desenho de verdade perto da legenda: legenda sem figura e
"nao localizada"; pagina que so lista figuras (sumario, lista de figuras) nao e entregue.

Formato do arquivo (6.3, complementos de 14/10): foto comum — JPEG, RGB ou cinza, sem mascara,
mostrada inteira e em pe — sai com os BYTES ORIGINAIS do PDF; todo o resto (recortada, girada,
montada de tiras, CMYK, com mascara, outro formato) sai "fotografada da janela": PNG do que
aparece na pagina, na resolucao nativa da imagem guardada. Desenho vetorial: PNG a 300 dpi.
Nada passa por compressao com perda (so a miniatura).

Situacoes (lista fechada, 6.3 item 6): `extraída`, `extraída — folha inteira`,
`não localizada`, `não extraída`. Marcas: `prancha compartilhada`, `continuação`,
`sem legenda reconhecida`, `repetida em N páginas` (19/10). Imagem cujo maior lado na pagina
e menor que 1 cm entra so na contagem (19/10; valor cravado aqui). O criterio de aceite
(item 12): o indice conta cada situacao e marca, e a soma das colocacoes de imagem fecha com
o total achado.

Uso:
    python extrair_imagens_eia.py --eia-dir <pasta-do-eia> --pasta-projeto projetos/<caso>
        [--incluir "<glob>"]  (testes: so parte do acervo)
    python extrair_imagens_eia.py --autoteste
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import html
import json
import re
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

try:
    import pymupdf as fitz
except ImportError:
    sys.exit("PyMuPDF nao instalado. Rode: pip install pymupdf")
try:
    from PIL import Image
    Image.MAX_IMAGE_PIXELS = None      # o limite e o do leitor de PDF (LIMITE_PIXELS)
except ImportError:
    sys.exit("Pillow nao instalado. Rode: pip install pillow")

CM = 72 / 2.54
LADO_MINIMO_PT = 1 * CM            # imagem com maior lado < 1 cm na pagina: so na contagem
DPI_VETOR = 300                    # 6.3, item 10
AREA_MINIMA_DESENHO = (2 * CM) ** 2  # grupo de desenho menor que 2 cm x 2 cm nao e figura
FOLGA_GRUPO = 4.0                  # pt: retangulos que se tocam ou quase formam um grupo
LARGURA_MINIATURA = 240
MAX_LEGENDAS_PAGINA_FIGURA = 6     # pagina com mais legendas que isso e lista de figuras
LIMITE_PIXELS = 120_000_000       # acima disso o leitor de PDF recusa: reduz COM marca
MARCA_REDUZIDA = "reduzida pelo limite do leitor de PDF"
DISTANCIA_MAXIMA = 150.0           # pt: figura mais longe que isso da legenda nao e "perto"

TIPOS_TXT = r"(FIGURA|FIGURAS|FOTO|FOTOS|MAPA|MAPAS|CARTA|QUADRO|TABELA|GR[AÁ]FICO|PRANCHA|DESENHO)"
RE_LEGENDA = re.compile(r"^\s*" + TIPOS_TXT + r"\s+(\d+(?:[.\-]\d+)*)((?:\s*(?:,|e|a)\s*\d+(?:[.\-]\d+)*)*)"
                        r"(?:\s*(?:[–—\-:.]\s*|\s+)(.*))?$", re.I)
# pagina de lista (sumario, lista de figuras): as legendas dela nao sao figuras (6.3, item 4)
RE_PAGINA_LISTA = re.compile(r"SUMARIO|INDICE|LISTA DE (FIGURAS|FOTOS|MAPAS|QUADROS|TABELAS)|"
                             r"VOLUMES? DE ANEXOS")
RE_ENTRADA_LISTA = re.compile(r"(\.{3,}|…)\s*\d+\s*$")
RE_NUM = re.compile(r"\d+(?:[.\-]\d+)*")
RE_CONTINUA = re.compile(r"\bcontinua(?:ç[aã]o)?\b", re.I)
SINGULAR = {"FIGURAS": "FIGURA", "FOTOS": "FOTO", "MAPAS": "MAPA", "GRAFICO": "GRAFICO"}


def sem_acento(s: str) -> str:
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()


def tipo_canonico(t: str) -> str:
    t = sem_acento(t).upper()
    return SINGULAR.get(t, t)


def slug(s: str) -> str:
    s = re.sub(r"[^A-Za-z0-9.\-]+", "-", sem_acento(s)).strip("-")
    return s[:60] or "x"


# --------------------------------------------------------------------------- #
# geometria
# --------------------------------------------------------------------------- #
def agrupar(rects, folga=FOLGA_GRUPO):
    """Junta retangulos que se tocam (com folga). Devolve lista de (Rect, [indices])."""
    grupos = [(fitz.Rect(r), [i]) for i, r in enumerate(rects)]
    mudou = True
    while mudou:
        mudou = False
        out = []
        for r, idx in grupos:
            for k, (r2, idx2) in enumerate(out):
                if (r + (-folga, -folga, folga, folga)).intersects(r2):
                    out[k] = (r2 | r, idx2 + idx)
                    mudou = True
                    break
            else:
                out.append((r, idx))
        grupos = out
    return grupos


def distancia(a: fitz.Rect, b: fitz.Rect) -> float:
    dx = max(0, max(a.x0, b.x0) - min(a.x1, b.x1))
    dy = max(0, max(a.y0, b.y0) - min(a.y1, b.y1))
    return (dx * dx + dy * dy) ** 0.5


def orientacao_em_pe(transform, pagina) -> bool:
    """Como o leitor ve (matriz da imagem x rotacao da pagina): a>0, d>0, b=c=0."""
    m = fitz.Matrix(transform) * pagina.rotation_matrix
    s = max(abs(m.a), abs(m.b), abs(m.c), abs(m.d), 1e-9)
    eps = 1e-3 * s
    return abs(m.b) <= eps and abs(m.c) <= eps and m.a > 0 and m.d > 0


# --- recorte por caminho de corte (porte de amostras/consultas-2026-10/insumos-imagens/recorte.py,
#     validado em 14/10 com teste-recorte.pdf) ---
_TOK = re.compile(rb"\((?:\\.|[^\\()])*\)|<<|>>|<[0-9A-Fa-f\s]*>|\[|\]|/[^\s/\[\]()<>{}%]*"
                  rb"|[-+]?\d*\.?\d+|[A-Za-z'\"*]+|%[^\r\n]*")


def _mul(m1, m2):
    a, b, c, d, e, f = m1
    A, B, C, D, E, F = m2
    return (a * A + b * C, a * B + b * D, c * A + d * C, c * B + d * D, e * A + f * C + E,
            e * B + f * D + F)


def _pt(m, x, y):
    return (m[0] * x + m[2] * y + m[4], m[1] * x + m[3] * y + m[5])


def _rect(ps):
    xs = [p[0] for p in ps]
    ys = [p[1] for p in ps]
    return (min(xs), min(ys), max(xs), max(ys))


def recortadas(pagina) -> set:
    """Nomes de XObject de imagem que a pagina mostra recortados (fracao escondida > 1%)."""
    nomes = {im[7] for im in pagina.get_images(full=True) if im[9] == 0}
    try:
        dados = pagina.read_contents()
    except Exception:  # noqa: BLE001
        return set()
    dados = re.sub(rb"(?<![A-Za-z0-9])BI(?=[\s/]).*?\sEI(?=\s|$)", b" ", dados, flags=re.S) \
        if len(dados) < 2_000_000 else dados
    ctm, pilha, corte, caminho, pend, nums, out = (1, 0, 0, 1, 0, 0), [], None, [], False, [], set()
    for t in _TOK.findall(dados):
        if t[:1] in b"(<[]%" or t in (b"<<", b">>"):
            nums = [] if t[:1] != b"[" else nums
            continue
        if t[:1] == b"/":
            nums.append(t)
            continue
        try:
            nums.append(float(t))
            continue
        except ValueError:
            pass
        vals = [v for v in nums if isinstance(v, float)]
        if t == b"q":
            pilha.append((ctm, corte))
        elif t == b"Q":
            if pilha:
                ctm, corte = pilha.pop()
        elif t == b"cm" and len(vals) >= 6:
            ctm = _mul(tuple(vals[-6:]), ctm)
        elif t == b"re" and len(vals) >= 4:
            x, y, w, h = vals[-4:]
            caminho += [_pt(ctm, x, y), _pt(ctm, x + w, y), _pt(ctm, x, y + h), _pt(ctm, x + w, y + h)]
        elif t in (b"m", b"l") and len(vals) >= 2:
            caminho.append(_pt(ctm, *vals[-2:]))
        elif t in (b"c", b"v", b"y"):
            for k in range(0, len(vals) - 1, 2):
                caminho.append(_pt(ctm, vals[k], vals[k + 1]))
        elif t in (b"W", b"W*"):
            pend = True
        elif t in (b"n", b"f", b"F", b"f*", b"S", b"s", b"B", b"B*", b"b", b"b*"):
            if pend and caminho:
                r = _rect(caminho)
                corte = r if corte is None else (max(corte[0], r[0]), max(corte[1], r[1]),
                                                 min(corte[2], r[2]), min(corte[3], r[3]))
            caminho, pend = [], False
        elif t == b"Do" and nums and isinstance(nums[-1], bytes):
            nome = nums[-1][1:].decode("latin-1")
            if nome in nomes and corte is not None:
                ir = _rect([_pt(ctm, 0, 0), _pt(ctm, 1, 0), _pt(ctm, 0, 1), _pt(ctm, 1, 1)])
                area = max((ir[2] - ir[0]) * (ir[3] - ir[1]), 1e-9)
                vx = max(0, min(ir[2], corte[2]) - max(ir[0], corte[0]))
                vy = max(0, min(ir[3], corte[3]) - max(ir[1], corte[1]))
                if 1 - vx * vy / area > 0.01:
                    out.add(nome)
        nums = []
    return out


# --------------------------------------------------------------------------- #
# leitura de uma pagina
# --------------------------------------------------------------------------- #
def legendas_da_pagina(pagina):
    """[(tipo, [numeros], texto_da_legenda, Rect)] — linha que COMECA com tipo + numero."""
    out = []
    d = pagina.get_text("dict")
    for bloco in d.get("blocks", []):
        if bloco.get("type") != 0:
            continue
        linhas = bloco.get("lines", [])
        for i, ln in enumerate(linhas):
            txt = "".join(s["text"] for s in ln.get("spans", [])).strip()
            m = RE_LEGENDA.match(txt)
            if not m:
                continue
            nums = [m.group(2)] + RE_NUM.findall(m.group(3) or "")
            resto = [txt] + ["".join(s["text"] for s in l2.get("spans", [])).strip()
                             for l2 in linhas[i + 1:]]
            legenda = re.sub(r"\s+", " ", " ".join(x for x in resto if x)).strip()
            out.append((tipo_canonico(m.group(1)), nums, legenda, fitz.Rect(ln["bbox"])))
            break                       # uma legenda por bloco de texto
    return out


def imagens_da_pagina(doc, pagina):
    """Colocacoes de imagem: [{xref, bbox, transform, nome, chave}] com bbox como o leitor ve."""
    nome_de = {im[0]: im[7] for im in pagina.get_images(full=True)}
    out = []
    for im in pagina.get_image_info(xrefs=True):
        bruto = fitz.Rect(im["bbox"]) * pagina.rotation_matrix
        r = bruto & pagina.rect
        if r.is_empty:
            continue
        xref = im.get("xref", 0)
        chave = im.get("digest")
        chave = chave.hex() if isinstance(chave, (bytes, bytearray)) else f"{xref}:{im.get('number')}"
        out.append({"xref": xref, "bbox": r, "transform": im["transform"],
                    "nome": nome_de.get(xref), "chave": chave,
                    "inteira": (pagina.rect + (-1, -1, 1, 1)).contains(bruto),
                    "w": im.get("width", 0), "h": im.get("height", 0)})
    return out


def desenhos_da_pagina(pagina):
    try:
        ds = pagina.get_drawings()
    except Exception:  # noqa: BLE001
        return []
    rects = [fitz.Rect(d["rect"]) * pagina.rotation_matrix for d in ds
             if d.get("rect") is not None and not fitz.Rect(d["rect"]).is_empty]
    rects = [r for r in rects if r.width < pagina.rect.width * 0.98 or r.height < pagina.rect.height * 0.98]
    return [g for g, _ in agrupar(rects) if g.get_area() >= AREA_MINIMA_DESENHO]


def foto_comum(doc, pagina, im, recortes) -> bool:
    """6.3, complemento de 14/10 (b), item 1."""
    xref = im["xref"]
    if not xref:
        return False
    try:
        info = doc.extract_image(xref)
    except Exception:  # noqa: BLE001
        return False
    if info.get("ext") not in ("jpeg", "jpg") or info.get("smask"):
        return False
    if doc.xref_get_key(xref, "Mask")[0] != "null" or doc.xref_get_key(xref, "SMask")[0] != "null":
        return False
    if info.get("colorspace") not in (1, 3):
        return False
    if im["nome"] in recortes or not im["inteira"] or not orientacao_em_pe(im["transform"], pagina):
        return False
    return True


def fotografar(pagina, regiao: fitz.Rect, ims) -> bytes:
    """PNG do que aparece na pagina, na densidade nativa da imagem guardada (14/10, c);
    sem imagem (desenho): 300 dpi."""
    zoom = DPI_VETOR / 72
    # a densidade e a da imagem que ocupa a MAIOR area da regiao (um logotipo pequeno do
    # carimbo nao define a resolucao do mapa); se nenhuma imagem cobre ao menos metade da
    # regiao, a regiao e desenho e sai a 300 dpi
    com_pixel = [i for i in ims if i["w"]]
    if com_pixel:
        maior = max(com_pixel, key=lambda i: (i["bbox"] & regiao).get_area())
        if (maior["bbox"] & regiao).get_area() >= 0.5 * regiao.get_area():
            zoom = max(zoom, max(maior["w"] / max(maior["bbox"].width, 1e-6),
                                 maior["h"] / max(maior["bbox"].height, 1e-6)))
    reduzida = False
    if regiao.width * regiao.height * zoom * zoom > LIMITE_PIXELS:
        zoom = (LIMITE_PIXELS / (regiao.width * regiao.height)) ** 0.5
        reduzida = True
    pix = pagina.get_pixmap(matrix=fitz.Matrix(zoom, zoom), clip=regiao, alpha=False)
    fotografar.reduzida = reduzida
    return pix.tobytes("png")


fotografar.reduzida = False


# --------------------------------------------------------------------------- #
# extracao de um acervo
# --------------------------------------------------------------------------- #
def extrair(eia_dir: Path, pp, incluir=None) -> dict:
    cls_p = pp.trabalho / "classificacao-fase0.json"
    cls = json.loads(cls_p.read_text(encoding="utf-8")) if cls_p.exists() else {"arquivos": [], "itens": []}
    por_arq = {a["arquivo"]: a for a in cls.get("arquivos", [])}
    item_de = {}
    for it in cls.get("itens", []):
        for arq in it.get("arquivos", []):
            item_de[arq] = it

    destino = pp.imagens
    (destino / "miniaturas").mkdir(parents=True, exist_ok=True)
    pdfs = sorted(p for p in eia_dir.rglob("*") if p.is_file() and p.suffix.lower() == ".pdf")
    if incluir:
        pdfs = [p for p in pdfs if any(fnmatch.fnmatch(p.relative_to(eia_dir).as_posix(), g)
                                       for g in incluir)]
    figuras = {}         # "TIPO numero" -> entrada
    sem_legenda = {}     # chave do conteudo -> entrada
    contas = {"colocacoes": 0, "em_figura_legendada": 0, "em_folha_inteira": 0,
              "sem_legenda": 0, "repetidas": 0, "minusculas": 0}
    nomes_usados = set()
    nao_abrem = []

    def nome_livre(base, ext):
        n, k = f"{base}.{ext}", 2
        while n in nomes_usados:
            n, k = f"{base}_{k}.{ext}", k + 1
        nomes_usados.add(n)
        return n

    def gravar(nome, dados: bytes):
        (destino / nome).write_bytes(dados)
        img = Image.open(destino / nome)
        img.thumbnail((LARGURA_MINIATURA, LARGURA_MINIATURA * 3))
        mini = Path(nome).stem + ".jpg"
        img.convert("RGB").save(destino / "miniaturas" / mini, "JPEG", quality=80)
        return mini

    for pdf in pdfs:
        rel = pdf.relative_to(eia_dir).as_posix()
        a = por_arq.get(rel, {})
        it = item_de.get(rel)
        rot = a.get("rotulo") or (("Anexo " + it["item"].replace("Anexo ", "")) if it else rel)
        try:
            cab = pdf.open("rb").read(1024)
            doc = fitz.open(pdf) if b"%PDF-" in cab else None
        except Exception:  # noqa: BLE001
            doc = None
        if doc is None or doc.needs_pass:
            nao_abrem.append(rel)
            continue
        e_folha = a.get("classe") == "mapas_cartas"
        for pno in range(doc.page_count):
            pagina = doc.load_page(pno)
            legendas = legendas_da_pagina(pagina)
            topo = sem_acento(pagina.get_text("text")[:600]).upper()
            if (len(legendas) > MAX_LEGENDAS_PAGINA_FIGURA or a.get("classe") == "pre_textual"
                    or RE_PAGINA_LISTA.search(topo)
                    or any(RE_ENTRADA_LISTA.search(x[2]) for x in legendas)):
                legendas = []              # lista de figuras / sumario: nao e figura (6.3, item 4)
            ims = imagens_da_pagina(doc, pagina)
            contas["colocacoes"] += len(ims)
            grandes = [i for i in ims if max(i["bbox"].width, i["bbox"].height) >= LADO_MINIMO_PT]
            contas["minusculas"] += len(ims) - len(grandes)
            grupos = agrupar([i["bbox"] for i in grandes])        # tiras/mosaicos viram um so
            desenhos = desenhos_da_pagina(pagina) if legendas or (e_folha and not grandes) else []
            usados = set()
            recortes = None
            texto_pag = pagina.get_text("text")

            # folha de mapa: a folha inteira e a figura
            if e_folha:
                leg = legendas[0] if legendas else None
                regiao = pagina.rect
                dados = fotografar(pagina, regiao, grandes)
                if leg:
                    tipo, nums, txt, _ = leg
                    chaves = [f"{tipo} {n}" for n in nums]
                    marca = [MARCA_REDUZIDA] if fotografar.reduzida else []
                else:
                    chaves = [f"FOLHA {rel} p. {pno + 1}"]
                    tipo, nums, txt = "FOLHA", [None], ""
                    marca = ["sem legenda reconhecida"] + ([MARCA_REDUZIDA] if fotografar.reduzida else [])
                base = f"{tipo}_{nums[0]}" if leg else f"FOLHA_{slug(Path(rel).stem)}_p{pno + 1:04d}"
                nome = nome_livre(base, "png")
                mini = gravar(nome, dados)
                for ch, n in zip(chaves, nums):
                    if ch in figuras and figuras[ch]["situacao"] == "não localizada":
                        del figuras[ch]
                    figuras.setdefault(ch, {"tipo": tipo, "numero": n, "situacao": "extraída — folha inteira",
                                            "marcas": list(marca), "legenda": txt, "arquivo": nome,
                                            "miniatura": mini, "origem": rel, "pagina": pno + 1,
                                            "rotulo": rot})
                contas["em_folha_inteira"] += len(grandes)
                continue

            for tipo, nums, txt, rleg in legendas:
                cands = [("img", g, idx, ("img", k)) for k, (g, idx) in enumerate(grupos)] +                         [("vet", r, [], ("vet", k)) for k, r in enumerate(desenhos)]
                cands = [c for c in cands if c[1].get_area() >= AREA_MINIMA_DESENHO
                         and distancia(c[1], rleg) <= DISTANCIA_MAXIMA]
                cands.sort(key=lambda c: distancia(c[1], rleg))
                livres = [c for c in cands if c[3] not in usados]
                escolha = livres[: len(nums)] if len(nums) > 1 else livres[:1]
                continua = bool(RE_CONTINUA.search(texto_pag))
                if not escolha:
                    for n in nums:
                        figuras.setdefault(f"{tipo} {n}", {"tipo": tipo, "numero": n,
                                                           "situacao": "não localizada", "marcas": [],
                                                           "legenda": txt, "arquivo": None,
                                                           "miniatura": None, "origem": rel,
                                                           "pagina": pno + 1, "rotulo": rot})
                    continue
                prancha = len(nums) > 1 and len(escolha) < len(nums)
                for c in escolha:
                    usados.add(c[3])
                if prancha:
                    regiao = fitz.Rect(escolha[0][1])
                    for c in escolha[1:]:
                        regiao |= c[1]
                    escolha = [(escolha[0][0], regiao, sum((c[2] for c in escolha), []), None)] * len(nums)
                else:
                    escolha = sorted(escolha, key=lambda c: (round(c[1].y0 / 20), c[1].x0))
                for n, (tipo_c, regiao, idx, _k) in zip(nums, escolha):
                    chave = f"{tipo} {n}"
                    anterior = figuras.get(chave)
                    ims_reg = [grandes[k] for k in idx]
                    if anterior and anterior["situacao"].startswith("extraída") and not (
                            anterior["origem"] == rel and pno + 1 - anterior.get("pagina_fim", 0) == 1):
                        anterior.setdefault("outras_ocorrencias", []).append(f"{rel} p. {pno + 1}")
                        contas["em_figura_legendada"] += len(ims_reg)
                        continue
                    if recortes is None:
                        recortes = recortadas(pagina)
                    ext, dados = "png", None
                    fotografar.reduzida = False
                    if tipo_c == "img" and len(ims_reg) == 1 and foto_comum(doc, pagina, ims_reg[0], recortes):
                        info = doc.extract_image(ims_reg[0]["xref"])
                        ext, dados = "jpg", info["image"]
                    if dados is None:
                        dados = fotografar(pagina, regiao, ims_reg)
                    contas["em_figura_legendada"] += len(ims_reg)
                    if anterior and anterior["situacao"].startswith("extraída"):
                        # tabela/figura que continua na pagina seguinte: um arquivo por pagina
                        k = anterior.get("partes", 1) + 1
                        nome = nome_livre(f"{tipo}_{n}_p{k}", ext)
                        mini = gravar(nome, dados)
                        anterior["partes"] = k
                        anterior["pagina_fim"] = pno + 1
                        anterior.setdefault("continuacoes", []).append({"arquivo": nome, "miniatura": mini,
                                                                        "pagina": pno + 1})
                        if "continuação" not in anterior["marcas"]:
                            anterior["marcas"].append("continuação")
                        continue
                    nome = nome_livre(f"{tipo}_{n}" + ("_p1" if continua else ""), ext)
                    mini = gravar(nome, dados)
                    figuras[chave] = {"tipo": tipo, "numero": n, "situacao": "extraída",
                                      "marcas": (["prancha compartilhada"] if prancha else [])
                                      + (["continuação"] if continua else [])
                                      + ([MARCA_REDUZIDA] if fotografar.reduzida else []),
                                      "legenda": txt, "arquivo": nome, "miniatura": mini,
                                      "origem": rel, "pagina": pno + 1, "pagina_fim": pno + 1,
                                      "rotulo": rot, "formato": "bytes originais" if ext == "jpg"
                                      else ("fotografada da janela" if tipo_c == "img" else "desenho a 300 dpi")}

            # imagens que nao ficaram com nenhuma legenda
            for k, (g, idx) in enumerate(grupos):
                if ("img", k) in usados:
                    continue
                ims_reg = [grandes[k] for k in idx]
                chave = hashlib.sha1("|".join(sorted(i["chave"] for i in ims_reg)).encode()).hexdigest()
                if chave in sem_legenda:
                    s = sem_legenda[chave]
                    s["paginas"].append(f"{rel} p. {pno + 1}")
                    contas["repetidas"] += len(ims_reg)
                    continue
                if recortes is None:
                    recortes = recortadas(pagina)
                fotografar.reduzida = False
                if len(ims_reg) == 1 and foto_comum(doc, pagina, ims_reg[0], recortes):
                    ext, dados = "jpg", doc.extract_image(ims_reg[0]["xref"])["image"]
                else:
                    ext, dados = "png", fotografar(pagina, g, ims_reg)
                nome = nome_livre(f"SEM-LEGENDA_{slug(Path(rel).stem)}_p{pno + 1:04d}", ext)
                mini = gravar(nome, dados)
                contas["sem_legenda"] += len(ims_reg)
                sem_legenda[chave] = {"situacao": "extraída", "marcas": ["sem legenda reconhecida"]
                                      + ([MARCA_REDUZIDA] if fotografar.reduzida else []),
                                      "arquivo": nome, "miniatura": mini, "origem": rel,
                                      "pagina": pno + 1, "rotulo": rot,
                                      "paginas": [f"{rel} p. {pno + 1}"]}
        doc.close()

    for s in sem_legenda.values():
        if len(s["paginas"]) > 1:
            s["marcas"].append(f"repetida em {len(s['paginas'])} páginas")

    # figuras de itens que nao estao nos arquivos ou cujo arquivo nao abre (6.3, item 6)
    for it in cls.get("itens", []):
        arqs = it.get("arquivos", [])
        ruins = [x for x in arqs if x in nao_abrem]
        if arqs and not ruins:
            continue
        for m in re.finditer(TIPOS_TXT + r"\s+(\d+(?:[.\-]\d+)*)", it.get("titulo", ""), re.I):
            ch = f"{tipo_canonico(m.group(1))} {m.group(2)}"
            if ch in figuras:
                continue
            figuras[ch] = {"tipo": tipo_canonico(m.group(1)), "numero": m.group(2),
                           "situacao": "não extraída" if ruins else "não localizada", "marcas": [],
                           "legenda": it["titulo"], "arquivo": None, "miniatura": None,
                           "origem": ruins[0] if ruins else f"{it['item']} (não está nos arquivos recebidos)",
                           "pagina": None, "rotulo": it["item"],
                           "motivo": "o arquivo-fonte não abre" if ruins else
                           "a figura está num item do sumário que não foi achado"}

    for f in figuras.values():
        if f.get("arquivo") and f["tipo"] != "FOLHA":
            f["legenda_pronta"] = (f"{f['legenda']} Fonte: EIA {f['rotulo']}, {f['tipo']} "
                                   f"{f['numero']}, p. {f['pagina']}")
    soma = contas["em_figura_legendada"] + contas["em_folha_inteira"] + contas["sem_legenda"] \
        + contas["repetidas"] + contas["minusculas"]
    contas["soma_fecha"] = soma == contas["colocacoes"]
    por_sit = {}
    for f in figuras.values():
        por_sit[f["situacao"]] = por_sit.get(f["situacao"], 0) + 1
    marcas = {}
    for f in list(figuras.values()) + list(sem_legenda.values()):
        for m in f["marcas"]:
            m = re.sub(r"\d+ páginas", "N páginas", m)
            marcas[m] = marcas.get(m, 0) + 1
    indice = {"criterio_de_aceite": {"figuras_por_situacao": por_sit, "marcas": marcas,
                                     "imagens_sem_legenda": len(sem_legenda), "colocacoes": contas},
              "figuras": sorted(figuras.values(), key=lambda f: (f["origem"], f["pagina"] or 0)),
              "sem_legenda": sorted(sem_legenda.values(), key=lambda f: (f["origem"], f["pagina"])),
              "nao_abrem": nao_abrem, "lado_minimo_cm": LADO_MINIMO_PT / CM}
    (destino / "indice.json").write_text(json.dumps(indice, ensure_ascii=False, indent=1), encoding="utf-8")
    (destino / "indice.html").write_text(indice_html(indice), encoding="utf-8")
    idx_fig = {}
    for f in figuras.values():
        if f.get("pagina"):
            idx_fig.setdefault(f["numero"], []).append({"arquivo": f["origem"], "pagina": f["pagina"],
                                                        "tipo": f["tipo"], "fonte": "legenda"})
    pp.trabalho.mkdir(parents=True, exist_ok=True)
    (pp.trabalho / "indice_figuras.json").write_text(json.dumps(idx_fig, ensure_ascii=False, indent=1),
                                                    encoding="utf-8", newline="\n")
    return indice


def indice_html(ind) -> str:
    e = html.escape
    c = ind["criterio_de_aceite"]
    linhas = []

    def linha(f, tipo_num):
        mini = f'<a href="{e(f["arquivo"])}"><img src="miniaturas/{e(f["miniatura"])}" loading="lazy"></a>' \
            if f.get("miniatura") else "—"
        extra = "".join(f'<br><a href="{e(x["arquivo"])}">continuação, p. {x["pagina"]}</a>'
                        for x in f.get("continuacoes", []))
        pags = ("<br><small>" + e("; ".join(f["paginas"])) + "</small>") if len(f.get("paginas", [])) > 1 else ""
        pronta = f'<textarea readonly rows="3">{e(f.get("legenda_pronta", ""))}</textarea>' \
            if f.get("legenda_pronta") else ""
        linhas.append(f"<tr><td>{mini}</td><td>{e(tipo_num)}</td><td>{e(f['situacao'])}"
                      f"{'<br><em>' + e(', '.join(f['marcas'])) + '</em>' if f['marcas'] else ''}</td>"
                      f"<td>{e(f.get('legenda') or '')}{e(' — ' + f['motivo']) if f.get('motivo') else ''}</td>"
                      f"<td>{e(str(f.get('rotulo') or ''))}<br><small>{e(f['origem'])}"
                      f"{', p. ' + str(f['pagina']) if f.get('pagina') else ''}</small>{pags}{extra}</td>"
                      f"<td>{pronta}</td></tr>")
    for f in ind["figuras"]:
        linha(f, f"{f['tipo']} {f['numero'] or ''}".strip())
    for f in ind["sem_legenda"]:
        linha(f, "—")
    resumo = "".join(f"<li>{e(k)}: {v}</li>" for k, v in c["figuras_por_situacao"].items())
    resumo += "".join(f"<li>marca “{e(k)}”: {v}</li>" for k, v in c["marcas"].items())
    col = c["colocacoes"]
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8"><title>Imagens do EIA</title>
<style>body{{font-family:sans-serif;margin:1em}}table{{border-collapse:collapse;width:100%}}
td,th{{border:1px solid #ccc;padding:4px;vertical-align:top;font-size:13px}}img{{max-width:200px}}
textarea{{width:100%;font-size:12px}}</style></head><body>
<h1>Imagens do EIA</h1>
<p>Todas as imagens do EIA, na ordem do EIA. A legenda pronta traz o crédito de fonte; copie-a
para o Word junto com a imagem.</p>
<h2>Critério de aceite</h2><ul>{resumo}
<li>imagens sem legenda reconhecida (entradas): {c['imagens_sem_legenda']}</li>
<li>colocações de imagem nos PDFs: {col['colocacoes']} = em figura com legenda {col['em_figura_legendada']}
+ em folha inteira {col['em_folha_inteira']} + sem legenda {col['sem_legenda']} + repetidas {col['repetidas']}
+ menores que {ind['lado_minimo_cm']:.0f} cm (só contadas) {col['minusculas']} —
{'a soma fecha' if col['soma_fecha'] else '<strong>A SOMA NÃO FECHA</strong>'}</li></ul>
<table><tr><th>Miniatura</th><th>Tipo e número</th><th>Situação</th><th>Legenda original do EIA</th>
<th>Volume e página</th><th>Legenda pronta para copiar</th></tr>
{chr(10).join(linhas)}
</table></body></html>
"""


# --------------------------------------------------------------------------- #
# autoteste: PDF sintetico
# --------------------------------------------------------------------------- #
def autoteste() -> int:
    ok = True

    def caso(n, c):
        nonlocal ok
        ok &= bool(c)
        print(f"[{'PASS' if c else 'FAIL'}] {n}")

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        eia = td / "eia"
        eia.mkdir()
        foto = td / "foto.jpg"
        Image.new("RGB", (400, 300), (30, 120, 60)).save(foto, "JPEG", quality=90)
        d = fitz.open()
        p1 = d.new_page()                       # foto comum com legenda
        p1.insert_image(fitz.Rect(72, 72, 372, 297), filename=str(foto))
        p1.insert_text((72, 315), "FOTO 1.2.3 – Vista da mata")
        p2 = d.new_page()                       # legenda sem figura
        p2.insert_text((72, 100), "Figura 9.9.9 – Mapa que não está aqui")
        p3 = d.new_page()                       # desenho vetorial com legenda
        p3.draw_rect(fitz.Rect(72, 72, 400, 300), color=(0, 0, 1), width=2)
        p3.insert_text((72, 320), "MAPA 4.5 – Localização")
        for k in (4, 5):                        # logotipo repetido, sem legenda
            pg = d.new_page()
            pg.insert_image(fitz.Rect(72, 72, 172, 147), filename=str(foto))
        pg = d.new_page()                       # imagem minuscula
        pg.insert_image(fitz.Rect(72, 72, 80, 78), filename=str(foto))
        d.save(eia / "vol.pdf")
        pp = pasta_projeto.PastaProjeto(td / "proj")
        pp.trabalho.mkdir(parents=True)
        ind = extrair(eia, pp)
        fig = {f"{f['tipo']} {f['numero']}": f for f in ind["figuras"]}
        caso("foto comum extraída com os bytes originais",
             fig.get("FOTO 1.2.3", {}).get("formato") == "bytes originais"
             and (pp.imagens / "FOTO_1.2.3.jpg").read_bytes() == d.extract_image(
                 d.load_page(0).get_images()[0][0])["image"])
        caso("legenda sem imagem fica 'não localizada'", fig.get("FIGURA 9.9.9", {}).get("situacao") == "não localizada")
        caso("desenho vetorial sai a 300 dpi", fig.get("MAPA 4.5", {}).get("formato") == "desenho a 300 dpi")
        rep = [s for s in ind["sem_legenda"] if any(m.startswith("repetida em 2") for m in s["marcas"])]
        caso("imagem repetida entra uma vez, com a marca", len(rep) == 1)
        col = ind["criterio_de_aceite"]["colocacoes"]
        caso("imagem minúscula só na contagem", col["minusculas"] == 1)
        caso("a soma das colocações fecha", col["soma_fecha"])
        h = (pp.imagens / "indice.html").read_text(encoding="utf-8")
        caso("índice sem barra invertida nem caminho absoluto", "\\" not in h and str(td) not in h)
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--eia-dir")
    ap.add_argument("--incluir", action="append")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    if not args.eia_dir:
        ap.error("informe --eia-dir")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    import tempo                     # 2.12: a Fase 0.5 roda em segundo plano e anota o proprio comeco e fim
    nome_tempo = "Fase 0.5 — pasta de imagens"
    tempo.anotar(pp, "bg_inicio", nome=nome_tempo)
    try:
        ind = extrair(Path(args.eia_dir), pp, args.incluir)
    finally:
        tempo.anotar(pp, "bg_fim", nome=nome_tempo)
    c = ind["criterio_de_aceite"]
    print(f"OK pasta de imagens: {pp.relativo(pp.imagens)}/ — figuras por situação "
          f"{c['figuras_por_situacao']}; marcas {c['marcas']}; {c['imagens_sem_legenda']} sem legenda")
    col = c["colocacoes"]
    print(f"    colocações {col['colocacoes']}: legendadas {col['em_figura_legendada']}, folha inteira "
          f"{col['em_folha_inteira']}, sem legenda {col['sem_legenda']}, repetidas {col['repetidas']}, "
          f"minúsculas {col['minusculas']} — {'a soma fecha' if col['soma_fecha'] else 'A SOMA NÃO FECHA'}")
    return 0 if col["soma_fecha"] else 1


if __name__ == "__main__":
    sys.exit(main())
