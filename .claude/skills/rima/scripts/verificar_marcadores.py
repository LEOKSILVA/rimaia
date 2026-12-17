#!/usr/bin/env python3
"""Confere, caso a caso, quais marcadores SOMEM e quais FICAM nos documentos publicos.

A limpeza e UMA so, pela estrutura (decisoes-arquitetura 7.2): o conversor da etapa 2
(`converter_docx_texto.py`) tira do `.docx` os elementos com o estilo de cada marcacao e as
marcacoes redigitadas; do texto limpo saem os dois destinos publicos:
  - cartilha   : o HTML de acabamento (`exportar_cartilha.py`), conferido pelo texto que o leitor ve;
  - docx_limpo : o `.docx` limpo, a ponte (2.3), conferido pelo texto dele.

O risco que este script existe para pegar: um marcador que DEVERIA sumir e acaba aparecendo no
documento publico -- ou o contrario, um rotulo editorial que DEVE ficar e e engolido pela limpeza.

Como funciona (7.1, teste de "some" pelo caminho REAL, onda de forma):
  1. TABELA DECLARATIVA (no topo do arquivo): cada marcador com um EXEMPLO literal e o veredito
     SOME/FICA por destino;
  2. um texto de exemplo, no formato do texto montado da etapa 1, leva cada marcador em prosa e
     em celula de tabela (e a legenda de figura colada no Word); ele vira `.docx` pelo mesmo
     caminho da etapa 1 (`exportar_docx.py`), passa pelo conversor e pela cartilha, e o texto que
     sai e conferido. Cada caso confere TAMBEM uma ancora (o texto ao redor), para que "sumiu"
     nunca seja obtido as custas do texto vizinho;
  3. varredura opcional (--rima-dir): procura nos .md qualquer colchete `[ALGO...]` (com os
     colchetes BALANCEADOS, scripts/marcacoes.py) que nao case com nenhuma entrada da tabela;
  4. `--docx <RIMA-rascunho.docx>`: a forma identificada nasce, com o estilo certo, no `.docx`
     auditavel (etapa 1).

Sai com codigo 1 se algum caso divergir do declarado ou se houver marcador nao declarado no RIMA.

Uso:
    python verificar_marcadores.py
    python verificar_marcadores.py --rima-dir projetos/<caso>/trabalho/rima
    python verificar_marcadores.py --docx projetos/<caso>/RIMA-rascunho.docx
"""
import argparse
import html as htmllib
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True   # nada gravado fora da pasta do projeto (2.9)

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))

import marcacoes          # noqa: E402  (colchetes balanceados; tipos e estilos)

SOME = "SOME"
FICA = "FICA"
DESTINOS = ("cartilha", "docx_limpo")

FIG_LEGENDA = "Vista da mata da ADA"
FIG_CREDITO = "Fonte: EIA Vol I-A, FOTO 5.2.4, p. 456"


# ===========================================================================
# TABELA DECLARATIVA  marcador -> some | fica
# ---------------------------------------------------------------------------
# chaves de cada entrada:
#   nome, descricao, exemplo  -- identificacao e o exemplo LITERAL do marcador
#   veredito                  -- {destino: SOME|FICA}
#   cenario                   -- "texto" (prosa e tabela), "figura" (legenda colada no Word)
#                                ou "pagina" (a pagina de instrucoes inteira)
#   sonda                     -- o que se procura na saida, quando nao e o proprio exemplo
#   tipo, estilo              -- reconhecimento na varredura e no .docx auditavel
# ===========================================================================

