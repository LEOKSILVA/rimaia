#!/usr/bin/env python3
"""Glossario unificado: uma definicao por termo em todo o RIMA (decisoes-arquitetura 4.9).

Passo entre a redacao (Fase 2) e a auditoria (Fase 3):

  1. juntar   — script: junta os blocos "## Termos para o glossario" de todas as secoes em
                trabalho/glossario-candidatos.json (termo -> definicoes, citacoes, formas,
                secoes). Nada e descartado.
  2. (IA)     — o subagente `unificador-glossario` escolhe ou funde UMA definicao por termo,
                tirada do EIA, com citacao (ou a pendencia com sugestao, quando o EIA nao
                define), e as formas que contam como ocorrencia; grava trabalho/glossario.json.
  3. (redator, modo encaixe) — em cada secao, a frase da 1a ocorrencia passa a trazer a
                definicao palavra por palavra; no box de Conceito, a 1a frase. Nao conta como
                volta (4.9, complemento de 19/10, item 4).
  4. conferir — script (chamado pelo conferir_secoes.py, com as mesmas voltas da 4.10): cada
                termo tem uma unica definicao; a 1a ocorrencia de qualquer forma, em cada secao
                (cada arquivo; a Secao 5 conta como 5.1, 5.2 e 5.3), traz a definicao palavra
                por palavra (a citacao ao lado fica fora da comparacao).
  O consolidar.py publica o glossario a partir de trabalho/glossario.json.

O que conta como ocorrencia: as formas do termo, sem diferenca de maiuscula, em PARAGRAFOS,
ITENS DE LISTA e BOXES DE CONCEITO. Titulos, tabelas e dados-chave nao contam: nao ha onde
caber a explicacao ali (decisao de engenharia, registrada no relatorio da implementacao).

Uso:
    python glossario.py juntar   --pasta-projeto projetos/<caso>
    python glossario.py conferir --pasta-projeto projetos/<caso>
    python glossario.py --autoteste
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

RE_BLOCO = re.compile(r"^#+\s*Termos?\s+(para\s+o\s+)?gloss[aá]rio.*$", re.I | re.M)
RE_ITEM = re.compile(r"^\s*[-*]\s+\**([^:*]+?)\**\s*:\s*(.+)$")
RE_FORMAS = re.compile(r"^\s*(?:[-*]\s+)?formas?\s*:\s*(.+)$", re.I)


def chave(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def normal(s):
    """Texto para a comparacao palavra por palavra: sem citacoes, sem marcas de enfase,
    espacos colapsados (so o que nao e palavra)."""
    out, pos = [], 0
    for ini, fim, tipo, _c in marcacoes.marcacoes(s):
        if tipo == "citacao":
            out.append(s[pos:ini])
            pos = fim
    out.append(s[pos:])
    t = "".join(out).replace("**", "").replace("__", "")
    t = re.sub(r"(?<!\w)[*_](?=\w)|(?<=\w)[*_](?!\w)", "", t)
    return re.sub(r"\s+", " ", t).strip()


# --------------------------------------------------------------------------- #
def termos_da_secao(texto):
    """[(termo, definicao, formas)] do bloco 'Termos para o glossario' de uma secao."""
    m = RE_BLOCO.search(texto)
    if not m:
        return []
    out, atual = [], None
    for ln in texto[m.end():].split("\n"):
        if re.match(r"^#{1,3}\s", ln):
            break
        f = RE_FORMAS.match(ln)
        if f and atual is not None:
            atual[2].extend(x.strip() for x in re.split(r"[;,]", f.group(1)) if x.strip())
            continue
        it = RE_ITEM.match(ln)
        if it:
            atual = [it.group(1).strip(), it.group(2).strip(), []]
            out.append(atual)
        elif atual is not None and ln.strip():
            atual[1] += " " + ln.strip()
    return [tuple(x) for x in out]


def juntar(pp) -> dict:
    cand = {}
    for p in sorted(pp.rima.glob("[0-9][0-9]*-*.md")):
        for termo, defin, formas in termos_da_secao(p.read_text(encoding="utf-8")):
            c = cand.setdefault(chave(termo), {"termo": termo, "definicoes": [], "formas": [],
                                               "secoes": []})
            c["definicoes"].append({"secao": p.name, "texto": defin})
            for f in formas + [termo]:
                if chave(f) not in {chave(x) for x in c["formas"]}:
                    c["formas"].append(f)
            if p.name not in c["secoes"]:
                c["secoes"].append(p.name)
    dados = {"termos": sorted(cand.values(), key=lambda c: chave(c["termo"]))}
    (pp.trabalho / "glossario-candidatos.json").write_text(
        json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return dados


def carregar(pp):
    p = pp.trabalho / "glossario.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def conferir_unico(glos) -> list:
    erros, vistos = [], {}
    for t in glos.get("termos", []):
        if not str(t.get("definicao", "")).strip():
            erros.append(f"4.9 termo sem definição no glossário: {t.get('termo')!r}")
        if "PENDÊNCIA" not in t.get("definicao", "") and not str(t.get("citacao", "")).strip():
            erros.append(f"4.9 definição sem citação do EIA: {t.get('termo')!r}")
        for f in set(chave(x) for x in t.get("formas", []) + [t.get("termo", "")]):
            if f in vistos and vistos[f] != t.get("termo"):
                erros.append(f"4.9 a forma {f!r} está em dois termos ({vistos[f]!r} e {t['termo']!r}): "
                             "um termo, uma definição")
            vistos[f] = t.get("termo")
    return erros


def unidades(texto):
    """[(tipo, texto)] em ordem: paragrafo, item, conceito. Fora: titulos, tabelas, dado-chave
    e o bloco de termos."""
    m = RE_BLOCO.search(texto)
    if m:
        texto = texto[:m.start()]
    import conferir_secoes as cs
    out = []
    for tipo, _lin, linhas in cs.blocos(texto):
        if tipo in ("paragrafo", "lista"):
            out.append((tipo, " ".join(linhas)))
        elif tipo == "div:Conceito":
            out.append(("conceito", " ".join(linhas)))
    return out


def primeira_frase(s):
    m = re.match(r"(.+?[.!?])(\s|$)", s.strip())
    return m.group(1) if m else s


def conferir_secao(nome, texto, glos) -> list:
    erros = []
    us = unidades(texto)
    for t in glos.get("termos", []):
        formas = sorted({x for x in t.get("formas", []) + [t["termo"]] if x.strip()}, key=len, reverse=True)
        rx = re.compile(r"(?<![\w])(" + "|".join(re.escape(f) for f in formas) + r")(?![\w])", re.I)
        defin = normal(t["definicao"])
        for tipo, txt in us:
            if rx.search(normal(txt)):
                alvo = normal(primeira_frase(txt)) if tipo == "conceito" else normal(txt)
                if defin not in alvo:
                    onde = "a 1ª frase do box de conceito" if tipo == "conceito" else "o parágrafo"
                    erros.append(f"4.9 glossário ({nome}): {onde} da 1ª ocorrência de "
                                 f"{t['termo']!r} não traz a definição do glossário palavra por "
                                 f"palavra: {t['definicao'][:80]!r}")
                break
    return erros


def glossario_md(glos) -> list:
    linhas = []
    for t in sorted(glos.get("termos", []), key=lambda t: chave(t["termo"])):
        cit = (" " + t["citacao"]) if t.get("citacao") else ""
        linhas.append(f"- **{t['termo']}**: {t['definicao']}{cit}")
    return linhas


# --------------------------------------------------------------------------- #
def autoteste() -> int:
    ok = True

    def caso(n, c):
        nonlocal ok
        ok &= bool(c)
        print(f"[{'PASS' if c else 'FAIL'}] {n}")

    sec = ("## Termos para o glossário\n- ADA: o terreno onde a obra será construída [EIA p. 2]\n"
           "  formas: área diretamente afetada; ADA\n- Q95: vazão mantida em 95% do tempo [EIA p. 9]\n")
    caso("termos do bloco lidos com as formas", termos_da_secao(sec)[0][2] == ["área diretamente afetada", "ADA"])
    glos = {"termos": [{"termo": "área diretamente afetada", "formas": ["área diretamente afetada", "ADA"],
                        "definicao": "o terreno onde a obra será construída", "citacao": "[EIA p. 2]"}]}
    bom = "A área diretamente afetada (ADA), que é o terreno onde a obra será construída [EIA p. 2], mede 2.722 ha.\n\nDepois, a ADA cresce.\n"
    caso("1ª ocorrência com a definição passa", conferir_secao("s", bom, glos) == [])
    ruim = "A ADA é a área das propriedades [EIA p. 3].\n\nA área diretamente afetada, que é o terreno onde a obra será construída.\n"
    caso("1ª ocorrência sem a definição volta", conferir_secao("s", ruim, glos))
    conc = '::: {custom-style="Conceito"}\nA **área diretamente afetada** é o terreno que a obra ocupa. Inclui a cava.\n:::\n'
    caso("conceito com 1ª frase diferente volta", conferir_secao("s", conc, glos))
    conc2 = '::: {custom-style="Conceito"}\nA **área diretamente afetada** é o terreno onde a obra será construída. Inclui a cava.\n:::\n'
    caso("conceito que começa com a definição passa", conferir_secao("s", conc2, glos) == [])
    dup = {"termos": glos["termos"] + [{"termo": "ADA (sigla)", "formas": ["ADA"], "definicao": "x", "citacao": "[EIA p. 1]"}]}
    caso("forma em dois termos é recusada", conferir_unico(dup))
    caso("definição sem citação é recusada", conferir_unico({"termos": [{"termo": "x", "formas": [], "definicao": "y", "citacao": ""}]}))
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("passo", nargs="?", choices=["juntar", "conferir"])
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    pp = pasta_projeto.abrir(args.pasta_projeto)
    if args.passo == "juntar":
        d = juntar(pp)
        n_div = sum(1 for c in d["termos"] if len(c["definicoes"]) > 1)
        print(f"OK {len(d['termos'])} termo(s) candidato(s), {n_div} com mais de uma definição -> "
              "trabalho/glossario-candidatos.json. Próximo: o subagente unificador-glossario.")
        return 0
    glos = carregar(pp)
    if glos is None:
        print("FALHOU — falta trabalho/glossario.json (passo do glossário, decisão 4.9)")
        return 1
    erros = conferir_unico(glos)
    for p in sorted(pp.rima.glob("[0-9][0-9]*-*.md")):
        if not p.name.startswith("00-"):
            erros += conferir_secao(p.name, p.read_text(encoding="utf-8"), glos)
    for e in erros:
        print(f"  — {e}")
    print("OK glossário conferido" if not erros else f"{len(erros)} problema(s) no glossário")
    return 1 if erros else 0


if __name__ == "__main__":
    sys.exit(main())
