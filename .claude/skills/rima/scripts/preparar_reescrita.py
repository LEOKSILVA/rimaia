#!/usr/bin/env python3
"""REESCREVER: acha a analise do mesmo RIMA pela impressao digital e prepara a passagem
(decisoes 12.1, 11.6 e 9.2, com os complementos de 14/10 e 20/10).

1. Recalcula o SHA-256 do RIMA recebido (os PDFs, no RIMA de terceiros; o .docx, no RIMA da
   skill) e compara com o cabecalho das analises `analise-<nome>-<carimbo>.md` da pasta do
   projeto. Usa a MAIS RECENTE cuja impressao digital bate. Nenhuma analise do RIMA -> saida 2
   (rode o ANALISAR). Ha analise, mas nenhuma bate -> saida 3, com a pergunta da 11.6:
   "Este RIMA mudou depois da analise de <data>, <hora>. Rodar o ANALISAR de novo?"
2. Cria a pasta da passagem, trabalho/reescrever-<carimbo>/, com achados.json:
     a_corrigir      os achados da analise (os descartados pela conferencia nao entram), numerados;
     nao_corrigidos  o achado da lacuna declarada pelo proprio RIMA (9.2: nao e tocado), com o
                     motivo da linha de onde se resolve;
     capitulos_citados  os capitulos do EIA (trabalho/capitulos/) com as paginas que os achados a
                     corrigir citam — no RIMA de terceiros, as Fases 1 e 1.5 rodam so neles.
3. `--snapshot-revisao`: copia trechos/ para trechos-antes-revisao/ (Fase 3.7; falha se ja existe).

O redator, em modo reescrita, grava por achado N: trechos/NN.md (so o texto reescrito; vazio no
tipo remover) e trechos/NN.json ({"tipo": "substituir|acrescentar|remover", "trecho_original",
"pagina", "parte"} ou {"nao_corrigido": "<motivo>"}). `carregar()` le tudo para os dois scripts
de entrega (lista_correcoes_docx.py e escrever_alteracoes_docx.py).

Uso:
    python preparar_reescrita.py --pasta-projeto projetos/<caso> --nome <nome> --carimbo <novo> \\
        (--rima <pdf> [--rima <pdf> ...] | --docx <RIMA-rascunho.docx>)
    python preparar_reescrita.py --pasta-projeto projetos/<caso> --carimbo <c> --snapshot-revisao
    python preparar_reescrita.py --autoteste
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402
import marcacoes  # noqa: E402
from conferir_achados import (MARCA_LACUNA, ler_paginas, trecho_na_pagina,  # noqa: E402
                              SEVERIDADES, cit_rima)

TIPOS = ("substituir", "acrescentar", "remover")
MOTIVO_NAO_ENCONTRADO = "trecho não encontrado no documento; pode já ter sido editado"
RE_SHA = re.compile(r"SHA-256 `([0-9a-f]{64})`")
RE_NOME = re.compile(r"^analise-(.+)-(\d{4}-\d{2}-\d{2}-\d{2}h\d{2})\.md$")
RE_PARTES = re.compile(r"\*\*Rótulos das partes \(confirmados pelo usuário\):\*\*\s*(.+)")
SEM = 2
MUDOU = 3


def sha256(p: Path) -> str:
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def dir_passagem(pp, carimbo: str) -> Path:
    return pp.trabalho / f"reescrever-{carimbo}"


def ler_cabecalho(analise: Path) -> dict:
    txt = analise.read_text(encoding="utf-8")
    cab = txt.split("## Resumo", 1)[0]
    m = RE_PARTES.search(cab)
    partes = [] if not m or "arquivo só" in m.group(1) else [p.strip() for p in m.group(1).split(",")]
    return {"hashes": sorted(RE_SHA.findall(cab)), "docx": ".docx recebido" in cab, "partes": partes}


def achar_analise(pp, nome: str, arquivos: list, e_docx: bool):
    """(analise, carimbo, cabecalho) da mais recente que bate; ou (None, ultimo_carimbo, None)."""
    hs = sorted(sha256(a) for a in arquivos)
    candidatas = []
    for f in pp.raiz.glob(f"analise-{nome}-*.md"):
        m = RE_NOME.match(f.name)
        if m and m.group(1) == nome:
            candidatas.append((m.group(2), f))
    candidatas.sort(reverse=True)
    for carimbo, f in candidatas:
        cab = ler_cabecalho(f)
        if cab["hashes"] == hs and cab["docx"] == e_docx:
            return f, carimbo, cab
    return None, (candidatas[0][0] if candidatas else None), None


def data_hora(carimbo: str) -> str:
    a, me, d, hm = carimbo.split("-")
    return f"{d}/{me}/{a}, {hm}"


def capitulos_citados(pp, achados: list) -> list:
    pags = {}
    for f in sorted(pp.capitulos.rglob("*.txt")):
        for m in re.finditer(r"\[\[p\. (?:(.+?):)?(\d+)\]\]", f.read_text(encoding="utf-8")):
            pags.setdefault(((m.group(1) or "").strip(), int(m.group(2))), set()).add(f)
    out = set()
    for a in achados:
        for t in a.get("trechos_eia") or []:
            out |= pags.get(((t.get("rotulo") or "").strip(), int(t.get("pagina", 0) or 0)), set())
    return sorted(pp.relativo(f) for f in out)


def preparar(pp, nome, carimbo, arquivos, e_docx):
    analise, car_a, cab = achar_analise(pp, nome, arquivos, e_docx)
    if analise is None and car_a is None:
        print(f"Não há análise do ANALISAR para o RIMA \"{nome}\" nesta pasta do projeto: rode o "
              "ANALISAR primeiro (decisão 12.1).")
        return SEM
    if analise is None:
        pergunta = f"Este RIMA mudou depois da análise de {data_hora(car_a)}. Rodar o ANALISAR de novo?"
        print(pergunta)
        import tempo                                   # 2.12: quem pergunta marca o comeco da espera
        tempo.anotar(pp, "espera", texto=pergunta)
        return MUDOU
    cons = pp.dir_analise(nome, car_a) / "achados-consolidados.json"
    if not cons.exists():
        raise SystemExit(f"falta {pp.relativo(cons)}: a análise {analise.name} não tem os achados da rodada")
    achados = json.loads(cons.read_text(encoding="utf-8"))["achados"]
    d = dir_passagem(pp, carimbo)
    if d.exists():
        raise SystemExit(f"já existe {pp.relativo(d)}: cada passagem tem a sua pasta")
    (d / "trechos").mkdir(parents=True)
    a_corrigir, nao = [], []
    for a in achados:
        if a.get("marca") == MARCA_LACUNA:
            nao.append({"achado": a, "motivo": a.get("onde_se_resolve") or
                        "não se resolve no RIMA (lacuna declarada pelo próprio RIMA)"})
        else:
            a_corrigir.append({"n": len(a_corrigir) + 1, "achado": a})
    dados = {"analise": analise.name, "carimbo_analise": car_a, "carimbo": carimbo, "nome": nome,
             "rima": "skill" if e_docx else "terceiros", "partes": cab["partes"],
             "dir_analise": pp.relativo(pp.dir_analise(nome, car_a)),
             "a_corrigir": a_corrigir, "nao_corrigidos": nao,
             "capitulos_citados": capitulos_citados(pp, [x["achado"] for x in a_corrigir])}
    (d / "achados.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    print(f"OK análise {analise.name} (a impressão digital bate). Passagem: {pp.relativo(d)}/ — "
          f"{len(a_corrigir)} achado(s) a corrigir; {len(nao)} que não se tocam (lacuna declarada "
          f"pelo próprio RIMA); {len(dados['capitulos_citados'])} capítulo(s) do EIA citado(s).")
    return 0


def fontes_eia(texto: str) -> str:
    return "; ".join(texto[i:f] for i, f, t, _ in marcacoes.marcacoes(texto) if t == "citacao")


def carregar(pp, d: Path) -> dict:
    """As correcoes da passagem, conferidas; o que nao serve vai para nao_corrigidos com motivo.

    No RIMA de terceiros, o trecho original (e o ponto do 'acrescentar') tem de estar na pagina
    citada do texto do RIMA analisado; no RIMA da skill, quem procura e o escrever_alteracoes."""
    dados = json.loads((d / "achados.json").read_text(encoding="utf-8"))
    pags = ler_paginas(pp.raiz / dados["dir_analise"] / "capitulos") if dados["rima"] == "terceiros" else None
    corr, nao = [], list(dados["nao_corrigidos"])
    for item in dados["a_corrigir"]:
        n, a = item["n"], item["achado"]
        fj, fm = d / "trechos" / f"{n:02d}.json", d / "trechos" / f"{n:02d}.md"
        if not fj.exists():
            nao.append({"achado": a, "motivo": "o redator não devolveu a correção"})
            continue
        c = json.loads(fj.read_text(encoding="utf-8"))
        tr = (a.get("trechos_rima") or [{}])[0]
        if c.get("nao_corrigido"):
            nao.append({"achado": a, "motivo": c["nao_corrigido"]})
            continue
        novo = fm.read_text(encoding="utf-8").strip() if fm.exists() else ""
        erro = None
        if c.get("tipo") not in TIPOS:
            erro = f"tipo de correção inválido: {c.get('tipo')!r}"
        elif not str(c.get("trecho_original", "")).strip():
            erro = "a correção não diz o trecho original"
        elif (c["tipo"] == "remover") != (not novo):
            erro = "trecho reescrito vazio fora do tipo remover (ou texto no tipo remover)"
        elif pags is not None:
            chave = ((c.get("parte") or "").strip(), int(c.get("pagina", 0) or 0))
            if chave not in pags or not trecho_na_pagina(c["trecho_original"], pags[chave]):
                erro = MOTIVO_NAO_ENCONTRADO
        if erro:
            nao.append({"achado": a, "motivo": erro, "trecho": c.get("trecho_original") or tr.get("texto", ""),
                        "pagina": c.get("pagina") or tr.get("pagina"), "parte": c.get("parte") or tr.get("parte")})
            continue
        corr.append(dict(c, n=n, achado=a, reescrito=novo, fontes=fontes_eia(novo)))
    ordem = {p: i for i, p in enumerate(dados.get("partes") or [])}
    corr.sort(key=lambda c: (ordem.get((c.get("parte") or "").strip(), 0), int(c.get("pagina", 0) or 0), c["n"]))
    return {"dados": dados, "correcoes": corr, "nao_corrigidos": nao}


def local(x) -> str:
    a = x.get("achado", {})
    tr = (a.get("trechos_rima") or [{}])[0]
    pag, parte = x.get("pagina") or tr.get("pagina"), x.get("parte") or tr.get("parte")
    return cit_rima({"pagina": pag, "parte": parte}) if pag else "—"


def motivo_achado(a) -> str:
    rot = " / ".join(a.get("etiquetas") or [a.get("conferencia", "")])
    return f"{rot} | {a.get('severidade')} — {a.get('descricao', '')}"


def contagem_por_severidade(corr) -> dict:
    return {s: sum(1 for c in corr if c["achado"].get("severidade") == s) for s in SEVERIDADES}


# --------------------------------------------------------------------------- #
def autoteste() -> int:
    ok = True

    def caso(n, c):
        nonlocal ok
        ok &= bool(c)
        print(f"[{'PASS' if c else 'FAIL'}] {n}")

    with tempfile.TemporaryDirectory() as td:
        pp = pasta_projeto.PastaProjeto(Path(td) / "caso")
        pp.raiz.mkdir()
        rima = pp.raiz / "rima.pdf"
        rima.write_bytes(b"%PDF-1 teste")
        h = sha256(rima)
        caso("sem análise: saída 2", preparar(pp, "R", "2026-10-21-10h00", [rima], False) == SEM)
        cab = ("# Análise de RIMA\n\n- **RIMA analisado:** R — 1 arquivo(s)\n"
               f"  - `rima.pdf`: SHA-256 `{h}`\n- **Rótulos das partes (confirmados pelo usuário):** "
               "RIMA num arquivo só\n\n## Resumo\n")
        (pp.raiz / "analise-R-2026-10-20-09h00.md").write_text(cab, encoding="utf-8")
        (pp.raiz / "analise-R-2026-10-20-11h00.md").write_text(cab.replace(h, "0" * 64), encoding="utf-8")
        d = pp.dir_analise("R", "2026-10-20-09h00")
        (d / "capitulos").mkdir(parents=True)
        (d / "capitulos" / "01.txt").write_text("[[p. 3]]\nO projeto ocupa 2.722 ha.\n", encoding="utf-8")
        lac = {"conferencia": "populações", "severidade": "grave", "marca": MARCA_LACUNA,
               "onde_se_resolve": "não se resolve no RIMA: depende de o EIA ser complementado"}
        bom = {"conferencia": "fidelidade ao EIA", "severidade": "grave", "compara_com": "EIA",
               "descricao": "x", "trechos_rima": [{"texto": "ocupa 2.722 ha", "pagina": 3, "parte": ""}]}
        (d / "achados-consolidados.json").write_text(json.dumps({"achados": [lac, bom, dict(bom)]}), encoding="utf-8")
        caso("usa a mais recente cuja impressão digital bate (não a mais nova, que não bate)",
             preparar(pp, "R", "2026-10-21-10h00", [rima], False) == 0)
        p = dir_passagem(pp, "2026-10-21-10h00")
        dd = json.loads((p / "achados.json").read_text(encoding="utf-8"))
        caso("a lacuna declarada pelo próprio RIMA vai direto aos não corrigidos, com o motivo",
             len(dd["nao_corrigidos"]) == 1 and "complementado" in dd["nao_corrigidos"][0]["motivo"]
             and len(dd["a_corrigir"]) == 2 and dd["carimbo_analise"] == "2026-10-20-09h00")
        (p / "trechos" / "01.json").write_text(json.dumps({"tipo": "substituir", "trecho_original": "ocupa 2.722 ha",
                                                           "pagina": 3, "parte": ""}), encoding="utf-8")
        (p / "trechos" / "01.md").write_text("ocupa 2.721,60 ha [EIA Vol I-A p. 458]", encoding="utf-8")
        (p / "trechos" / "02.json").write_text(json.dumps({"tipo": "substituir", "trecho_original": "ocupa 3.000 ha",
                                                           "pagina": 3, "parte": ""}), encoding="utf-8")
        (p / "trechos" / "02.md").write_text("ocupa 2.721,60 ha [EIA Vol I-A p. 458]", encoding="utf-8")
        c = carregar(pp, p)
        caso("correção certa entra, com a fonte no EIA tirada do texto reescrito",
             len(c["correcoes"]) == 1 and c["correcoes"][0]["fontes"] == "[EIA Vol I-A p. 458]")
        caso("trecho original que não está na página vai aos não corrigidos com o motivo",
             any(x["motivo"] == MOTIVO_NAO_ENCONTRADO for x in c["nao_corrigidos"]))
        rima.write_bytes(b"%PDF-1 mudou")
        caso("RIMA alterado depois da análise: saída 3 (a pergunta)",
             preparar(pp, "R", "2026-10-21-11h00", [rima], False) == MUDOU)
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--nome")
    ap.add_argument("--carimbo", help="o desta passagem (AAAA-MM-DD-HHhMM)")
    ap.add_argument("--rima", action="append", default=[])
    ap.add_argument("--docx")
    ap.add_argument("--snapshot-revisao", action="store_true")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    pp = pasta_projeto.abrir(args.pasta_projeto)
    if not args.carimbo:
        ap.error("informe --carimbo")
    if args.snapshot_revisao:
        d = dir_passagem(pp, args.carimbo)
        antes = d / "trechos-antes-revisao"
        if antes.exists():
            raise SystemExit(f"FALHOU: {pp.relativo(antes)} já existe; a cópia não é feita por cima.")
        shutil.copytree(d / "trechos", antes)
        print(f"OK cópia antes da revisão: {pp.relativo(antes)}")
        return 0
    if not args.nome or not (args.rima or args.docx) or (args.rima and args.docx):
        ap.error("informe --nome e --rima (terceiros) ou --docx (RIMA da skill)")
    arquivos = [Path(args.docx)] if args.docx else [Path(r) for r in args.rima]
    return preparar(pp, args.nome, args.carimbo, arquivos, bool(args.docx))


if __name__ == "__main__":
    sys.exit(main())
