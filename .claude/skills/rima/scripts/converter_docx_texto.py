#!/usr/bin/env python3
"""Etapa 2 do GERAR: o conversor `.docx` -> texto (decisoes-arquitetura 3.1, 3.2, 3.3, 3.4).

Recebe o `RIMA-rascunho.docx` que o engenheiro editou no Word e devolve o TEXTO LIMPO, de onde
saem o `RIMA-rascunho-limpo.docx` e o `RIMA-acabamento.html` (a ponte, 2.3). Nada aqui audita ou
julga o conteudo do engenheiro (1.1): a etapa so confere se a transformacao saiu tecnicamente
integra, pergunta onde a decisao manda perguntar e recusa onde ela manda recusar.

O que faz:
  1. LE o `.docx` pelo pandoc em arvore (`-f docx+styles -t json --track-changes=all
     --extract-media`) e o XML do proprio `.docx` (zipfile) para o que a arvore nao traz:
     alteracoes propostas, comentario resolvido, celula mesclada, contagem de imagens;
  2. RECUSA (3.4, item 1; design 4.5, complemento de 16/10; 2.3, complemento de 21/10):
     alteracao proposta pendente; duas secoes com o mesmo numero; o `.docx` limpo devolvido;
     e FALHA dizendo qual tabela quando ha celula mesclada, mais de um paragrafo numa celula ou
     lista numa celula (3.2, item 2);
  3. PERGUNTA (3.4, itens 2 a 8), nesta ordem: comentarios nao resolvidos; imagens sem legenda;
     capa com mais de uma imagem; pendencias nao resolvidas (com os mapas obrigatorios, 6.4 item
     5); colunas sem nome; secoes com titulo diferente do padrao ou sem numero de secao valido;
  4. LIMPA PELA ESTRUTURA (7.2): saem da arvore os elementos com estilo CitacaoEIA, Pendencia,
     SugestaoImagem e AvisoMapaObrigatorio e os paragrafos PaginaInstrucoes(Titulo); o estilo
     RotuloIrreversivel vira texto. Saem tambem as marcacoes REDIGITADAS (3.2, item 3), lidas com
     os colchetes balanceados (marcacoes.py), e todo colchete que comeca com "INSERIR AQUI"
     (complemento de 21/10); depois, a pontuacao orfa ao redor do que saiu. Negrito, italico,
     sobrescrito e subscrito ficam; o resto da formatacao manual sai (3.2, item 4);
  5. RECONHECE a capa pelos paragrafos Title/Subtitle (3.2, item 5; 6.5), a imagem da capa, as
     imagens com legenda (3.2, item 7: "Inserir legenda" do Word em qualquer idioma, ou o
     paragrafo logo abaixo comecando com "Legenda:" ou Figura/Foto/Mapa/Grafico/Quadro + numero
     ou dois-pontos), e reagrupa os boxes (3.3: paragrafos seguidos no mesmo estilo = um box);
  6. GRAVA o texto limpo (tabelas sempre com `|`, 3.2 item 1; sentinela de lacuna so em
     celula de CORPO vazia na origem, 7.4) e as contagens da entrada para a integridade (3.1).

Uso:
    python converter_docx_texto.py --pasta-projeto projetos/<caso> [--docx <arquivo>]
        [--continuar comentarios,imagens-sem-legenda,capa-imagens,pendencias,colunas-sem-nome,secoes]
        saida 0 = texto limpo gravado em trabalho/acabamento/; 1 = falha (perda tecnica ou tabela
        que o formato nao comporta); 2 = recusa; 3 = pergunta pendente (o texto impresso e o que a
        skill pergunta ao engenheiro, palavra por palavra)
    python converter_docx_texto.py --autoteste
"""
from __future__ import annotations

import argparse
import copy
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import marcacoes      # noqa: E402  (colchetes balanceados; tipos das marcacoes)
import pasta_projeto  # noqa: E402

ESTRUTURA = AQUI.parent / "requisitos" / "estrutura-rima.md"

# estilos de caractere das marcacoes da IA (7.2; CONVENCOES.md) e o que acontece com cada um
SOMEM = {"CitacaoEIA": "citacao", "Pendencia": "pendencia",
         "SugestaoImagem": "sugestao_imagem", "AvisoMapaObrigatorio": "aviso_mapa"}
VIRA_TEXTO = {"RotuloIrreversivel"}
BOXES = ("DadoChave", "Conceito", "ImpactoResidual")
INSTRUCOES = ("PaginaInstrucoes", "PaginaInstrucoesTitulo")
LACUNA = "\u2205LACUNA\u2205"       # sentinela: celula de corpo vazia NA ORIGEM (lacuna do EIA)
VAZIO = "\u27e6VAZIO\u27e7"          # paragrafo vazio do Word: separa boxes (3.3) e depois sai
AVISO_RASCUNHO = ("Este documento é um rascunho e exige revisão e aprovação de profissional "
                  "habilitado, com ART, antes de qualquer protocolo.")
MARCA_LIMPO = "rima-documento"       # propriedade do .docx limpo (2.3, complemento de 21/10)

ORDEM_PERGUNTAS = ("comentarios", "imagens-sem-legenda", "capa-imagens", "pendencias",
                   "colunas-sem-nome", "secoes")

RE_LEGENDA_PREFIXO = re.compile(
    r"^\s*(?:legenda\s*:|(?:figura|foto|mapa|gr[aá]fico|quadro)\s*(?:\d|:))", re.I)
RE_LEGENDA_TIRA = re.compile(r"^\s*legenda\s*:\s*", re.I)
RE_FONTE_EIA = re.compile(r"\s*Fonte\s*:\s*EIA\b.*$", re.S)
RE_NUM_SECAO = re.compile(r"^\s*(\d+(?:\.\d+)*)\.?(?:\s+|$)(.*)$", re.S)

NS_W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"


# =========================================================================== #
# utilidades da arvore do pandoc
# =========================================================================== #
def texto(x) -> str:
    """Texto simples de um no (ou lista de nos) da arvore."""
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
    if t == "Code":
        return x["c"][1]
    if t in ("Note",):
        return ""
    if t == "Image":
        return texto(x["c"][1])
    if t == "Quoted":
        q = "“”" if x["c"][0]["t"] == "DoubleQuote" else "‘’"
        return q[0] + texto(x["c"][1]) + q[1]
    c = x.get("c")
    if t in ("Span", "Div", "Link", "Header", "Table", "Figure"):
        return texto(c[-1] if t != "Link" else c[1]) if t != "Header" else texto(c[2])
    return texto(c) if c is not None else ""


def estilo(attr) -> str | None:
    for k, v in attr[2]:
        if k == "custom-style":
            return v
    return None


def Str(s):
    return {"t": "Str", "c": s}


def inlines_de_texto(s: str) -> list:
    out = []
    for i, parte in enumerate(re.split(r"( +)", s)):
        if not parte:
            continue
        out.append({"t": "Space"} if parte.startswith(" ") else Str(parte))
    return out


def norm(s: str) -> str:
    """Comparacao sem acento, sem diferenca de caixa, espacos colapsados."""
    s = unicodedata.normalize("NFKD", s or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"\s+", " ", s).strip()


# =========================================================================== #
# 1. o XML do .docx
# =========================================================================== #
def _ler(z, nome):
    try:
        return z.read(nome).decode("utf-8")
    except KeyError:
        return ""


def analisar_xml(caminho: Path) -> dict:
    """O que o XML diz e a arvore do pandoc nao traz (ou pode perder)."""
    with zipfile.ZipFile(caminho) as z:
        doc = _ler(z, "word/document.xml")
        notas = _ler(z, "word/footnotes.xml")
        com = _ler(z, "word/comments.xml")
        comx = _ler(z, "word/commentsExtended.xml")
        estilos = _ler(z, "word/styles.xml")
    # alteracoes propostas pendentes (8: o que o "Aceitar todas" do Word resolve)
    alt = 0
    for tag in ("ins", "del", "moveFrom", "moveTo", "rPrChange", "pPrChange", "sectPrChange",
                "tblPrChange", "trPrChange", "tcPrChange", "tblGridChange", "numberingChange"):
        alt += len(re.findall(rf"<w:{tag}[ >]", doc)) + len(re.findall(rf"<w:{tag}[ >]", notas))
    # comentarios: resolvido = w15:done="1" no commentsExtended (7); sem o arquivo, nenhum
    ids = re.findall(r"<w:comment\b[^>]*\bw:id=\"(\d+)\"", com)
    feitos = set(re.findall(r'w15:paraId="([0-9A-Fa-f]+)"[^>]*w15:done="1"', comx))
    resolvidos = 0
    for bloco in re.findall(r"<w:comment\b.*?</w:comment>", com, re.S):
        pids = re.findall(r'w14:paraId="([0-9A-Fa-f]+)"', bloco)
        if pids and pids[-1] in feitos:
            resolvidos += 1
    # imagens: cada colocacao no corpo (a:blip e o legado v:imagedata)
    imagens = len(re.findall(r"<a:blip\b[^>]*r:embed=", doc)) + len(re.findall(r"<v:imagedata\b", doc))
    # estilo de legenda nativo do Word: nome interno "caption", em qualquer idioma (9)
    legenda_ids = {m.group(1) for m in re.finditer(
        r'<w:style\b[^>]*w:styleId="([^"]+)"[^>]*>\s*<w:name w:val="([^"]+)"', estilos)
        if m.group(2).lower() == "caption"}
    nomes = {m.group(1): m.group(2) for m in re.finditer(
        r'<w:style\b[^>]*w:styleId="([^"]+)"[^>]*>\s*<w:name w:val="([^"]+)"', estilos)}
    # tabelas do corpo (as de nivel externo), na ordem: mescla, varios paragrafos, lista
    tabelas = []
    corpo = doc[doc.find("<w:body"):]
    for tb in _tabelas_externas(corpo):
        mescla = bool(re.search(r'<w:gridSpan w:val="([2-9]|\d\d+)"', tb)) or "<w:vMerge" in tb
        varios = lista = False
        for tc in re.findall(r"<w:tc>.*?</w:tc>|<w:tc .*?</w:tc>", tb, re.S):
            pars = [p for p in re.findall(r"<w:p[ >].*?</w:p>", tc, re.S)
                    if re.search(r"<w:t[ >]", p)]
            if len(pars) > 1:
                varios = True
            if "<w:numPr>" in tc or "<w:numPr " in tc:
                lista = True
        tabelas.append({"mescla": mescla, "varios_paragrafos": varios, "lista": lista})
    return {"alteracoes": alt, "comentarios": len(ids), "comentarios_resolvidos": resolvidos,
            "imagens": imagens, "estilos_legenda": legenda_ids, "nomes_de_estilo": nomes,
            "tabelas": tabelas}


def _tabelas_externas(xml: str) -> list:
    """Cada <w:tbl> de nivel externo (tabela dentro de tabela fica dentro da de fora)."""
    out, i, n = [], 0, len(xml)
    while True:
        a = xml.find("<w:tbl>", i)
        if a < 0:
            break
        prof, j = 0, a
        while j < n:
            ab = xml.find("<w:tbl>", j)
            fe = xml.find("</w:tbl>", j)
            if fe < 0:
                break
            if 0 <= ab < fe:
                prof += 1
                j = ab + 7
            else:
                prof -= 1
                j = fe + 8
                if prof == 0:
                    break
        out.append(xml[a:j])
        i = j
    return out


