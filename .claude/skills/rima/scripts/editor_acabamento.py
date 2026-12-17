#!/usr/bin/env python3
"""O editor do HTML de acabamento: um programa local que serve o `RIMA-acabamento.html` ao navegador,
grava os ajustes e gera a previa em PDF. Decisoes-arquitetura 5.1, 5.2, 5.3; design 6.1.

O que o engenheiro faz no HTML (e so isto):
  - correcao pontual de texto, digitando dentro de um elemento de texto que ja existe: paragrafos,
    itens de lista, celulas de tabela, legendas e textos de box (5.1, complemento de 21/10). Titulos
    nao (correcao de titulo e no Word); nem a capa (titulo, subtitulo, aviso de rascunho) nem a
    celula de lacuna. Enter nao cria paragrafo; colar entra so como texto;
  - os ajustes da lista fechada da design 6.1, por menu, nunca valor livre: tamanho e posicao da
    imagem, lado de um box, quebra de pagina (titulo, paragrafo, imagem, tabela) e tamanho da tabela,
    cada um com "automatico" (tira a excecao). O ajuste fica como EXCECAO no proprio elemento, num
    atributo `data-ajuste-*` que o CSS do sistema de design atende (5.2, item 5).
Fora do editor: cor, fonte, margens, faixas, folio, espacamento; criar, apagar ou reordenar.

Como grava (5.2, item 3): o navegador manda so as MUDANCAS (texto de um elemento, ajustes de um
elemento), pelo numero `data-rima-id`; este programa as aplica ao arquivo, confere a estrutura contra
o HTML que a etapa 2 gerou (guardado intocado em `trabalho/acabamento/RIMA-acabamento-etapa2.html`) e
grava por troca atomica. O mesmo vale para a previa, que vai para `trabalho/previa/` sem tocar no
arquivo salvo. A guarda de estrutura (`comparar`) e a mesma da etapa 3 (5.1, complemento de 21/10):
os mesmos elementos, na mesma ordem, com os mesmos atributos (fora os `data-ajuste-*`), o mesmo texto
nos elementos que nao se editam, e o mesmo CSS e a mesma identificacao no cabecalho.

Seguranca: so em 127.0.0.1, porta 8765 ou a proxima livre, uma chave aleatoria no endereco, o
cabecalho Host conferido e, nos pedidos que gravam, a origem conferida; nada carregado de fora (o
editor funciona sem internet); uma previa por vez.

Uso:
    python editor_acabamento.py --pasta-projeto projetos/<caso> [--porta N] [--abrir]
        imprime o endereco (abre no navegador com --abrir); Ctrl+C encerra.
    python editor_acabamento.py --autoteste
"""
from __future__ import annotations

import argparse
import difflib
import hashlib
import html as htmllib
import json
import os
import re
import secrets
import socket
import sys
import tempfile
import threading
import time
from html.parser import HTMLParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

sys.dont_write_bytecode = True   # nada gravado fora da pasta do projeto (2.9)
AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
import gerar_pdf  # noqa: E402  (FONTCONFIG_FILE antes de qualquer import do weasyprint)
import pasta_projeto  # noqa: E402

EDITOR_DIR = AQUI / "editor"
PORTA = 8765
AVISO_MAO_UNICA = "Se você voltar ao Word, os ajustes feitos aqui serão perdidos."   # 5.2, item 1
MSG_FORA_DO_EDITOR = ("O HTML de acabamento foi mudado fora do editor: {o}. Criar, apagar ou reordenar "
                      "elementos é no Word: faça a mudança no `RIMA-rascunho.docx` e gere o HTML de novo.")

# a lista fechada (design 6.1, item 2): valor gravado -> texto do menu
OPCOES = {
    "tamanho": {"1/3": "1/3 da coluna", "1/2": "1/2 da coluna", "largura-toda": "largura toda",
                "pagina-inteira": "página inteira"},
    "posicao": {"esquerda": "à esquerda, com texto em volta", "direita": "à direita, com texto em volta",
                "sozinha": "sozinha"},
    "lado": {"direita": "direita", "esquerda": "esquerda"},
    "quebra": {"pagina-nova": "começar em página nova", "junto-do-seguinte": "manter junto com o seguinte"},
    "tabela": {"10pt": "letra de 10 pt", "8pt": "letra de 8 pt", "deitada": "página deitada"},
}
NOMES_AJUSTE = {"tamanho": "Tamanho da imagem", "posicao": "Posição da imagem", "lado": "Lado do box",
                "quebra": "Quebra de página", "tabela": "Tabela"}
MENUS = {"figura": ("tamanho", "posicao", "quebra"), "box": ("lado",), "tabela": ("tabela", "quebra"),
         "titulo": ("quebra",), "paragrafo": ("quebra",)}
NOME_MENU = {"figura": "imagem", "box": "box", "tabela": "tabela", "titulo": "título", "paragrafo": "parágrafo"}
SOZINHA_SEMPRE = ("largura-toda", "pagina-inteira")           # design 6.1: sempre "sozinha"
EDITAVEIS = ("p", "li", "td", "th", "figcaption")
NAO_EDITAVEIS = ("capa-titulo", "capa-subtitulo", "capa-aviso", "lacuna")
VAZIOS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source",
          "track", "wbr"}


