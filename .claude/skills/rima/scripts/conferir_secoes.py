#!/usr/bin/env python3
"""Conferencias por script da etapa 1 do GERAR (decisoes-arquitetura 4.6, 4.7, 4.8, 7.4, 4.9, 4.10).

Rodam sobre as secoes que a IA escreveu (trabalho/rima/NN-*.md), ANTES da auditoria — assim
todo texto corrigido e auditado. O que falha volta ao redator, dizendo onde; no maximo
**2 voltas** por trecho (4.10); esgotado o limite, a etapa 1 para e lista o que nao passou.
O numero de voltas de cada trecho fica no relatorio da execucao.

Conferencias:
  4.6  dado-chave: um par por box; numero sozinho na 1a linha; legenda <= 60 caracteres
       (contando espacos, sem a citacao); o numero esta no paragrafo ou tabela IMEDIATAMENTE
       antes do box, com o mesmo valor, a unidade (palavra abre a legenda; simbolo junto do
       numero) e o modalizador; dois dados-chave seguidos sao proibidos.
  4.7  conceito: pelo menos um trecho em negrito.
  4.8  numeracao: todo titulo de 2o nivel para baixo comeca com o numero; o nivel acompanha o
       numero; os numeros comecam em 1, nao pulam nem se repetem; as subsecoes obrigatorias
       estao presentes com o numero certo. Roda tambem no texto montado (--montado),
       para pegar titulo apagado ou inserido na montagem (engenharia 8).
  7.4  tabela: toda celula de cabecalho tem texto, exceto a primeira (o canto).
  4.9  glossario: uma definicao por termo e, em cada secao, a definicao palavra por palavra
       na 1a ocorrencia (glossario.py; mesma contagem de voltas; o glossario.json conta como
       trecho do unificador).

Uso:
    python conferir_secoes.py --pasta-projeto projetos/<caso>             # as secoes
    python conferir_secoes.py --pasta-projeto projetos/<caso> --montado   # trabalho/RIMA-rascunho.md
    python conferir_secoes.py --pasta-projeto projetos/<caso> --ciclo-3-5
        conta um ciclo de correcao verificada da Fase 3.5 (limite 2, gerar.md); o 3o e recusado
    python conferir_secoes.py --autoteste
Saidas: 0 = tudo passou; 2 = ha trechos a devolver ao redator (a volta ja foi contada);
        1 = limite de 2 voltas esgotado (ou falha no texto montado): a etapa 1 PARA.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402
import marcacoes  # noqa: E402
import glossario  # noqa: E402

LIMITE_VOLTAS = 2
LIMITE_LEGENDA = 60
OBRIGATORIAS = {3: 4, 5: 3, 6: 3, 9: 3}          # estrutura-rima.md: 3.1–3.4, 5.1–5.3...
SIMBOLOS = ["%", "km²", "km2", "m²", "m2", "m³/s", "m3/s", "m³", "ha", "t", "km", "m", "°C",
            "R$", "mm", "kg", "MW", "kW", "L/s", "l/s", "Mt", "Mtpa", "t/ano"]
MODALIZADORES = ["cerca de", "aproximadamente", "estima-se", "estimado", "estimada",
                 "prevê-se", "previsto", "prevista", "previstos", "previstas", "até", "em torno de",
                 "mais de", "menos de", "pelo menos", "no máximo", "no mínimo"]
RE_HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*$")
RE_NUM_TIT = re.compile(r"^(\d+(?:\.\d+)*)\.?(?:\s+|$)")
RE_DIV_INI = re.compile(r'^:::+\s*\{\s*custom-style="([^"]+)"\s*\}\s*$')
RE_DIV_FIM = re.compile(r"^:::+\s*$")
RE_NUMERO = re.compile(r"~?\s?\d+(?:[.,]\d+)*")
EXCECOES_TITULO = ("termos para o gloss", "capa", "página de identificação",
                   "pagina de identificacao", "sumário", "sumario", "glossário", "glossario")


def sem_acento(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def sem_citacoes(s: str) -> str:
    out, pos = [], 0
    for ini, fim, tipo, _c in marcacoes.marcacoes(s):
        if tipo == "citacao":
            out.append(s[pos:ini])
            pos = fim
    out.append(s[pos:])
    return re.sub(r"\s+", " ", "".join(out)).strip()


# --------------------------------------------------------------------------- #
# blocos do texto
# --------------------------------------------------------------------------- #
def blocos(texto: str):
    """[(tipo, linha_inicial, linhas)] — tipo: titulo | paragrafo | tabela | div:<estilo> | lista."""
    out, i, L = [], 0, texto.split("\n")
    while i < len(L):
        ln = L[i]
        if not ln.strip():
            i += 1
            continue
        m = RE_DIV_INI.match(ln.strip())
        if m:
            j = i + 1
            while j < len(L) and not RE_DIV_FIM.match(L[j].strip()):
                j += 1
            out.append((f"div:{m.group(1)}", i + 1, L[i + 1:j]))
            i = j + 1
            continue
        if RE_HEADING.match(ln):
            out.append(("titulo", i + 1, [ln]))
            i += 1
            continue
        tipo = "tabela" if ln.lstrip().startswith("|") else (
            "lista" if re.match(r"^\s*(?:[-*+]|\d+[.)])\s+", ln) else "paragrafo")
        j = i
        while j < len(L) and L[j].strip() and not RE_HEADING.match(L[j]) \
                and not RE_DIV_INI.match(L[j].strip()):
            j += 1
        out.append((tipo, i + 1, L[i:j]))
        i = j
    return out


# --------------------------------------------------------------------------- #
# 4.6 e 4.7
# --------------------------------------------------------------------------- #
def conferir_dado_chave(bls) -> list:
    erros = []
    for k, (tipo, lin, linhas) in enumerate(bls):
        if tipo != "div:DadoChave":
            continue
        onde = f"linha {lin}"
        cont = [x.strip() for x in linhas]
        nao_vazias = [x for x in cont if x]
        if "" in cont[cont.index(nao_vazias[0]) if nao_vazias else 0:] and len(nao_vazias) > 2:
            erros.append(f"4.6 dado-chave ({onde}): mais de um par número + legenda no box")
        if len(nao_vazias) != 2:
            erros.append(f"4.6 dado-chave ({onde}): o box tem de ter exatamente 2 linhas "
                         f"(número; legenda) — tem {len(nao_vazias)}")
            continue
        num_lin, leg = nao_vazias
        leg_sem = sem_citacoes(leg)
        if len(leg_sem) > LIMITE_LEGENDA:
            erros.append(f"4.6 dado-chave ({onde}): legenda com {len(leg_sem)} caracteres "
                         f"(máximo {LIMITE_LEGENDA}): {leg_sem!r}")
        mnum = RE_NUMERO.search(num_lin)
        if not mnum or re.search(r"[A-Za-zÀ-ú]{3,}", re.sub(r"(" + "|".join(map(re.escape, SIMBOLOS)) + r")", "", num_lin)):
            erros.append(f"4.6 dado-chave ({onde}): a 1ª linha tem de ser só o número "
                         f"(com unidade em símbolo): {num_lin!r}")
            continue
        if k + 1 < len(bls) and bls[k + 1][0] == "div:DadoChave":
            erros.append(f"4.6 dado-chave ({onde}): dois dados-chave seguidos são proibidos")
        ant = bls[k - 1] if k > 0 else None
        if ant is None or ant[0] not in ("paragrafo", "tabela", "lista"):
            erros.append(f"4.6 dado-chave ({onde}): o bloco imediatamente antes do box tem de ser "
                         f"o parágrafo ou a tabela com o número (é {ant[0] if ant else 'o começo'})")
            continue
        texto_ant = sem_citacoes(" ".join(ant[2]))
        numero = mnum.group(0).replace("~", "").strip()
        achou = [m for m in re.finditer(r"(?<![\d.,])" + re.escape(numero) + r"(?![\d]|[.,]\d)", texto_ant)]
        if not achou:
            erros.append(f"4.6 dado-chave ({onde}): o número {numero} não está no bloco "
                         "imediatamente antes do box")
            continue
        ok_alguma = False
        motivos = []
        for m in achou:
            depois = texto_ant[m.end():m.end() + 25]
            antes = texto_ant[max(0, m.start() - 30):m.start()]
            prob = []
            simb = next((s for s in sorted(SIMBOLOS, key=len, reverse=True)
                         if re.match(r"\s?" + re.escape(s) + r"(?![A-Za-zÀ-ú])", depois)), None)
            if simb:
                if simb not in num_lin:
                    prob.append(f"o símbolo {simb!r} tem de estar junto do número no box")
            else:
                mpal = re.match(r"\s+([A-Za-zÀ-ú]+)", depois)
                if mpal and mpal.group(1).lower() not in ("de", "do", "da", "e", "a", "o", "em"):
                    if not leg_sem.lower().startswith(mpal.group(1).lower()):
                        prob.append(f"a legenda tem de começar com a unidade {mpal.group(1)!r}")
            if antes.rstrip().endswith("~") and "~" not in num_lin:
                prob.append("o modalizador '~' do texto tem de ir com o número")
            for mod in MODALIZADORES:
                if re.search(r"\b" + re.escape(mod) + r"\s*$", antes, re.I) and \
                        mod.lower() not in (num_lin + " " + leg_sem).lower():
                    prob.append(f"o modalizador {mod!r} do texto tem de ir no box")
            if not prob:
                ok_alguma = True
                break
            motivos = prob
        if not ok_alguma:
            erros.append(f"4.6 dado-chave ({onde}): " + "; ".join(motivos))
    return erros


def conferir_conceito(bls) -> list:
    return [f"4.7 conceito (linha {lin}): o box não tem nenhum trecho em negrito "
            "(o termo explicado vai em negrito)"
            for tipo, lin, linhas in bls if tipo == "div:Conceito"
            and not re.search(r"\*\*[^*\n]+\*\*|__[^_\n]+__", "\n".join(linhas))]


# --------------------------------------------------------------------------- #
# 7.4
# --------------------------------------------------------------------------- #
def celulas(linha):
    ln = linha.strip()
    partes = re.split(r"(?<!\\)\|", ln)[1:]
    if ln.endswith("|") and partes:
        partes = partes[:-1]
    return [c.strip() for c in partes]


def conferir_cabecalhos(bls, titulo_de) -> list:
    erros = []
    for tipo, lin, linhas in bls:
        if tipo != "tabela" or len(linhas) < 2:
            continue
        cab = celulas(linhas[0])
        vazias = [i + 1 for i, c in enumerate(cab) if i > 0 and not c]
        if vazias:
            comeco = " | ".join(c for c in cab[:3] if c)
            erros.append(f"7.4 coluna sem nome ({titulo_de(lin)}): tabela que começa com "
                         f"'{comeco} | …', coluna(s) {', '.join(map(str, vazias))} — dê o nome "
                         "que o EIA permite saber, ou escreva [PENDÊNCIA] no lugar do nome")
    return erros


# --------------------------------------------------------------------------- #
# 4.8
# --------------------------------------------------------------------------- #
def numero_da_secao(nome: str):
    m = re.match(r"(\d+)([a-z]?)-", nome)
    if not m:
        return None, None
    n, letra = int(m.group(1)), m.group(2)
    return n, ("abcdefghij".index(letra) + 1 if letra else None)


def titulos(texto, nivel_secao=2):
    """[(linha, nivel_markdown, texto)]."""
    out = []
    for i, ln in enumerate(texto.split("\n"), 1):
        m = RE_HEADING.match(ln)
        if m:
            out.append((i, len(m.group(1)), m.group(2).strip()))
    return out


def conferir_numeracao(secao, parte, tits, rotulo) -> list:
    """`tits` ja sem o titulo da propria secao. `parte` = k da 5.k (Secao 5 dividida)."""
    erros, filhos, vistos = [], {}, set()
    for lin, nivel, txt in tits:
        if sem_acento(txt).startswith(tuple(sem_acento(x) for x in EXCECOES_TITULO)):
            continue
        m = RE_NUM_TIT.match(txt)
        if not m:
            erros.append(f"4.8 título sem número ({rotulo}, linha {lin}): {txt!r} — numere "
                         "(vira subseção) ou tire o título (vira texto de abertura)")
            continue
        comp = [int(x) for x in m.group(1).split(".")]
        if comp[0] != secao or len(comp) < 2:
            erros.append(f"4.8 número fora da seção ({rotulo}, linha {lin}): {txt!r}")
            continue
        if parte and comp[1] != parte:
            erros.append(f"4.8 número fora da parte {secao}.{parte} ({rotulo}, linha {lin}): {txt!r}")
        esperado = len(comp) + 1                       # N.M -> ###, N.M.P -> ####
        if nivel != esperado:
            erros.append(f"4.8 nível do título não bate com o número ({rotulo}, linha {lin}): "
                         f"{txt!r} está em {'#' * nivel}, devia estar em {'#' * esperado}")
        chave = tuple(comp)
        if chave in vistos:
            erros.append(f"4.8 número repetido ({rotulo}, linha {lin}): {m.group(1)}")
        vistos.add(chave)
        filhos.setdefault(tuple(comp[:-1]), []).append((comp[-1], lin))
    for pai, lst in filhos.items():
        nums = [n for n, _ in lst]
        esperado = list(range(1, len(nums) + 1))
        if parte and pai == (secao,):
            continue                                   # a parte tem um so titulo 5.k
        if sorted(set(nums)) != esperado[:len(set(nums))] or nums != sorted(nums):
            pref = ".".join(map(str, pai))
            erros.append(f"4.8 numeração pula ou sai de ordem ({rotulo}): em {pref}.x os números "
                         f"são {nums} (devem começar em 1 e seguir sem pular)")
    if not parte and secao in OBRIGATORIAS:
        tem = {n for n, _ in filhos.get((secao,), [])}
        faltam = [f"{secao}.{k}" for k in range(1, OBRIGATORIAS[secao] + 1) if k not in tem]
        if faltam:
            erros.append(f"4.8 subseção obrigatória ausente ({rotulo}): {', '.join(faltam)}")
    if parte and not any(len(k) == 1 and n == parte for k, ls in filhos.items() for n, _ in ls
                         if k == (secao,)):
        erros.append(f"4.8 a parte {secao}.{parte} não tem o título numerado {secao}.{parte} ({rotulo})")
    return erros


def tirar_titulo_da_secao(tits, secao):
    """Tira do topo o titulo que repete a propria secao ('# 1. Apresentação', '## Seção 2 —')."""
    if tits and re.match(r"^(se[cç][aã]o\s*)?" + str(secao) + r"(?![.\d]*\d)\s*[.\-—–:)]?\s*\D",
                         tits[0][2], re.I) and not RE_NUM_TIT.match(tits[0][2]).group(1).count(".") \
            if tits and RE_NUM_TIT.match(tits[0][2]) else (
            tits and re.match(r"^se[cç][aã]o\s*" + str(secao) + r"\b", tits[0][2], re.I)):
        return tits[1:]
    return tits


# --------------------------------------------------------------------------- #
# por arquivo e no texto montado
# --------------------------------------------------------------------------- #
def conferir_arquivo(p: Path) -> list:
    secao, parte = numero_da_secao(p.name)
    texto = p.read_text(encoding="utf-8")
    # o bloco "Termos para o glossario" nao e texto do RIMA
    corte = re.search(r"^#+\s*Termos?\s+(para\s+o\s+)?gloss", texto, re.M | re.I)
    corpo = texto[:corte.start()] if corte else texto
    bls = blocos(corpo)
    tits = titulos(corpo)
    titulo_em = {}
    atual = "abertura"
    for lin, _n, txt in tits:
        titulo_em[lin] = txt
    def titulo_de(lin):
        ant = [t for l, t in titulo_em.items() if l < lin]
        return ant[-1] if ant else "abertura da seção"
    erros = conferir_dado_chave(bls) + conferir_conceito(bls) + conferir_cabecalhos(bls, titulo_de)
    if secao and secao > 0:
        erros += conferir_numeracao(secao, parte, tirar_titulo_da_secao(tits, secao), p.name)
    return erros


def conferir_montado(md: Path) -> list:
    texto = md.read_text(encoding="utf-8")
    erros = []
    secoes = list(re.finditer(r"^## (\d+)\. .*$", texto, re.M))
    for i, m in enumerate(secoes):
        n = int(m.group(1))
        fim = secoes[i + 1].start() if i + 1 < len(secoes) else len(texto)
        bloco = texto[m.end():fim]
        g = re.search(r"^## Gloss", bloco, re.M)
        bloco = bloco[:g.start()] if g else bloco
        tits = [(lin, nv, t) for lin, nv, t in titulos(bloco)]
        erros += conferir_numeracao(n, None, tits, f"texto montado, Seção {n}")
    return erros


# --------------------------------------------------------------------------- #
# voltas (4.10)
# --------------------------------------------------------------------------- #
def estado(pp):
    p = pp.trabalho / "conferencias-etapa1.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else {"arquivos": {}}


def gravar_estado(pp, est):
    (pp.trabalho / "conferencias-etapa1.json").write_text(
        json.dumps(est, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    linhas = ["| Trecho | Voltas ao redator | Última conferência |", "|---|---|---|"]
    for nome, e in sorted(est["arquivos"].items()):
        linhas.append(f"| `{nome}` | {e['voltas']} | "
                      f"{'passou' if not e['falhas'] else str(len(e['falhas'])) + ' falha(s)'} |")
    if est.get("montado"):
        linhas += ["", f"Texto montado: {'passou' if not est['montado'] else '; '.join(est['montado'])}"]
    pasta_projeto.registrar_no_relatorio(pp, "Conferências por script da etapa 1 (voltas)",
                                         "\n".join(linhas))


def rodar(pp, montado=False) -> int:
    est = estado(pp)
    if montado:
        erros = conferir_montado(pp.rascunho_md)
        est["montado"] = erros
        gravar_estado(pp, est)
        for e in erros:
            print(f"FALHOU (montagem) — {e}")
        print("OK texto montado: numeração conferida" if not erros else
              "A etapa 1 PARA: o texto montado não bate com as seções (defeito da montagem).")
        return 1 if erros else 0
    devolver, esgotados = {}, {}
    glos = glossario.carregar(pp)
    if glos is None:
        print("FALHOU — falta trabalho/glossario.json: o passo do glossário (decisão 4.9) vem "
              "antes das conferências")
        return 1
    alvos = [("glossario.json", glossario.conferir_unico(glos))]
    for p in sorted(pp.rima.glob("[0-9][0-9]*-*.md")):
        if p.name.startswith("00-"):
            continue
        alvos.append((p.name, conferir_arquivo(p)
                      + glossario.conferir_secao(p.name, p.read_text(encoding="utf-8"), glos)))
    for nome, erros in alvos:
        e = est["arquivos"].setdefault(nome, {"voltas": 0, "falhas": []})
        e["falhas"] = erros
        if erros:
            if e["voltas"] >= LIMITE_VOLTAS:
                esgotados[nome] = erros
            else:
                e["voltas"] += 1
                devolver[nome] = erros
    gravar_estado(pp, est)
    for nome, erros in esgotados.items():
        print(f"LIMITE DE {LIMITE_VOLTAS} VOLTAS ESGOTADO — {nome}:")
        for x in erros:
            print(f"  — {x}")
    for nome, erros in devolver.items():
        print(f"DEVOLVER AO REDATOR (volta {est['arquivos'][nome]['voltas']} de {LIMITE_VOLTAS}) — {nome}:")
        for x in erros:
            print(f"  — {x}")
    if esgotados:
        print("A etapa 1 PARA: os trechos acima não passaram nas conferências depois de "
              f"{LIMITE_VOLTAS} voltas.")
        return 1
    if devolver:
        return 2
    print("OK — todas as seções passaram nas conferências da etapa 1.")
    return 0


# --------------------------------------------------------------------------- #
def autoteste() -> int:
    ok = True

    def caso(nome, erros, espera):
        nonlocal ok
        passou = (bool(erros) == bool(espera)) and (
            not isinstance(espera, str) or any(espera in e for e in erros))
        ok &= passou
        print(f"[{'PASS' if passou else 'FAIL'}] {nome}" + ("" if passou else f" -> {erros}"))

    dc = lambda ant, box: conferir_dado_chave(blocos(ant + "\n\n::: {custom-style=\"DadoChave\"}\n" + box + "\n:::\n"))
    caso("dado-chave certo passa", dc("A obra ocupa 2.722 ha [EIA p. 1].", "2.722 ha\nÁrea diretamente afetada [EIA p. 1]"), False)
    caso("número ausente do bloco anterior", dc("A obra é grande [EIA p. 1].", "2.722 ha\nÁrea afetada [EIA p. 1]"), "não está no bloco")
    caso("unidade por extenso tem de abrir a legenda", dc("São 24 municípios [EIA p. 1].", "24\nNa área de influência"), "começar com a unidade")
    caso("modalizador ~ perdido", dc("Redução de ~70% [EIA p. 1].", "70%\nRedução da poeira"), "'~'")
    caso("legenda de 61 caracteres", dc("São 24 municípios [EIA p. 1].", "24\nmunicípios " + "x" * 50), "61 caracteres")
    caso("dois pares no box", dc("São 24 municípios e 3 vilas [EIA p. 1].", "24\nmunicípios\n\n3\nvilas"), "2 linhas")
    caso("box logo depois de título", conferir_dado_chave(blocos("### 3.1 X\n\n::: {custom-style=\"DadoChave\"}\n24\nmunicípios\n:::\n")), "bloco imediatamente antes")
    caso("dois dados-chave seguidos", conferir_dado_chave(blocos("São 24 municípios e 5 vilas.\n\n::: {custom-style=\"DadoChave\"}\n24\nmunicípios\n:::\n\n::: {custom-style=\"DadoChave\"}\n5\nvilas\n:::\n")), "seguidos")
    caso("conceito sem negrito", conferir_conceito(blocos('::: {custom-style="Conceito"}\nA ADA é o terreno.\n:::')), "negrito")
    caso("conceito com negrito passa", conferir_conceito(blocos('::: {custom-style="Conceito"}\nA **ADA** é o terreno.\n:::')), False)
    caso("coluna sem nome no cabeçalho", conferir_cabecalhos(blocos("| Parâmetro | | Ponto 2 |\n|---|---|---|\n| a | b | c |"), lambda l: "5.3.8"), "coluna(s) 2")
    caso("canto vazio passa", conferir_cabecalhos(blocos("| | Ponto 1 |\n|---|---|\n| a | b |"), lambda l: "x"), False)
    num = lambda s, txt, parte=None: conferir_numeracao(s, parte, titulos(txt), "teste")
    caso("1.2 sem 1.1", num(1, "### 1.2 A\n"), "pula")
    caso("título sem número", num(4, "### 4.1 A\n### Por que o estudo divide\n"), "sem número")
    caso("nível errado (## 5.3.1)", num(5, "### 5.1 A\n### 5.2 B\n### 5.3 C\n## 5.3.1 D\n"), "nível")
    caso("obrigatória ausente (3.4)", num(3, "### 3.1 A\n### 3.2 B\n### 3.3 C\n"), "3.4")
    caso("número repetido", num(2, "### 2.1 A\n### 2.1 B\n"), "repetido")
    caso("seção 3 certa passa", num(3, "### 3.1 A\n#### 3.1.1 x\n### 3.2 B\n### 3.3 C\n### 3.4 D\n### 3.5 E\n"), False)
    caso("parte 5.1 com subdivisões passa", num(5, "### 5.1 Meio físico\n#### 5.1.1 Clima\n#### 5.1.2 Ar\n", 1), False)
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--montado", action="store_true")
    ap.add_argument("--ciclo-3-5", action="store_true",
                    help="registra um ciclo da Fase 3.5; sai com 1 no 3o (limite de 2)")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    pp = pasta_projeto.abrir(args.pasta_projeto)
    if args.ciclo_3_5:
        est = estado(pp)
        n = est.get("ciclos_3_5", 0) + 1
        if n > LIMITE_VOLTAS:
            print(f"LIMITE DE {LIMITE_VOLTAS} CICLOS DA FASE 3.5 ESGOTADO — pare e reporte ao usuário "
                  "as divergências remanescentes.")
            return 1
        est["ciclos_3_5"] = n
        gravar_estado(pp, est)
        pasta_projeto.registrar_no_relatorio(pp, "Fase 3.5 — ciclos de correção verificada",
                                             f"Ciclos usados: {n} de {LIMITE_VOLTAS}.")
        print(f"OK ciclo {n} de {LIMITE_VOLTAS} da Fase 3.5 registrado")
        return 0
    return rodar(pp, args.montado)


if __name__ == "__main__":
    sys.exit(main())