TABELA = [
    {
        "nome": "citacao_pagina",
        "descricao": "citação de página",
        "exemplo": "[EIA Vol V-A p. 130]",
        "veredito": {"cartilha": SOME, "docx_limpo": SOME},
        "tipo": "citacao", "estilo": "CitacaoEIA",
        "nota": "",
    },
    {
        "nome": "pendencia",
        "descricao": "pendência",
        "exemplo": "[PENDÊNCIA: dado não localizado]",
        "veredito": {"cartilha": SOME, "docx_limpo": SOME},
        "tipo": "pendencia", "estilo": "Pendencia",
        "nota": "",
    },
    {
        "nome": "pendencia_com_citacao",
        "descricao": "pendência com citação dentro",
        "exemplo": "[PENDÊNCIA: dado de mão de obra [EIA Vol I-A p. 5] não localizado]",
        "sonda": "não localizado",
        "veredito": {"cartilha": SOME, "docx_limpo": SOME},
        "tipo": "pendencia", "estilo": "Pendencia",
        "nota": "decisão 7.3 (b): o fim da pendência não pode sobrar depois da citação de dentro",
    },
    {
        "nome": "sugestao_imagem",
        "descricao": "sugestão de tipo de imagem",
        "exemplo": "[SUGESTÃO DE IMAGEM: um mapa mostrando a cava e as comunidades vizinhas]",
        "veredito": {"cartilha": SOME, "docx_limpo": SOME},
        "tipo": "sugestao_imagem", "estilo": "SugestaoImagem",
        "nota": "decisão 6.1/7.1; sem citação e sem colchete dentro",
    },
    {
        "nome": "aviso_mapa_localizacao",
        "descricao": "aviso de mapa obrigatório (3.1)",
        "exemplo": marcacoes.AVISO_LOCALIZACAO,
        "veredito": {"cartilha": SOME, "docx_limpo": SOME},
        "tipo": "aviso_mapa", "estilo": "AvisoMapaObrigatorio",
        "nota": "decisão 6.4 (complemento de 13/10: some na limpeza)",
    },
    {
        "nome": "aviso_mapa_areas",
        "descricao": "aviso de mapa obrigatório (Seção 4)",
        "exemplo": marcacoes.AVISO_AREAS,
        "veredito": {"cartilha": SOME, "docx_limpo": SOME},
        "tipo": "aviso_mapa", "estilo": "AvisoMapaObrigatorio",
        "nota": "idem",
    },
    {
        "nome": "pagina_instrucoes",
        "descricao": "página de instruções do .docx",
        "exemplo": "(estilo de parágrafo PaginaInstrucoes)",
        "sonda": "Como usar este documento",
        "cenario": "pagina",
        "veredito": {"cartilha": SOME, "docx_limpo": SOME},
        "tipo": None, "estilo": "PaginaInstrucoes",
        "nota": "decisão 4.5: só existe no .docx; a limpeza a reconhece pelo estilo",
    },
    {
        "nome": "rotulo_impacto_prosa",
        "descricao": "rótulo de impacto residual em prosa",
        "exemplo": "[IMPACTO IRREVERSÍVEL]",
        "veredito": {"cartilha": FICA, "docx_limpo": FICA},
        "tipo": "rotulo_irreversivel", "estilo": "RotuloIrreversivel",
        "nota": "padrão = literal declarado: variantes (ex.: [IMPACTO REVERSÍVEL]) caem na "
                "varredura como NÃO DECLARADAS, de propósito",
    },
    {
        "nome": "rotulo_impacto_tabela",
        "descricao": "rótulo de impacto residual em tabela",
        "exemplo": "[IRREVERSÍVEL]",
        "veredito": {"cartilha": FICA, "docx_limpo": FICA},
        "tipo": "rotulo_celula", "estilo": None,
        "nota": "idem: padrão = literal declarado",
    },
    {
        "nome": "nao_aplicavel",
        "descricao": "valor de não-aplicabilidade",
        "exemplo": "não se aplica",
        "veredito": {"cartilha": FICA, "docx_limpo": FICA},
        "tipo": None,
        "nota": "não é token [..]; fora da varredura",
    },
    {
        "nome": "legenda_descritiva",
        "descricao": "legenda descritiva de figura",
        "exemplo": FIG_LEGENDA,
        "cenario": "figura",
        "veredito": {"cartilha": FICA, "docx_limpo": FICA},
        "tipo": None,
        "nota": "a legenda que o engenheiro cola no Word, logo abaixo da imagem",
    },
    {
        "nome": "credito_fonte_figura",
        "descricao": "crédito de fonte da figura",
        "exemplo": FIG_CREDITO,
        "sonda": "Fonte: EIA",
        "cenario": "figura",
        "veredito": {"cartilha": SOME, "docx_limpo": SOME},
        "tipo": None,
        "nota": "decisão 7.1, complemento de 21/10: some também no .docx limpo (é a ponte para "
                "o HTML); o crédito fica no RIMA-rascunho.docx e na pasta de imagens",
    },
]


# ===========================================================================
# o caminho real: texto de exemplo -> .docx (etapa 1) -> conversor -> cartilha e limpo
# ===========================================================================

def _ancora(k, contexto):
    return f"Âncora {contexto} {k}"


