#!/usr/bin/env python3
"""Fase 4 do fluxo EIA->RIMA: exporta o RIMA-rascunho.md para .docx via pandoc.

Wrapper fino sobre o pandoc. A identidade visual vive no ARTEFATO GOVERNADO
assets/modelo-referencia.docx (estilos de paragrafo/heading, estilos de caractere
dos marcadores e rodape) — para mudar o visual, edita-se o modelo no Word; este
script nao muda.

O que o script faz (etapa 1 do GERAR, o .docx auditavel):
  1. le o texto montado (trabalho/RIMA-rascunho.md), em que o consolidar.py ja gravou cada
     marcacao como elemento identificado (`[[...]]{custom-style="Pendencia"}`, decisao 7.2):
     o pandoc as leva para o Word como estilos de caractere (CitacaoEIA, Pendencia,
     SugestaoImagem, AvisoMapaObrigatorio, RotuloIrreversivel). Nenhum estilo dentro de codigo;
  2. capa no corpo (estilos Title e Subtitle), com a frase fixa de rascunho; sem metadado de
     "RASCUNHO PARA REVISAO" (6.6); dado-chave com numero e legenda no mesmo paragrafo,
     separados por quebra de linha manual (4.2); sumario do Word com o titulo "Sumário" (4.4),
     depois da pagina de identificacao;
  3. pagina de instrucoes (templates/pagina-instrucoes.md) ANTES da capa, nos estilos
     PaginaInstrucoesTitulo e PaginaInstrucoes (4.5; design 5.1);
  4. identificacao invisivel nas propriedades personalizadas (2.2): rima-skill-versao e
     rima-skill-impressao (a versao e a impressao digital da skill, de pasta_projeto.
     identificacao_skill(); 13.4), rima-codigo-projeto, rima-sha256-texto-ia (do RIMA-rascunho.md)
     e rima-data-geracao;
  5. travas (4.1, 4.3, 8.1): o numero de paragrafos com cada etiqueta de box no texto e igual
     ao do .docx (lista dentro de box faz falhar, dizendo a linha); nenhuma sintaxe interna
     (`custom-style`, `]{`, barra antes de colchete) impressa no .docx.

NAO e documento final: o .docx continua sendo rascunho e exige revisao e aprovacao
de profissional habilitado (com ART) antes de qualquer protocolo.

O .docx limpo (etapa 2 do GERAR; 2.3, 2.5) sai do MESMO texto limpo que gera o HTML de
acabamento (trabalho/acabamento/texto-limpo.md, saida do converter_docx_texto.py): a limpeza ja
foi feita pela estrutura (7.2), e aqui nao ha faxina por expressao. Sem pagina de instrucoes,
com a identificacao da skill e a marca de limpo (2.3, complemento de 21/10: devolvido a etapa 2, a
skill o recusa) e com a opcao do Word "abrir como somente leitura recomendado". Lacuna do EIA
(celula de corpo vazia na origem) volta vazia, como estava no Word.

Os dois .docx declaram o Word atual (compatibilityMode 15): sem isso o Word os abre em "Modo de
Compatibilidade" e desliga, entre outros, o resolver comentario (achado do teste W, 21/10).

Uso (o limpo):
    python exportar_docx.py --pasta-projeto projetos/<caso> --limpo
        le <pasta>/trabalho/acabamento/texto-limpo.md e grava <pasta>/RIMA-rascunho-limpo.docx;
        quem o chama na etapa 2 e o gerar_etapa2.py (que grava primeiro em trabalho/acabamento/).
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

MODELO_PADRAO = Path(__file__).resolve().parent.parent / "assets" / "modelo-referencia.docx"

QUEBRA = "⟦QUEBRA-DE-PAGINA⟧"
SUMARIO = "⟦SUMARIO⟧"
ESTILOS_BOX = ("DadoChave", "Conceito", "ImpactoResidual")
INSTRUCOES = Path(__file__).resolve().parent.parent / "templates" / "pagina-instrucoes.md"
RE_DIV_INI = re.compile(r'^:::+\s*\{\s*custom-style="([^"]+)"\s*\}\s*$')
RE_DIV_FIM = re.compile(r"^:::+\s*$")


def preparar_md(texto: str) -> str:
    """O texto montado (trabalho/RIMA-rascunho.md, ja com as marcacoes identificadas) como o
    pandoc deve ler para o .docx auditavel:
      - capa no CORPO, com os estilos Title e Subtitle do Word (nao como metadado: assim a
        pagina de instrucoes pode vir ANTES dela, 4.5), seguida de quebra de pagina;
      - o Sumario textual vira o lugar do sumario do Word (titulo "Sumário", 4.4), depois da
        pagina de identificacao, como manda a estrutura-rima.md;
      - dado-chave: numero e legenda no mesmo paragrafo, com quebra de linha manual (4.2)."""
    linhas = texto.split("\n")
    # capa: do '# RIMA' ate a primeira regra '---'
    i_tit = next((i for i, l in enumerate(linhas) if re.match(r"^#\s+\S", l)), None)
    if i_tit is not None:
        fim = next((i for i in range(i_tit + 1, len(linhas)) if linhas[i].strip() == "---"), i_tit)
        capa = linhas[i_tit:fim]
        novo = [f'::: {{custom-style="Title"}}', re.sub(r"^#\s+", "", capa[0]).strip(), ":::", ""]
        for l in capa[1:]:
            if re.match(r"^##\s+", l):
                novo += ['::: {custom-style="Subtitle"}', re.sub(r"^##\s+", "", l).strip(), ":::", ""]
            else:
                novo.append(l)
        novo += ["", QUEBRA, ""]
        linhas = linhas[:i_tit] + novo + linhas[fim + 1:]
    texto = "\n".join(linhas)
    # sumario textual -> lugar do sumario do Word (com quebra de pagina antes e depois)
    texto = re.sub(r"(?ms)^##\s*Sum[aá]rio\b.*?^---\s*$\n?", f"\n{QUEBRA}\n\n{SUMARIO}\n\n{QUEBRA}\n\n",
                   texto, count=1)
    # regra horizontal entre capa e identificacao sobra como linha: tira a primeira
    texto = re.sub(r"(?m)^---\s*$\n", "", texto, count=1)
    return quebra_dado_chave(texto)


def quebra_dado_chave(texto: str) -> str:
    """Dentro de cada box DadoChave, junta numero e legenda com a quebra de linha manual do
    pandoc (barra invertida no fim da linha) — vira um paragrafo so, com <w:br/> (4.2)."""
    out, dentro = [], False
    for ln in texto.split("\n"):
        m = RE_DIV_INI.match(ln.strip())
        if m:
            dentro = m.group(1) == "DadoChave"
            out.append(ln)
            continue
        if dentro and RE_DIV_FIM.match(ln.strip()):
            dentro = False
            out.append(ln)
            continue
        if dentro and ln.strip() and out and out[-1].strip() and not RE_DIV_INI.match(out[-1].strip()) \
                and not out[-1].endswith("\\"):
            out[-1] = out[-1].rstrip() + "\\"
        out.append(ln)
    return "\n".join(out)


def contar_paragrafos_box(texto: str):
    """{estilo: N} paragrafos com cada etiqueta de box no texto, e [(estilo, linha)] de LISTA
    dentro de box (4.1: o item de lista perde a etiqueta na ida para o Word)."""
    cont, listas, atual, ini = {e: 0 for e in ESTILOS_BOX}, [], None, 0
    em_item = False
    bloco = []

    def fechar():
        nonlocal bloco
        if atual and bloco:
            cont[atual] += 1
        bloco = []

    for n, ln in enumerate(texto.split("\n"), 1):
        m = RE_DIV_INI.match(ln.strip())
        if m:
            atual = m.group(1) if m.group(1) in ESTILOS_BOX else None
            ini = n
            bloco = []
            em_item = False
            continue
        if atual and RE_DIV_FIM.match(ln.strip()):
            fechar()
            atual = None
            em_item = False
            continue
        if atual:
            if not ln.strip():
                fechar()
                em_item = False
            elif re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", ln):
                fechar()
                listas.append((atual, n))
                cont[atual] += 1
                em_item = True
            elif not em_item:
                bloco.append(ln)            # continuacao de item de lista nao e paragrafo novo
    return cont, listas


# --------------------------------------------------------------------------- #
# pos-processamento do .docx (python-docx)
# --------------------------------------------------------------------------- #
def _quebra_pagina(par):
    from docx.enum.text import WD_BREAK
    par.text = ""
    par.add_run().add_break(WD_BREAK.PAGE)


def _campo_sumario(par):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    par.text = ""
    run = par.add_run()
    for tipo, txt in (("begin", None), (None, 'TOC \\o "1-3" \\h \\z \\u'), ("separate", None),
                      (None, "Atualize o sumário: clique com o botão direito e escolha Atualizar campo."),
                      ("end", None)):
        if tipo:
            f = OxmlElement("w:fldChar")
            f.set(qn("w:fldCharType"), tipo)
            run._r.append(f)
        elif txt.startswith("TOC"):
            it = OxmlElement("w:instrText")
            it.set(qn("xml:space"), "preserve")
            it.text = txt
            run._r.append(it)
        else:
            t = OxmlElement("w:t")
            t.text = txt
            run._r.append(t)


# As compatSettings de um documento novo do Word 2013 ou mais novo. Sem `compatibilityMode`, o Word
# abre o arquivo em "Modo de Compatibilidade" (o do Word 2007, e grava val="12" ao salvar): os
# recursos posteriores ao Word 2007 ficam desligados — entre eles, resolver comentario, de que a
# pergunta dos comentarios da etapa 2 depende (3.4; achado do teste W, 21/10).
COMPAT_WORD_ATUAL = (("compatibilityMode", "15"), ("overrideTableStyleFontSizeAndJustification", "1"),
                     ("enableOpenTypeFeatures", "1"), ("doNotFlipMirrorIndents", "1"),
                     ("differentiateMultirowTableHeaders", "1"))


def modo_word_atual(doc):
    """Declara o documento como do Word atual (compatibilityMode 15) no settings.xml, no lugar que o
    esquema manda (`w:compat` vem antes de `w:rsids`)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    st = doc.settings.element
    compat = st.find(qn("w:compat"))
    if compat is None:
        compat = OxmlElement("w:compat")
        depois = next((st.find(qn(t)) for t in ("w:docVars", "w:rsids", "m:mathPr", "w:themeFontLang",
                                                 "w:clrSchemeMapping", "w:decimalSymbol")
                       if st.find(qn(t)) is not None), None)
        if depois is not None:
            depois.addprevious(compat)
        else:
            st.append(compat)
    for cs in compat.findall(qn("w:compatSetting")):
        if cs.get(qn("w:name")) in dict(COMPAT_WORD_ATUAL):
            compat.remove(cs)
    for nome, val in COMPAT_WORD_ATUAL:
        cs = OxmlElement("w:compatSetting")
        cs.set(qn("w:name"), nome)
        cs.set(qn("w:uri"), "http://schemas.microsoft.com/office/word")
        cs.set(qn("w:val"), val)
        compat.append(cs)


