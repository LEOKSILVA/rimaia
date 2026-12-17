#!/usr/bin/env python3
"""Verificador estatico da PALETA OFICIAL da cartilha RIMA.

Le a fonte canonica `assets/paleta-oficial-hex.txt` (10 secoes x 2 cores) e
trava, ANTES de gerar qualquer cartilha, os dois erros que ja aconteceram no
projeto:

  1. cor da paleta ilegivel como texto sobre a pagina branca
     -> toda cor tem de ter contraste WCAG 2.x >= 3:1 contra o branco;
  2. 1a subsecao saindo IGUAL a cor principal da secao
     -> a verificacao e da FUNCAO GERADORA (interpolacao), varrendo n de 1 a 9
        subsecoes, e nao de uma lista de tons digitados.

O que este script NAO faz, deliberadamente: nao compara a paleta com nenhuma
lista de tons intermediarios. Tom intermediario e resultado de funcao; conferi-lo
contra valores fixos foi justamente o que induziu erro na equipe.

A funcao `tons_de_subsecao(principal, limite, n)` e a implementacao de
referencia da regra de interpolacao e existe para ser IMPORTADA (pelo
`exportar_cartilha.py`, entre outros), de modo que a regra viva num lugar so:

    from verificar_paleta import carregar_paleta, tons_de_subsecao

Sem dependencia externa: so a biblioteca padrao. Saida: 0 se tudo passa, 1 se
qualquer verificacao falha.

Uso:
    python3 verificar_paleta.py [--paleta CAMINHO] [--max-subsecoes N] [--quieto]
"""
import argparse
import os
import re
import sys

# ---------------------------------------------------------------------------
# constantes da regua (ver o cabecalho de paleta-oficial-hex.txt)
# ---------------------------------------------------------------------------
BRANCO = (255, 255, 255)
MINIMO_CONTRASTE = 3.0          # regua WCAG 2.x para texto grande (>=14pt negrito)
SECOES_ESPERADAS = 10           # a estrutura regulada do RIMA tem 10 secoes
MAX_SUBSECOES_PADRAO = 9        # varredura n = 1..9 subsecoes por secao

CAMINHO_PADRAO = os.path.normpath(os.path.join(
    os.path.dirname(os.path.abspath(__file__)), os.pardir,
    "assets", "paleta-oficial-hex.txt"))

# <numero> <nome> principal <#rrggbb> limite <#rrggbb>
LINHA_DADO = re.compile(
    r"^\s*(\d+)\s+(.+?)\s+principal\s+(#[0-9a-fA-F]{6})\s+limite\s+(#[0-9a-fA-F]{6})\s*$")

HEX_VALIDO = re.compile(r"^#[0-9a-fA-F]{6}$")


# ---------------------------------------------------------------------------
# cor: conversao, luminancia e contraste (WCAG 2.x)
# ---------------------------------------------------------------------------
def hex_para_rgb(cor):
    """'#ec1c84' -> (236, 28, 132). Aceita ja-tupla e devolve tupla de int."""
    if isinstance(cor, (tuple, list)):
        if len(cor) != 3:
            raise ValueError("cor RGB precisa de 3 canais: %r" % (cor,))
        return tuple(int(c) for c in cor)
    texto = str(cor).strip()
    if not HEX_VALIDO.match(texto):
        raise ValueError("cor hex invalida: %r (esperado #rrggbb)" % (cor,))
    return (int(texto[1:3], 16), int(texto[3:5], 16), int(texto[5:7], 16))


def rgb_para_hex(rgb):
    """(236, 28, 132) -> '#ec1c84' (minusculo, sempre 6 digitos)."""
    r, g, b = (int(c) for c in rgb)
    for c in (r, g, b):
        if not 0 <= c <= 255:
            raise ValueError("canal RGB fora de 0..255: %r" % (rgb,))
    return "#%02x%02x%02x" % (r, g, b)


