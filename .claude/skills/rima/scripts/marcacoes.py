#!/usr/bin/env python3
"""Marcacoes internas da skill como ELEMENTOS IDENTIFICADOS POR TIPO (decisoes-arquitetura 7.2).

Uma fonte unica para reconhecer, no texto que a IA escreve, cada marcacao com os colchetes
BALANCEADOS — `[PENDÊNCIA: ... [EIA Vol I-A p. 3] ...]` e UMA pendencia com uma citacao dentro,
nunca um pedaco ate o primeiro `]` (o defeito que vazou o fim de 6 pendencias na cartilha da
leva 1). Usado pelo consolidar.py (que grava a forma identificada no texto de origem), pelo
verificar_marcadores.py (varredura), pelo verificar_revisao.py (o que fica congelado) e pelas
conferencias da etapa 1.

Nomes (7.2, complemento de 19/10; registrados no CONVENCOES.md):

    tipo                  texto que a IA escreve                     estilo no Word / forma no texto de origem
    citacao               [EIA Vol I-A p. 432]                       CitacaoEIA
    pendencia             [PENDÊNCIA: ...]                           Pendencia
    sugestao_imagem       [SUGESTÃO DE IMAGEM: <tipo>]               SugestaoImagem
    aviso_mapa            [INSERIR AQUI O MAPA DE LOCALIZAÇÃO]       AvisoMapaObrigatorio
                          [INSERIR AQUI O MAPA DAS ÁREAS DE INFLUÊNCIA]
    rotulo_irreversivel   [IMPACTO IRREVERSÍVEL] (so em prosa)       RotuloIrreversivel
    rotulo_celula         [IRREVERSÍVEL] (celula de tabela)          texto puro, sem estilo (engenharia 11)

Forma no texto de origem: span do pandoc com o estilo, `[[PENDÊNCIA: ...]]{custom-style="Pendencia"}`.
O texto da marcacao (com os colchetes) e o que o engenheiro ve no Word, no estilo do tipo.
"""
from __future__ import annotations

import re
import sys

sys.dont_write_bytecode = True

AVISO_LOCALIZACAO = "[INSERIR AQUI O MAPA DE LOCALIZAÇÃO]"
AVISO_AREAS = "[INSERIR AQUI O MAPA DAS ÁREAS DE INFLUÊNCIA]"

# (tipo, regex do conteudo entre os colchetes externos, estilo ou None)
TIPOS = [
    ("citacao", re.compile(r"EIA\b.*", re.S), "CitacaoEIA"),
    ("pendencia", re.compile(r"PEND[EÊ]NCIA\b.*", re.S | re.I), "Pendencia"),
    ("sugestao_imagem", re.compile(r"SUGEST[AÃ]O DE IMAGEM:.*", re.S), "SugestaoImagem"),
    ("aviso_mapa", re.compile(r"INSERIR AQUI O MAPA (DE LOCALIZAÇÃO|DAS ÁREAS DE INFLUÊNCIA)"),
     "AvisoMapaObrigatorio"),
    ("rotulo_irreversivel", re.compile(r"IMPACTO IRREVERSÍVEL"), "RotuloIrreversivel"),
    ("rotulo_celula", re.compile(r"IRREVERSÍVEL"), None),
]
ESTILO = {t: e for t, _, e in TIPOS}
ESTILOS_DE_MARCACAO = {e for _, _, e in TIPOS if e}
# marcacoes antigas, que a IA nao emite mais (6.1): a varredura acusa como nao declaradas
ANTIGAS = re.compile(r"FIGURA SUGERIDA\b", re.I)


def classificar(conteudo: str):
    """Tipo de uma marcacao pelo conteudo entre os colchetes externos, ou None."""
    c = re.sub(r"\s+", " ", conteudo).strip()
    for tipo, rx, _ in TIPOS:
        if rx.fullmatch(c):
            return tipo
    return None


def colchetes(texto: str):
    """Pares de colchetes BALANCEADOS de nivel externo: [(inicio, fim)] (fim exclusivo).

    Ignora colchete escapado (\\[), link markdown `[x](url)` e span ja identificado
    `[...]{...}` (devolvidos a parte por `spans_identificados`)."""
    out, pilha, i, n = [], [], 0, len(texto)
    while i < n:
        ch = texto[i]
        if ch == "\\" and i + 1 < n:
            i += 2
            continue
        if ch == "[":
            pilha.append(i)
        elif ch == "]" and pilha:
            ini = pilha.pop()
            if not pilha:
                out.append((ini, i + 1))
        i += 1
    return out