def montar_exemplo():
    """O texto de exemplo (formato do texto montado da etapa 1) com cada marcador em prosa e em
    celula de tabela."""
    paras, linhas = [], []
    for k, ent in enumerate(TABELA):
        if ent.get("cenario", "texto") != "texto":
            continue
        paras.append(f"{_ancora(k, 'prosa')}: a supressão atinge cerca de 10 hectares "
                     f"{ent['exemplo']} e a compensação está prevista.")
        linhas.append(f"| {_ancora(k, 'tabela')} | {ent['exemplo']} | Vol V-A |")
    return ("# RIMA — Relatório de Impacto Ambiental\n## Projeto Teste\n\n"
            "- **Empreendedor:** Empresa Teste\n\n---\n\n## Página de identificação\n\nDados.\n\n---\n\n"
            "## Sumário\n\n- 1. Apresentação\n\n---\n\n## 1. Apresentação\n\n"
            + "\n\n".join(paras) + "\n\nParágrafo que recebe a figura.\n\n"
            + "| Impacto | Classificação | Volume |\n|---|---|---|\n" + "\n".join(linhas) + "\n")


def _texto_do_html(h):
    h = re.sub(r"(?s)<head>.*?</head>", "", h)
    h = re.sub(r"(?s)<nav.*?</nav>", "", h)
    return htmllib.unescape(re.sub(r"<[^>]+>", " ", h))


def saidas_reais():
    """{destino: texto} pelo caminho real. O .docx limpo vem do texto limpo, como na etapa 2."""
    import converter_docx_texto as conv
    import exportar_cartilha
    import pasta_projeto
    from docx import Document
    from docx.shared import Cm
    from PIL import Image
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        raiz = td / "proj"
        trab = raiz / "trabalho" / "acabamento"
        trab.mkdir(parents=True)
        docx = td / "exemplo.docx"
        conv._exportar_fixture(montar_exemplo(), docx)
        d = Document(str(docx))
        alvo = next(p for p in d.paragraphs if p.text.startswith("Parágrafo que recebe a figura"))
        img = td / "foto.png"
        Image.new("RGB", (60, 40), (40, 90, 50)).save(img)
        p_img = alvo.insert_paragraph_before("")
        alvo._p.addnext(p_img._p)
        p_img.add_run().add_picture(str(img), width=Cm(4))
        p_leg = alvo.insert_paragraph_before(f"Legenda: {FIG_LEGENDA} {FIG_CREDITO}")
        p_img._p.addnext(p_leg._p)
        d.save(str(docx))
        res = conv.preparar(docx, trab)
        (trab / "texto-limpo.md").write_text(res["md"], encoding="utf-8")
        import json
        (trab / "conversao.json").write_text(json.dumps({"props": {}}), encoding="utf-8")
        r = exportar_cartilha.construir(pasta_projeto.PastaProjeto(raiz))
        cartilha = _texto_do_html(r["saida"].read_text(encoding="utf-8"))
        limpo = saida_docx_limpo(raiz, res["md"])
    return {"cartilha": cartilha, "docx_limpo": limpo}


def saida_docx_limpo(raiz, md):
    """Texto do .docx limpo gerado do texto limpo (exportar_docx.py, modo limpo)."""
    import exportar_docx
    from docx import Document
    destino = raiz / "RIMA-rascunho-limpo.docx"
    exportar_docx.exportar_limpo(md, destino, {}, raiz / "trabalho" / "acabamento")
    d = Document(str(destino))
    partes = [p.text for p in d.paragraphs]
    partes += [c.text for t in d.tables for row in t.rows for c in row.cells]
    return "\n".join(partes)


def conferir_tabela():
    saidas = saidas_reais()
    casos = []
    for k, ent in enumerate(TABELA):
        cen = ent.get("cenario", "texto")
        alvo = ent.get("sonda", ent["exemplo"])
        for destino in DESTINOS:
            saida = saidas[destino]
            norm = re.sub(r"\s+", " ", saida)
            contextos = {"texto": [("prosa", _ancora(k, "prosa")), ("tabela", _ancora(k, "tabela"))],
                         "figura": [("figura", "Parágrafo que recebe a figura")],
                         "pagina": [("página", "Parágrafo que recebe a figura")]}[cen]
            for contexto, ancora in contextos:
                if cen == "texto":
                    trecho = norm.split(ancora, 1)[1][:160] if ancora in norm else ""
                else:
                    trecho = norm
                presente = alvo in trecho
                esperado = ent["veredito"][destino]
                ok = (not presente) if esperado == SOME else presente
                anc_ok = ancora in norm
                obtido = (f"{alvo!r} " + ("AINDA PRESENTE" if presente and esperado == SOME else
                                          "presente" if presente else
                                          "FOI REMOVIDO" if esperado == FICA else "ausente")
                          + f'; âncora ' + ("preservada" if anc_ok else "PERDIDA"))
                casos.append({"ent": ent, "contexto": contexto, "destino": destino,
                              "esperado": esperado, "obtido": obtido, "ok": ok and anc_ok,
                              "alvo": alvo, "entrada": ent["exemplo"], "saida": trecho[:200]})
    return casos