def luminancia_relativa(cor):
    """Luminancia relativa WCAG 2.x de uma cor sRGB (0.0 = preto, 1.0 = branco)."""
    canais = []
    for bruto in hex_para_rgb(cor):
        c = bruto / 255.0
        canais.append(c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4)
    r, g, b = canais
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def razao_de_contraste(cor_a, cor_b):
    """Razao de contraste WCAG 2.x entre duas cores: (L_claro + .05)/(L_escuro + .05)."""
    la = luminancia_relativa(cor_a)
    lb = luminancia_relativa(cor_b)
    claro, escuro = (la, lb) if la >= lb else (lb, la)
    return (claro + 0.05) / (escuro + 0.05)


def contraste_com_branco(cor):
    """Razao de contraste da cor contra o branco (#ffffff) — a regua da paleta."""
    return razao_de_contraste(cor, BRANCO)


# ---------------------------------------------------------------------------
# a FUNCAO GERADORA — regra unica dos tons de subsecao (exportada)
# ---------------------------------------------------------------------------
def tons_de_subsecao(principal, limite, n):
    """Gera os n tons das subsecoes de uma secao, da principal ate a cor-limite.

    Regra canonica (secao "INTERPOLACAO" de assets/paleta-oficial-hex.txt):
    para a subsecao k (k = 1..n), t = k/n e cada canal RGB e interpolado
    linearmente entre a cor principal (t = 0) e a cor-limite (t = 1), com
    arredondamento ao inteiro mais proximo.

    Consequencias que o verificador cobra:
      - t = 0 e a PRINCIPAL e nao e subsecao: a 1a subsecao nunca sai igual a ela;
      - k = n da t = 1: a ultima subsecao e EXATAMENTE a cor-limite;
      - mudar n redistribui o meio do gradiente e mantem os extremos parados.

    Args:
        principal: cor principal da secao ('#rrggbb' ou tupla RGB).
        limite:    cor-limite da secao ('#rrggbb' ou tupla RGB).
        n:         quantidade de subsecoes daquela secao NAQUELE RIMA (int >= 1).

    Returns:
        list[str]: n cores '#rrggbb', na ordem das subsecoes (k = 1..n).
    """
    if not isinstance(n, int) or isinstance(n, bool):
        raise TypeError("n precisa ser int, veio %r" % (type(n).__name__,))
    if n < 1:
        raise ValueError("n precisa ser >= 1 (secao sem subsecao nao gera tom): %r" % (n,))
    p = hex_para_rgb(principal)
    l = hex_para_rgb(limite)
    tons = []
    for k in range(1, n + 1):
        t = k / float(n)
        tons.append(rgb_para_hex(tuple(
            int(round(p[i] + t * (l[i] - p[i]))) for i in range(3))))
    return tons


# ---------------------------------------------------------------------------
# leitura da fonte canonica
# ---------------------------------------------------------------------------
class Secao(object):
    """Uma secao da paleta: numero, nome e suas DUAS cores fixas."""

    __slots__ = ("numero", "nome", "principal", "limite")

    def __init__(self, numero, nome, principal, limite):
        self.numero = numero
        self.nome = nome
        self.principal = principal
        self.limite = limite


def carregar_paleta(caminho=CAMINHO_PADRAO):
    """Le paleta-oficial-hex.txt e devolve a lista de Secao, na ordem do arquivo.

    Erros de formato viram ValueError com o numero da linha ofensora.
    """
    with open(caminho, "r", encoding="utf-8") as fh:
        linhas = fh.readlines()

    secoes = []
    for numero_linha, linha in enumerate(linhas, start=1):
        nua = linha.strip()
        if not nua or nua.startswith("#"):
            continue
        casou = LINHA_DADO.match(linha.rstrip("\n"))
        if not casou:
            raise ValueError(
                "linha %d de %s nao esta no formato "
                "'<n> <nome> principal <#rrggbb> limite <#rrggbb>': %r"
                % (numero_linha, caminho, nua))
        secoes.append(Secao(
            numero=int(casou.group(1)),
            nome=casou.group(2).strip(),
            principal=casou.group(3).lower(),
            limite=casou.group(4).lower(),
        ))
    if not secoes:
        raise ValueError("nenhuma linha de dado encontrada em %s" % caminho)
    return secoes