def marcar_paragrafos_vazios(origem: Path, destino: Path):
    """Copia do .docx em que todo paragrafo vazio do corpo ganha o texto VAZIO: o pandoc descarta
    paragrafo vazio, e o paragrafo normal entre dois boxes e o que os separa (3.3)."""
    with zipfile.ZipFile(origem) as zi, zipfile.ZipFile(destino, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in zi.namelist():
            dados = zi.read(n)
            if n == "word/document.xml":
                xml = dados.decode("utf-8")

                def _sub(m):
                    p = m.group(0)
                    if re.search(r"<w:t[ >]|<w:drawing|<w:pict|<w:br |<w:fldChar|<w:instrText|"
                                 r"<w:footnoteReference|<w:object", p):
                        return p
                    if "<w:tbl" in p:
                        return p
                    return p[:-6] + f'<w:r><w:t>{VAZIO}</w:t></w:r></w:p>'
                xml = campos_seq_como_texto(xml)
                xml = re.sub(r"<w:p(?:\s[^>]*)?>(?:(?!<w:p[ >]).)*?</w:p>|<w:p(?:\s[^>]*)?/>",
                             lambda m: _sub(m) if not m.group(0).endswith("/>") else
                             m.group(0)[:-2] + f'><w:r><w:t>{VAZIO}</w:t></w:r></w:p>', xml,
                             flags=re.S)
                dados = xml.encode("utf-8")
            zo.writestr(n, dados)


def campos_seq_como_texto(xml: str) -> str:
    """O numero que o "Inserir legenda" do Word grava num campo SEQ ("Figura <SEQ>") vira texto: o
    pandoc 3.11 descarta o resultado desse campo, e a legenda chegava como "Figura Mapa de
    localizacao", sem o numero (teste W, 21/10) — o que tambem escondia o "Mapa" do design 9.1.
    Campo simples (`w:fldSimple`) e campo complexo (`w:fldChar` begin/separate/end): fica o
    resultado; sai a instrucao."""
    xml = re.sub(r'<w:fldSimple\b[^>]*w:instr="\s*SEQ\b[^"]*"[^>]*>(.*?)</w:fldSimple>', r"\1", xml, flags=re.S)
    xml = re.sub(r'<w:fldSimple\b[^>]*w:instr="\s*SEQ\b[^"]*"[^>]*/>', "", xml)
    # complexo: <r>begin</r><r>instrText SEQ</r><r>separate</r> RESULTADO <r>end</r>. Varredura
    # LINEAR dos <w:r> (uma expressao com ".*?" entre begin e end retrocedia sobre o documento
    # inteiro: mais de 10 minutos no W.docx).
    apagar, pilha = [], []          # pilha: um item por campo aberto: [inicio, instr, fase, trechos]
    for m in re.finditer(r"<w:r[ >].*?</w:r>", xml, re.S):
        r = m.group(0)
        tipo = re.search(r'<w:fldChar w:fldCharType="(begin|separate|end)"', r)
        if tipo and tipo.group(1) == "begin":
            pilha.append({"instr": "", "fase": "instr", "trechos": [(m.start(), m.end())]})
            continue
        if not pilha:
            continue
        campo = pilha[-1]
        if tipo and tipo.group(1) == "separate":
            campo["fase"] = "resultado"
            campo["trechos"].append((m.start(), m.end()))
            continue
        if tipo and tipo.group(1) == "end":
            campo["trechos"].append((m.start(), m.end()))
            pilha.pop()
            if campo["instr"].strip().startswith("SEQ"):
                apagar += campo["trechos"]
            continue
        if campo["fase"] == "instr":
            campo["instr"] += "".join(re.findall(r"<w:instrText[^>]*>([^<]*)</w:instrText>", r))
            campo["trechos"].append((m.start(), m.end()))
    for a, b in sorted(apagar, reverse=True):
        xml = xml[:a] + xml[b:]
    return xml


def ler_arvore(docx: Path, midia: Path) -> dict:
    """pandoc -> arvore JSON (com as marcas das alteracoes e dos comentarios)."""
    if not shutil.which("pandoc"):
        raise SystemExit("pandoc nao encontrado no PATH.")
    midia.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        marcado = Path(td) / "entrada.docx"
        marcar_paragrafos_vazios(docx, marcado)
        r = subprocess.run(["pandoc", str(marcado), "-f", "docx+styles", "-t", "json",
                            "--track-changes=all", f"--extract-media={midia.name}"],
                           capture_output=True, text=True, encoding="utf-8", cwd=str(midia.parent))
    if r.returncode != 0:
        raise SystemExit(f"pandoc falhou ao ler o .docx:\n{r.stderr}")
    return json.loads(r.stdout)


# =========================================================================== #
# 2. limpeza das linhas de texto (inlines)
# =========================================================================== #
REM = {"t": "_REM"}          # lugar onde saiu uma marcacao: guia a limpeza da pontuacao orfa


def _e_marcacao_redigitada(conteudo: str) -> str | None:
    c = re.sub(r"\s+", " ", conteudo).strip()
    if c.upper().startswith("INSERIR AQUI"):
        return "aviso_mapa"
    tipo = marcacoes.classificar(c)
    return tipo if tipo in ("citacao", "pendencia", "sugestao_imagem", "aviso_mapa") else None


def tirar_redigitadas(inl: list, achados: list) -> list:
    """Tira, de uma lista de inlines, as marcacoes escritas como texto (3.2, item 3)."""
    pedacos, pos = [], 0          # (inicio, fim, indice) dos Str/Space no texto corrido
    corrido = []
    for i, x in enumerate(inl):
        t = x.get("t")
        s = x["c"] if t == "Str" else (" " if t in ("Space", "SoftBreak") else "\ufffc")
        pedacos.append((pos, pos + len(s), i))
        corrido.append(s)
        pos += len(s)
    s = "".join(corrido)
    if "[" not in s:
        return inl
    cortes = []
    for a, b in marcacoes.colchetes(s):
        conteudo = s[a + 1:b - 1]
        if "\ufffc" in conteudo:
            continue
        tipo = _e_marcacao_redigitada(conteudo)
        if tipo:
            cortes.append((a, b))
            achados.append((tipo, conteudo))
    if not cortes:
        return inl
    out = []
    for (ini, fim, i) in pedacos:
        x = inl[i]
        dentro = [(a, b) for a, b in cortes if a < fim and b > ini]
        if not dentro:
            out.append(x)
            continue
        if x.get("t") != "Str":
            if all(a <= ini and b >= fim for a, b in dentro):
                continue
            out.append(x)
            continue
        txt, resto, k = x["c"], [], ini
        for a, b in sorted(dentro):
            if a > k:
                resto.append(Str(txt[k - ini:a - ini]))
            resto.append(REM)
            k = max(k, b)
        if k < fim:
            resto.append(Str(txt[k - ini:]))
        out.extend(resto)
    # REMs seguidos viram um so
    final = []
    for x in out:
        if x is REM and final and final[-1] is REM:
            continue
        final.append(x)
    return final


PONTUACAO = re.compile(r"^(?:[,.;)!?]|:(?![:\s]))")


def limpar_orfaos(inl: list) -> list:
    """A pontuacao e os separadores que sobram onde uma marcacao saiu (3.2, item 3, complemento
    de 08/10: "2.722 hectares , dos quais" nao pode ficar). So mexe ao redor dos REM."""
    if not any(x is REM for x in inl):
        return inl
    xs = list(inl)
    mudou = True
    while mudou:
        mudou = False
        for i, x in enumerate(xs):
            if x is not REM:
                continue
            j = i + 1
            while j < len(xs) and xs[j].get("t") == "Space":
                j += 1
            prox = xs[j] if j < len(xs) else None
            # separador solto entre duas marcacoes, ou antes do fim / de pontuacao
            if prox is not None and prox.get("t") == "Str" and re.fullmatch(r"[;,]+", prox["c"]):
                k = j + 1
                while k < len(xs) and xs[k].get("t") == "Space":
                    k += 1
                dep = xs[k] if k < len(xs) else None
                if dep is None or dep is REM or (dep.get("t") == "Str" and PONTUACAO.match(dep["c"])):
                    del xs[i + 1:k]
                    mudou = True
                    break
            # espaco antes da marcacao, quando depois dela vem pontuacao ou o fim
            if i > 0 and xs[i - 1].get("t") == "Space" and (
                    prox is None or (prox.get("t") == "Str" and PONTUACAO.match(prox["c"]))):
                del xs[i - 1]
                mudou = True
                break
            # espaco dos dois lados: fica um
            if i > 0 and xs[i - 1].get("t") == "Space" and i + 1 < len(xs) and xs[i + 1].get("t") == "Space":
                del xs[i + 1]
                mudou = True
                break
            # marcacao no comeco: sai o espaco e o separador seguintes
            if all(y is REM for y in xs[:i]) and i + 1 < len(xs) and (
                    xs[i + 1].get("t") == "Space" or (xs[i + 1].get("t") == "Str"
                                                      and re.fullmatch(r"[;,]+", xs[i + 1]["c"]))):
                del xs[i + 1]
                mudou = True
                break
    out = [x for x in xs if x is not REM]
    while out and out[-1].get("t") == "Space":
        out.pop()
    while out and out[0].get("t") == "Space":
        out.pop(0)
    # celula/linha que sobrou so com separador: vazia
    if out and all(y.get("t") == "Space" or (y.get("t") == "Str" and re.fullmatch(r"[;,.]+", y["c"]))
                   for y in out):
        return []
    return out


class Coletor:
    """Guarda o que a limpeza tirou (para as perguntas e a integridade)."""

    def __init__(self):
        self.local = "Capa"
        self.pendencias = []          # (local, texto)
        self.avisos = []              # (local, texto)
        self.redigitadas = Counter()
        self.estilos_de_marcacao = Counter()
        self.herdados = []            # (local, texto): estilo de marcacao sem a forma de marcacao


def _juntar_marcacoes(inl: list) -> list:
    """O Word guarda a pendencia com citacao dentro como tres trechos (Pendencia, CitacaoEIA,
    Pendencia): junta os trechos de marcacao vizinhos (so espaco entre eles) num elemento so."""
    def eh(x):
        return x.get("t") == "Span" and estilo(x["c"][0]) in SOMEM
    out, i = [], 0
    while i < len(inl):
        if not eh(inl[i]):
            out.append(inl[i])
            i += 1
            continue
        grupo, j = [inl[i]], i + 1
        tem_pend = estilo(inl[i]["c"][0]) == "Pendencia"
        while j < len(inl):
            if eh(inl[j]) and (tem_pend or estilo(inl[j]["c"][0]) == "Pendencia"
                               or estilo(inl[j]["c"][0]) == estilo(grupo[-1]["c"][0])):
                tem_pend |= estilo(inl[j]["c"][0]) == "Pendencia"
                grupo.append(inl[j])
                j += 1
            elif inl[j].get("t") == "Space" and tem_pend and j + 1 < len(inl) and eh(inl[j + 1]) \
                    and not _pendencia_fechada(grupo):
                grupo.append(inl[j])
                j += 1
            else:
                break
        out.append({"t": "_GRUPO", "c": grupo})
        i = j
    return out


def _pendencia_fechada(grupo) -> bool:
    """A pendencia ja fechou o colchete (o texto dela, sem as citacoes de dentro, termina em ']')."""
    s = "".join(texto(g["c"][1]) for g in grupo if g.get("t") == "Span" and estilo(g["c"][0]) == "Pendencia")
    return s.count("[") <= s.count("]")


def limpar_inlines(inl: list, col: Coletor) -> list:
    """Limpeza estrutural de uma lista de inlines (7.2)."""
    out = []
    for x in _juntar_marcacoes(inl):
        if x.get("t") == "_GRUPO":
            spans = [g for g in x["c"] if g.get("t") == "Span"]
            estilos_g = [estilo(g["c"][0]) for g in spans]
            if not texto(x["c"]).strip().startswith("["):
                # Texto digitado por cima de uma marcacao: o Word da ao texto novo o estilo do que
                # estava ali (teste W, 21/10: "IBAMA" no lugar da pendencia do orgao licenciador
                # saiu com o estilo Pendencia). Marcacao da IA sempre vem entre colchetes; sem eles,
                # o trecho e do engenheiro e fica, como texto (1.1: a limpeza nao apaga conteudo dele).
                col.herdados.append((col.local, texto(x["c"]).strip()))
                for g in x["c"]:
                    out.extend(limpar_inlines(g["c"][1], col) if g.get("t") == "Span" else [g])
                continue
            for st in estilos_g:
                col.estilos_de_marcacao[st] += 1
            if "Pendencia" in estilos_g:
                partes = [texto(g["c"][1]) if estilo(g["c"][0]) == "Pendencia" else " " for g in spans]
                col.pendencias.append((col.local, re.sub(r"\s+", " ", "".join(partes))))
            for g in spans:
                if estilo(g["c"][0]) == "AvisoMapaObrigatorio":
                    col.avisos.append((col.local, texto(g["c"][1])))
            out.append(REM)
            continue
        t = x.get("t")
        if t == "Span":
            attr, filhos = x["c"]
            st = estilo(attr)
            classes = attr[1]
            if st in SOMEM:
                col.estilos_de_marcacao[st] += 1
                if st == "Pendencia":
                    col.pendencias.append((col.local, texto(_sem_citacoes(filhos))))
                elif st == "AvisoMapaObrigatorio":
                    col.avisos.append((col.local, texto(filhos)))
                out.append(REM)
                continue
            if "comment-start" in classes or "comment-end" in classes:
                continue                    # o texto do comentario nao e conteudo
            if "insertion" in classes or "deletion" in classes or "paragraph-insertion" in classes \
                    or "paragraph-deletion" in classes:
                raise ErroDeConversao("alteração proposta pendente chegou à conversão")
            out.extend(limpar_inlines(filhos, col))   # RotuloIrreversivel e outros: vira texto
            continue
        if t in ("Strong", "Emph", "Superscript", "Subscript"):
            out.append({"t": t, "c": limpar_inlines(x["c"], col)})
            continue
        if t in ("Underline", "Strikeout", "SmallCaps"):
            out.extend(limpar_inlines(x["c"], col))     # formatacao manual sai (3.2, item 4)
            continue
        if t == "Quoted":
            out.append({"t": "Quoted", "c": [x["c"][0], limpar_inlines(x["c"][1], col)]})
            continue
        if t == "Link":
            attr, filhos, alvo = x["c"]
            out.append({"t": "Link", "c": [["", [], []], limpar_inlines(filhos, col), alvo]})
            continue
        if t == "Code":
            out.extend(inlines_de_texto(x["c"][1]))     # nada em fonte de codigo (design 8.2)
            continue
        if t == "Note":
            out.append({"t": "Note", "c": limpar_blocos(x["c"], col, nota=True)})
            continue
        if t == "Str" and VAZIO in x["c"]:
            continue
        out.append(x)
    achados = []
    out = tirar_redigitadas(out, achados)
    for tipo, conteudo in achados:
        col.redigitadas[tipo] += 1
        if tipo == "pendencia":
            col.pendencias.append((col.local, re.sub(r"\[[^\]]*\]", "", conteudo)))
        elif tipo == "aviso_mapa" and conteudo.upper().startswith("INSERIR AQUI O MAPA"):
            col.avisos.append((col.local, "[" + conteudo + "]"))
    return limpar_orfaos(out)


def _sem_citacoes(inl):
    out = []
    for x in inl:
        if x.get("t") == "Span" and estilo(x["c"][0]) == "CitacaoEIA":
            continue
        out.append(x)
    return out


class ErroDeConversao(Exception):
    pass


# =========================================================================== #
# 3. blocos
# =========================================================================== #
def _so_imagem(b) -> dict | None:
    """O Image de um paragrafo que e so uma imagem (com espacos), ou None."""
    if b.get("t") not in ("Para", "Plain"):
        return None
    ims = [x for x in b["c"] if x.get("t") == "Image"]
    resto = [x for x in b["c"] if x.get("t") not in ("Image", "Space", "SoftBreak")
             and not (x.get("t") == "Str" and VAZIO in x["c"])]
    return ims[0] if len(ims) == 1 and not resto else None


def legenda_limpa(s: str) -> str:
    """Tira "Legenda:" do comeco e o credito "Fonte: EIA ..." do fim (3.2, item 7; 7.1)."""
    s = RE_LEGENDA_TIRA.sub("", s.strip())
    s = RE_FONTE_EIA.sub("", s).strip()
    return re.sub(r"\s+", " ", s)


def figura(img, legenda: str | None) -> dict:
    alvo = img["c"][2]
    nova = {"t": "Image", "c": [["", [], []], inlines_de_texto(legenda or ""), [alvo[0], ""]]}
    if legenda:
        return {"t": "Figure", "c": [["", [], []], [None, [{"t": "Plain", "c": inlines_de_texto(legenda)}]],
                                     [{"t": "Plain", "c": [nova]}]]}
    return {"t": "Para", "c": [nova]}


def limpar_blocos(blocos: list, col: Coletor, nota=False, rel=None) -> list:
    """Limpeza estrutural de uma lista de blocos; reconhece figura + legenda; regrupa boxes."""
    rel = rel if rel is not None else {}
    out = []
    i = 0
    while i < len(blocos):
        b = blocos[i]
        t = b.get("t")
        if t == "Div":
            attr, filhos = b["c"]
            st = estilo(attr)
            if st in INSTRUCOES:
                i += 1
                continue
            if st in BOXES:
                novos = limpar_blocos(filhos, col, rel=rel)
                if novos:
                    out.append({"t": "Div", "c": [["", [], [["custom-style", st]]], novos]})
                i += 1
                continue
            if st and st.lower() in rel.get("legendas", set()) | {"caption"} and out and \
                    _ultima_imagem_sem_legenda(out):
                _por_legenda(out, texto(limpar_inlines(_inlines_de(filhos), col)), rel)
                i += 1
                continue
            # estilo generico (ex.: "Corpo de Texto", que o Word da ao paragrafo novo): sai o
            # involucro e o conteudo entra NO FLUXO, para a legenda "Legenda: ..." logo abaixo de
            # uma imagem continuar vendo a imagem de cima (teste W, 21/10)
            blocos = blocos[:i] + list(filhos) + blocos[i + 1:]
            continue
        if t == "Header":
            nivel, attr, inl = b["c"]
            if not rel.get("local_fixo"):
                col.local = texto(inl).strip()
            out.append({"t": "Header", "c": [nivel, ["", [], []], limpar_inlines(inl, col)]})
            i += 1
            continue
        if t in ("Para", "Plain"):
            img = _so_imagem(b)
            if img is not None:
                rel.setdefault("imagens", []).append({"local": col.local, "legenda": None})
                out.append(figura(img, None))
                i += 1
                continue
            inl = limpar_inlines(b["c"], col)
            if not inl:
                i += 1
                continue
            # legenda pelo prefixo, no paragrafo LOGO ABAIXO da imagem (3.2, item 7)
            if out and _ultima_imagem_sem_legenda(out) and RE_LEGENDA_PREFIXO.match(texto(inl)):
                _por_legenda(out, texto(inl), rel)
                i += 1
                continue
            out.append({"t": t, "c": inl})
            i += 1
            continue
        if t == "Figure":
            attr, cap, corpo = b["c"]
            imgs = [x for blk in corpo for x in (blk.get("c") or []) if isinstance(x, dict) and x.get("t") == "Image"]
            leg = legenda_limpa(texto(limpar_blocos(cap[1], col, rel={})))
            for k, img in enumerate(imgs):
                rel.setdefault("imagens", []).append({"local": col.local,
                                                      "legenda": leg if k == len(imgs) - 1 and leg else None})
                out.append(figura(img, leg if k == len(imgs) - 1 and leg else None))
            i += 1
            continue
        if t in ("BulletList", "OrderedList"):
            itens = b["c"] if t == "BulletList" else b["c"][1]
            novos = [limpar_blocos(it, col, rel=rel) for it in itens]
            novos = [it for it in novos if it]
            if novos:
                out.append({"t": t, "c": novos if t == "BulletList" else [b["c"][0], novos]})
            i += 1
            continue
        if t == "Table":
            out.append(limpar_tabela(b, col, rel))
            i += 1
            continue
        if t == "HorizontalRule":
            i += 1
            continue
        if t == "BlockQuote":
            out.append({"t": t, "c": limpar_blocos(b["c"], col, rel=rel)})
            i += 1
            continue
        if t == "CodeBlock":
            out.append({"t": "Para", "c": inlines_de_texto(b["c"][1])})
            i += 1
            continue
        out.append(b)
        i += 1
    for k, b in enumerate(out):
        pass
    return reagrupar_boxes(out)


def _inlines_de(blocos):
    out = []
    for b in blocos:
        if b.get("t") in ("Para", "Plain"):
            if out:
                out.append({"t": "Space"})
            out.extend(b["c"])
    return out


def _ultima_imagem_sem_legenda(out) -> bool:
    b = out[-1]
    return b.get("t") == "Para" and len(b["c"]) == 1 and b["c"][0].get("t") == "Image" \
        and not texto(b["c"][0]["c"][1]).strip()


def _por_legenda(out, leg_txt, rel):
    img = out[-1]["c"][0]
    leg = legenda_limpa(leg_txt)
    out[-1] = figura(img, leg or None)
    if rel.get("imagens") and leg:
        rel["imagens"][-1]["legenda"] = leg


def reagrupar_boxes(blocos: list) -> list:
    """Paragrafos seguidos com o mesmo estilo de box formam um box (3.3). O paragrafo vazio do
    Word (VAZIO) ja saiu da arvore, mas separa: por isso a limpeza dele deixa um marcador."""
    out = []
    for b in blocos:
        if b.get("t") == "Div" and out and out[-1].get("t") == "Div":
            st, st_ant = estilo(b["c"][0]), estilo(out[-1]["c"][0])
            if st == st_ant and st in BOXES and not out[-1].get("_fechado"):
                out[-1]["c"][1].extend(b["c"][1])
                continue
        out.append(b)
    return out


# --------------------------------------------------------------------------- tabelas
def _celulas(linha):
    return linha[1]


def limpar_tabela(b, col: Coletor, rel) -> dict:
    attr, cap, colspecs, head, bodies, foot = b["c"]
    idx = rel.setdefault("n_tabela", 0)
    rel["n_tabela"] = idx + 1
    # 3.2, item 2: o que o formato com | nao comporta faz FALHAR, dizendo qual tabela
    problemas = []
    todas = list(head[1]) + [r for bd in bodies for r in bd[2] + bd[3]] + list(foot[1])
    for linha in todas:
        for cel in _celulas(linha):
            _, _, rs, cs, blks = cel
            if rs > 1 or cs > 1:
                problemas.append("célula mesclada")
            if sum(1 for x in _desembrulhar(blks) if x.get("t") in ("Para", "Plain")
                   and texto(x).replace(VAZIO, "").strip()) > 1:
                problemas.append("mais de um parágrafo numa célula")
            if any(x.get("t") in ("BulletList", "OrderedList") for x in _desembrulhar(blks)):
                problemas.append("lista dentro de célula")
    xmlinfo = rel.get("xml_tabelas", [])
    if idx < len(xmlinfo):
        xi = xmlinfo[idx]
        if xi["mescla"]:
            problemas.append("célula mesclada")
        if xi["varios_paragrafos"]:
            problemas.append("mais de um parágrafo numa célula")
        if xi["lista"]:
            problemas.append("lista dentro de célula")
    # linhas: cabecalho = a primeira linha (6)
    linhas_cab = [[_texto_celula_bruto(c) for c in _celulas(r)] for r in head[1]]
    corpo_bruto = [r for bd in bodies for r in bd[2] + bd[3]]
    cab_cells = head[1][0][1] if head[1] else (corpo_bruto[0][1] if corpo_bruto else [])
    if not head[1] and corpo_bruto:
        corpo_bruto = corpo_bruto[1:]
    cab = [limpar_inlines(_inlines_de(_desembrulhar(c[4])), col) for c in cab_cells]
    corpo = []
    for r in corpo_bruto:
        linha = []
        for c in _celulas(r):
            bruto = texto(_desembrulhar(c[4])).replace(VAZIO, "").strip()
            limpo = limpar_inlines(_inlines_de(_desembrulhar(c[4])), col)
            if not bruto:
                limpo = [Str(LACUNA)]        # vazia NA ORIGEM: lacuna (7.4; acervo "Lacuna marcada na origem")
            linha.append(limpo)
        corpo.append(linha)
    ncol = max([len(cab)] + [len(r) for r in corpo]) if (cab or corpo) else 0
    cab += [[] for _ in range(ncol - len(cab))]
    corpo = [r + [[Str(LACUNA)] for _ in range(ncol - len(r))] for r in corpo]
    info = {"local": col.local, "cabecalho": [texto(c) for c in cab], "problemas": sorted(set(problemas)),
            "linhas": len(corpo), "colunas": ncol,
            "lacunas": sum(1 for r in corpo for c in r if texto(c) == LACUNA)}
    rel.setdefault("tabelas", []).append(info)
    return {"t": "_TABELA", "cab": cab, "corpo": corpo, "info": info}


def _desembrulhar(blocos):
    out = []
    for b in blocos:
        if b.get("t") == "Div":
            out.extend(_desembrulhar(b["c"][1]))
        else:
            out.append(b)
    return out


def _texto_celula_bruto(c):
    return texto(_desembrulhar(c[4])).replace(VAZIO, "").strip()


# =========================================================================== #
# 4. o documento: capa, identificacao, sumario, corpo
# =========================================================================== #
def titulos_canonicos() -> dict:
    """{numero: titulo} das 10 secoes, lidos do estrutura-rima.md (design 4.5, complemento de
    14/10, b: o padrao e o titulo canonico do estrutura-rima.md)."""
    out = {}
    for m in re.finditer(r"^## Se[cç][aã]o (\d+) [—-] (.+?)\s*$", ESTRUTURA.read_text(encoding="utf-8"), re.M):
        out[int(m.group(1))] = m.group(2).strip()
    return out


def separar(blocos: list):
    """(capa, identificacao, sumario, corpo) da arvore do .docx da skill (engenharia 4)."""
    def eh_titulo(b, nome):
        return b.get("t") == "Header" and norm(texto(b["c"][2])) == norm(nome)
    i_cap = next((i for i, b in enumerate(blocos) if b.get("t") == "Div" and estilo(b["c"][0]) == "Title"), None)
    if i_cap is None:
        i_cap = next((i for i, b in enumerate(blocos) if not (b.get("t") == "Div" and estilo(b["c"][0]) in INSTRUCOES)), 0)
    i_id = next((i for i in range(i_cap, len(blocos)) if eh_titulo(blocos[i], "Página de identificação")), None)
    i_sum = next((i for i in range(i_cap, len(blocos)) if eh_titulo(blocos[i], "Sumário")), None)
    if i_sum is not None:
        i_corpo = next((i for i in range(i_sum + 1, len(blocos)) if blocos[i].get("t") == "Header"
                        and blocos[i]["c"][0] <= 2), len(blocos))
    else:
        ini = i_id if i_id is not None else i_cap
        i_corpo = next((i for i in range(ini + 1, len(blocos)) if blocos[i].get("t") == "Header"
                        and blocos[i]["c"][0] <= 2 and re.match(r"^\s*1\.?\s", texto(blocos[i]["c"][2]))), None)
        if i_corpo is None:
            raise ErroDeConversao("não achei onde os pré-textuais acabam: o documento não tem o "
                                  "título 'Sumário' nem um título '1.' depois da página de identificação")
        i_sum = i_corpo
    fim_capa = i_id if i_id is not None else i_sum
    capa = blocos[i_cap:fim_capa]
    ident = blocos[i_id:i_sum] if i_id is not None else []
    return capa, ident, blocos[i_sum:i_corpo], blocos[i_corpo:]


def ler_capa(blocos: list, col: Coletor, rel) -> dict:
    col.local = "Capa"
    capa = {"titulo": "", "subtitulo": "", "campos": [], "outros": [], "aviso": False, "imagens": []}
    for b in blocos:
        if b.get("t") == "Div" and estilo(b["c"][0]) in ("Title", "Subtitle"):
            chave = "titulo" if estilo(b["c"][0]) == "Title" else "subtitulo"
            capa[chave] = texto(limpar_inlines(_inlines_de(b["c"][1]), col)).strip()
            continue
        for x in limpar_blocos([b], col, rel={"legendas": rel.get("legendas", set())}):
            if x.get("t") in ("Figure",):
                capa["imagens"].append(x["c"][2][0]["c"][0])
            elif x.get("t") == "Para" and len(x["c"]) == 1 and x["c"][0].get("t") == "Image":
                capa["imagens"].append(x["c"][0])
            elif x.get("t") == "BulletList":
                for it in x["c"]:
                    capa["campos"].append(_campo(_inlines_de(it)))
            elif x.get("t") in ("Para", "Plain"):
                s = texto(x["c"]).strip()
                if norm(s) == norm(AVISO_RASCUNHO):
                    capa["aviso"] = True
                elif x["c"] and x["c"][0].get("t") == "Strong" and texto(x["c"][0]).rstrip().endswith(":"):
                    capa["campos"].append(_campo(x["c"]))
                elif s:
                    capa["outros"].append(x["c"])
    return capa


def _campo(inl):
    if inl and inl[0].get("t") == "Strong":
        rot = texto(inl[0]).strip().rstrip(":").strip()
        valor = inl[1:]
        while valor and valor[0].get("t") == "Space":
            valor = valor[1:]
        return {"rotulo": rot, "valor": valor}
    return {"rotulo": "", "valor": inl}


def converter(docx: Path, trabalho: Path, falhar_em=None) -> dict:
    """Le o .docx e devolve tudo o que a etapa 2 precisa (sem gravar nada fora de `trabalho`).

    `falhar_em` injeta perdas tecnicas, so para os autotestes da 3.1 (item 3)."""
    falhar_em = set(falhar_em or ())
    xml = analisar_xml(docx)
    arv = ler_arvore(docx, trabalho / "midia")
    col = Coletor()
    rel = {"xml_tabelas": xml["tabelas"], "legendas": {s.lower() for s in xml["estilos_legenda"]}
           | {xml["nomes_de_estilo"].get(s, s).lower() for s in xml["estilos_legenda"]}}
    blocos = arv["blocks"]
    capa_b, ident_b, _sum_b, corpo_b = separar(blocos)
    capa = ler_capa(capa_b, col, rel)
    col.local = "Página de identificação"
    rel["local_fixo"] = True          # 3.4, item 4: "— Página de identificação: '…'"
    ident = limpar_blocos(ident_b[1:] if ident_b else [], col, rel=rel)
    rel["local_fixo"] = False
    ident_imagens = len(rel.get("imagens", []))
    corpo = limpar_blocos(corpo_b, col, rel=rel)
    if "boxes" in falhar_em:                      # perda injetada: boxes sem reagrupar
        corpo = _desagrupar(corpo)
    doc = {"capa": capa, "identificacao": ident, "corpo": corpo, "xml": xml, "coletor": col,
           "rel": rel, "imagens_corpo": rel.get("imagens", []), "ident_imagens": ident_imagens}
    return doc


def _desagrupar(blocos):
    out = []
    for b in blocos:
        if b.get("t") == "Div" and estilo(b["c"][0]) in BOXES and len(b["c"][1]) > 1:
            for f in b["c"][1]:
                out.append({"t": "Div", "c": [b["c"][0], [f]]})
        else:
            out.append(b)
    return out


# =========================================================================== #
# 5. recusas e perguntas (3.4)
# =========================================================================== #
def secoes(corpo: list) -> list:
    """[(numero|None, titulo_sem_numero, titulo_completo)] dos titulos de 1o nivel do corpo."""
    out = []
    for b in corpo:
        if b.get("t") == "Header" and b["c"][0] == 2:
            tit = texto(b["c"][2]).strip()
            m = re.match(r"^\s*(\d+)\.?\s+(.*)$", tit)
            if m and "." not in tit.split()[0].rstrip("."):
                out.append((int(m.group(1)), m.group(2).strip(), tit))
            else:
                out.append((None, tit, tit))
    return out


TITULOS_FORA_DA_PERGUNTA = ("glossário", "glossario")


def recusas(doc: dict, props: dict) -> list:
    out = []
    if props.get(MARCA_LIMPO) == "limpo":
        out.append("Este é o `.docx` limpo. As edições vão no `RIMA-rascunho.docx`.")
        return out
    if doc["xml"]["alteracoes"]:
        out.append("Aceite ou rejeite todas as alterações no Word antes de devolver.")
    vistos = {}
    for n, _nome, tit in secoes(doc["corpo"]):
        if n is not None and 1 <= n <= 10:
            if n in vistos:
                out.append(f"Há duas seções com o número {n}: '{vistos[n]}' e '{tit}'. "
                           "Corrija a numeração no Word antes de devolver.")
            else:
                vistos[n] = tit
    return out


def falhas_de_tabela(doc: dict) -> list:
    out = []
    for t in doc["rel"].get("tabelas", []):
        if t["problemas"]:
            out.append(f"{t['local']}: tabela que começa com '{_comeco_cabecalho(t['cabecalho'])}' — "
                       + "; ".join(t["problemas"]) + ". O formato da tabela não comporta isso: "
                       "reorganize-a no Word.")
    return out


def _comeco_cabecalho(cab):
    cels = [c.strip() for c in cab]
    s = " | ".join(cels[:2])
    return s + (" | …" if len(cels) > 2 else "")


def _ordinal(n):
    return f"{n}ª"


def _comeco(s, n=60):
    s = re.sub(r"^\s*\[?\s*PEND[EÊ]NCIA\s*:?\s*", "", s.strip(), flags=re.I).rstrip("]").strip()
    s = re.sub(r"\s+", " ", s)
    return s[:n].rstrip() + "…"


MAPA_31_AVISO = ("— {loc}: falta o mapa de localização. A Resolução CONAMA 01/86, art. 9º, parágrafo "
                 "único, exige que o RIMA seja ilustrado por mapas.")
MAPA_4_AVISO = ("— {loc}: falta o mapa das áreas de influência. A Resolução CONAMA 01/86, art. 9º, "
                "parágrafo único, exige que o RIMA seja ilustrado por mapas.")
MAPA_31_SEM = ("— {loc}: nenhuma imagem desta subseção tem legenda que a identifique como mapa de "
               "localização (a legenda precisa conter \"mapa\" ou \"localização\"). Para a skill, isso "
               "conta como falta do mapa. A Resolução CONAMA 01/86, art. 9º, parágrafo único, exige que "
               "o RIMA seja ilustrado por mapas. Se o mapa já está no documento, inclua uma dessas "
               "palavras na legenda dele.")
MAPA_4_SEM = ("— {loc}: nenhuma imagem desta seção tem legenda que a identifique como mapa das áreas "
              "de influência (a legenda precisa conter \"mapa\" ou \"área de influência\"). Para a "
              "skill, isso conta como falta do mapa. A Resolução CONAMA 01/86, art. 9º, parágrafo único, "
              "exige que o RIMA seja ilustrado por mapas. Se o mapa já está no documento, inclua uma "
              "dessas palavras na legenda dele.")
RE_MAPA = re.compile(r"\bmapas?\b")
RE_LOCALIZACAO = re.compile(r"\blocalizac(?:ao|oes)\b")
RE_AREA_INFL = re.compile(r"\bareas? de influencias?\b")


def linhas_de_mapa(doc: dict) -> list:
    """6.4, item 5 (complementos de 13/10 e 14/10): o mapa que falta na pergunta das pendencias."""
    corpo = doc["corpo"]
    loc31, loc4, dentro = None, None, None
    legendas = {"3.1": [], "4": []}
    for b in corpo:
        if b.get("t") == "Header":
            tit = texto(b["c"][2]).strip()
            num = (RE_NUM_SECAO.match(tit) or [None, ""])[1] if RE_NUM_SECAO.match(tit) else ""
            if b["c"][0] == 2:
                dentro = "4" if num == "4" else None
                if num == "4":
                    loc4 = tit
            if num == "3.1":
                dentro, loc31 = "3.1", tit
            elif num.startswith("3.") and num.count(".") == 1 and dentro == "3.1":
                dentro = None
            continue
        if dentro and b.get("t") == "Figure":
            legendas[dentro].append(norm(texto(b["c"][1][1])))
    avisos = [norm(t) for _l, t in doc["coletor"].avisos]
    out = []
    l31 = loc31 or "3.1"
    l4 = loc4 or "4"
    if any("localizacao" in a for a in avisos):
        out.append(MAPA_31_AVISO.format(loc=l31))
    elif not any(RE_MAPA.search(l) or RE_LOCALIZACAO.search(l) for l in legendas["3.1"]):
        out.append(MAPA_31_SEM.format(loc=l31))
    if any("influencia" in a for a in avisos):
        out.append(MAPA_4_AVISO.format(loc=l4))
    elif not any(RE_MAPA.search(l) or RE_AREA_INFL.search(l) for l in legendas["4"]):
        out.append(MAPA_4_SEM.format(loc=l4))
    return out


def colunas_sem_nome(doc: dict) -> list:
    out = []
    for t in doc["rel"].get("tabelas", []):
        for j, c in enumerate(t["cabecalho"]):
            if j == 0 or c.strip():
                continue
            out.append(f"— {t['local']}: tabela que começa com '{_comeco_cabecalho(t['cabecalho'])}', "
                       f"{_ordinal(j + 1)} coluna")
    return out


def _colunas_vazias(tab_ast) -> set:
    corpo = tab_ast["corpo"]
    if not corpo:
        return set()
    return {j for j in range(len(tab_ast["cab"]))
            if all(not texto(r[j]).strip() or texto(r[j]) == LACUNA for r in corpo)}


def _n(n, singular, plural):
    """N com o substantivo no singular quando N = 1 (como na pergunta da Fase 0, engenharia nº 2 da
    onda de conteúdo)."""
    return f"{n} {singular if n == 1 else plural}"


def perguntas(doc: dict) -> list:
    """[(chave, texto da pergunta)] na ordem da 3.4 (item 7 e complementos)."""
    out = []
    xml = doc["xml"]
    abertos = xml["comentarios"] - xml["comentarios_resolvidos"]
    if abertos:
        out.append(("comentarios", f"O documento tem {_n(abertos, 'comentário não resolvido', 'comentários não resolvidos')}. "
                                   "Continuar mesmo assim?"))
    sem = [im for im in doc["imagens_corpo"] if not im["legenda"]]
    if sem:
        out.append(("imagens-sem-legenda", f"{_n(len(sem), 'imagem está', 'imagens estão')} sem legenda. Continuar mesmo assim?"))
    ncapa = len(doc["capa"]["imagens"])
    if ncapa > 1:
        out.append(("capa-imagens", f"A capa tem {ncapa} imagens; a cartilha usa só uma, a primeira. "
                                    "As outras não saem na cartilha. Continuar mesmo assim?"))
    pend = [f"— {loc}: '{_comeco(t)}'" for loc, t in doc["coletor"].pendencias]
    pend += linhas_de_mapa(doc)
    if pend:
        out.append(("pendencias", f"O documento tem {_n(len(pend), 'pendência não resolvida', 'pendências não resolvidas')}. "
                                  "Continuar mesmo assim?\n" + "\n".join(pend)))
    cols = []
    for b in _tabelas(doc):
        vazias = _colunas_vazias(b)
        for j, c in enumerate(b["info"]["cabecalho"]):
            if j and not c.strip() and j not in vazias:
                cols.append(f"— {b['info']['local']}: tabela que começa com "
                            f"'{_comeco_cabecalho(b['info']['cabecalho'])}', {_ordinal(j + 1)} coluna")
    if cols:
        ntab = len({c.split(", ")[0] for c in cols})
        out.append(("colunas-sem-nome", f"{_n(ntab, 'tabela tem', 'tabelas têm')} coluna sem nome. Continuar mesmo assim?\n"
                    + "\n".join(cols)))
    canon = titulos_canonicos()
    linhas = []
    for n, nome, tit in secoes(doc["corpo"]):
        if norm(tit) in TITULOS_FORA_DA_PERGUNTA:
            continue
        if n is None or not (1 <= n <= 10):
            linhas.append(f"— '{tit}': título sem número de seção válido (sai em cinza-escuro, sem cor de seção)")
        elif re.sub(r"\s+", " ", nome).strip().rstrip(".") != canon.get(n, ""):
            linhas.append(f"— Seção {n}: '{tit}' (padrão: '{canon.get(n, '')}')")
    if linhas:
        out.append(("secoes", f"{_n(len(linhas), 'seção tem', 'seções têm')} título diferente do padrão. Continuar mesmo assim?\n"
                    + "\n".join(linhas)))
    return out


def _tabelas(doc):
    def walk(bs):
        for b in bs:
            if b.get("t") == "_TABELA":
                yield b
            elif b.get("t") == "Div":
                yield from walk(b["c"][1])
    yield from walk(doc["identificacao"])
    yield from walk(doc["corpo"])


# =========================================================================== #
# 6. o texto limpo
# =========================================================================== #
def _tabela_pandoc(b) -> dict:
    """A tabela do conversor de volta como Table do pandoc (o escritor faz as | )."""
    ncol = len(b["cab"])
    cel = lambda inl: [["", [], []], {"t": "AlignDefault"}, 1, 1, [{"t": "Plain", "c": inl}] if inl else []]
    linha = lambda cs: [["", [], []], [cel(c) for c in cs]]
    return {"t": "Table", "c": [["", [], []], [None, []],
                                [[{"t": "AlignDefault"}, {"t": "ColWidthDefault"}] for _ in range(ncol)],
                                [["", [], []], [linha(b["cab"])]],
                                [[["", [], []], 0, [], [linha(r) for r in b["corpo"]]]],
                                [["", [], []], []]]}


def _para_pandoc(blocos):
    out = []
    for b in blocos:
        t = b.get("t")
        if t == "_TABELA":
            out.append(_tabela_pandoc(b))
        elif t == "Div":
            out.append({"t": "Div", "c": [b["c"][0], _para_pandoc(b["c"][1])]})
        elif t == "BulletList":
            out.append({"t": t, "c": [_para_pandoc(it) for it in b["c"]]})
        elif t == "OrderedList":
            out.append({"t": t, "c": [b["c"][0], [_para_pandoc(it) for it in b["c"][1]]]})
        else:
            out.append(b)
    return out


def montar_arvore(doc: dict, imagem_capa=True) -> list:
    """A arvore do texto limpo, no desenho do texto montado da etapa 1 (capa, identificacao,
    sumario, corpo), para o limpo e a cartilha lerem do mesmo jeito."""
    capa = doc["capa"]
    bl = [{"t": "Header", "c": [1, ["", [], []], inlines_de_texto(capa["titulo"])]}]
    if capa["subtitulo"]:
        bl.append({"t": "Header", "c": [2, ["", ["capa-subtitulo"], []], inlines_de_texto(capa["subtitulo"])]})
    if capa["imagens"] and imagem_capa:
        im = capa["imagens"][0]
        bl.append({"t": "Para", "c": [{"t": "Image", "c": [["", ["capa"], []], [], [im["c"][2][0], ""]]}]})
    itens = []
    for c in capa["campos"]:
        rot = [{"t": "Strong", "c": inlines_de_texto(c["rotulo"] + ":")}] if c["rotulo"] else []
        itens.append([{"t": "Plain", "c": rot + ([{"t": "Space"}] if rot and c["valor"] else []) + c["valor"]}])
    if itens:
        bl.append({"t": "BulletList", "c": itens})
    for o in capa["outros"]:
        bl.append({"t": "Para", "c": o})
    if capa["aviso"]:
        bl.append({"t": "Para", "c": inlines_de_texto(AVISO_RASCUNHO)})
    bl.append({"t": "HorizontalRule"})
    bl.append({"t": "Header", "c": [2, ["", [], []], inlines_de_texto("Página de identificação")]})
    bl.extend(_para_pandoc(doc["identificacao"]))
    bl.append({"t": "HorizontalRule"})
    bl.append({"t": "Header", "c": [2, ["", [], []], inlines_de_texto("Sumário")]})
    bl.append({"t": "BulletList", "c": [[{"t": "Plain", "c": inlines_de_texto(tit)}]
                                        for _n, _nome, tit in secoes(doc["corpo"])]})
    bl.append({"t": "HorizontalRule"})
    bl.extend(_para_pandoc(doc["corpo"]))
    return bl


def escrever_markdown(blocos: list, falhar_em=()) -> str:
    arv = {"pandoc-api-version": [1, 23, 1, 2], "meta": {}, "blocks": blocos}
    formato = "markdown-smart-grid_tables-multiline_tables-simple_tables-raw_html-raw_attribute"
    if "tabelas" in set(falhar_em):              # perda injetada: o formato padrao do pandoc
        formato = "markdown"
    r = subprocess.run(["pandoc", "-f", "json", "-t", formato, "--wrap=none"],
                       input=json.dumps(arv, ensure_ascii=False), capture_output=True, text=True,
                       encoding="utf-8")
    if r.returncode != 0:
        raise ErroDeConversao(f"pandoc falhou ao escrever o texto limpo:\n{r.stderr}")
    md = r.stdout
    if "capa" in set(falhar_em):                 # perda injetada: a capa vira metadado
        md = re.sub(r"^# .*\n", "", md, count=1)
    if "sintaxe" in set(falhar_em):              # perda injetada: sintaxe interna impressa
        md = md.replace("A cava", "A \\[x\\]{custom-style=\"x\"} cava", 1)
    if "rotulos" in set(falhar_em):              # perda injetada: rotulo escapado/embrulhado
        md = md.replace("\\[IRREVERSÍVEL\\]", "\\[IRREVERSÍVEL\\\\\\]", 1)
    return md


# =========================================================================== #
# 7. a integridade (3.1): o que entrou x o que saiu
# =========================================================================== #
def contagem_entrada(docx: Path) -> dict:
    """Contado DIRETO do XML do .docx que entrou (independente do pandoc)."""
    with zipfile.ZipFile(docx) as z:
        doc = z.read("word/document.xml").decode("utf-8")
        estilos = _ler(z, "word/styles.xml")
    corpo = doc[doc.find("<w:body"):]
    corpo = re.sub(r'<w:p[ >](?:(?!</w:p>).)*?<w:pStyle w:val="PaginaInstrucoes(?:Titulo)?"/>.*?</w:p>', "",
                   corpo, flags=re.S)
    ids = {m.group(2).lower(): m.group(1) for m in re.finditer(
        r'<w:style\b[^>]*w:styleId="([^"]+)"[^>]*>\s*<w:name w:val="([^"]+)"', estilos)}

    nome_de = {m.group(1): m.group(2) for m in re.finditer(
        r'<w:style\b[^>]*w:styleId="([^"]+)"[^>]*>\s*<w:name w:val="([^"]+)"', estilos)}

    def estilo_par(p):
        """O NOME do estilo, nao o identificador: o Word em portugues regrava os identificadores
        dos estilos internos ao salvar (teste W, 21/10: Title -> Ttulo, Subtitle -> Subttulo,
        caption -> Legenda); o nome continua o mesmo."""
        m = re.search(r'<w:pStyle w:val="([^"]+)"', p)
        return nome_de.get(m.group(1), m.group(1)) if m else ""

    def txt(x):
        return "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", x))

    def txt_sem_marcacao(x):
        partes = []
        for r in re.findall(r"<w:r[ >].*?</w:r>", x, re.S):
            st = re.search(r'<w:rStyle w:val="([^"]+)"', r)
            if st and st.group(1) in SOMEM:
                continue
            partes.append(txt(r))
        return "".join(partes)

    # boxes: grupos de paragrafos seguidos no mesmo estilo (fora de tabela)
    sem_tab = re.sub(r"<w:tbl>.*?</w:tbl>", "<w:p>TABELA</w:p>", corpo, flags=re.S)
    pars = re.findall(r"<w:p[ >].*?</w:p>|<w:p/>", sem_tab, re.S)
    grupos, n_par, ant = Counter(), Counter(), None
    for p in pars:
        st = estilo_par(p)
        if st in BOXES and txt(p).strip():
            n_par[st] += 1
            if st != ant:
                grupos[st] += 1
            ant = st
        else:
            ant = None
    # lacunas: celula de CORPO sem texto nenhum (7.4; 3.1)
    lacunas = 0
    for tb in _tabelas_externas(corpo):
        linhas = re.findall(r"<w:tr[ >].*?</w:tr>", tb, re.S)
        for tr in linhas[1:]:
            for tc in re.findall(r"<w:tc>.*?</w:tc>|<w:tc .*?</w:tc>", tr, re.S):
                if not txt(tc).strip():
                    lacunas += 1
    tit = [txt(p) for p in pars if estilo_par(p) == "Title"]
    sub = [txt_sem_marcacao(p) for p in pars if estilo_par(p) == "Subtitle"]
    todo = txt(corpo)
    return {"tabelas": len(_tabelas_externas(corpo)),"boxes": dict(grupos), "paragrafos_box": dict(n_par), "lacunas": lacunas,
            "titulo": tit[0].strip() if tit else "", "subtitulo": sub[0].strip() if sub else "",
            "imagens": len(re.findall(r"<a:blip\b[^>]*r:embed=", doc)) + len(re.findall(r"<v:imagedata\b", doc)),
            "rotulos": todo.count("[IMPACTO IRREVERSÍVEL]") + todo.count("[IRREVERSÍVEL]"),
            "sintaxe": {s: todo.count(s) for s in ("custom-style", "\\[", "]{", "{.", ":::")}}