# =========================================================================== #
# arvore do HTML, com as posicoes no texto (para trocar so o que mudou)
# =========================================================================== #
class No:
    __slots__ = ("tag", "attrs", "pai", "filhos", "ini", "ini_fim", "fim", "fim_fim")

    def __init__(self, tag, attrs, pai, ini, ini_fim):
        self.tag, self.attrs, self.pai = tag, attrs, pai
        self.filhos = []                  # No ou str (texto)
        self.ini, self.ini_fim = ini, ini_fim     # a etiqueta de abertura: texto[ini:ini_fim]
        self.fim = self.fim_fim = None            # a de fechamento: texto[fim:fim_fim]

    def attr(self, nome, padrao=None):
        for k, v in self.attrs:
            if k == nome:
                return v if v is not None else ""
        return padrao

    @property
    def classes(self):
        return (self.attr("class") or "").split()

    @property
    def rid(self):
        return self.attr("data-rima-id")

    def nos(self):
        for f in self.filhos:
            if isinstance(f, No):
                yield f
                yield from f.nos()

    def texto(self):
        partes = []
        for f in self.filhos:
            partes.append(f if isinstance(f, str) else f.texto())
        return "".join(partes)

    def dentro_de(self, pred):
        p = self.pai
        while p is not None:
            if pred(p):
                return True
            p = p.pai
        return False


class _Arvore(HTMLParser):
    def __init__(self, texto):
        super().__init__(convert_charrefs=True)
        self.src = texto
        self.linhas = [0]
        for m in re.finditer("\n", texto):
            self.linhas.append(m.end())
        self.raiz = No("#documento", [], None, 0, 0)
        self.pilha = [self.raiz]

    def _pos(self):
        ln, col = self.getpos()
        return self.linhas[ln - 1] + col

    def handle_starttag(self, tag, attrs):
        ini = self._pos()
        no = No(tag, attrs, self.pilha[-1], ini, ini + len(self.get_starttag_text()))
        self.pilha[-1].filhos.append(no)
        if tag in VAZIOS:
            return
        self.pilha.append(no)

    def handle_startendtag(self, tag, attrs):
        ini = self._pos()
        no = No(tag, attrs, self.pilha[-1], ini, ini + len(self.get_starttag_text()))
        self.pilha[-1].filhos.append(no)

    def handle_endtag(self, tag):
        if tag in VAZIOS:
            return
        ini = self._pos()
        fim = self.src.find(">", ini) + 1
        for i in range(len(self.pilha) - 1, 0, -1):
            if self.pilha[i].tag == tag:
                for no in self.pilha[i + 1:]:          # fechados sem etiqueta: terminam aqui
                    no.fim = no.fim_fim = ini
                no = self.pilha[i]
                no.fim, no.fim_fim = ini, fim
                del self.pilha[i:]
                return

    def handle_data(self, data):
        self.pilha[-1].filhos.append(data)


def arvore(texto: str) -> No:
    p = _Arvore(texto)
    p.feed(texto)
    p.close()
    return p.raiz


def _no_tag(raiz, tag):
    return next((n for n in raiz.nos() if n.tag == tag), None)


# =========================================================================== #
# o que cada elemento aceita
# =========================================================================== #
def editavel(no: No) -> bool:
    """Elemento de texto em que se digita (5.1, complemento de 21/10): paragrafo, item de lista,
    celula, legenda, texto de dado-chave; com identificador e sem outro identificado dentro."""
    if not no.rid:
        return False
    if no.tag not in EDITAVEIS and not (no.tag == "div" and "dc-par" in no.classes):
        return False
    if any(c in NAO_EDITAVEIS for c in no.classes):
        return False
    return not any(n.rid for n in no.nos())


def tipo_menu(no: No):
    if not no.rid:
        return None
    cl = no.classes
    if no.tag == "div" and "figura" in cl:
        return "figura"
    if no.tag == "div" and ("DadoChave" in cl or "Conceito" in cl):
        return "box"
    if no.tag == "div" and "tabela" in cl:
        return "tabela"
    if no.tag in ("h2", "h3", "h4", "h5", "h6"):
        return "titulo"
    if no.tag == "p" and not no.dentro_de(lambda p: p.tag in ("li", "td", "th", "figure", "nav")
                                          or p.tag == "section" and "capa" in p.classes
                                          or p.tag == "div" and {"figura", "DadoChave", "Conceito", "tabela"} & set(p.classes)):
        return "paragrafo"
    return None


def base_de(no: No, tipo: str) -> dict:
    """O valor que a etapa 2 deu (o "automatico" do menu)."""
    cl = no.classes
    if tipo == "figura":
        tam = "1/3" if "fig-terco" in cl else "largura-toda" if "fig-toda" in cl else "1/2"
        pos = "esquerda" if "flutua-esq" in cl else "direita" if "flutua-dir" in cl else "sozinha"
        return {"tamanho": tam, "posicao": pos, "quebra": None}
    if tipo == "box":
        return {"lado": "esquerda" if "flutua-esq" in cl else "direita"}
    if tipo == "tabela":
        if "deitada" in cl:
            tam = "deitada"
        else:
            tab = next((n for n in no.nos() if n.tag == "table"), None)
            tam = "8pt" if tab is not None and "t-8" in tab.classes else "10pt"
        return {"tabela": tam, "quebra": None}
    return {"quebra": None}