# ---------------------------------------------------------------------------
# apresentacao
# ---------------------------------------------------------------------------
def num(x, casas=4):
    """Formata com 4 casas e virgula decimal (notacao do projeto)."""
    return ("%.*f" % (casas, x)).replace(".", ",")


def largura_nome(secoes):
    return max(len(s.nome) for s in secoes)


# ---------------------------------------------------------------------------
# verificacoes
# ---------------------------------------------------------------------------
def verificar_estrutura(secoes, caminho, falhas, saida):
    saida("[1/4] Parse da fonte canonica")
    saida("      arquivo: %s" % caminho)
    saida("      %d secoes lidas -> %d cores fixas (principal + limite por secao)"
          % (len(secoes), 2 * len(secoes)))

    esperados = list(range(1, len(secoes) + 1))
    lidos = [s.numero for s in secoes]
    if lidos != esperados:
        falhas.append("FALHA estrutura: numeracao das secoes deveria ser %s e veio %s"
                      % (esperados, lidos))
        saida("      FALHA: numeracao nao e 1..%d contigua e em ordem" % len(secoes))
    else:
        saida("      numeracao 1..%d contigua e em ordem  OK" % len(secoes))

    if len(secoes) != SECOES_ESPERADAS:
        falhas.append(
            "FALHA estrutura: a estrutura regulada do RIMA tem %d secoes e o arquivo "
            "traz %d. Se a estrutura mudou de verdade, a mudanca e deliberada e este "
            "verificador tem de ser atualizado junto." % (SECOES_ESPERADAS, len(secoes)))
        saida("      FALHA: esperadas %d secoes, lidas %d" % (SECOES_ESPERADAS, len(secoes)))
    else:
        saida("      %d secoes, como manda a estrutura regulada  OK" % SECOES_ESPERADAS)

    for s in secoes:
        if s.principal == s.limite:
            falhas.append("FALHA estrutura: secao %d tem principal igual a cor-limite (%s); "
                          "o gradiente nao existiria" % (s.numero, s.principal))
    vistas = {}
    for s in secoes:
        for papel, cor in (("principal", s.principal), ("limite", s.limite)):
            vistas.setdefault(cor, []).append("secao %d %s" % (s.numero, papel))
    repetidas = sorted(c for c, onde in vistas.items() if len(onde) > 1)
    if repetidas:
        # repeticao nao e proibida pela decisao ("cores parecidas sao aceitaveis"),
        # mas cor identica em dois papeis costuma ser erro de digitacao: avisa.
        for cor in repetidas:
            saida("      AVISO: %s aparece em %s" % (cor, " e ".join(vistas[cor])))
    saida("")


def verificar_20_cores(secoes, falhas, saida):
    saida("[2/4] Contraste WCAG 2.x das %d cores fixas contra o branco (#ffffff)"
          % (2 * len(secoes)))
    larg = largura_nome(secoes)
    saida("      minimo exigido: %s:1" % num(MINIMO_CONTRASTE, 1))
    saida("")
    cabecalho = "%-3s %-*s   %-9s %9s    %-9s %9s" % (
        "sec", larg, "nome", "principal", "razao", "limite", "razao")
    saida("      %s" % cabecalho)
    saida("      %s" % ("-" * len(cabecalho)))

    razoes = []
    for s in secoes:
        linha_ok = True
        colunas = []
        for cor in (s.principal, s.limite):
            razao = contraste_com_branco(cor)
            razoes.append((razao, cor, s))
            marca = "" if razao >= MINIMO_CONTRASTE else " <<< FALHA"
            if razao < MINIMO_CONTRASTE:
                linha_ok = False
            colunas.append((cor, razao, marca))
        saida("      %-3d %-*s   %-9s %9s    %-9s %9s%s" % (
            s.numero, larg, s.nome,
            colunas[0][0], num(colunas[0][1]),
            colunas[1][0], num(colunas[1][1]),
            "" if linha_ok else "   <<< FALHA"))
        for cor, razao, marca in colunas:
            if marca:
                falhas.append(
                    "FALHA contraste: secao %d, cor %s = %s:1 < %s:1 contra o branco"
                    % (s.numero, cor, num(razao), num(MINIMO_CONTRASTE, 1)))

    reprovadas = [r for r in razoes if r[0] < MINIMO_CONTRASTE]
    saida("")
    saida("      %d/%d cores fixas >= %s:1  %s" % (
        len(razoes) - len(reprovadas), len(razoes), num(MINIMO_CONTRASTE, 1),
        "OK" if not reprovadas else "FALHA"))
    saida("")
    return razoes