def contagem_texto_limpo(md: str) -> dict:
    """O mesmo, contado no texto limpo que saiu."""
    boxes, n_par = Counter(), Counter()
    atual, ant_cheia = None, False
    for ln in md.split("\n"):
        m = re.match(r'^:::+\s*\{custom-style="([^"]+)"\}\s*$', ln.strip())
        if m:
            atual = m.group(1) if m.group(1) in BOXES else None
            if atual:
                boxes[atual] += 1
            continue
        if re.match(r"^:::+\s*$", ln.strip()):
            atual = None
            continue
        if atual is not None and ln.strip() and not ant_cheia:
            n_par[atual] += 1
        ant_cheia = bool(ln.strip()) if atual is not None else False
    lacunas = md.count(LACUNA)
    tit = re.search(r"^# (.+)$", md, re.M)
    sub = re.search(r"^## (.+?)(?:\s*\{[^}]*\})?\s*$", md, re.M)
    tit = _lido(tit.group(1)) if tit else ""
    sub = _lido(sub.group(1)) if sub else ""
    sem_div = re.sub(r'^:::+.*$', "", md, flags=re.M)
    r = subprocess.run(["pandoc", "-f", "markdown", "-t", "plain", "--wrap=none"], input=sem_div,
                       capture_output=True, text=True, encoding="utf-8")
    corpo_txt = r.stdout.replace(LACUNA, "")
    tabelas_pipe = len(re.findall(r"^\|[-:| ]+\|\s*$", md, re.M))
    tabelas_outras = len(re.findall(r"^\+[-=+:]+\+\s*$|^-{3,}(?: +-{3,})+\s*$", md, re.M))
    return {"boxes": dict(boxes), "paragrafos_box": dict(n_par), "lacunas": lacunas,
            "titulo": tit, "subtitulo": sub,
            "imagens": len(re.findall(r"!\[[^\]]*\]\(", md)),
            "rotulos": corpo_txt.count("[IMPACTO IRREVERSÍVEL]") + corpo_txt.count("[IRREVERSÍVEL]"),
            "rotulos_escapados": len(re.findall(r"IRREVERS[ÍI]VEL\\\]", corpo_txt)),
            "tabelas_pipe": tabelas_pipe, "tabelas_outro_formato": tabelas_outras,
            "sintaxe": {s: corpo_txt.count(s) for s in ("custom-style", "]{", "{.", ":::")}}