def pagina_de_instrucoes(doc):
    """Insere a pagina de instrucoes (templates/pagina-instrucoes.md) ANTES da capa, nos estilos
    PaginaInstrucoesTitulo e PaginaInstrucoes, terminando com quebra de pagina (4.5)."""
    from docx.enum.text import WD_BREAK
    linhas = [l for l in INSTRUCOES.read_text(encoding="utf-8").split("\n")]
    primeiro = doc.paragraphs[0]
    paragrafos, atual = [], []
    for l in linhas + [""]:
        if not l.strip():
            if atual:
                paragrafos.append(" ".join(atual))
                atual = []
            continue
        if l.startswith("#") or re.match(r"^\s*[-*]\s+|^\s*\d+\.\s+", l):
            if atual:
                paragrafos.append(" ".join(atual))
                atual = []
            paragrafos.append(l.strip())
            continue
        atual.append(l.strip())
    ultimo = None
    for p in paragrafos:
        if p.startswith("#"):
            ultimo = primeiro.insert_paragraph_before(re.sub(r"^#+\s*", "", p), style="PaginaInstrucoesTitulo")
        else:
            ultimo = primeiro.insert_paragraph_before(re.sub(r"^\s*[-*]\s+", "• ", p), style="PaginaInstrucoes")
    q = primeiro.insert_paragraph_before("", style="PaginaInstrucoes")
    q.add_run().add_break(WD_BREAK.PAGE)
    return len(paragrafos)


