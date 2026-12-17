#!/usr/bin/env python3
"""Bootstrap do ARTEFATO GOVERNADO assets/modelo-referencia.docx (roda UMA VEZ).

A identidade visual do .docx (fontes, hierarquia de titulos, estilos de caractere
dos marcadores de rastreabilidade e rodape) vive NO MODELO, nao em codigo. Depois
de gerado, o modelo e editado no Word para mudar o visual — o exportar_docx.py
nunca precisa mudar.

Passo 1 (feito fora daqui):
    pandoc --print-default-data-file reference.docx > assets/modelo-referencia.docx
Passo 2 (este script): ajusta estilos e cria os estilos de caractere + rodape.

Uso:
    python construir_modelo_docx.py [assets/modelo-referencia.docx]
Dependencia: python-docx
"""
import sys
from pathlib import Path

from docx import Document
from docx.shared import Pt, RGBColor, Inches, Emu
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_TAB_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

if len(sys.argv) > 1 and sys.argv[1] in ("-h", "--help"):
    print(__doc__)
    sys.exit(0)

ALVO = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    Path(__file__).resolve().parent.parent / "assets" / "modelo-referencia.docx"

SERIF = "Cambria"
# Estilos das marcacoes (decisao 7.2, nomes aprovados em 19/10). Sugestao de imagem, aviso de
# mapa e rotulo NAO tem desenho proprio (design 5.1): so o nome identifica o tipo.
ESTILOS_MARCACAO = {
    "CitacaoEIA": dict(cor=(0x70, 0x70, 0x70), tam=9),
    "Pendencia": dict(cor=(0xC0, 0x00, 0x00), bold=True),
    "SugestaoImagem": {},
    "AvisoMapaObrigatorio": {},
    "RotuloIrreversivel": {},
}
ESTILOS_QUE_SAIRAM = ("MarcadorEIA", "MarcadorPendencia", "MarcadorFigura")
# pagina de instrucoes (4.5; design 5.1): estilo proprio com a aparencia do Normal — a limpeza
# da etapa 2 a reconhece por ele
ESTILOS_INSTRUCOES = ("PaginaInstrucoes", "PaginaInstrucoesTitulo")


def set_style_font(style, nome=None, tam=None, cor=None, bold=None, italic=None):
    f = style.font
    if nome:
        f.name = nome
    if tam is not None:
        f.size = Pt(tam)
    if cor is not None:
        f.color.rgb = RGBColor(*cor)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic


def ensure_char_style(doc, nome, cor=None, bold=None, italic=None, tam=None):
    styles = doc.styles
    try:
        st = styles[nome]
    except KeyError:
        st = styles.add_style(nome, WD_STYLE_TYPE.CHARACTER)
    set_style_font(st, cor=cor, bold=bold, italic=italic, tam=tam)
    return st


def ensure_par_style(doc, nome, bold=None):
    styles = doc.styles
    try:
        st = styles[nome]
    except KeyError:
        st = styles.add_style(nome, WD_STYLE_TYPE.PARAGRAPH)
    st.base_style = styles["Normal"]
    set_style_font(st, bold=bold)
    return st


def remover_estilo(doc, nome):
    for st in doc.styles:
        if st.name == nome:
            st.element.getparent().remove(st.element)
            return True
    return False


def page_field(paragraph):
    run = paragraph.add_run()
    for tipo, txt in (("begin", None), (None, "PAGE"), ("end", None)):
        if tipo:
            fld = OxmlElement("w:fldChar"); fld.set(qn("w:fldCharType"), tipo)
            run._r.append(fld)
        else:
            it = OxmlElement("w:instrText"); it.set(qn("xml:space"), "preserve"); it.text = txt
            run._r.append(it)