def ajustes_de(no: No) -> dict:
    return {k[len("data-ajuste-"):]: v for k, v in no.attrs if k.startswith("data-ajuste-")}


def mapa(texto: str) -> dict:
    """Para o navegador: o que cada elemento aceita (menu, edicao), a base e os ajustes em vigor."""
    raiz = arvore(texto)
    out = {}
    for no in raiz.nos():
        if not no.rid:
            continue
        t, ed = tipo_menu(no), editavel(no)
        if not t and not ed:
            continue
        item = {"tag": no.tag, "editavel": ed}
        if t:
            item.update(menu=t, nome=NOME_MENU[t], base=base_de(no, t), ajustes=ajustes_de(no),
                        orientacao=no.attr("data-orientacao"))
        out[no.rid] = item
    return {"elementos": out, "opcoes": OPCOES, "nomes": NOMES_AJUSTE, "menus": MENUS,
            "sozinha_sempre": list(SOZINHA_SEMPRE)}


# =========================================================================== #
# aplicar as mudancas do navegador
# =========================================================================== #
class Recusa(Exception):
    """A mudanca nao e permitida no HTML: a mensagem diz por que."""


def _etiqueta(tag, attrs) -> str:
    partes = [tag]
    for k, v in attrs:
        partes.append(k if v is None else f'{k}="{htmllib.escape(v, quote=True)}"')
    return "<" + " ".join(partes) + ">"


class _Fragmento(HTMLParser):
    """O texto editado: fica o texto; fica a etiqueta em linha que ja estava no elemento (mesmos
    atributos); qualquer outra sai e deixa o texto (colar entra so como texto)."""

    def __init__(self, permitidas):
        super().__init__(convert_charrefs=True)
        self.permitidas, self.out, self.pilha = permitidas, [], []

    def handle_starttag(self, tag, attrs):
        chave = (tag, tuple(attrs))
        ok = chave in self.permitidas and tag not in VAZIOS
        if tag not in VAZIOS:
            self.pilha.append((tag, ok))
        if ok:
            self.out.append(_etiqueta(tag, attrs))

    def handle_startendtag(self, tag, attrs):
        pass

    def handle_endtag(self, tag):
        for i in range(len(self.pilha) - 1, -1, -1):
            if self.pilha[i][0] == tag:
                for t, ok in reversed(self.pilha[i:]):
                    if ok:
                        self.out.append(f"</{t}>")
                del self.pilha[i:]
                return

    def handle_data(self, data):
        self.out.append(htmllib.escape(data.replace("\r", "").replace("\n", " "), quote=False))

    def resultado(self):
        for t, ok in reversed(self.pilha):
            if ok:
                self.out.append(f"</{t}>")
        return "".join(self.out)


def _limpar_fragmento(fragmento: str, no: No) -> str:
    permitidas = {(n.tag, tuple(n.attrs)) for n in no.nos() if n.tag not in VAZIOS}
    f = _Fragmento(permitidas)
    f.feed(fragmento)
    f.close()
    return f.resultado()


def aplicar(texto: str, mudancas: list) -> str:
    """Aplica as mudancas [{id, texto?, ajustes?}] e devolve o HTML novo. Levanta Recusa."""
    raiz = arvore(texto)
    por_id = {n.rid: n for n in raiz.nos() if n.rid}
    trocas = []                                   # (ini, fim, novo)
    for m in mudancas:
        rid = str(m.get("id", ""))
        no = por_id.get(rid)
        if no is None:
            raise Recusa(f"o elemento {rid} não existe no documento.")
        if "texto" in m and m["texto"] is not None:
            if not editavel(no):
                raise Recusa(f"o elemento {rid} ({no.tag}) não é editável no HTML: títulos, capa e estrutura "
                             "se corrigem no Word.")
            if no.fim is None:
                raise Recusa(f"o elemento {rid} não tem fechamento no documento.")
            trocas.append((no.ini_fim, no.fim, _limpar_fragmento(str(m["texto"]), no)))
        if m.get("ajustes"):
            tipo = tipo_menu(no)
            if not tipo:
                raise Recusa(f"o elemento {rid} ({no.tag}) não tem ajuste no editor.")
            atuais = ajustes_de(no)
            for nome, val in m["ajustes"].items():
                if nome not in MENUS[tipo]:
                    raise Recusa(f"'{nome}' não é ajuste de {NOME_MENU[tipo]} (design 6.1).")
                if val is None or val == "":
                    atuais.pop(nome, None)
                elif val not in OPCOES[nome]:
                    raise Recusa(f"'{val}' não é opção de {NOMES_AJUSTE[nome].lower()} (design 6.1): só menu, "
                                 "nunca valor livre.")
                else:
                    atuais[nome] = val
            if tipo == "figura":
                tam = atuais.get("tamanho") or base_de(no, tipo)["tamanho"]
                if tam in SOZINHA_SEMPRE:
                    if m["ajustes"].get("posicao"):
                        raise Recusa("imagem em largura toda ou página inteira é sempre sozinha (design 6.1).")
                    atuais.pop("posicao", None)
            attrs = [(k, v) for k, v in no.attrs if not k.startswith("data-ajuste-")]
            attrs += [(f"data-ajuste-{k}", v) for k, v in sorted(atuais.items())]
            trocas.append((no.ini, no.ini_fim, _etiqueta(no.tag, attrs)))
    for ini, fim, novo in sorted(trocas, key=lambda t: t[0], reverse=True):
        texto = texto[:ini] + novo + texto[fim:]
    return texto