def gravar_propriedades(caminho: Path, props: dict):
    """Propriedades PERSONALIZADAS do documento (docProps/custom.xml), que o Word preserva ao
    salvar (2.2): a identificacao invisivel do arquivo gerado pela skill."""
    import zipfile
    from xml.sax.saxutils import escape
    tmp = caminho.with_suffix(".tmp-props")
    itens = "".join(
        f'<property fmtid="{{D5CDD505-2E9C-101B-9397-08002B2CF9AE}}" pid="{i + 2}" name="{escape(k)}">'
        f'<vt:lpwstr>{escape(str(v))}</vt:lpwstr></property>' for i, (k, v) in enumerate(props.items()))
    custom = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
              '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/custom-properties" '
              'xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
              + itens + "</Properties>")
    with zipfile.ZipFile(caminho) as zi, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zo:
        nomes = zi.namelist()
        for n in nomes:
            dados = zi.read(n)
            if n == "docProps/custom.xml":
                continue
            if n == "[Content_Types].xml" and b"docProps/custom.xml" not in dados:
                dados = dados.replace(b"</Types>", b'<Override PartName="/docProps/custom.xml" '
                                      b'ContentType="application/vnd.openxmlformats-officedocument.'
                                      b'custom-properties+xml"/></Types>')
            if n == "_rels/.rels" and b"docProps/custom.xml" not in dados:
                dados = dados.replace(b"</Relationships>", b'<Relationship Id="rIdCustomProps" '
                                      b'Type="http://schemas.openxmlformats.org/officeDocument/2006/'
                                      b'relationships/custom-properties" Target="docProps/custom.xml"/>'
                                      b"</Relationships>")
            zo.writestr(n, dados)
        zo.writestr("docProps/custom.xml", custom.encode("utf-8"))
    tmp.replace(caminho)