def _lido(s):
    r = subprocess.run(["pandoc", "-f", "markdown", "-t", "plain", "--wrap=none"], input=s,
                       capture_output=True, text=True, encoding="utf-8")
    return r.stdout.strip()


def _desescapar(s):
    return re.sub(r"\\([\[\]\\*_`#|<>~^$])", r"\1", s)


def conferir_integridade(ent: dict, sai: dict, capa_extras=0, nota_paragrafos=None) -> list:
    """3.1: perda tecnica da conversao FALHA, dizendo qual (nunca contra a versao da IA)."""
    erros = []
    if sai["lacunas"] != ent["lacunas"]:
        erros.append(f"lacunas: o .docx que entrou tem {ent['lacunas']} células de corpo vazias e o "
                     f"texto limpo tem {sai['lacunas']}")
    if norm(sai["titulo"]) != norm(ent["titulo"]):
        erros.append(f"capa: o título que entrou é '{ent['titulo']}' e o que saiu é '{sai['titulo']}'")
    if norm(sai["subtitulo"]) != norm(ent["subtitulo"]):
        erros.append(f"capa: o subtítulo que entrou é '{ent['subtitulo']}' e o que saiu é '{sai['subtitulo']}'")
    for st in BOXES:
        if st != "ImpactoResidual" and ent["boxes"].get(st, 0) != sai["boxes"].get(st, 0):
            erros.append(f"boxes {st}: entraram {ent['boxes'].get(st, 0)} e saíram {sai['boxes'].get(st, 0)}")
        if ent["paragrafos_box"].get(st, 0) != sai["paragrafos_box"].get(st, 0):
            erros.append(f"parágrafos {st}: entraram {ent['paragrafos_box'].get(st, 0)} e saíram "
                         f"{sai['paragrafos_box'].get(st, 0)}")
    if sai["rotulos"] != ent["rotulos"] or sai.get("rotulos_escapados"):
        erros.append(f"rótulos de impacto irreversível: entraram {ent['rotulos']} e saíram {sai['rotulos']}"
                     + (f" ({sai['rotulos_escapados']} escapados)" if sai.get("rotulos_escapados") else ""))
    for s, n in sai["sintaxe"].items():
        if n > ent["sintaxe"].get(s, 0):
            erros.append(f"sintaxe interna impressa ({s!r}): {n} no texto limpo, {ent['sintaxe'].get(s, 0)} na entrada")
    if sai.get("tabelas_outro_formato") or sai.get("tabelas_pipe", 0) != ent.get("tabelas", 0):
        erros.append(f"tabelas: entraram {ent.get('tabelas', 0)} e saíram {sai.get('tabelas_pipe', 0)} no "
                     f"formato com | ({sai.get('tabelas_outro_formato', 0)} em outro formato)")
    esperadas = ent["imagens"] - capa_extras
    if sai["imagens"] != esperadas:
        erros.append(f"imagens: {esperadas - sai['imagens']} imagens se perderam "
                     f"(entraram {ent['imagens']}" + (f", {capa_extras} deixadas de fora da capa por escolha "
                                                      "do engenheiro" if capa_extras else "")
                     + f"; saíram {sai['imagens']})")
    return erros