# ===========================================================================
# etapa 2 -- varredura de marcadores NAO DECLARADOS
# ===========================================================================

# elipse de citacao: "[...]", "[…]", "[. . .]" -- omissao em citacao literal
ELIPSE = re.compile(r"\[\s*(?:\.\s*\.\s*\.|…)\s*\]")


def _norm(tok):
    return re.sub(r"\s+", " ", tok).strip()


def _forma(tok):
    """Forma normalizada p/ agrupar: espacos colapsados e digitos -> N."""
    return re.sub(r"\d+", "N", _norm(tok))


TIPO_PARA_NOME = {}
for _e in TABELA:
    if _e.get("tipo"):
        TIPO_PARA_NOME.setdefault(_e["tipo"], _e["nome"])


def classificar(tok):
    """Nome da entrada da tabela que reconhece a marcacao, ou None."""
    tipo = marcacoes.classificar(_norm(tok)[1:-1])
    return TIPO_PARA_NOME.get(tipo)


def varrer(rima_dir):
    """Retorna (achados, resumo) ou (None, motivo) quando a etapa e pulada."""
    d = Path(rima_dir)
    if not d.is_dir():
        return None, f"diretório não existe: {d}"
    arquivos = sorted(d.rglob("*.md"))
    if not arquivos:
        return None, f"nenhum .md em {d}"
    achados = []       # (forma, nome_ou_None, arquivo, linha, literal)
    ignorados = {"link_markdown": 0, "vazio": 0, "elipse_citacao": 0}
    for arq in arquivos:
        texto = arq.read_text(encoding="utf-8")
        for ini, fim in marcacoes.colchetes(texto):
            tok = texto[ini:fim]
            if texto[fim:fim + 1] in ("(", "{"):     # link markdown / span ja identificado
                ignorados["link_markdown"] += 1
                continue
            if not tok[1:-1].strip():
                ignorados["vazio"] += 1
                continue
            if ELIPSE.fullmatch(tok):
                # omissao dentro de citacao literal do EIA: uso editorial, nao marcador
                ignorados["elipse_citacao"] += 1
                continue
            linha = texto.count("\n", 0, ini) + 1
            achados.append((_forma(tok), classificar(tok), arq, linha, _norm(tok)))
    return achados, {"arquivos": len(arquivos), "ignorados": ignorados}


# ===========================================================================
# etapa 1 do GERAR -- a forma identificada nasce no .docx auditavel (7.1, 19/10)
# ===========================================================================