def ler_propriedades(caminho: Path) -> dict:
    import zipfile
    try:
        with zipfile.ZipFile(caminho) as z:
            if "docProps/custom.xml" not in z.namelist():
                return {}
            xml = z.read("docProps/custom.xml").decode("utf-8")
    except (zipfile.BadZipFile, OSError):
        return {}
    return {m.group(1): m.group(2) for m in
            re.finditer(r'name="([^"]+)"[^>]*>\s*<vt:lpwstr>(.*?)</vt:lpwstr>', xml, re.S)}


def codigo_do_projeto(pp) -> str:
    """Codigo do projeto (2.2, item 2; engenharia 4): UUID4 gerado na primeira etapa 1 e gravado
    em versao-da-IA/codigo-do-projeto.txt; as rodadas seguintes reaproveitam."""
    import uuid
    p = pp.versao_ia / "codigo-do-projeto.txt"
    if p.exists():
        return p.read_text(encoding="utf-8").strip()
    p.parent.mkdir(parents=True, exist_ok=True)
    cod = str(uuid.uuid4())
    p.write_text(cod + "\n", encoding="utf-8", newline="\n")
    return cod


def conferir_docx(md_texto: str, docx_path: Path) -> list:
    """Travas da exportacao (4.1, 4.3): mesmo numero de paragrafos com cada etiqueta de box no
    texto e no .docx; nenhuma sintaxe interna impressa no .docx."""
    from docx import Document
    doc = Document(str(docx_path))
    erros = []
    cont_md, listas = contar_paragrafos_box(md_texto)
    cont_docx = {e: 0 for e in ESTILOS_BOX}
    for par in doc.paragraphs:
        if par.style is not None and par.style.name in cont_docx and par.text.strip():
            cont_docx[par.style.name] += 1
    for e in ESTILOS_BOX:
        if cont_md[e] != cont_docx[e]:
            onde = "; ".join(f"linha {n} do texto montado" for est, n in listas if est == e) or "ver o texto montado"
            erros.append(f"4.1 {e}: {cont_md[e]} parágrafo(s) com a etiqueta no texto e {cont_docx[e]} "
                         f"no .docx — lista dentro de box? ({onde})")
    corpo = "\n".join(p.text for p in doc.paragraphs) + "\n".join(
        c.text for t in doc.tables for r in t.rows for c in r.cells)
    for sintaxe in ("custom-style", "]{", "\\[", "{.", ":::"):
        if sintaxe in corpo:
            i = corpo.index(sintaxe)
            erros.append(f"4.3 sintaxe interna impressa no .docx ({sintaxe!r}): …{corpo[max(0, i - 40):i + 40]}…")
    return erros