def verificar_funcao_geradora(secoes, max_subsecoes, falhas, saida):
    saida("[3/4] Funcao geradora (interpolacao RGB), n = 1..%d subsecoes por secao"
          % max_subsecoes)
    saida("      confere, para cada secao e cada n: (a) nenhum tom igual a principal,")
    saida("      (b) o tom k=n e exatamente a cor-limite, (c) todo tom >= %s:1 vs branco"
          % num(MINIMO_CONTRASTE, 1))
    saida("")
    larg = largura_nome(secoes)

    total_tons = 0
    piso_gerado = None
    for s in secoes:
        problemas_secao = []
        piso_secao = None
        for n in range(1, max_subsecoes + 1):
            tons = tons_de_subsecao(s.principal, s.limite, n)
            if len(tons) != n:
                falhas.append("FALHA geracao: secao %d, n=%d gerou %d tons"
                              % (s.numero, n, len(tons)))
                problemas_secao.append("n=%d: quantidade errada de tons" % n)
                continue
            total_tons += n
            for k, tom in enumerate(tons, start=1):
                if tom == s.principal:
                    msg = ("FALHA geracao: secao %d, n=%d, k=%d gerou %s, IGUAL a cor "
                           "principal — a 1a subsecao tem de diferir da faixa"
                           % (s.numero, n, k, tom))
                    falhas.append(msg)
                    problemas_secao.append("n=%d k=%d igual a principal" % (n, k))
                razao = contraste_com_branco(tom)
                if piso_secao is None or razao < piso_secao[0]:
                    piso_secao = (razao, tom, n, k)
                if piso_gerado is None or razao < piso_gerado[0]:
                    piso_gerado = (razao, tom, s.numero, n, k)
                if razao < MINIMO_CONTRASTE:
                    falhas.append(
                        "FALHA contraste: secao %d, n=%d, k=%d gerou %s = %s:1 < %s:1"
                        % (s.numero, n, k, tom, num(razao), num(MINIMO_CONTRASTE, 1)))
                    problemas_secao.append("n=%d k=%d contraste %s" % (n, k, num(razao)))
            if tons[-1] != s.limite:
                falhas.append(
                    "FALHA geracao: secao %d, n=%d, k=%d (ultimo tom) gerou %s e deveria "
                    "ser exatamente a cor-limite %s" % (s.numero, n, n, tons[-1], s.limite))
                problemas_secao.append("n=%d ultimo tom != cor-limite" % n)

        estado = "OK" if not problemas_secao else "FALHA (%s)" % "; ".join(problemas_secao)
        escada = tons_de_subsecao(s.principal, s.limite, max_subsecoes)
        saida("      %-3d %-*s  principal %s -> n=%d: 1a %s ... ultima %s (= limite)"
              "   piso dos tons %s   %s" % (
                  s.numero, larg, s.nome, s.principal, max_subsecoes,
                  escada[0], escada[-1],
                  num(piso_secao[0]) if piso_secao else "-",
                  estado))

    saida("")
    saida("      %d tons gerados e conferidos (%d secoes x n=1..%d)"
          % (total_tons, len(secoes), max_subsecoes))
    if piso_gerado is not None:
        razao, tom, sec, n, k = piso_gerado
        saida("      tom interpolado de menor contraste: %s = %s:1 (secao %d, n=%d, k=%d)"
              % (tom, num(razao), sec, n, k))
    saida("")