def marcacoes(texto: str):
    """[(inicio, fim, tipo_ou_None, conteudo)] — cada colchete externo do texto, com o tipo.

    tipo None = colchete que nao e marcacao declarada (a varredura decide se e problema).
    Links markdown `[texto](url)` e colchete vazio ficam de fora."""
    out = []
    for ini, fim in colchetes(texto):
        if texto[fim:fim + 1] in ("(", "{"):
            continue                      # link markdown ou span do pandoc
        conteudo = texto[ini + 1:fim - 1]
        if not conteudo.strip():
            continue
        out.append((ini, fim, classificar(conteudo), conteudo))
    return out


RE_CODIGO = re.compile(r"(`+)(.+?)\1", re.S)


def tirar_crases(texto: str) -> str:
    """Tira o par de crases colado a UMA marcacao (`[EIA p. 495]` -> [EIA p. 495]) —
    4.3, complemento de 19/10. Outro codigo fica como esta."""
    def _sub(m):
        dentro = m.group(2)
        ms = marcacoes(dentro)
        if len(ms) == 1 and ms[0][0] == 0 and ms[0][1] == len(dentro) and ms[0][2]:
            return dentro
        return m.group(0)
    return RE_CODIGO.sub(_sub, texto)


def identificar(texto: str) -> str:
    """Grava cada marcacao como elemento identificado: `[[...]]{custom-style="<Estilo>"}`.

    Marcacao com marcacao dentro (pendencia com citacao) vira UM elemento externo, e a de
    dentro tambem e identificada. Rotulo de celula fica como texto. Nunca entra em codigo."""
    texto = tirar_crases(texto)
    partes, pos = [], 0
    codigos = [(m.start(), m.end()) for m in RE_CODIGO.finditer(texto)]

    def em_codigo(i):
        return any(a <= i < b for a, b in codigos)

    for ini, fim, tipo, conteudo in marcacoes(texto):
        if tipo is None or ESTILO.get(tipo) is None or em_codigo(ini):
            continue
        partes.append(texto[pos:ini])
        interno = identificar(conteudo) if colchetes(conteudo) else conteudo
        partes.append(f'[[{interno}]]{{custom-style="{ESTILO[tipo]}"}}')
        pos = fim
    partes.append(texto[pos:])
    return "".join(partes)


RE_SPAN = re.compile(r'\{custom-style="([^"]+)"\}')


def spans_identificados(texto: str):
    """[(estilo, texto_visivel)] dos elementos ja identificados no texto de origem."""
    out = []
    for ini, fim in colchetes(texto):
        m = RE_SPAN.match(texto, fim)
        if m and texto[ini + 1:ini + 2] == "[":
            out.append((m.group(1), texto[ini + 1:fim - 1]))
    return out


def autoteste() -> int:
    casos = [
        ("pendência com citação dentro é UM elemento",
         marcacoes("a [PENDÊNCIA: dado [EIA Vol I-A p. 3] ausente] b"),
         lambda r: len(r) == 1 and r[0][2] == "pendencia" and r[0][3].endswith("ausente")),
        ("link markdown não é marcação", marcacoes("ver [site](http://x)"), lambda r: r == []),
        ("aviso de mapa reconhecido", marcacoes(AVISO_AREAS), lambda r: r[0][2] == "aviso_mapa"),
        ("sugestão de imagem reconhecida", marcacoes("[SUGESTÃO DE IMAGEM: um mapa da cava]"),
         lambda r: r[0][2] == "sugestao_imagem"),
        ("FIGURA SUGERIDA não é declarada", marcacoes("[FIGURA SUGERIDA: x — fonte EIA fig. 1 p. 2]"),
         lambda r: r[0][2] is None),
        ("crases coladas saem", tirar_crases("tabela `[EIA p. 495]`. Código `x`."),
         lambda r: r == "tabela [EIA p. 495]. Código `x`."),
        ("identificar aninha a citação dentro da pendência",
         identificar("[PENDÊNCIA: x [EIA p. 3] y]"),
         lambda r: r == '[[PENDÊNCIA: x [[EIA p. 3]]{custom-style="CitacaoEIA"} y]]{custom-style="Pendencia"}'),
        ("rótulo de célula fica texto", identificar("| a | [IRREVERSÍVEL] |"),
         lambda r: r == "| a | [IRREVERSÍVEL] |"),
        ("spans identificados lidos de volta",
         spans_identificados(identificar("x [EIA p. 1] y [SUGESTÃO DE IMAGEM: foto]")),
         lambda r: [e for e, _ in r] == ["CitacaoEIA", "SugestaoImagem"]),
    ]
    ok = True
    for nome, obtido, cond in casos:
        passou = cond(obtido)
        ok &= passou
        print(f"[{'PASS' if passou else 'FAIL'}] {nome}" + ("" if passou else f" -> {obtido!r}"))
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(autoteste())