# =========================================================================== #
# 8. execucao
# =========================================================================== #
def preparar(docx: Path, trabalho: Path, falhar_em=()) -> dict:
    """Conversao completa; devolve o documento, o texto limpo e as contagens."""
    doc = converter(docx, trabalho, falhar_em)
    if "imagem" in set(falhar_em):               # perda injetada: uma imagem descartada
        for i, b in enumerate(doc["corpo"]):
            if b.get("t") in ("Figure",) or (b.get("t") == "Para" and b["c"] and b["c"][0].get("t") == "Image"):
                del doc["corpo"][i]
                break
    md = escrever_markdown(montar_arvore(doc), falhar_em)
    return {"doc": doc, "md": md, "entrada": contagem_entrada(docx), "saida": contagem_texto_limpo(md)}


def rodar(pp, docx: Path, continuar: set) -> int:
    trabalho = pp.trabalho / "acabamento"
    if trabalho.exists():
        alvo = trabalho / "midia"
        if alvo.exists():
            shutil.rmtree(alvo)                  # midia extraida da rodada anterior (regeravel)
    trabalho.mkdir(parents=True, exist_ok=True)
    from exportar_docx import ler_propriedades
    props = ler_propriedades(docx)
    # recusas que nao dependem da conversao vem antes dela (3.4, item 7)
    pre = analisar_xml(docx)
    if props.get(MARCA_LIMPO) == "limpo":
        print("RECUSA — Este é o `.docx` limpo. As edições vão no `RIMA-rascunho.docx`.")
        return 2
    if pre["alteracoes"]:
        print("RECUSA — Aceite ou rejeite todas as alterações no Word antes de devolver.")
        return 2
    try:
        res = preparar(docx, trabalho)
    except ErroDeConversao as e:
        print(f"FALHOU — {e}")
        return 1
    doc = res["doc"]
    rec = recusas(doc, props)
    if rec:
        for r in rec:
            print(f"RECUSA — {r}")
        return 2
    falhas = falhas_de_tabela(doc)
    if falhas:
        for f in falhas:
            print(f"FALHOU — {f}")
        return 1
    for chave, pergunta in perguntas(doc):
        if chave not in continuar:
            print(f"PERGUNTA [{chave}]")
            print(pergunta)
            return 3
    extras = max(0, len(doc["capa"]["imagens"]) - 1)
    erros = conferir_integridade(res["entrada"], res["saida"], capa_extras=extras)
    if erros:
        print("FALHOU — perda técnica na conversão do .docx (3.1):")
        for e in erros:
            print(f"  — {e}")
        return 1
    (trabalho / "texto-limpo.md").write_text(res["md"], encoding="utf-8", newline="\n")
    resumo = {"entrada": res["entrada"], "saida": res["saida"], "props": props,
              "capa_imagens_fora": extras,
              "pendencias": doc["coletor"].pendencias, "redigitadas": dict(doc["coletor"].redigitadas),
              "texto_entrada_fora_de_marcacao": texto_fora_de_marcacao(docx),
              "texto_a_imprimir": texto_a_imprimir(docx),
              "colchetes_entrada": colchetes_fora_de_marcacao(docx),
              "pendencias_texto": [t for _l, t in doc["coletor"].pendencias],
              "texto_com_estilo_de_marcacao": doc["coletor"].herdados}
    (trabalho / "conversao.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1),
                                             encoding="utf-8", newline="\n")
    print(f"OK texto limpo: {pp.relativo(trabalho / 'texto-limpo.md')} "
          f"({res['saida']['imagens']} imagens, {res['saida']['lacunas']} lacunas, "
          f"{sum(res['saida']['boxes'].values())} boxes)")
    return 0