# --------------------------------------------------------------------------- #
# o .docx pelo pandoc + pos-processamento (comum ao auditavel e ao limpo)
# --------------------------------------------------------------------------- #
def gerar_docx(conteudo_md: str, saida: Path, modelo: Path, tmpdir: Path, titulo: str, subtitulo: str,
               instrucoes: bool = True, recursos: Path | None = None) -> int:
    """pandoc (markdown -> docx, com o modelo de referencia) e o pos-processamento: pagina de
    instrucoes (so no auditavel), sumario, quebras de pagina, Word atual e titulo/assunto.
    Devolve o numero de paragrafos da pagina de instrucoes (0 no limpo)."""
    tmpdir.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".md", delete=False, encoding="utf-8",
                                     dir=tmpdir) as tf:
        tf.write(conteudo_md)
        tmp = tf.name
    cmd = ["pandoc", tmp, "--reference-doc", str(modelo), "--from", "markdown", "-o", str(saida)]
    if recursos is not None:
        cmd += ["--resource-path", str(recursos)]
    try:
        subprocess.run(cmd, check=True, capture_output=True, text=True)
    except subprocess.CalledProcessError as e:
        sys.exit(f"pandoc falhou:\n{e.stderr}")
    finally:
        Path(tmp).unlink(missing_ok=True)

    from docx import Document
    doc = Document(str(saida))
    n_instr = pagina_de_instrucoes(doc) if instrucoes else 0
    for par in list(doc.paragraphs):
        if par.text.strip() == QUEBRA:
            _quebra_pagina(par)
        elif par.text.strip() == SUMARIO:
            par.text = "Sumário"
            try:
                par.style = doc.styles["TOC Heading"]
            except KeyError:
                par.style = doc.styles["Heading 1"]
            campo = par.insert_paragraph_before("")
            # o campo vem DEPOIS do titulo: troca a ordem
            par._p.addnext(campo._p)
            _campo_sumario(campo)
    modo_word_atual(doc)
    if not instrucoes:
        somente_leitura_recomendado(doc)
    doc.core_properties.title = titulo
    doc.core_properties.subject = subtitulo
    doc.core_properties.comments = ""
    doc.save(str(saida))
    return n_instr


