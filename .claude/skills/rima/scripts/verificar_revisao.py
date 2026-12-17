#!/usr/bin/env python3
"""Fase 4 do fluxo EIA->RIMA: diff-gate mecanico do revisor de portugues.

O revisor de PT edita os .md de secao corrigindo SO ortografia/pontuacao/regencia/
concordancia (forma-linguagem — regra de re-auditoria de alteracao de conteudo, no CONVENCOES.md). Este script compara o
arquivo ANTES e DEPOIS da revisao e ABORTA (exit 1) se a revisao tocou em qualquer
coisa de CONTEUDO (fatos, numeros, citacoes, marcadores, classificacao de impacto,
hipoteses/modalizadores, nomes cientificos).

O gate e POSICIONAL por UNIDADE ESTRUTURAL (nao por documento inteiro — um conjunto
global e cego a posicao e nao pegaria uma citacao MOVIDA de um paragrafo para outro).
Unidades: paragrafo, linha de tabela markdown (| ... |), item de lista (-/*/1.).

Regras:
  1. o NUMERO de unidades estruturais nao pode mudar (fundir/remover unidade = ABORTA);
  2. para CADA unidade (comparada por indice posicional), o multiconjunto de cada
     classe de conteudo tem de ser identico antes/depois (citacoes, marcadores, ` · fig`,
     numeros+unidades, datas, coordenadas, nomes cientificos, vocabulario de
     classificacao de impacto, modalizadores). Divergiu -> ABORTA, listando unidade e diff;
  3. passou -> imprime "OK: revisao preserva conteudo (N unidades conferidas)".

Uso:
    python verificar_revisao.py <antes.md> <depois.md>
    python verificar_revisao.py --autoteste

NAO julga estilo: acentuacao, virgula, crase e regencia podem mudar a vontade desde que
nenhuma classe de conteudo mude dentro de cada unidade. Vocabulario de classificacao e
modalizadores sao normalizados por lema, de modo que concordancia de genero/numero
legitima (negativo->negativos, previsto->prevista) NAO dispara o gate, mas a troca de
sentido (negativo->positivo, remocao do ~) dispara.
"""
import argparse
import re
import sys
import unicodedata
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import marcacoes  # noqa: E402  (colchetes balanceados; fonte unica das marcacoes)


def _fold(s):
    """Remove diacriticos (mantendo caixa). 'irreversível' -> 'irreversivel'. Usado so
    para casar vocabulario de classificacao / modalizadores, de modo que a correcao de
    acentuacao — o trabalho legitimo do revisor — nao dispare o gate."""
    return ''.join(c for c in unicodedata.normalize('NFKD', s)
                   if not unicodedata.combining(c))

# --------------------------------------------------------------------------- #
# Marcadores de processo (mascarados antes de extrair as demais classes, para que
# numeros de pagina / IDs de figura dentro deles nao poluam a classe 'numeros').
# As marcacoes vem do marcacoes.marcacoes(), com os colchetes BALANCEADOS (a pendencia com
# citacao dentro e uma marcacao so); o [FIGURA SUGERIDA] da leva 1 continua congelado, so para o
# texto antigo (RE_FIGURA, usado em mascarar()).
# --------------------------------------------------------------------------- #
RE_FIGURA = re.compile(r'\[FIGURA SUGERIDA\b[^\]]*\]')
RE_PENDENCIA = re.compile(r'\[PEND[EÊ]NCIA\b[^\]]*\]')
RE_EIA = re.compile(r'\[EIA\b[^\]]*\]')
# sufixo de proveniencia de figura rasterizada (CONVENCOES: ` · fig`)
RE_FIG = re.compile(r'·\s*fig\b')

MASCARA = '￼'  # OBJECT REPLACEMENT CHARACTER: sem digito nem letra -> classe-neutro