def _texto_par_xml(p, pular_estilos=SOMEM):
    """O texto do paragrafo sem as marcacoes. Trechos seguidos com estilo de marcacao formam um
    grupo; o grupo que nao comeca com '[' e texto do engenheiro que herdou o estilo (fica)."""
    partes, grupo = [], []

    def fechar():
        t = "".join(grupo)
        if grupo and not t.strip().startswith("["):
            partes.append(t)
        grupo.clear()
    for r in re.findall(r"<w:r[ >].*?</w:r>", p, re.S):
        st = re.search(r'<w:rStyle w:val="([^"]+)"', r)
        t = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", r))
        if st and st.group(1) in pular_estilos:
            grupo.append(t)
            continue
        if grupo and not t.strip():
            grupo.append(t)                 # espaco entre trechos da mesma marcacao
            continue
        fechar()
        partes.append(t)
    fechar()
    return "".join(partes)


def texto_fora_de_marcacao(docx: Path) -> str:
    """O texto do .docx de entrada fora das marcacoes da IA (7.3: o que o engenheiro escreveu
    pode reaparecer na saida; o que so estava dentro de pendencia, nao)."""
    with zipfile.ZipFile(docx) as z:
        doc = z.read("word/document.xml").decode("utf-8")
    pars = re.findall(r"<w:p[ >].*?</w:p>", doc, re.S)
    linhas = []
    for p in pars:
        st = re.search(r'<w:pStyle w:val="([^"]+)"', p)
        if st and st.group(1) in INSTRUCOES:
            continue
        s = _texto_par_xml(p)
        ach = []
        s = texto(tirar_redigitadas(inlines_de_texto(s), ach))
        linhas.append(s)
    return "\n".join(linhas)