def somente_leitura_recomendado(doc):
    """A opcao do Word "abrir como somente leitura recomendado" (2.3, complemento de 21/10, item
    3.3): `w:writeProtection w:recommended="1"`, o PRIMEIRO elemento do settings.xml pelo esquema.
    Sem senha: o Word so pergunta, ao abrir, se o engenheiro quer abrir como somente leitura."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    st = doc.settings.element
    wp = st.find(qn("w:writeProtection"))
    if wp is None:
        wp = OxmlElement("w:writeProtection")
        st.insert(0, wp)
    wp.set(qn("w:recommended"), "1")


def titulo_e_subtitulo(texto: str):
    titulo = (re.search(r"^#\s+(.+?)\s*$", texto, re.M) or [None, "RIMA — Relatório de Impacto Ambiental"])[1]
    sub = re.search(r"^##\s+(.+?)\s*$", texto, re.M)
    subtitulo = re.sub(r"\[\[([^\]]*)\]\]\{[^}]*\}", "", sub.group(1)).strip() if sub else ""
    subtitulo = re.sub(r"\s*\{[^}]*\}\s*$", "", subtitulo)
    return titulo, subtitulo


def preparar_limpo(texto_limpo: str) -> str:
    """O texto limpo (saida do conversor) no formato que o preparar_md le: as regras horizontais
    longas do pandoc viram '---'; sai o atributo `{.capa-subtitulo}` do subtitulo; a sentinela de
    lacuna (celula de corpo vazia NA ORIGEM) volta a ser celula vazia, como estava no Word (7.4)."""
    from converter_docx_texto import LACUNA
    t = re.sub(r"(?m)^-{3,}\s*$", "---", texto_limpo)
    t = re.sub(r"(?m)^(##\s+.+?)\s*\{\.capa-subtitulo\}\s*$", r"\1", t)
    t = t.replace(LACUNA, "")
    return preparar_md(t)


def exportar_limpo(texto_limpo: str, saida: Path, props: dict, recursos: Path,
                   modelo: Path = MODELO_PADRAO, tmpdir: Path | None = None, skill: dict | None = None) -> list:
    """O `RIMA-rascunho-limpo.docx` (2.3, 2.5): do texto limpo, sem pagina de instrucoes, com a
    identificacao da entrada, a versao e a impressao digital da skill que fez a etapa 2 (13.4,
    complemento de 22/10, b) e a marca de limpo, somente leitura recomendado. Devolve as falhas das
    travas do .docx (4.1, 4.3) — vazias se ok."""
    from converter_docx_texto import MARCA_LIMPO
    titulo, subtitulo = titulo_e_subtitulo(texto_limpo)
    conteudo = '---\nlang: "pt-BR"\n---\n\n' + preparar_limpo(texto_limpo)
    with tempfile.TemporaryDirectory() as td:
        gerar_docx(conteudo, Path(saida), modelo, Path(tmpdir or td), titulo, subtitulo,
                   instrucoes=False, recursos=recursos)
    skill = skill or pasta_projeto.identificacao_skill()
    gravar_propriedades(Path(saida), {**{k: v for k, v in props.items() if k != MARCA_LIMPO},
                                      "rima-skill-versao-etapa2": skill["versao"],
                                      "rima-skill-impressao-etapa2": skill["impressao"],
                                      MARCA_LIMPO: "limpo"})
    return conferir_docx(preparar_limpo(texto_limpo), Path(saida))


# --------------------------------------------------------------------------- #
# Autoteste embutido (fixtures em memoria; o caso do limpo usa o pandoc).
# --------------------------------------------------------------------------- #
def autoteste() -> int:
    todos = True

    def caso(nome, cond, det=""):
        nonlocal todos
        todos &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {nome}" + ("" if cond else f"  {det}"))

    # 4.2: quebra de linha manual dentro do dado-chave (funcao pura, sem pandoc)
    q = quebra_dado_chave('::: {custom-style="DadoChave"}\n2.722 ha\nÁrea afetada\n:::\n')
    caso("4.2 número e legenda com quebra de linha manual", "2.722 ha\\\nÁrea afetada" in q)
    # 4.1: lista dentro de box e contada e localizada
    c, l = contar_paragrafos_box('::: {custom-style="ImpactoResidual"}\nIntro.\n\n- a\n  cont.\n- b\n:::\n'
                                 '::: {custom-style="DadoChave"}\n24\nmunicípios\n:::\n')
    caso(f"4.1 lista dentro de box contada e localizada ({c}, {l})",
         c["ImpactoResidual"] == 3 and len(l) == 2 and c["DadoChave"] == 1)
    if not shutil.which("pandoc"):
        caso("o .docx limpo (precisa do pandoc no PATH)", False, "pandoc não encontrado")
        return 1
    import zipfile
    from converter_docx_texto import LACUNA, MARCA_LIMPO
    regua = "-" * 72
    limpo = ("# RIMA — Relatório de Impacto Ambiental\n\n## Projeto Exemplo {.capa-subtitulo}\n\n"
             "- **Empreendedor:** Empresa Exemplo S.A.\n\n" + regua + "\n\n## Página de identificação\n\n"
             "Dados.\n\n" + regua + "\n\n## Sumário\n\n- 1. Apresentação\n\n" + regua + "\n\n"
             "## 1. Apresentação\n\nTexto.\n\n::: {custom-style=\"DadoChave\"}\n2.722 hectares\\\nÁrea\n:::\n\n"
             f"| Meio | Impacto |\n|----|----|\n| Físico | {LACUNA} |\n\n"
             "Rótulo \\[IMPACTO IRREVERSÍVEL\\] no texto.\n")
    with tempfile.TemporaryDirectory() as td:
        saida = Path(td) / "RIMA-rascunho-limpo.docx"
        falhas = exportar_limpo(limpo, saida, {"rima-codigo-projeto": "abc"}, Path(td), tmpdir=Path(td))
        caso("limpo gerado, sem falha nas travas do .docx", saida.exists() and not falhas, falhas)
        from docx import Document
        d = Document(str(saida))
        txt = "\n".join([p.text for p in d.paragraphs] + [cl.text for t in d.tables for r in t.rows for cl in r.cells])
        estilos = [p.style.name for p in d.paragraphs]
        caso("sem página de instruções; capa em Title e Subtitle, sem o atributo",
             "PaginaInstrucoes" not in " ".join(estilos) and "Title" in estilos and "Subtitle" in estilos
             and "{.capa" not in txt and "Projeto Exemplo" in txt, estilos[:6])
        caso("lacuna volta vazia; rótulo como texto; sem sintaxe interna",
             LACUNA not in txt and "[IMPACTO IRREVERSÍVEL]" in txt and "custom-style" not in txt)
        props = ler_propriedades(saida)
        caso("identificação da entrada e a marca de limpo", props.get("rima-codigo-projeto") == "abc"
             and props.get(MARCA_LIMPO) == "limpo", props)
        ident = pasta_projeto.identificacao_skill()
        caso("o limpo leva a skill que fez a etapa 2 (13.4): versão e impressão digital de agora",
             props.get("rima-skill-versao-etapa2") == ident["versao"]
             and props.get("rima-skill-impressao-etapa2") == ident["impressao"], props)
        st = zipfile.ZipFile(saida).read("word/settings.xml").decode("utf-8")
        caso("somente leitura recomendado, primeiro elemento do settings.xml",
             re.search(r'<w:settings[^>]*><w:writeProtection w:recommended="1"/>', st) is not None, st[:400])
        caso("Word atual: compatibilityMode 15, antes de w:rsids",
             'w:name="compatibilityMode" w:uri="http://schemas.microsoft.com/office/word" w:val="15"' in st
             and st.index("<w:compat>") < st.index("<w:rsids"), st[-900:])
    print()
    print("AUTOTESTE: TODOS PASS" if todos else "AUTOTESTE: HA FALHAS")
    return 0 if todos else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--limpo", action="store_true",
                    help="o .docx limpo, do texto limpo da etapa 2 (trabalho/acabamento/texto-limpo.md)")
    ap.add_argument("--modelo", help="modelo .docx de referencia (sobrepoe o padrao)")
    ap.add_argument("--autoteste", action="store_true",
                    help="roda o autoteste e sai")
    args = ap.parse_args()

    if args.autoteste:
        sys.exit(autoteste())
    pp = pasta_projeto.abrir(args.pasta_projeto)

    if not shutil.which("pandoc"):
        sys.exit("pandoc nao encontrado no PATH. Instale-o: 'brew install pandoc', "
                 "'apt-get install pandoc' ou o binario do release em github.com/jgm/pandoc.")
    modelo = Path(args.modelo) if args.modelo else MODELO_PADRAO
    if not modelo.exists():
        sys.exit(f"Modelo de referencia nao encontrado: {modelo}\n"
                 "Gere-o: pandoc --print-default-data-file reference.docx > "
                 f"{modelo} && python construir_modelo_docx.py")

    if args.limpo:
        import json
        acab = pp.trabalho / "acabamento"
        tl = acab / "texto-limpo.md"
        if not tl.exists():
            sys.exit(f"Texto limpo nao encontrado: {pp.relativo(tl)} (rode antes o converter_docx_texto.py)")
        conv = json.loads((acab / "conversao.json").read_text(encoding="utf-8")) \
            if (acab / "conversao.json").exists() else {}
        saida = pp.raiz / "RIMA-rascunho-limpo.docx"
        falhas = exportar_limpo(tl.read_text(encoding="utf-8"), saida, conv.get("props", {}), acab,
                                modelo, pp.tmp)
        for e in falhas:
            print(f"FALHOU — {e}")
        if falhas:
            sys.exit(1)
        print(f"OK docx limpo: {pp.relativo(saida)} (identificação e marca de limpo; somente leitura recomendado)")
        return

    md = pp.rascunho_md
    if not md.exists():
        sys.exit(f"Arquivo nao encontrado: {md}")
    saida = pp.rascunho_docx
    texto = md.read_text(encoding="utf-8")
    titulo, subtitulo = titulo_e_subtitulo(texto)
    conteudo = '---\nlang: "pt-BR"\n---\n\n' + preparar_md(texto)
    n_instr = gerar_docx(conteudo, saida, modelo, pp.tmp, titulo, subtitulo)

    # identificacao invisivel (2.2): versao e impressao digital da skill (13.4), codigo do projeto,
    # SHA-256 do texto auditado, data
    import datetime
    import hashlib
    ident = pasta_projeto.identificacao_skill()
    if ident["aviso"]:
        print(ident["aviso"])
    props = {"rima-skill-versao": ident["versao"],
             "rima-skill-impressao": ident["impressao"],
             "rima-codigo-projeto": codigo_do_projeto(pp),
             "rima-sha256-texto-ia": hashlib.sha256(md.read_bytes()).hexdigest(),
             "rima-data-geracao": datetime.date.today().isoformat()}
    gravar_propriedades(saida, props)

    erros = conferir_docx(texto, saida)
    if erros:
        for e in erros:
            print(f"FALHOU — {e}")
        sys.exit(1)
    print(f"OK docx: {pp.relativo(saida)} — página de instruções ({n_instr} parágrafos), "
          f"identificação nas propriedades (versão {props['rima-skill-versao']})")
    print("    LEMBRETE: rascunho — exige revisao e aprovacao de profissional habilitado (ART).")


if __name__ == "__main__":
    main()