def verificar_piso(razoes, falhas, saida):
    saida("[4/4] Piso da paleta (menor razao entre as %d cores fixas)" % len(razoes))
    piso = min(razoes, key=lambda item: item[0])
    razao, cor, secao = piso
    papel = "principal" if cor == secao.principal else "limite"
    saida("      %s (secao %d, %s — %s) = %s:1" % (cor, secao.numero, papel, secao.nome,
                                                   num(razao)))
    if razao >= MINIMO_CONTRASTE:
        saida("      piso >= %s:1  OK" % num(MINIMO_CONTRASTE, 1))
    else:
        falhas.append("FALHA piso: menor razao da paleta e %s:1, abaixo de %s:1"
                      % (num(razao), num(MINIMO_CONTRASTE, 1)))
        saida("      piso ABAIXO de %s:1  FALHA" % num(MINIMO_CONTRASTE, 1))
    saida("")


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------
def construir_parser():
    parser = argparse.ArgumentParser(
        prog="verificar_paleta.py",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=(
            "Verificador estatico da paleta oficial da cartilha RIMA.\n"
            "Le assets/paleta-oficial-hex.txt (10 secoes x 2 cores: principal e "
            "cor-limite),\nconfere o contraste WCAG 2.x das cores fixas contra o branco "
            "e exercita a\nFUNCAO GERADORA dos tons de subsecao (interpolacao RGB) para "
            "n = 1..9."),
        epilog=(
            "Verificacoes (qualquer violacao => saida 1):\n"
            "  1. formato e numeracao das secoes na fonte canonica;\n"
            "  2. as 20 cores fixas com contraste >= 3,0:1 contra #ffffff;\n"
            "  3. a funcao geradora, para cada secao e cada n de 1 a 9:\n"
            "     - nenhum tom igual a cor principal (a 1a subsecao tem de diferir),\n"
            "     - o tom k=n e exatamente a cor-limite,\n"
            "     - todo tom gerado >= 3,0:1 contra o branco;\n"
            "  4. o piso da paleta (menor razao entre as 20 cores fixas).\n"
            "\n"
            "Este script NAO confere tons intermediarios contra lista digitada: tom\n"
            "intermediario e resultado de funcao. A funcao tons_de_subsecao() e\n"
            "exportada para ser importada por exportar_cartilha.py.\n"))
    parser.add_argument(
        "--paleta", default=CAMINHO_PADRAO, metavar="CAMINHO",
        help="fonte canonica a verificar (padrao: %(default)s)")
    parser.add_argument(
        "--max-subsecoes", type=int, default=MAX_SUBSECOES_PADRAO, metavar="N",
        help="maior contagem de subsecoes exercitada na funcao geradora "
             "(padrao: %(default)s)")
    parser.add_argument(
        "--quieto", action="store_true",
        help="imprime so o veredito e as falhas (sem as tabelas)")
    return parser


def main(argv=None):
    args = construir_parser().parse_args(argv)
    if args.max_subsecoes < 1:
        sys.stderr.write("erro: --max-subsecoes precisa ser >= 1\n")
        return 2

    linhas_saida = []

    def saida(texto=""):
        linhas_saida.append(texto)
        if not args.quieto:
            print(texto)

    falhas = []
    saida("verificar_paleta.py — paleta oficial da cartilha RIMA")
    saida("regua: contraste WCAG 2.x >= %s:1 contra o branco (#ffffff), para as cores"
          % num(MINIMO_CONTRASTE, 1))
    saida("fixas e para todo tom de subsecao gerado por interpolacao.")
    saida("")

    try:
        secoes = carregar_paleta(args.paleta)
    except IOError as erro:
        sys.stderr.write("erro: nao consegui ler a paleta: %s\n" % erro)
        return 1
    except ValueError as erro:
        sys.stderr.write("erro: paleta invalida: %s\n" % erro)
        return 1

    verificar_estrutura(secoes, args.paleta, falhas, saida)
    razoes = verificar_20_cores(secoes, falhas, saida)
    verificar_funcao_geradora(secoes, args.max_subsecoes, falhas, saida)
    verificar_piso(razoes, falhas, saida)

    if falhas:
        print("RESULTADO: FALHOU — %d violacao(oes)" % len(falhas))
        for f in falhas:
            print("  - %s" % f)
        return 1
    print("RESULTADO: PASSOU — %d cores fixas e todos os tons interpolados "
          "(n=1..%d) dentro da regua." % (2 * len(secoes), args.max_subsecoes))
    return 0


if __name__ == "__main__":
    sys.exit(main())