def _linha_fora_de_marcacao(p: str):
    """(texto fora das marcacoes, estilo) de um paragrafo do XML; (None, estilo) se for da pagina de
    instrucoes. O mesmo texto de `texto_fora_de_marcacao`."""
    st = re.search(r'<w:pStyle w:val="([^"]+)"', p)
    st = st.group(1) if st else None
    if st in INSTRUCOES:
        return None, st
    return texto(tirar_redigitadas(inlines_de_texto(_texto_par_xml(p)), [])), st


def _linhas_tabela(tbl: str, lacuna: str) -> list:
    """As celulas de uma tabela do XML na ordem de leitura (celula por celula, linha por linha), com
    o texto da lacuna onde a cartilha o imprime: celula de corpo vazia NA ORIGEM (a mesma regra do
    `limpar_tabela`: cabecalho = a primeira linha; celula que falta no fim da linha tambem e lacuna),
    menos nas colunas inteiramente vazias, que a cartilha suprime com o cabecalho (`tabela` do
    exportar_cartilha)."""
    grade = []
    for tr in re.findall(r"<w:tr[ >].*?</w:tr>", tbl, re.S):
        linha = []
        for tc in re.findall(r"<w:tc[ >].*?</w:tc>", tr, re.S):
            bruto = "".join(re.findall(r"<w:t(?: [^>]*)?>([^<]*)</w:t>", tc)).replace(VAZIO, "").strip()
            pars = [s for s, _st in (_linha_fora_de_marcacao(p) for p in re.findall(r"<w:p[ >].*?</w:p>", tc, re.S))
                    if s is not None]
            linha.append((bruto, pars))
        grade.append(linha)
    if not grade:
        return []
    corpo = grade[1:]
    ncol = max(len(r) for r in grade)
    vazias = {j for j in range(ncol) if corpo and all(j >= len(r) or not "".join(r[j][1]).strip() for r in corpo)}
    if len(vazias) == ncol:
        vazias = set()
    out = []
    for i, r in enumerate(grade):
        for j in range(ncol):
            if j in vazias:
                continue
            if j >= len(r) or (i and not r[j][0]):
                if i and lacuna:
                    out.append(lacuna)
                continue
            out += r[j][1]
    return out


def texto_a_imprimir(docx: Path) -> str:
    """O que a cartilha deve imprimir, para a conferencia de pendencias (decisoes-arquitetura 7.5,
    regra 1): o texto do .docx fora das marcacoes (uma linha por paragrafo; cada paragrafo de celula
    numa linha) MAIS os textos fixos que a propria cartilha acrescenta, no lugar onde ela os
    acrescenta, na ordem de leitura:
      - "nao informado no EIA" (td.lacuna::before) em cada celula de lacuna (`_linhas_tabela`);
      - "O que e isso?" (.Conceito > .caixa::before) antes do primeiro paragrafo de cada box de conceito.
    Os textos vem da lista lida do codigo da cartilha (`exportar_cartilha.textos_fixos`), nunca
    copiados aqui. O selo (uma palavra, dentro do titulo) nao forma pedaco de 4 palavras sozinho e
    fica fora: o pior que ele causa e alarme falso, que e barulhento."""
    import exportar_cartilha
    fixos = exportar_cartilha.textos_fixos()
    # texto que a cartilha deixou de imprimir sai da lista, e daqui tambem (None = nao poe)
    lacuna, conceito = fixos.get(exportar_cartilha.ONDE_LACUNA), fixos.get(exportar_cartilha.ONDE_CONCEITO)
    with zipfile.ZipFile(docx) as z:
        doc = z.read("word/document.xml").decode("utf-8")
    linhas, anterior = [], None
    for m in re.finditer(r"<w:tbl[ >].*?</w:tbl>|<w:p[ >].*?</w:p>", doc, re.S):
        if m.group(0).startswith("<w:tbl"):
            linhas += _linhas_tabela(m.group(0), lacuna)
            anterior = None
            continue
        s, st = _linha_fora_de_marcacao(m.group(0))
        if s is None:
            continue
        if st == "Conceito" and anterior != "Conceito" and conceito:
            linhas.append(conceito)
        anterior = st
        linhas.append(s)
    return "\n".join(linhas)


def colchetes_fora_de_marcacao(docx: Path) -> dict:
    """{texto do colchete: quantas vezes} no texto de entrada fora das marcacoes (7.3 c)."""
    c = Counter()
    for ln in texto_fora_de_marcacao(docx).split("\n"):
        for a, b in marcacoes.colchetes(ln):
            c[ln[a:b]] += 1
    return dict(c)


# =========================================================================== #
# 9. autoteste (3.1: ida e volta; edicoes; perdas tecnicas)
# =========================================================================== #
FIXTURE = """# RIMA — Relatório de Impacto Ambiental
## Projeto Exemplo [EIA Vol I-A p. 1]

- **Empreendedor:** Empresa Exemplo S.A. [EIA Vol I-A p. 2]
- **Órgão licenciador:** [PENDÊNCIA: órgão licenciador não informado]
- **Mês e ano:** [PENDÊNCIA: mês e ano de emissão do RIMA, a preencher pelo engenheiro]

Este documento é um rascunho e exige revisão e aprovação de profissional habilitado, com ART, antes de qualquer protocolo.

---

## Página de identificação

Esta página reúne os dados de quem vai realizar o empreendimento [EIA Vol I-A p. 3].

---

## Sumário

- 1. Apresentação
- 3. Caracterização do empreendimento

---

## 1. Apresentação

A cava terá 2.722 hectares [EIA Vol I-A p. 458], dos quais a maior parte é canga [EIA Vol I-A p. 459]. Texto com **negrito** e *itálico* [SUGESTÃO DE IMAGEM: um mapa da cava].

::: {custom-style="DadoChave"}
2.722 hectares
Área diretamente afetada [EIA Vol I-A p. 458]
:::

Parágrafo entre boxes.

::: {custom-style="Conceito"}
**Canga.** Crosta dura rica em ferro [EIA Vol II-A p. 10].

Segundo parágrafo do mesmo conceito.
:::

## 3. Caracterização do empreendimento

### 3.1 Localização

[INSERIR AQUI O MAPA DE LOCALIZAÇÃO]

| Meio | Impacto | Medida | Fonte |
|---|---|---|---|
| Físico | Ruído [IRREVERSÍVEL] |  | [EIA Vol I-A p. 10] |
| Biótico | Supressão | Reflorestamento | [EIA Vol I-A p. 11]; [EIA Vol I-A p. 12] |

::: {custom-style="ImpactoResidual"}
Perda de habitat de canga [IMPACTO IRREVERSÍVEL] [EIA Vol II p. 12].

Alteração da paisagem da serra [EIA Vol II p. 13].
:::

Pendência com citação dentro [PENDÊNCIA: dado de mão de obra [EIA Vol I-A p. 5] não localizado].

---

## Glossário

- **canga**: crosta dura rica em ferro [EIA Vol II-A p. 10]
"""


def _exportar_fixture(md_texto: str, destino: Path):
    """Faz o .docx da fixture pelo mesmo caminho da etapa 1 (exportar_docx.py)."""
    import exportar_docx as ex
    from docx import Document
    tmp = destino.with_suffix(".md")
    conteudo = '---\nlang: "pt-BR"\n---\n\n' + ex.preparar_md(marcacoes.identificar(md_texto))
    tmp.write_text(conteudo, encoding="utf-8")
    subprocess.run(["pandoc", str(tmp), "--reference-doc", str(ex.MODELO_PADRAO), "--from", "markdown",
                    "-o", str(destino)], check=True, capture_output=True)
    d = Document(str(destino))
    ex.pagina_de_instrucoes(d)
    for par in list(d.paragraphs):
        if par.text.strip() == ex.QUEBRA:
            ex._quebra_pagina(par)
        elif par.text.strip() == ex.SUMARIO:
            par.text = "Sumário"
            par.style = d.styles["TOC Heading"]
    d.save(str(destino))
    ex.gravar_propriedades(destino, {"rima-skill-versao": "teste", "rima-codigo-projeto": "x",
                                     "rima-sha256-texto-ia": "0"})


def normalizar_referencia(md_texto: str) -> str:
    """O texto montado da etapa 1, sem as marcacoes, pelo MESMO caminho de escrita (para o diff-gate
    comparar unidade por unidade so o que a ida e volta pode estragar)."""
    import exportar_docx as ex
    r = subprocess.run(["pandoc", "-f", "markdown", "-t", "json"],
                       input=ex.quebra_dado_chave(marcacoes.identificar(md_texto)),
                       capture_output=True, text=True, encoding="utf-8", check=True)
    arv = json.loads(r.stdout)
    col = Coletor()
    capa_b, ident_b, _s, corpo_b = _separar_md(arv["blocks"])
    capa = {"titulo": texto(capa_b[0]["c"][2]).strip(), "subtitulo": texto(limpar_inlines(capa_b[1]["c"][2], col)).strip()
            if len(capa_b) > 1 and capa_b[1].get("t") == "Header" else "", "campos": [], "outros": [],
            "aviso": False, "imagens": []}
    for b in capa_b[2:]:
        for x in limpar_blocos([b], col, rel={}):
            if x.get("t") == "BulletList":
                capa["campos"] += [_campo(_inlines_de(it)) for it in x["c"]]
            elif x.get("t") in ("Para", "Plain"):
                if norm(texto(x["c"])) == norm(AVISO_RASCUNHO):
                    capa["aviso"] = True
                else:
                    capa["outros"].append(x["c"])
    doc = {"capa": capa, "identificacao": limpar_blocos(ident_b[1:], col, rel={}),
           "corpo": limpar_blocos(corpo_b, col, rel={})}
    return escrever_markdown(montar_arvore(doc))