def conferir_docx(caminho):
    """Para cada linha da tabela com estilo: o estilo existe no .docx e o texto que leva o
    estilo e uma marcacao daquele tipo; e nenhuma marcacao declarada ficou sem estilo.
    Devolve (linhas_do_relatorio, falhas)."""
    from docx import Document
    from docx.oxml.ns import qn
    doc = Document(str(caminho))
    estilos = {s.name for s in doc.styles}
    nome_do_id = {s.style_id: s.name for s in doc.styles}

    def estilo_run(r):
        rpr = r._r.rPr
        st = rpr.find(qn("w:rStyle")) if rpr is not None else None
        return nome_do_id.get(st.get(qn("w:val")), "") if st is not None else ""
    falhas, linhas = [], []
    por_estilo = {}
    sem_estilo = []
    for par in doc.paragraphs:
        pst = par._p.pPr.find(qn("w:pStyle")) if par._p.pPr is not None else None
        pnome = nome_do_id.get(pst.get(qn("w:val")), "") if pst is not None else ""
        if pnome in ("PaginaInstrucoes", "PaginaInstrucoesTitulo"):
            por_estilo.setdefault("PaginaInstrucoes", []).append(par.text)
            continue
        texto_por_estilo = {}
        for run in par.runs:
            nome = estilo_run(run)
            if nome in marcacoes.ESTILOS_DE_MARCACAO:
                por_estilo.setdefault(nome, []).append(run.text)
                texto_por_estilo[nome] = texto_por_estilo.get(nome, "") + run.text
        def _sem_espaco(s):
            return re.sub(r"[\s ]+", "", s)
        for ini, fim, tipo, conteudo in marcacoes.marcacoes(par.text):
            est = marcacoes.ESTILO.get(tipo)
            if est:
                # o texto da marcacao, sem as marcacoes de DENTRO (a citacao dentro da
                # pendencia leva o estilo dela), tem de estar coberto por runs do estilo do tipo
                proprio = par.text[ini:fim]
                for i2, f2, _t2, _c2 in marcacoes.marcacoes(conteudo):
                    proprio = proprio.replace(conteudo[i2:f2], "")
                coberto = texto_por_estilo.get(est, "")
                if _sem_espaco(proprio) not in _sem_espaco(coberto):
                    sem_estilo.append((tipo, par.text[ini:fim][:70]))
    for ent in TABELA:
        est = ent.get("estilo")
        if not est:
            continue
        existe = est in estilos
        n = len(por_estilo.get(est, []))
        ok = existe
        linhas.append(f"   [{'OK ' if ok else ' X '}] {ent['nome']:<22} estilo {est:<22} "
                      f"{'no modelo' if existe else 'AUSENTE do .docx'}; {n} trecho(s) com o estilo")
        if not ok:
            falhas.append(f"{ent['nome']}: estilo {est} ausente do .docx")
    for tipo, txt in sem_estilo:
        falhas.append(f"marcação {tipo} sem o estilo do tipo: {txt!r}")
    if sem_estilo:
        linhas.append(f"   [ X ] {len(sem_estilo)} marcação(ões) sem o estilo do tipo")
    return linhas, falhas


# ===========================================================================
# relatorio
# ===========================================================================

def _corta(s, n):
    return s if len(s) <= n else s[:n - 1] + "…"


def imprimir_tabela_declarada():
    print("# 1. TABELA DECLARADA  (marcador -> some | fica, por destino)")
    print()
    print("   {:<22} {:<48} {:^9} {:^11}".format("nome", "exemplo", "cartilha", "docx_limpo"))
    print("   " + "-" * 22 + " " + "-" * 48 + " " + "-" * 9 + " " + "-" * 11)
    notas = []
    for ent in TABELA:
        marca = ""
        if ent["nota"]:
            notas.append((ent["nome"], ent["nota"]))
            marca = " *"
        print("   {:<22} {:<48} {:^9} {:^11}{}".format(
            _corta(ent["nome"], 22), _corta(ent["exemplo"], 48),
            ent["veredito"]["cartilha"], ent["veredito"]["docx_limpo"], marca))
    if notas:
        print()
        for nome, nota in notas:
            print(f"   * {nome}: {nota}")
    print()


def imprimir_casos(casos):
    total = len(casos)
    falhas = [c for c in casos if not c["ok"]]
    print(f"# 2. CASOS TESTADOS  ({total} casos)")
    print("   contextos: prosa / tabela = marcador no texto; figura = legenda colada no Word, logo "
          "abaixo da imagem; página = a página de instruções")
    print("   caminho real: texto de exemplo -> .docx (exportar_docx) -> conversor -> cartilha e limpo")
    print()
    for c in casos:
        print("   [{}] {:<22} | {:<8} | {:<10} | declarado {} -> {}".format(
            "OK " if c["ok"] else " X ", c["ent"]["nome"], c["contexto"],
            c["destino"], c["esperado"], c["obtido"]))
    print()
    print(f"   passaram: {total - len(falhas)}/{total}"
          + (f"   FALHARAM: {len(falhas)}" if falhas else ""))
    if falhas:
        print()
        print("   --- divergências (declarado x observado) ---")
        for c in falhas:
            print(f"   * {c['ent']['nome']} ({c['ent']['descricao']}) | contexto "
                  f"{c['contexto']} | faxina {c['destino']}")
            print(f"       declarado : {c['esperado']}  (alvo procurado: {c['alvo']!r})")
            print(f"       observado : {c['obtido']}")
            print(f"       entrada   : {_corta(_norm(c['entrada']), 110)}")
            print(f"       saída     : {_corta(_norm(c['saida']), 110)}")
    print()
    return falhas