# =========================================================================== #
# guarda de estrutura (5.1, complemento de 21/10): editor ao gravar e etapa 3
# =========================================================================== #
def _registro(no: No):
    attrs = tuple(sorted((k, v or "") for k, v in no.attrs if not k.startswith("data-ajuste-")))
    if editavel(no):
        return (no.tag, attrs, None)             # o texto de dentro e livre (correcao pontual)
    proprio = " ".join("".join(f for f in no.filhos if isinstance(f, str)).split())
    return (no.tag, attrs, proprio)


def _estrutura(raiz: No) -> list:
    out = []

    def anda(no, local):
        for f in no.filhos:
            if not isinstance(f, No):
                continue
            if f.tag in ("h2", "h3", "h4") and f.rid:
                local[0] = " ".join(f.texto().split())[:60]
            out.append((_registro(f), f, local[0]))
            if not editavel(f):
                anda(f, local)
    corpo = _no_tag(raiz, "body") or raiz
    anda(corpo, [""])
    return out


def _cabecalho(raiz: No) -> dict:
    head = _no_tag(raiz, "head")
    if head is None:
        return {}
    return {"css": [n.texto() for n in head.nos() if n.tag == "style"],
            "meta": sorted((n.attr("name") or n.attr("charset") or "", n.attr("content") or "")
                           for n in head.nos() if n.tag == "meta"),
            "title": [n.texto() for n in head.nos() if n.tag == "title"]}


def _descreve(item) -> str:
    (tag, attrs, proprio), no, local = item
    d = dict(attrs)
    quem = f"<{tag}>" + (f" {d['data-rima-id']}" if "data-rima-id" in d else "")
    txt = " ".join(no.texto().split())[:50]
    return quem + (f" '{txt}'" if txt else "") + (f" (em '{local}')" if local else "")


def comparar(original: str, novo: str, limite: int = 4) -> list:
    """O que mudou na estrutura do HTML de acabamento, em frases; [] = nada."""
    ra, rb = arvore(original), arvore(novo)
    out = []
    ca, cb = _cabecalho(ra), _cabecalho(rb)
    if ca.get("css") != cb.get("css"):
        out.append("o estilo do documento (CSS) foi mudado")
    if ca.get("meta") != cb.get("meta"):
        out.append("a identificação do documento (<meta>) foi mudada")
    ea, eb = _estrutura(ra), _estrutura(rb)
    sm = difflib.SequenceMatcher(a=[x[0] for x in ea], b=[x[0] for x in eb], autojunk=False)
    for op, a1, a2, b1, b2 in sm.get_opcodes():
        if op == "equal":
            # dentro do texto editavel so pode ficar etiqueta em linha que ja estava la
            for x, y in zip(ea[a1:a2], eb[b1:b2]):
                if x[0][2] is None:
                    antes = {(n.tag, tuple(n.attrs)) for n in x[1].nos()}
                    novas = sorted({n.tag for n in y[1].nos() if (n.tag, tuple(n.attrs)) not in antes})
                    if novas:
                        out.append(f"elemento {', '.join(f'<{t}>' for t in novas)} posto dentro de {_descreve(y)}")
            continue
        if op == "delete":
            out += [f"apagado {_descreve(x)}" for x in ea[a1:a2]]
        elif op == "insert":
            out += [f"criado {_descreve(x)}" for x in eb[b1:b2]]
        else:
            for x, y in zip(ea[a1:a2], eb[b1:b2]):
                (ta, aa, pa), (tb, ab, pb) = x[0], y[0]
                if ta == tb and aa == ab:
                    out.append(f"texto mudado em {_descreve(y)} (título e capa se corrigem no Word)")
                elif ta == tb:
                    mud = sorted({k for k, _ in set(aa) ^ set(ab)})
                    out.append(f"atributo {', '.join(mud)} mudado em {_descreve(y)}")
                else:
                    out.append(f"{_descreve(x)} trocado por {_descreve(y)}")
            if a2 - a1 > b2 - b1:
                out += [f"apagado {_descreve(x)}" for x in ea[a1 + (b2 - b1):a2]]
            elif b2 - b1 > a2 - a1:
                out += [f"criado {_descreve(x)}" for x in eb[b1 + (a2 - a1):b2]]
    if len(out) > limite:
        out = out[:limite] + [f"e mais {len(out) - limite} mudança(s)"]
    return out


def mensagem_fora_do_editor(diferencas: list) -> str:
    return MSG_FORA_DO_EDITOR.format(o="; ".join(diferencas))


# =========================================================================== #
# gravar e previa
# =========================================================================== #
def sha(texto: str) -> str:
    return hashlib.sha256(texto.encode("utf-8")).hexdigest()