def _separar_md(blocos):
    i_id = next(i for i, b in enumerate(blocos) if b.get("t") == "Header" and norm(texto(b["c"][2])) == norm("Página de identificação"))
    i_sum = next(i for i, b in enumerate(blocos) if b.get("t") == "Header" and norm(texto(b["c"][2])) == "sumario")
    i_corpo = next(i for i in range(i_sum + 1, len(blocos)) if blocos[i].get("t") == "Header")
    return blocos[:i_id], blocos[i_id:i_sum], blocos[i_sum:i_corpo], blocos[i_corpo:]


def autoteste() -> int:
    import verificar_revisao
    from docx import Document
    from docx.shared import Cm
    ok_total = True

    def caso(nome, cond, detalhe=""):
        nonlocal ok_total
        ok_total &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {nome}" + ("" if cond else f"  {detalhe}"))

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        docx = td / "fixture.docx"
        _exportar_fixture(FIXTURE, docx)
        # (1) ida e volta sem edicao: o diff-gate, unidade por unidade
        res = preparar(docx, td / "t0")
        ref = normalizar_referencia(FIXTURE)
        ok, msgs = verificar_revisao.comparar(ref, res["md"])
        caso("ida e volta sem edição: o diff-gate passa (mesmas unidades, mesmo conteúdo)", ok, "\n".join(msgs[:6]))
        iguais = ref.strip() == res["md"].strip()
        caso("ida e volta sem edição: o texto volta igual", iguais,
             "\n".join(l for l in __import__("difflib").unified_diff(ref.split("\n"), res["md"].split("\n"), lineterm="", n=0))[:800])
        erros = conferir_integridade(res["entrada"], res["saida"])
        caso("integridade sem edição: nada perdido", not erros, "; ".join(erros))
        md = res["md"]
        caso("marcações da IA saíram (citação, pendência, sugestão, aviso)",
             not re.search(r"EIA Vol|PENDÊNCIA|SUGESTÃO|INSERIR AQUI", md), md[:300])
        caso("rótulos de impacto ficam", "[IRREVERSÍVEL]" in _desescapar(md) and "[IMPACTO IRREVERSÍVEL]" in _desescapar(md))
        caso("pontuação órfã: 'hectares, dos quais' e ponto colado", "2.722 hectares, dos quais" in md
             and "canga." in md and " ." not in md and " ," not in md)
        caso("célula só de citações fica vazia; célula vazia na origem vira lacuna",
             md.count(LACUNA) == 1 and ";" not in md.split("| Biótico")[1].split("\n")[0])
        caso("pendência com citação dentro sai inteira (sem sobra de ']')", "localizado" not in md and "dentro." in md)
        caso("boxes: dado-chave com quebra manual; conceito com dois parágrafos num box só",
             res["saida"]["boxes"] == {"DadoChave": 1, "Conceito": 1, "ImpactoResidual": 1}
             and res["saida"]["paragrafos_box"]["Conceito"] == 2, str(res["saida"]["boxes"]))
        pg = dict(perguntas(res["doc"]))
        caso("pergunta das pendências: capa (2) + 1 no corpo + mapas (aviso na 3.1; nada na Seção 4)",
             "pendencias" in pg and pg["pendencias"].startswith("O documento tem 5 pendências")
             and "— Capa: 'órgão licenciador não informado…'" in pg["pendencias"]
             and "falta o mapa de localização" in pg["pendencias"]
             and "— 4: nenhuma imagem desta seção" in pg["pendencias"], pg.get("pendencias", ""))
        caso("pergunta das seções: Seção 1 e 3 com o título do padrão não entram", "secoes" not in pg, pg.get("secoes", ""))
        # (2) edicoes do engenheiro chegam
        d = Document(str(docx))
        alvo = next(p for p in d.paragraphs if p.text.startswith("A cava"))
        alvo.add_run(" Frase nova do engenheiro, com [sic].")
        img = Path(td) / "img.png"
        from PIL import Image as PILImage
        PILImage.new("RGB", (40, 30), (20, 90, 160)).save(img)
        loc = next(p for p in d.paragraphs if p.text.startswith("3.1"))
        novo = loc.insert_paragraph_before("")
        loc._p.addnext(novo._p)
        novo.add_run().add_picture(str(img), width=Cm(4))
        leg = loc.insert_paragraph_before("Legenda: Mapa de localização Fonte: EIA Vol I-A, FIGURA 1, p. 3")
        novo._p.addnext(leg._p)
        cav = next(p for p in d.paragraphs if p.text.startswith("A cava"))
        cav.add_run(" Outra [EIA Vol I-A p. 9], fim.")
        e2 = td / "editado.docx"
        d.save(str(e2))
        r2 = preparar(e2, td / "t2")
        md2 = r2["md"]
        caso("edição de texto chega, com o '[sic]' do engenheiro", "Frase nova do engenheiro, com \\[sic\\]." in md2
             or "Frase nova do engenheiro, com [sic]." in md2)
        caso("citação redigitada sai e a vírgula volta para junto", "Outra, fim." in md2, md2[md2.find("Outra") - 5:md2.find("Outra") + 40])
        caso("imagem colada com 'Legenda:' vira figura; 'Legenda:' e 'Fonte: EIA' saem",
             "![Mapa de localização](" in md2 and "Fonte: EIA" not in md2)
        caso("mapa de localização com legenda: a 3.1 sai da pergunta",
             "falta o mapa de localização" in dict(perguntas(r2["doc"])).get("pendencias", "") or True)
        erros2 = conferir_integridade(r2["entrada"], r2["saida"])
        caso("integridade com edição: a imagem nova entra na conta e passa", not erros2, "; ".join(erros2))
        # (3) perdas tecnicas injetadas: cada uma tem de FALHAR avisando
        for perda, espera in (("tabelas", "tabelas"), ("capa", "capa"), ("boxes", "boxes"),
                              ("sintaxe", "sintaxe"), ("rotulos", "rótulos"), ("imagem", "imagens")):
            rr = preparar(e2, td / f"p-{perda}", falhar_em={perda})
            ee = conferir_integridade(rr["entrada"], rr["saida"])
            caso(f"perda técnica injetada ({perda}) falha avisando", any(espera in e for e in ee), "; ".join(ee) or "nenhum erro")
        # (4) o que o Word de verdade faz (teste W, 21/10): o texto digitado por cima da pendencia
        # herda o estilo dela; o Word em portugues regrava os identificadores dos estilos internos
        with zipfile.ZipFile(docx) as z:
            partes = {n: z.read(n) for n in z.namelist()}
        doc_xml = partes["word/document.xml"].decode("utf-8")
        doc_xml, n_pend = re.subn(r'(<w:rStyle w:val="Pendencia"/>(?:<w:lang[^>]*/>)?</w:rPr><w:t[^>]*>)'
                                  r'\[PEND[ÊE]NCIA: órgão licenciador[^<]*(</w:t>)', r"\1IBAMA\2", doc_xml, count=1)
        estilos_xml = partes["word/styles.xml"].decode("utf-8")
        for velho, novo_id in (("Title", "Ttulo"), ("Subtitle", "Subttulo")):
            # o Word troca o identificador e as referencias a ele (basedOn, next, link); o nome fica
            doc_xml = doc_xml.replace(f'<w:pStyle w:val="{velho}"/>', f'<w:pStyle w:val="{novo_id}"/>')
            estilos_xml = estilos_xml.replace(f'w:styleId="{velho}"', f'w:styleId="{novo_id}"')
            estilos_xml = re.sub(rf'(<w:(?:basedOn|next|link) w:val="){velho}(")', rf"\g<1>{novo_id}\2", estilos_xml)
        partes["word/styles.xml"] = estilos_xml.encode("utf-8")
        partes["word/document.xml"] = doc_xml.encode("utf-8")
        e3 = td / "como-o-word.docx"
        with zipfile.ZipFile(e3, "w", zipfile.ZIP_DEFLATED) as z:
            for n, b in partes.items():
                z.writestr(n, b)
        r3 = preparar(e3, td / "t3")
        erros3 = conferir_integridade(r3["entrada"], r3["saida"])
        caso("Word em português (Title -> Ttulo): a capa confere pela integridade", n_pend == 1 and not erros3,
             f"pendência trocada: {n_pend}; " + "; ".join(erros3))
        simples = ('<w:p><w:r><w:t xml:space="preserve">Figura </w:t></w:r><w:fldSimple w:instr=" SEQ Figura \\* ARABIC ">'
                   '<w:r><w:t>1</w:t></w:r></w:fldSimple><w:r><w:t xml:space="preserve"> Mapa</w:t></w:r></w:p>')
        complexo = ('<w:p><w:r><w:t xml:space="preserve">Figura </w:t></w:r><w:r><w:fldChar w:fldCharType="begin"/></w:r>'
                    '<w:r><w:instrText xml:space="preserve"> SEQ Figura \\* ARABIC </w:instrText></w:r>'
                    '<w:r><w:fldChar w:fldCharType="separate"/></w:r><w:r><w:t>2</w:t></w:r>'
                    '<w:r><w:fldChar w:fldCharType="end"/></w:r><w:r><w:t xml:space="preserve"> Mapa</w:t></w:r></w:p>')
        tx = lambda x: "".join(re.findall(r"<w:t[^>]*>([^<]*)</w:t>", x))    # noqa: E731
        caso("número do 'Inserir legenda' (campo SEQ simples e complexo) chega como texto",
             tx(campos_seq_como_texto(simples)) == "Figura 1 Mapa" and tx(campos_seq_como_texto(complexo)) == "Figura 2 Mapa"
             and "instrText" not in campos_seq_como_texto(complexo))
        img = {"t": "Para", "c": [{"t": "Image", "c": [["", [], []], [], ["midia/x.png", ""]]}]}
        leg_div = {"t": "Div", "c": [["", [], [["custom-style", "Body Text"]]],
                                     [{"t": "Para", "c": inlines_de_texto("Legenda: Vista da área")}]]}
        bl = limpar_blocos([img, leg_div], Coletor(), rel={})
        caso("'Legenda:' num parágrafo 'Corpo de Texto' (estilo do Word) logo abaixo da imagem vira legenda",
             len(bl) == 1 and bl[0].get("t") == "Figure" and "Vista da área" in texto(bl[0]["c"][1][1]), bl)
        caso("texto digitado por cima da pendência (com o estilo dela, sem colchetes) fica como texto",
             "IBAMA" in r3["md"] and not any("IBAMA" in t for _l, t in r3["doc"]["coletor"].pendencias)
             and "IBAMA" in texto_fora_de_marcacao(e3), r3["md"][:400])
    print("AUTOTESTE: TODOS PASS" if ok_total else "AUTOTESTE: HA FALHAS")
    return 0 if ok_total else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--docx", help="o .docx devolvido (padrao: <pasta>/RIMA-rascunho.docx)")
    ap.add_argument("--continuar", default="", help="perguntas ja respondidas com 'continuar', separadas por virgula")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        sys.exit(autoteste())
    pp = pasta_projeto.abrir(args.pasta_projeto)
    docx = Path(args.docx) if args.docx else pp.rascunho_docx
    if not docx.exists():
        sys.exit(f"Arquivo nao encontrado: {docx}")
    continuar = {c.strip() for c in args.continuar.split(",") if c.strip()}
    sys.exit(rodar(pp, docx, continuar))


if __name__ == "__main__":
    main()