# --------------------------------------------------------------------------- #
# Segmentacao em unidades estruturais.
# --------------------------------------------------------------------------- #
RE_BLANK = re.compile(r'^\s*$')
RE_TABELA = re.compile(r'^\s*\|')                       # linha de tabela markdown
RE_ITEM = re.compile(r'^\s*(?:[-*+]|\d+[.)])\s+\S')     # item de lista (- / * / 1.)
RE_HEADING = re.compile(r'^\s*#{1,6}\s')                # titulo (bloco proprio)


def segmentar(texto):
    """Quebra o texto numa lista ordenada de unidades (kind, texto)."""
    linhas = texto.splitlines()
    unidades = []
    para = []
    lista = None  # linhas do item de lista corrente (inclui continuacao)

    def flush_para():
        nonlocal para
        if para:
            unidades.append(("paragrafo", "\n".join(para)))
            para = []

    def flush_lista():
        nonlocal lista
        if lista is not None:
            unidades.append(("item", "\n".join(lista)))
            lista = None

    for ln in linhas:
        if RE_BLANK.match(ln):
            flush_para(); flush_lista()
        elif RE_TABELA.match(ln):
            flush_para(); flush_lista()
            unidades.append(("tabela", ln))
        elif RE_ITEM.match(ln):
            flush_para(); flush_lista()
            lista = [ln]
        elif RE_HEADING.match(ln):
            flush_para(); flush_lista()
            unidades.append(("titulo", ln))
        else:  # linha de texto simples
            if lista is not None:
                lista.append(ln)   # continuacao do item de lista
            else:
                para.append(ln)
    flush_para(); flush_lista()
    return unidades


# --------------------------------------------------------------------------- #
# Extratores de classe de conteudo.
# --------------------------------------------------------------------------- #
def mascarar(texto):
    """Retorna (texto_mascarado, citacoes, marcadores) — remove os marcadores de
    processo do texto substituindo-os por um caractere classe-neutro e devolve as
    strings capturadas para servirem de multiconjunto proprio."""
    citacoes, marcadores = [], []
    # cada marcacao com os colchetes BALANCEADOS (pendencia com citacao dentro e UMA
    # marcacao inteira — o `[^\]]*` antigo parava no primeiro `]`); congela tambem a
    # sugestao de imagem, os avisos de mapa e os rotulos (engenharia 12, decisao 7.2)
    partes, pos = [], 0
    for ini, fim, tipo, _c in marcacoes.marcacoes(texto):
        if tipo is None and not RE_FIGURA.fullmatch(texto[ini:fim]):
            continue
        partes.append(texto[pos:ini])
        (citacoes if tipo == "citacao" else marcadores).append(
            re.sub(r"\s+", " ", texto[ini:fim]))
        partes.append(MASCARA)
        pos = fim
    partes.append(texto[pos:])
    return "".join(partes), citacoes, marcadores


# numeros: inteiros e decimais com , ou . (e milhar), ex.: 70 · 12,5 · 1.234,56
RE_NUM = re.compile(r'\d+(?:[.,]\d+)*')

# numero + unidade (token unico, espaco interno normalizado). Unidades longas ANTES das
# curtas para o alternador nao casar "m" dentro de "m³/s". Lista aberta (as tipicas de EIA).
_UNID = (r'%|km²|km/h|km|m³/s|m³/dia|m³|m²|mm|cm|m/s|kg|t/ano|t/dia|t|ha|MW|kW|GW|kV|'
         r'°C|hab/km²|hab|l/s|L/s|m|°|anos?|meses|mês|dias?|horas?|h')
RE_QTD = re.compile(r'(\d+(?:[.,]\d+)*)\s?(' + _UNID + r')\b')

# datas dd/mm/aaaa
RE_DATA = re.compile(r'\b\d{1,2}/\d{1,2}/\d{2,4}\b')

# coordenadas: grau (com min/seg/hemisferio opcionais)
RE_COORD = re.compile(r"\d{1,3}°(?:\s?\d{1,2}['′](?:\s?\d{1,2}[\"″])?)?\s?[NSLOWE]?")