def gravar_atomico(caminho: Path, texto: str):
    fd, tmp = tempfile.mkstemp(prefix=".gravando-", suffix=".html", dir=str(caminho.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(texto)
        os.replace(tmp, caminho)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


class Editor:
    """O estado do programa: a pasta do projeto, as travas de gravar e de previa."""

    def __init__(self, pp):
        self.pp = pp
        self.trava_gravar = threading.Lock()
        self.trava_previa = threading.Lock()
        self.ultima_previa = None

    def ler(self) -> str:
        return self.pp.acabamento_html.read_text(encoding="utf-8")

    def intocado(self) -> str:
        return self.pp.acabamento_intocado.read_text(encoding="utf-8")

    def preparar(self, base: str, mudancas: list) -> str:
        atual = self.ler()
        if base and base != sha(atual):
            raise Recusa("o RIMA-acabamento.html mudou no disco depois que o editor o abriu. Recarregue a "
                         "página (os ajustes não salvos desta tela se perdem).")
        novo = aplicar(atual, mudancas)
        dif = comparar(self.intocado(), novo)
        if dif:
            raise Recusa(mensagem_fora_do_editor(dif))
        return novo

    def salvar(self, base: str, mudancas: list) -> dict:
        with self.trava_gravar:
            novo = self.preparar(base, mudancas)
            gravar_atomico(self.pp.acabamento_html, novo)
            return {"ok": True, "base": sha(novo), "salvo_em": time.strftime("%H:%M")}

    def previa(self, base: str, mudancas: list) -> dict:
        if not self.trava_previa.acquire(blocking=False):
            raise Recusa("uma prévia já está sendo gerada; espere ela terminar.")
        try:
            import conferir_documento as cdoc
            t0 = time.time()
            novo = self.preparar(base, mudancas)
            self.pp.previa.mkdir(parents=True, exist_ok=True)
            html = self.pp.previa / "RIMA-acabamento.html"
            gravar_atomico(html, novo)
            pdf = self.pp.previa / "previa.pdf"
            g = gerar_pdf.gerar(html, pdf, base_url=self.pp.raiz)
            res = {"ok": g["ok"], "falhas": list(g["falhas"]), "avisos": [], "paginas": g["paginas"],
                   "avisos_motor": len(g["avisos_motor"]), "avisos_ambiente": g["avisos_ambiente"]}
            if g["documento"] is not None and g["ok"]:
                cj = self.pp.conversao_publicada
                conv = json.loads(cj.read_text(encoding="utf-8")) if cj.exists() else {}
                cf = cdoc.conferir(g["documento"], pdf, html, conv, None, modo="previa")
                res["falhas"] += [str(f) for f in cf["falhas"]]
                res["avisos"] = [str(a) for a in cf["avisos"]]
                res["ok"] = not res["falhas"]
            res["pdf"] = pdf.exists()
            res["hora"] = time.strftime("%H:%M")
            res["segundos"] = round(time.time() - t0)
            self.ultima_previa = res
            return res
        finally:
            self.trava_previa.release()


# =========================================================================== #
# o servidor local
# =========================================================================== #
TIPOS = {".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
         ".css": "text/css; charset=utf-8", ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
         ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml", ".tif": "image/tiff",
         ".tiff": "image/tiff", ".bmp": "image/bmp", ".pdf": "application/pdf", ".json": "application/json"}


def fazer_handler(editor: Editor, chave: str, porta_ref: list):
    class Handler(BaseHTTPRequestHandler):
        server_version = "editor-rima"

        def log_message(self, fmt, *args):      # silencioso: so os erros vao para a tela
            pass

        def _host_ok(self):
            h = (self.headers.get("Host") or "").lower()
            return h in (f"127.0.0.1:{porta_ref[0]}", f"localhost:{porta_ref[0]}")

        def _origem_ok(self):
            o = (self.headers.get("Origin") or "").lower()
            return o in (f"http://127.0.0.1:{porta_ref[0]}", f"http://localhost:{porta_ref[0]}")

        def _envia(self, cod, corpo: bytes, tipo="text/plain; charset=utf-8"):
            self.send_response(cod)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(corpo)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(corpo)

        def _json(self, cod, obj):
            self._envia(cod, json.dumps(obj, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")

        def _caminho(self):
            p = unquote(urlsplit(self.path).path)
            pre = f"/{chave}/"
            if not p.startswith(pre):
                return None
            return p[len(pre):]

        def _arquivo(self, arq: Path, base: Path):
            try:
                arq = arq.resolve()
                arq.relative_to(base.resolve())
            except (ValueError, OSError):
                return self._envia(404, b"nao encontrado")
            if not arq.is_file():
                return self._envia(404, b"nao encontrado")
            self._envia(200, arq.read_bytes(), TIPOS.get(arq.suffix.lower(), "application/octet-stream"))

        def do_GET(self):
            if not self._host_ok():
                return self._envia(403, b"host recusado")
            rel = self._caminho()
            if rel is None:
                return self._envia(404, b"nao encontrado")
            if rel in ("", "index.html"):
                return self._arquivo(EDITOR_DIR / "editor.html", EDITOR_DIR)
            if rel in ("editor.js", "editor.css"):
                return self._arquivo(EDITOR_DIR / rel, EDITOR_DIR)
            if rel == "estado":
                texto = editor.ler()
                m = mapa(texto)
                m.update(base=sha(texto), aviso=AVISO_MAO_UNICA, previa=editor.ultima_previa)
                return self._json(200, m)
            if rel == "doc/RIMA-acabamento.html":
                return self._arquivo(editor.pp.acabamento_html, editor.pp.raiz)
            if rel.startswith("doc/RIMA-acabamento-imagens/"):
                return self._arquivo(editor.pp.raiz / rel[len("doc/"):], editor.pp.acabamento_imagens)
            if rel == "previa.pdf":
                return self._arquivo(editor.pp.previa / "previa.pdf", editor.pp.previa)
            return self._envia(404, b"nao encontrado")

        def do_POST(self):
            if not self._host_ok() or not self._origem_ok():
                return self._envia(403, b"origem recusada")
            rel = self._caminho()
            if rel not in ("salvar", "previa"):
                return self._envia(404, b"nao encontrado")
            try:
                n = int(self.headers.get("Content-Length") or 0)
                pedido = json.loads(self.rfile.read(n).decode("utf-8")) if n else {}
                mud = pedido.get("mudancas") or []
                if not isinstance(mud, list):
                    raise Recusa("pedido mal formado.")
                fn = editor.salvar if rel == "salvar" else editor.previa
                return self._json(200, fn(str(pedido.get("base") or ""), mud))
            except Recusa as e:
                return self._json(409, {"ok": False, "recusa": str(e)})
            except (ValueError, json.JSONDecodeError) as e:
                return self._json(400, {"ok": False, "recusa": f"pedido mal formado: {e}"})

    return Handler


def porta_livre(inicio: int) -> int:
    for p in range(inicio, inicio + 50):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    raise SystemExit(f"nenhuma porta livre entre {inicio} e {inicio + 49}")


def servidor(pp, porta: int = PORTA, chave: str | None = None):
    """(servidor, endereco). So 127.0.0.1."""
    chave = chave or secrets.token_urlsafe(16)
    porta = porta_livre(porta)
    ref = [porta]
    srv = ThreadingHTTPServer(("127.0.0.1", porta), fazer_handler(Editor(pp), chave, ref))
    srv.daemon_threads = True
    return srv, f"http://127.0.0.1:{porta}/{chave}/"


def conferir_pasta(pp) -> str | None:
    if not pp.acabamento_html.exists():
        return f"não há {pp.relativo(pp.acabamento_html) if pp.raiz.exists() else 'RIMA-acabamento.html'}: rode a etapa 2 antes."
    if not pp.acabamento_intocado.exists():
        return ("não achei o HTML que a etapa 2 gerou (trabalho/acabamento/RIMA-acabamento-etapa2.html), "
                "contra o qual o editor confere a estrutura: gere o HTML de novo pela etapa 2.")
    dif = comparar(pp.acabamento_intocado.read_text(encoding="utf-8"), pp.acabamento_html.read_text(encoding="utf-8"))
    if dif:
        return mensagem_fora_do_editor(dif)
    return None


# =========================================================================== #
# autoteste
# =========================================================================== #
DOC = """<!DOCTYPE html>
<html><head><meta charset="utf-8"><meta name="rima-codigo-projeto" content="x"><style>p{}</style></head>
<body>
<section class="capa"><p class="capa-titulo" data-rima-id="e1">RIMA</p><p class="capa-campo" data-rima-id="e2"><strong>Empreendedor:</strong> Vale</p>
<p class="capa-aviso" data-rima-id="e3">Este documento é um rascunho</p></section>
<section id="s1" class="sec-1"><h2 data-rima-id="e4"><span class="num">1</span> <span class="tit">Apresentação</span></h2>
<p data-rima-id="e5">Texto com <strong>negrito</strong> e nota<span class="nota-rodape">nota</span>.</p>
<div id="dc-0" class="DadoChave flutua-dir" style="width:28%" data-rima-id="e6"><div class="caixa"><div class="dc-par" data-rima-id="e7"><span class="dc-num dc-n1">2.722</span><span class="dc-leg">hectares</span></div></div></div>
<div id="tabela-0" class="tabela" data-rima-id="e8"><table class="t-10" data-rima-id="e9"><thead><tr><th data-rima-id="e10">Meio</th></tr></thead>
<tbody><tr><td data-rima-id="e11">Físico</td></tr><tr><td class="lacuna" data-rima-id="e12"></td></tr></tbody></table></div>
<div id="figura-0" class="figura fig-meia flutua-esq" data-orientacao="deitada" data-rima-id="e13"><div class="caixa"><figure data-rima-id="e14"><img src="RIMA-acabamento-imagens/imagem-001.png" alt="">
<figcaption data-rima-id="e15">Vista da cava</figcaption></figure></div></div>
<ul><li data-rima-id="e16"><p data-rima-id="e17">item</p></li></ul>
</section></body></html>
"""


def autoteste() -> int:
    import urllib.error
    import urllib.request
    ok_total = True

    def caso(nome, cond, det=""):
        nonlocal ok_total
        ok_total &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {nome}" + ("" if cond else f"  {det}"))

    def recusa(fn):
        try:
            fn()
        except Recusa as e:
            return str(e)
        return None

    m = mapa(DOC)["elementos"]
    caso("editáveis: parágrafo, campo da capa, texto do dado-chave, célula, legenda, li sem p dentro não",
         m["e5"]["editavel"] and m["e2"]["editavel"] and m["e7"]["editavel"] and m["e11"]["editavel"]
         and m["e15"]["editavel"] and m["e10"]["editavel"] and "e16" not in m and m["e17"]["editavel"], m)
    caso("não editáveis: título, título e aviso da capa, célula de lacuna",
         "e1" not in m and "e3" not in m and "e12" not in m and not m["e4"]["editavel"], m)
    caso("menus: imagem, box, tabela, título, parágrafo (não o da lista)",
         m["e13"]["menu"] == "figura" and m["e6"]["menu"] == "box" and m["e8"]["menu"] == "tabela"
         and m["e4"]["menu"] == "titulo" and m["e5"]["menu"] == "paragrafo" and "menu" not in m["e17"], m)
    caso("base: imagem 1/2 à esquerda; box à direita; tabela 10 pt",
         m["e13"]["base"] == {"tamanho": "1/2", "posicao": "esquerda", "quebra": None}
         and m["e6"]["base"] == {"lado": "direita"} and m["e8"]["base"]["tabela"] == "10pt", m)

    novo = aplicar(DOC, [{"id": "e5", "texto": 'Texto corrigido com <strong>negrito</strong>, <b>colado</b> e nota<span class="nota-rodape">nota</span>.<div>x</div>'}])
    caso("texto: a correção entra; etiqueta que não estava sai e deixa o texto",
         '<p data-rima-id="e5">Texto corrigido com <strong>negrito</strong>, colado e nota<span class="nota-rodape">nota</span>.x</p>' in novo, novo[:900])
    caso("texto: o resto do arquivo fica byte a byte", novo.replace("corrigido com <strong>negrito</strong>, colado e nota<span class=\"nota-rodape\">nota</span>.x", "com <strong>negrito</strong> e nota<span class=\"nota-rodape\">nota</span>.") == DOC)
    caso("texto: aspas e < viram texto, nunca etiqueta", "&lt;script&gt;" in aplicar(DOC, [{"id": "e11", "texto": "&lt;script&gt;"}]))
    caso("texto em título é recusado", recusa(lambda: aplicar(DOC, [{"id": "e4", "texto": "x"}])) is not None)
    caso("texto no aviso de rascunho é recusado", recusa(lambda: aplicar(DOC, [{"id": "e3", "texto": ""}])) is not None)
    n2 = aplicar(DOC, [{"id": "e13", "ajustes": {"tamanho": "1/3", "posicao": "direita"}}])
    caso("ajuste vira atributo data-ajuste-* no elemento", 'data-ajuste-posicao="direita" data-ajuste-tamanho="1/3"' in n2, n2)
    n3 = aplicar(n2, [{"id": "e13", "ajustes": {"tamanho": "pagina-inteira"}}])
    caso("página inteira tira a posição (sempre sozinha)", 'data-ajuste-tamanho="pagina-inteira"' in n3
         and "data-ajuste-posicao" not in n3, n3)
    n4 = aplicar(n3, [{"id": "e13", "ajustes": {"tamanho": None}}])
    caso("automático tira a exceção", "data-ajuste" not in n4)
    caso("valor livre é recusado", recusa(lambda: aplicar(DOC, [{"id": "e13", "ajustes": {"tamanho": "37%"}}])) is not None)
    caso("ajuste fora do menu do elemento é recusado (lado em tabela)",
         recusa(lambda: aplicar(DOC, [{"id": "e8", "ajustes": {"lado": "esquerda"}}])) is not None)
    caso("posição em imagem de largura toda é recusada",
         recusa(lambda: aplicar(DOC, [{"id": "e13", "ajustes": {"tamanho": "largura-toda", "posicao": "esquerda"}}])) is not None)
    caso("elemento inexistente é recusado", recusa(lambda: aplicar(DOC, [{"id": "e99", "texto": "x"}])) is not None)

    tudo = aplicar(DOC, [{"id": "e5", "texto": "outro"}, {"id": "e6", "ajustes": {"lado": "esquerda"}},
                         {"id": "e8", "ajustes": {"tabela": "deitada", "quebra": "pagina-nova"}}])
    caso("guarda: texto e ajustes do editor passam", comparar(DOC, tudo) == [], comparar(DOC, tudo))
    fora = [
        ("parágrafo criado", DOC.replace('<ul>', '<p>novo</p><ul>'), "criado <p>"),
        ("parágrafo apagado", DOC.replace('<ul><li data-rima-id="e16"><p data-rima-id="e17">item</p></li></ul>', ''), "apagado <ul>"),
        ("título mudado", DOC.replace("Apresentação</span>", "Outra</span>"), "texto mudado"),
        ("classe mudada", DOC.replace('class="DadoChave flutua-dir"', 'class="DadoChave"'), "atributo class"),
        ("CSS mudado", DOC.replace("<style>p{}</style>", "<style>p{color:red}</style>"), "CSS"),
        ("imagem posta dentro de um parágrafo", DOC.replace("nota</span>.", 'nota</span>.<img src="x.png">'), "<img> posto dentro"),
        ("identificador trocado", DOC.replace('<p data-rima-id="e5">', '<p data-rima-id="e5x">'), "atributo data-rima-id"),
        ("parágrafos reordenados", DOC.replace('<p data-rima-id="e5">Texto com <strong>negrito</strong> e nota<span class="nota-rodape">nota</span>.</p>\n', '')
         .replace('<ul>', '<p data-rima-id="e5">Texto com <strong>negrito</strong> e nota<span class="nota-rodape">nota</span>.</p>\n<ul>'), "apagado <p> e5"),
    ]
    for nome, doc, espera in fora:
        assert doc != DOC, nome
        d = comparar(DOC, doc)
        caso(f"guarda recusa: {nome}", d and espera in "; ".join(d), d)
    caso("mensagem da recusa com o texto decidido",
         mensagem_fora_do_editor(["x"]).startswith("O HTML de acabamento foi mudado fora do editor: x. Criar, apagar"))

    # o servidor: gravar, chave, origem
    with tempfile.TemporaryDirectory() as td:
        raiz = Path(td)
        pp = pasta_projeto.PastaProjeto(raiz)
        pp.acabamento.mkdir(parents=True)
        pp.acabamento_imagens.mkdir()
        (pp.acabamento_imagens / "imagem-001.png").write_bytes(b"\x89PNG")
        pp.acabamento_html.write_text(DOC, encoding="utf-8", newline="\n")
        pp.acabamento_intocado.write_text(DOC, encoding="utf-8", newline="\n")
        srv, url = servidor(pp, porta=PORTA + 60)
        th = threading.Thread(target=srv.serve_forever, daemon=True)
        th.start()
        origem = url.split("/", 3)[:3]
        origem = "/".join(origem)
        try:
            def pedir(caminho, dados=None, cab=None):
                rq = urllib.request.Request(url + caminho, data=None if dados is None else json.dumps(dados).encode(),
                                            headers=cab or {}, method="GET" if dados is None else "POST")
                try:
                    with urllib.request.urlopen(rq, timeout=10) as r:
                        return r.status, r.read()
                except urllib.error.HTTPError as e:
                    return e.code, e.read()
            st, corpo = pedir("estado")
            est = json.loads(corpo)
            caso("estado: base, aviso da rua de mão única e o mapa", st == 200 and est["aviso"] == AVISO_MAO_UNICA
                 and est["base"] == sha(DOC) and "e13" in est["elementos"], corpo[:200])
            st, _ = pedir("doc/RIMA-acabamento-imagens/imagem-001.png")
            caso("serve as imagens ao lado do HTML", st == 200)
            st, _ = pedir("doc/RIMA-acabamento-imagens/../../RIMA-acabamento.html")
            caso("não serve nada fora da pasta", st == 404)
            rq = urllib.request.Request(url.replace(url.split("/")[3], "chave-errada") + "estado")
            try:
                urllib.request.urlopen(rq, timeout=10)
                caso("chave errada: 404", False)
            except urllib.error.HTTPError as e:
                caso("chave errada: 404", e.code == 404)
            mud = {"base": sha(DOC), "mudancas": [{"id": "e11", "texto": "Biótico"}, {"id": "e13", "ajustes": {"tamanho": "1/3"}}]}
            st, _ = pedir("salvar", mud)
            caso("gravar sem a origem é recusado", st == 403 and pp.acabamento_html.read_text(encoding="utf-8") == DOC)
            st, corpo = pedir("salvar", mud, {"Origin": origem, "Content-Type": "application/json"})
            salvo = pp.acabamento_html.read_text(encoding="utf-8")
            caso("gravar: texto e ajuste no arquivo, troca atômica, nova base", st == 200 and ">Biótico</td>" in salvo
                 and 'data-ajuste-tamanho="1/3"' in salvo and json.loads(corpo)["base"] == sha(salvo), corpo)
            st, corpo = pedir("salvar", mud, {"Origin": origem})
            caso("gravar sobre base velha é recusado (o arquivo mudou no disco)", st == 409 and b"mudou no disco" in corpo, corpo)
            pp.acabamento_html.write_text(salvo.replace("<ul>", "<p>colado fora</p><ul>"), encoding="utf-8", newline="\n")
            st, corpo = pedir("salvar", {"base": "", "mudancas": []}, {"Origin": origem})
            caso("gravar sobre HTML mudado fora do editor é recusado, com a mensagem decidida",
                 st == 409 and "mudado fora do editor" in json.loads(corpo)["recusa"], corpo)
            caso("sobras da gravação atômica: nenhuma", not list(raiz.glob(".gravando-*")))
        finally:
            srv.shutdown()
            srv.server_close()
    print("AUTOTESTE: TODOS PASS" if ok_total else "AUTOTESTE: HA FALHAS")
    return 0 if ok_total else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--porta", type=int, default=PORTA)
    ap.add_argument("--abrir", action="store_true", help="abre o endereço no navegador padrão")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        sys.exit(autoteste())
    if not args.pasta_projeto:
        ap.error("informe --pasta-projeto")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    msg = conferir_pasta(pp)
    if msg:
        print(f"PARA — {msg}")
        sys.exit(2)
    srv, url = servidor(pp, args.porta)
    print("Editor do HTML de acabamento — só nesta máquina, sem internet.")
    print(f"Abra no navegador: {url}")
    print(AVISO_MAO_UNICA)
    print("Ctrl+C encerra (salve antes).")
    if args.abrir:
        import webbrowser
        webbrowser.open(url)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()


if __name__ == "__main__":
    main()