def imprimir_varredura(achados, resumo, rima_dir):
    print(f"# 3. VARREDURA DE MARCADORES NÃO DECLARADOS  ({rima_dir})")
    print()
    if achados is None:
        print(f"   PULADA — {resumo}")
        print()
        return []
    ign = resumo["ignorados"]
    print(f"   {resumo['arquivos']} arquivo(s) .md; {len(achados)} token(s) [..] considerado(s); "
          f"{ign['link_markdown']} link(s) markdown e {ign['vazio']} token(s) vazio(s) ignorados")
    print()

    por_classe = {}
    for forma, nome, arq, linha, literal in achados:
        por_classe.setdefault(nome, []).append((forma, arq, linha, literal))

    declarados = {k: v for k, v in por_classe.items() if k is not None}
    print("   classificados:")
    if not declarados:
        print("      (nenhum)")
    for ent in TABELA:
        itens = declarados.get(ent["nome"])
        if not itens:
            continue
        formas = sorted({i[0] for i in itens})
        print("      {:>5}x  {:<22} cartilha={}  docx_limpo={}  ({} forma(s) distinta(s))".format(
            len(itens), ent["nome"], ent["veredito"]["cartilha"],
            ent["veredito"]["docx_limpo"], len(formas)))
        print(f"             ex.: {_corta(itens[0][3], 88)}")

    nao_decl = por_classe.get(None, [])
    print()
    if not nao_decl:
        print("   NÃO DECLARADOS: nenhum")
        print()
        return []
    formas = {}
    for forma, arq, linha, literal in nao_decl:
        formas.setdefault(forma, []).append((arq, linha, literal))
    print(f"   NÃO DECLARADOS: {len(nao_decl)} token(s), {len(formas)} forma(s) distinta(s) —")
    print("   declare cada um na TABELA (com veredito SOME/FICA por destino) ou corrija o texto:")
    for forma, ocorr in sorted(formas.items(), key=lambda kv: -len(kv[1])):
        arq, linha, literal = ocorr[0]
        print(f"      {len(ocorr):>5}x  {_corta(literal, 84)}")
        print(f"             1a ocorrência: {arq}:{linha}")
    print()
    return nao_decl


# ===========================================================================
def main():
    ap = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--docx", default=None,
                    help="RIMA-rascunho.docx: confere que cada marcacao nasce com o estilo do "
                         "tipo (etapa 1 do GERAR)")
    ap.add_argument("--rima-dir", default=None,
                    help="diretório com os .md do RIMA (ex.: trabalho/rima) para a varredura "
                         "de marcadores não declarados; se não existir, a etapa é pulada")
    args = ap.parse_args()

    print("=" * 78)
    print("verificar_marcadores.py — tabela declarativa `marcador -> some | fica`")
    print("limpeza conferida pelo caminho real: converter_docx_texto -> exportar_cartilha | limpo")
    print("=" * 78)
    print()

    imprimir_tabela_declarada()
    casos = conferir_tabela()
    falhas = imprimir_casos(casos)

    if args.rima_dir is None:
        print("# 3. VARREDURA DE MARCADORES NÃO DECLARADOS")
        print()
        print("   PULADA — informe --rima-dir (ex.: --rima-dir trabalho/rima)")
        print()
        nao_decl = []
    else:
        achados, resumo = varrer(args.rima_dir)
        nao_decl = imprimir_varredura(achados, resumo, args.rima_dir)

    falhas_docx = []
    if args.docx:
        print(f"# 4. FORMA IDENTIFICADA NO .docx AUDITÁVEL  ({args.docx})")
        print()
        linhas, falhas_docx = conferir_docx(args.docx)
        for ln in linhas:
            print(ln)
        for f in falhas_docx:
            print(f"   * {f}")
        print()

    print("=" * 78)
    if falhas or nao_decl or falhas_docx:
        partes = []
        if falhas:
            partes.append(f"{len(falhas)} caso(s) divergente(s) da tabela")
        if nao_decl:
            partes.append(f"{len(nao_decl)} marcador(es) não declarado(s) no RIMA")
        if falhas_docx:
            partes.append(f"{len(falhas_docx)} falha(s) na forma identificada do .docx")
        print("# RESULTADO: FALHOU — " + "; ".join(partes))
        print("=" * 78)
        return 1
    print("# RESULTADO: OK — todas as faxinas batem com a tabela declarada")
    print("=" * 78)
    return 0


if __name__ == "__main__":
    sys.exit(main())