def _numeros(masked):
    return Counter(RE_NUM.findall(masked))


def _num_unidades(masked):
    return Counter(f"{num}{uni}" for num, uni in RE_QTD.findall(masked))


def _datas(masked):
    return Counter(RE_DATA.findall(masked))


def _coordenadas(masked):
    return Counter(re.sub(r'\s+', '', c) for c in RE_COORD.findall(masked) if '°' in c)


# nomes cientificos: binomio latino "Genus species". SO detectamos os ITALICOS
# (*..* / _.._) — sinal inequivoco. Detectar binomio NAO-italico seria "qualquer
# maiuscula + minuscula", que colide de frente com o trabalho legitimo do revisor
# (corrigir acento/ortografia de palavra capitalizada, ex.: "Supressão vegetal" no
# inicio de uma celula), gerando abort falso. Convencao do redator ja italiciza nomes.
RE_ITALICO = re.compile(r'\*{1,2}([^*\n]+?)\*{1,2}|_([^_\n]+?)_')
RE_BINOMIO_INI = re.compile(r'^\s*([A-Z][a-zà-ÿ]{2,})\s+([a-zà-ÿ]{2,})')


def _nomes_cientificos(masked):
    nomes = []
    for m in RE_ITALICO.finditer(masked):
        conteudo = m.group(1) or m.group(2) or ''
        b = RE_BINOMIO_INI.match(conteudo)
        if b:
            nomes.append(f"{b.group(1).lower()} {b.group(2).lower()}")
    return Counter(nomes)


# vocabulario de classificacao de impacto — (lema, regex). PADROES SEM ACENTO, casados
# contra o texto _fold-ado: normaliza por lema (tolera concordancia negativo/negativos e
# a correcao de acento reversivel->reversível) mas nao tolera troca de sentido
# (negativo->positivo, irreversível->reversível continuam sendo lemas distintos).
_CLASSIF = [
    ('magnitude', r'magnitude'),
    ('reversibilidade', r'reversibilidade'),
    ('reversivel', r'reversive(?:l|is)'),
    ('irreversivel', r'irreversive(?:l|is)'),
    ('natureza', r'natureza'),
    ('positivo', r'positiv[oa]s?'),
    ('negativo', r'negativ[oa]s?'),
    ('significancia', r'significancia'),
    ('insignificante', r'insignificantes?'),
    ('baixa', r'baix[oa]s?'),
    ('media', r'medi[oa]s?'),
    ('alta', r'alt[oa]s?'),
    ('abrangencia', r'abrangencia'),
    ('pontual', r'pontua(?:l|is)'),
    ('local', r'loca(?:l|is)'),
    ('regional', r'regiona(?:l|is)'),
    ('permanente', r'permanentes?'),
    ('temporario', r'temporari[oa]s?'),
]
_CLASSIF = [(lema, re.compile(r'\b' + pat + r'\b', re.I | re.U)) for lema, pat in _CLASSIF]

# modalizadores (classe congelada, CONVENCOES). PADROES SEM ACENTO (casados contra texto
# _fold-ado); o ~ e contado a parte no texto nao-dobrado. Lema tolera concordancia; formas
# verbais/tensais distintas (pode/podera/poderia) sao lemas distintos de proposito.
_MODAL = [
    ('pode', r'pode'),
    ('podera', r'podera'),
    ('poderia', r'poderia'),
    ('provavel', r'provave(?:l|is)'),
    ('possivel', r'possive(?:l|is)'),
    ('potencial', r'potencia(?:l|is)'),
    ('estima-se', r'estima-se'),
    ('preve-se', r'preve-se'),
    ('previsto', r'previst[oa]s?'),
    ('esperado', r'esperad[oa]s?'),
    ('tende-a', r'tende\s+a'),
    ('devera', r'devera'),
    ('em-tese', r'em\s+tese'),
    ('cerca-de', r'cerca\s+de'),
    ('aproximadamente', r'aproximadamente'),
]
_MODAL = [(lema, re.compile(r'\b' + pat + r'\b', re.I | re.U)) for lema, pat in _MODAL]