def main():
    if not ALVO.exists():
        sys.exit(f"Modelo base nao encontrado: {ALVO}\n"
                 "Rode antes: pandoc --print-default-data-file reference.docx > "
                 f"{ALVO}")
    doc = Document(str(ALVO))

    # corpo: serifada, 11pt, espacamento 1,15
    normal = doc.styles["Normal"]
    set_style_font(normal, nome=SERIF, tam=11, cor=(0x22, 0x22, 0x22))
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(6)

    # hierarquia de titulos (cores sobrias, espaco antes/depois). Chaveada por
    # style_id, NAO por nome localizado: o lookup por nome ("Heading 1") depende da
    # localizacao/versao do pandoc e ja mudou de comportamento entre 3.1.3 e 3.9. O
    # style_id ("Heading1") e estavel. Estilo ausente vira AVISO, nao silencio — a
    # migracao 8->10 acrescentou H4 (subsecoes 3.x/6.x/9.x da v0.5).
    byid = {s.style_id: s for s in doc.styles}
    niveis = {
        "Heading1": (16, (0x1F, 0x38, 0x64), 14, 6),
        "Heading2": (13, (0x2E, 0x54, 0x96), 12, 4),
        "Heading3": (11.5, (0x44, 0x54, 0x6A), 10, 3),
        "Heading4": (11, (0x44, 0x54, 0x6A), 8, 2),
        "Title": (26, (0x1F, 0x38, 0x64), 0, 6),
        "Subtitle": (15, (0x44, 0x54, 0x6A), 0, 12),
    }
    faltando = []
    for sid, (tam, cor, antes, depois) in niveis.items():
        st = byid.get(sid)
        if st is None:
            faltando.append(sid)
            continue
        cabecalho = sid.startswith("Heading")
        set_style_font(st, nome=SERIF, tam=tam, cor=cor, bold=cabecalho, italic=False)
        st.paragraph_format.space_before = Pt(antes)
        st.paragraph_format.space_after = Pt(depois)
        if cabecalho:
            st.paragraph_format.keep_with_next = True
    if faltando:
        print(f"AVISO: estilos ausentes no modelo base do pandoc: {faltando} — os "
              "elementos correspondentes NAO foram estilizados (confira a versao do pandoc).")

    # estilos de caractere das marcacoes (7.2) e de paragrafo da pagina de instrucoes (4.5)
    for nome, fmt in ESTILOS_MARCACAO.items():
        ensure_char_style(doc, nome, **fmt)
    for nome in ESTILOS_QUE_SAIRAM:
        remover_estilo(doc, nome)
    ensure_par_style(doc, "PaginaInstrucoes")
    ensure_par_style(doc, "PaginaInstrucoesTitulo", bold=True)

    # rodape: so "Pagina N" a direita. O aviso de rascunho do rodape saiu (6.6, 19/10):
    # o unico aviso do .docx e a frase fixa da capa, que so o engenheiro apaga.
    for section in doc.sections:
        section.footer.is_linked_to_previous = False
        p = section.footer.paragraphs[0] if section.footer.paragraphs else section.footer.add_paragraph()
        p.text = ""
        # tab stop a direita na largura util (com fallback se a secao nao define dimensoes)
        pw = section.page_width or Inches(8.5)
        lm = section.left_margin or Inches(1)
        rm = section.right_margin or Inches(1)
        largura = Emu(int(pw) - int(lm) - int(rm))
        p.paragraph_format.tab_stops.add_tab_stop(largura, WD_TAB_ALIGNMENT.RIGHT)
        rt = p.add_run("\tPágina "); rt.font.size = Pt(8); rt.font.color.rgb = RGBColor(0x80, 0x80, 0x80)
        page_field(p)

    # updateFields: o --toc do pandoc gera um sumario ESTATICO (numeros de pagina so
    # aparecem depois de F9/atualizar campos). Marcado no modelo, o Word reatualiza os
    # campos ao abrir o documento. Vive no modelo — sobrevive ao pandoc 3.9.
    settings = doc.settings.element
    if settings.find(qn('w:updateFields')) is None:
        uf = OxmlElement('w:updateFields')
        uf.set(qn('w:val'), 'true')
        settings.insert(0, uf)

    doc.save(str(ALVO))
    estilos = [s.name for s in doc.styles]
    ok = all(m in estilos for m in list(ESTILOS_MARCACAO) + list(ESTILOS_INSTRUCOES)) and \
        not any(m in estilos for m in ESTILOS_QUE_SAIRAM)
    tem_uf = doc.settings.element.find(qn('w:updateFields')) is not None
    print(f"OK modelo: {ALVO}")
    print(f"    estilos de marcador presentes: {ok} | updateFields (auto-atualiza sumario): {tem_uf}")
    print(f"    corpo={SERIF} 11pt/1.15 | Heading 1-4 + Title/Subtitle estilizados | rodape so com n. de pagina")


if __name__ == "__main__":
    main()