def _por_lema(masked, tabela):
    c = Counter()
    for lema, rx in tabela:
        n = len(rx.findall(masked))
        if n:
            c[lema] += n
    return c


def _modalizadores(masked, masked_fold):
    c = _por_lema(masked_fold, _MODAL)
    til = masked.count('~')   # ~ nao tem acento -> conta na versao nao-dobrada
    if til:
        c['~'] += til
    return c


def extrair_classes(unidade_texto):
    """Devolve dict {classe: Counter} das classes de conteudo da unidade.

    Numeros/unidades/datas/coordenadas/nomes usam o texto mascarado NAO-dobrado (o
    _fold quebraria unidades como m³ -> m3). Classificacao/modalizadores usam a versao
    _fold-ada, para que corrigir acento nesses termos nao dispare o gate."""
    masked, citacoes, marcadores = mascarar(unidade_texto)
    masked_fold = _fold(masked)
    return {
        'citacoes': Counter(citacoes),
        'marcadores': Counter(marcadores),
        'fig': Counter(RE_FIG.findall(unidade_texto)),
        'numeros': _numeros(masked),
        'unidades': _num_unidades(masked),
        'datas': _datas(masked),
        'coordenadas': _coordenadas(masked),
        'nomes_cientificos': _nomes_cientificos(masked),
        'classificacao': _por_lema(masked_fold, _CLASSIF),
        'modalizadores': _modalizadores(masked, masked_fold),
    }


# --------------------------------------------------------------------------- #
# Comparacao posicional por unidade.
# --------------------------------------------------------------------------- #
def _snippet(texto, n=90):
    s = ' '.join(texto.split())
    return s if len(s) <= n else s[:n - 1] + '…'


def _resumo_kinds(unidades):
    c = Counter(k for k, _ in unidades)
    return ', '.join(f"{k}={v}" for k, v in sorted(c.items())) or '(vazio)'


def comparar(antes, depois):
    """Retorna (ok: bool, mensagens: list[str])."""
    ua = segmentar(antes)
    ub = segmentar(depois)
    msgs = []

    # Regra 1: o numero de unidades nao pode mudar.
    if len(ua) != len(ub):
        msgs.append(f"ABORTA: o numero de unidades estruturais mudou: {len(ua)} -> {len(ub)}")
        msgs.append(f"  antes:  [{_resumo_kinds(ua)}]")
        msgs.append(f"  depois: [{_resumo_kinds(ub)}]")
        return False, msgs

    # Regra 2: por unidade posicional, cada classe tem multiconjunto identico.
    ok = True
    for i, ((ka, ta), (kb, tb)) in enumerate(zip(ua, ub)):
        if ka != kb:
            ok = False
            msgs.append(f"ABORTA: unidade #{i} mudou de tipo estrutural: {ka} -> {kb}")
            msgs.append(f"    antes:  {_snippet(ta)}")
            msgs.append(f"    depois: {_snippet(tb)}")
            continue
        ca = extrair_classes(ta)
        cb = extrair_classes(tb)
        for classe in ca:
            if ca[classe] != cb[classe]:
                ok = False
                so_antes = ca[classe] - cb[classe]
                so_depois = cb[classe] - ca[classe]
                msgs.append(f"ABORTA: unidade #{i} ({ka}) — classe '{classe}' divergente")
                if so_antes:
                    msgs.append(f"    so no ANTES:  {dict(so_antes)}")
                if so_depois:
                    msgs.append(f"    so no DEPOIS: {dict(so_depois)}")
                msgs.append(f"    trecho antes:  {_snippet(ta)}")
                msgs.append(f"    trecho depois: {_snippet(tb)}")
    return ok, msgs


# --------------------------------------------------------------------------- #
# Autoteste embutido.
# --------------------------------------------------------------------------- #
def autoteste():
    casos = [
        # (nome, antes, depois, ok_esperado)
        (
            "a) correcao legitima de acentuacao numa unidade -> OK",
            "O empreendimento localiza-se na regiao de Carajas, com area total de "
            "200 ha `[EIA Vol I-A p. 12]`. A vegetacao nativa e predominante.",
            "O empreendimento localiza-se na região de Carajás, com área total de "
            "200 ha `[EIA Vol I-A p. 12]`. A vegetação nativa é predominante.",
            True,
        ),
        (
            "b) citacao movida de um paragrafo para outro -> ABORTA",
            "A fauna local inclui muitas espécies raras `[EIA Vol II p. 45]`.\n\n"
            "A flora é bastante diversa.",
            "A fauna local inclui muitas espécies raras.\n\n"
            "A flora é bastante diversa `[EIA Vol II p. 45]`.",
            False,
        ),
        (
            "c) modalizador removido (~ some: 'estimada em ~70%' -> 'de 70%') -> ABORTA",
            "A redução estimada em ~70% dos níveis de ruído `[EIA Vol III p. 88]`.",
            "A redução de 70% dos níveis de ruído `[EIA Vol III p. 88]`.",
            False,
        ),
        (
            "d) dois paragrafos fundidos (contagem muda) -> ABORTA",
            "Primeiro parágrafo sobre a qualidade da água.\n\n"
            "Segundo parágrafo sobre o solo exposto.",
            "Primeiro parágrafo sobre a qualidade da água. "
            "Segundo parágrafo sobre o solo exposto.",
            False,
        ),
        (
            "e) numero alterado (150 ha -> 180 ha) -> ABORTA",
            "A área desmatada prevista será de 150 ha `[EIA Vol I p. 5]`.",
            "A área desmatada prevista será de 180 ha `[EIA Vol I p. 5]`.",
            False,
        ),
    ]
    todos = True
    for nome, antes, depois, esperado in casos:
        ok, msgs = comparar(antes, depois)
        passou = (ok == esperado)
        todos &= passou
        print(f"[{'PASS' if passou else 'FAIL'}] {nome}")
        if not passou:
            print(f"       esperava ok={esperado}, obteve ok={ok}")
            for m in msgs:
                print("       " + m)
        elif not esperado and msgs:
            print(f"       (prova do abort: {msgs[0]})")
    print()
    print("AUTOTESTE: TODOS PASS" if todos else "AUTOTESTE: HA FALHAS")
    return todos


# --------------------------------------------------------------------------- #
# CLI.
# --------------------------------------------------------------------------- #
def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser(
        description="Diff-gate do revisor de PT da skill rima: aborta se a revisao "
                    "tocou em conteudo (comparacao posicional por unidade estrutural).")
    ap.add_argument("antes", nargs="?", help="arquivo .md ANTES da revisao")
    ap.add_argument("depois", nargs="?", help="arquivo .md DEPOIS da revisao")
    ap.add_argument("--autoteste", action="store_true",
                    help="roda o autoteste embutido (fixtures em memoria) e sai")
    args = ap.parse_args(argv)

    if args.autoteste:
        return 0 if autoteste() else 1

    if not args.antes or not args.depois:
        ap.error("informe <antes.md> <depois.md> (ou use --autoteste)")

    try:
        antes = Path(args.antes).read_text(encoding="utf-8")
        depois = Path(args.depois).read_text(encoding="utf-8")
    except OSError as e:
        print(f"ERRO ao ler arquivo: {e}", file=sys.stderr)
        return 2

    ok, msgs = comparar(antes, depois)
    for m in msgs:
        print(m)
    if ok:
        n = len(segmentar(antes))
        print(f"OK: revisao preserva conteudo ({n} unidades conferidas)")
        return 0
    print("\nGATE FECHADO: a revisao alterou conteudo — devolva a secao ao redator "
          "(Fase 2) e re-audite. Revisao de PT so pode mexer em forma-linguagem.",
          file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
