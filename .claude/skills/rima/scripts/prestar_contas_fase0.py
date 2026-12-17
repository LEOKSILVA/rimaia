#!/usr/bin/env python3
"""Fase 0: prestacao de contas de toda pagina do EIA (decisoes-arquitetura 2.6, 2.7, 9.2).

Tres passos, com a IA no meio (2.7, complemento de 19/10):

  1. juntar   — script: junta as provas de cada PDF da pasta do EIA (abre? paginas? tem
                texto? titulo e 2 primeiras paginas) e o texto das paginas de sumario.
                Grava trabalho/fase0-provas.json, trabalho/fase0-provas.md e
                trabalho/fase0-sumario.md.
  2. (IA)     — o subagente `classificador-eia` le as provas e grava
                trabalho/classificacao-fase0.json: cada item do sumario ligado aos seus
                arquivos PELO CONTEUDO (o nome do arquivo e so pista), cada PDF com a classe e
                um motivo escrito, e o rotulo de citacao dos que serao lidos.
     plano    — script: confere que a classificacao cobre todo PDF, com classe e motivo, e
                grava trabalho/fase0-leitura.json (o que o preprocessar.py le).
     (preprocessar.py --plano-fase0 grava os capitulos e o manifesto.)
  3. conferir — script: confere que a soma das paginas FECHA com o total dos PDFs — cada
                pagina lida (virou capitulo), excluida com motivo ou que nao pode ser lida
                — e monta as duas listas e o texto das perguntas da Fase 0.
                Grava trabalho/prestacao-de-contas-fase0.json e a secao "Fase 0 —
                prestacao de contas" do relatorio-execucao.md.

Saidas do `conferir`: 0 = tudo lido, sem pergunta; 3 = ha pergunta para o engenheiro
(o texto sai impresso, palavra por palavra); 1 = a soma nao fecha ou a classificacao esta
incompleta — a geracao FALHA, dizendo quais paginas.

Uso:
    python prestar_contas_fase0.py juntar   --eia-dir <pasta-do-eia> --pasta-projeto projetos/<caso>
    python prestar_contas_fase0.py plano    --pasta-projeto projetos/<caso>
    python prestar_contas_fase0.py conferir --pasta-projeto projetos/<caso>
    python prestar_contas_fase0.py --autoteste
"""
from __future__ import annotations

import argparse
import fnmatch
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

try:
    import pymupdf as fitz  # PyMuPDF
except ImportError:
    sys.exit("PyMuPDF nao instalado. Rode: pip install pymupdf")

CHARS_PAGINA_VAZIA = 20            # mesmo limiar do preprocessar.py: pagina sem texto
FRACAO_SEM_TEXTO_ESCANEADO = 0.60  # mesmo limiar do alerta_escaneado do preprocessar.py
EXCERTO = 1500                     # caracteres por pagina nas provas
PAGINAS_PROCURA_SUMARIO = 40       # primeiras paginas de cada PDF onde se procura o sumario
RE_SUMARIO = re.compile(r"\b(SUM[AÁ]RIO|[IÍ]NDICE)\b")

CLASSES_LIDAS = {"volume_texto", "estudo"}
CLASSES = {
    "volume_texto": "volume de texto do EIA",
    "estudo": "anexo que é estudo em texto corrido",
    "laudos_dados": "anexo de laudos e dados de campo: não lido como texto",
    "mapas_cartas": "mapas e cartas: não lido como texto (vai para a pasta de imagens)",
    "administrativo": "documento administrativo: não lido como texto (consultado só para a "
                      "página de identificação)",
    "pre_textual": "capa, folha de rosto ou sumário: não lido como texto",
    "duplicata": "duplicata de outro arquivo do EIA",
}


# --------------------------------------------------------------------------- #
# util
# --------------------------------------------------------------------------- #
def faixas(paginas) -> list:
    """[1,2,3,7,9,10] -> [(1,3),(7,7),(9,10)] (1-based)."""
    out = []
    for p in sorted(set(paginas)):
        if out and p == out[-1][1] + 1:
            out[-1] = (out[-1][0], p)
        else:
            out.append((p, p))
    return out


def faixas_txt(paginas) -> str:
    partes = [f"{a}" if a == b else f"{a}–{b}" for a, b in faixas(paginas)]
    if not partes:
        return ""
    return ("p. " if len(paginas) == 1 else "pp. ") + ", ".join(partes)


def abre_pdf(caminho: Path):
    """(doc ou None, motivo). Assinatura %PDF- nos primeiros 1024 bytes, como no indexar."""
    try:
        cabeca = caminho.open("rb").read(1024)
    except OSError as e:
        return None, f"não pôde ser lido do disco ({e})"
    if b"%PDF-" not in cabeca:
        nulos = cabeca.count(0)
        return None, ("arquivo nulo (bytes nulos)" if cabeca and nulos == len(cabeca)
                      else "sem a assinatura %PDF-")
    try:
        doc = fitz.open(caminho)
    except Exception as e:  # noqa: BLE001
        return None, f"recusado pelo leitor de PDF ({e})"
    if doc.needs_pass:
        doc.close()
        return None, "protegido por senha"
    return doc, ""


def sha256(caminho: Path) -> str:
    h = hashlib.sha256()
    with caminho.open("rb") as f:
        for bloco in iter(lambda: f.read(1 << 20), b""):
            h.update(bloco)
    return h.hexdigest()


# --------------------------------------------------------------------------- #
# 1. juntar
# --------------------------------------------------------------------------- #
def juntar(eia_dir: Path, pp, incluir=None) -> dict:
    todos = sorted(p for p in eia_dir.rglob("*") if p.is_file())
    if incluir:
        todos = [p for p in todos
                 if any(fnmatch.fnmatch(p.relative_to(eia_dir).as_posix(), g) for g in incluir)]
    pdfs = [p for p in todos if p.suffix.lower() == ".pdf"]
    outros = [p.relative_to(eia_dir).as_posix() for p in todos if p.suffix.lower() != ".pdf"]
    arquivos, sumario = [], []
    vistos_sumario = set()
    for p in pdfs:
        rel = p.relative_to(eia_dir).as_posix()
        doc, motivo = abre_pdf(p)
        reg = {"arquivo": rel, "bytes": p.stat().st_size, "sha256": sha256(p),
               "abre": doc is not None, "motivo_nao_abre": motivo}
        if doc is not None:
            chars = []
            for i in range(doc.page_count):
                chars.append(len(doc.load_page(i).get_text("text").strip()))
            reg["paginas"] = doc.page_count
            reg["chars_por_pagina"] = chars
            reg["paginas_sem_texto"] = sum(1 for c in chars if c < CHARS_PAGINA_VAZIA)
            reg["primeiras_paginas"] = [doc.load_page(i).get_text("text").strip()[:EXCERTO]
                                        for i in range(min(2, doc.page_count))]
            limite = doc.page_count if "SUMARIO" in p.name.upper() else \
                min(PAGINAS_PROCURA_SUMARIO, doc.page_count)
            for i in range(limite):
                t = doc.load_page(i).get_text("text").strip()
                if RE_SUMARIO.search(t[:300].upper()) or "SUMARIO" in p.name.upper():
                    chave = hashlib.sha1(t.encode("utf-8")).hexdigest()
                    if chave in vistos_sumario:
                        continue
                    vistos_sumario.add(chave)
                    sumario.append({"arquivo": rel, "pagina": i + 1, "texto": t})
            doc.close()
        arquivos.append(reg)
    provas = {"eia_dir": str(eia_dir.resolve()), "arquivos": arquivos,
              "nao_pdf": outros, "sumario": sumario,
              "limiar_chars_pagina_sem_texto": CHARS_PAGINA_VAZIA}
    pp.trabalho.mkdir(parents=True, exist_ok=True)
    (pp.trabalho / "fase0-provas.json").write_text(
        json.dumps(provas, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    # versao legivel, para o classificador
    L = ["# Fase 0 — provas de cada PDF do EIA", "",
         f"Pasta do EIA: `{eia_dir}` — {len(pdfs)} PDF(s), {len(outros)} arquivo(s) não PDF.", ""]
    for r in arquivos:
        L.append(f"## `{r['arquivo']}`")
        if not r["abre"]:
            L += [f"- **não abre**: {r['motivo_nao_abre']}", ""]
            continue
        L.append(f"- {r['paginas']} página(s); {r['paginas_sem_texto']} sem texto selecionável")
        for i, t in enumerate(r["primeiras_paginas"], 1):
            L += [f"- página {i}:", "", "```", t.replace("```", "'''"), "```"]
        L.append("")
    if outros:
        L += ["## Arquivos que não são PDF (não contam páginas)", ""] + [f"- `{o}`" for o in outros]
    (pp.trabalho / "fase0-provas.md").write_text("\n".join(L) + "\n", encoding="utf-8", newline="\n")
    S = ["# Fase 0 — páginas de sumário encontradas", ""]
    for s in sumario:
        S += [f"## `{s['arquivo']}`, página {s['pagina']}", "", "```",
              s["texto"].replace("```", "'''"), "```", ""]
    if not sumario:
        S.append("Nenhuma página de sumário encontrada.")
    (pp.trabalho / "fase0-sumario.md").write_text("\n".join(S) + "\n", encoding="utf-8", newline="\n")
    return provas


# --------------------------------------------------------------------------- #
# 2. plano (confere a classificacao da IA)
# --------------------------------------------------------------------------- #
def carregar(pp, nome):
    p = pp.trabalho / nome
    if not p.exists():
        raise SystemExit(f"falta {pp.relativo(p) if p.parent.exists() else p}")
    return json.loads(p.read_text(encoding="utf-8"))


def conferir_classificacao(provas, cls) -> list:
    """Problemas na classificacao (lista de strings). Vazia = completa."""
    erros = []
    por_arq = {}
    for a in cls.get("arquivos", []):
        if a.get("arquivo") in por_arq:
            erros.append(f"arquivo classificado duas vezes: {a.get('arquivo')}")
        por_arq[a.get("arquivo")] = a
    for r in provas["arquivos"]:
        a = por_arq.get(r["arquivo"])
        if a is None:
            erros.append(f"PDF sem classificação: {r['arquivo']}")
            continue
        if not r["abre"]:
            continue                         # nao abre: vai para a 2a lista pelo item
        if a.get("classe") not in CLASSES:
            erros.append(f"classe inválida ({a.get('classe')!r}): {r['arquivo']}")
        if not str(a.get("motivo", "")).strip():
            erros.append(f"sem motivo escrito: {r['arquivo']}")
        if a.get("classe") in CLASSES_LIDAS and not str(a.get("rotulo", "")).strip():
            erros.append(f"lido sem rótulo de citação: {r['arquivo']}")
    rotulos = [a.get("rotulo") for a in cls.get("arquivos", [])
               if a.get("classe") in CLASSES_LIDAS | {"administrativo"} and a.get("rotulo")]
    for rot in sorted({x for x in rotulos if rotulos.count(x) > 1}):
        erros.append(f"rótulo repetido: {rot}")
    conhecidos = {r["arquivo"] for r in provas["arquivos"]}
    for a in cls.get("arquivos", []):
        if a.get("arquivo") not in conhecidos:
            erros.append(f"classificado mas não está nas provas: {a.get('arquivo')}")
    for it in cls.get("itens", []):
        if not it.get("item") or not it.get("titulo"):
            erros.append(f"item do sumário sem número ou título: {it}")
        for arq in it.get("arquivos", []):
            if arq not in conhecidos:
                erros.append(f"item {it.get('item')}: arquivo não está nas provas: {arq}")
    if "sumario" not in cls or "legivel" not in cls["sumario"]:
        erros.append("falta dizer se o sumário do EIA foi lido (sumario.legivel)")
    return erros


def plano(pp) -> dict:
    provas = carregar(pp, "fase0-provas.json")
    cls = carregar(pp, "classificacao-fase0.json")
    erros = conferir_classificacao(provas, cls)
    if erros:
        print("FALHOU — classificação da Fase 0 incompleta:")
        for e in erros:
            print(f"  — {e}")
        raise SystemExit(1)
    abre = {r["arquivo"]: r["abre"] for r in provas["arquivos"]}
    eia = Path(provas["eia_dir"])
    ler = [{"arquivo": a["arquivo"], "caminho": str(eia / a["arquivo"]), "rotulo": a["rotulo"],
            "classe": a["classe"], "faixas": a.get("faixas")}
           for a in cls["arquivos"] if a.get("classe") in CLASSES_LIDAS and abre[a["arquivo"]]]
    adm = [{"arquivo": a["arquivo"], "caminho": str(eia / a["arquivo"]),
            "rotulo": a.get("rotulo") or a["arquivo"], "classe": "administrativo"}
           for a in cls["arquivos"] if a.get("classe") == "administrativo" and abre[a["arquivo"]]]
    leitura = {"ler": ler, "administrativos": adm}
    (pp.trabalho / "fase0-leitura.json").write_text(
        json.dumps(leitura, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return leitura


# --------------------------------------------------------------------------- #
# 3. conferir (soma das paginas, as duas listas, as perguntas)
# --------------------------------------------------------------------------- #
def prestar_contas(provas, cls, manifesto) -> dict:
    por_cls = {a["arquivo"]: a for a in cls["arquivos"]}
    vols = {v.get("arquivo"): v for v in manifesto.get("volumes", [])}
    contas, nao_lidas, sem_explicacao, nao_abrem = [], [], [], []
    total = lidas = excluidas = n_nao_lidas = 0
    for r in provas["arquivos"]:
        a = por_cls[r["arquivo"]]
        rot = a.get("rotulo") or r["arquivo"]
        if not r["abre"]:
            nao_abrem.append({"arquivo": r["arquivo"], "item": a.get("item"),
                              "motivo": r["motivo_nao_abre"]})
            contas.append({"arquivo": r["arquivo"], "paginas": 0, "abre": False,
                           "motivo": r["motivo_nao_abre"]})
            continue
        n = r["paginas"]
        total += n
        reg = {"arquivo": r["arquivo"], "rotulo": rot, "classe": a["classe"], "paginas": n,
               "lidas": [], "nao_lidas": [], "excluidas": []}
        if a["classe"] in CLASSES_LIDAS:
            v = vols.get(r["arquivo"])
            escritas = set()
            if v is None:
                sem_explicacao.append({"arquivo": r["arquivo"], "rotulo": rot,
                                       "paginas": list(range(1, n + 1)),
                                       "motivo": "classificado para leitura, mas não está no "
                                                 "manifesto do preprocessar.py"})
            else:
                for ini, fim in v.get("paginas_escritas", []):
                    escritas.update(range(ini, fim + 1))
                expl = set()
                for e in v.get("paginas_excluidas", []):
                    pags = set(range(e["de"], e["ate"] + 1))
                    if str(e.get("motivo", "")).strip():
                        reg["excluidas"].append({"paginas": faixas_txt(pags), "motivo": e["motivo"]})
                        expl |= pags
                    else:
                        pass                     # sem motivo: cai em "sem explicacao"
                resto = set(range(1, n + 1)) - escritas - expl
                if resto:
                    sem_explicacao.append({"arquivo": r["arquivo"], "rotulo": rot,
                                           "paginas": sorted(resto),
                                           "motivo": "não viraram capítulo e não têm motivo "
                                                     "de exclusão"})
                excluidas += len(expl)
            vazias = {i for i in escritas if r["chars_por_pagina"][i - 1] < CHARS_PAGINA_VAZIA}
            reg["lidas"] = faixas_txt(escritas - vazias)
            reg["nao_lidas"] = faixas_txt(vazias)
            lidas += len(escritas - vazias)
            n_nao_lidas += len(vazias)
            if vazias:
                nao_lidas.append({"rotulo": rot, "paginas": sorted(vazias),
                                  "motivo": "sem texto selecionável"})
        else:
            reg["excluidas"].append({"paginas": faixas_txt(range(1, n + 1)),
                                     "motivo": f"{CLASSES[a['classe']]} — {a['motivo']}"})
            excluidas += n
        contas.append(reg)

    # 2a lista: itens do sumario sem arquivo ou cujo arquivo nao abre
    itens_faltam = []
    arquivo_do_item = {}
    for it in cls.get("itens", []):
        arqs = it.get("arquivos", [])
        if not arqs:
            itens_faltam.append({"item": it["item"], "titulo": it["titulo"],
                                 "motivo": "não está nos arquivos recebidos"})
        for arq in arqs:
            arquivo_do_item.setdefault(arq, it)
    for na in nao_abrem:
        it = arquivo_do_item.get(na["arquivo"])
        item, titulo = ((it["item"], it["titulo"]) if it else
                        (na.get("item") or f"arquivo {Path(na['arquivo']).name}", "sem item no sumário"))
        if not any(x["item"] == item and x["motivo"] == "não abre" for x in itens_faltam):
            itens_faltam.append({"item": item, "titulo": titulo, "motivo": "não abre",
                                 "arquivo": na["arquivo"]})

    # itens que a skill nao leu (9.2): os da 2a lista + estudos sem texto legivel
    nao_lidos_92 = [dict(x) for x in itens_faltam]
    provas_por = {r["arquivo"]: r for r in provas["arquivos"]}
    for it in cls.get("itens", []):
        for arq in it.get("arquivos", []):
            r = provas_por.get(arq)
            a = por_cls.get(arq, {})
            if r and r["abre"] and a.get("classe") == "estudo" and r["paginas"] and \
                    r["paginas_sem_texto"] / r["paginas"] >= FRACAO_SEM_TEXTO_ESCANEADO:
                nao_lidos_92.append({"item": it["item"], "titulo": it["titulo"],
                                     "motivo": "não tem texto legível", "arquivo": arq})

    soma = lidas + n_nao_lidas + excluidas
    sem_expl_n = sum(len(s["paginas"]) for s in sem_explicacao)
    return {"total_paginas": total, "lidas": lidas, "nao_puderam_ser_lidas": n_nao_lidas,
            "excluidas_com_motivo": excluidas, "sem_explicacao": sem_expl_n,
            "soma_fecha": soma == total and not sem_explicacao,
            "por_arquivo": contas, "lista_paginas_nao_lidas": nao_lidas,
            "lista_itens_faltam": itens_faltam, "itens_nao_lidos_92": nao_lidos_92,
            "paginas_sem_explicacao": sem_explicacao,
            "sumario_legivel": bool(cls.get("sumario", {}).get("legivel")),
            "nome_engana": [a for a in cls["arquivos"] if a.get("nome_engana")],
            "nao_pdf": provas.get("nao_pdf", [])}


def perguntas(c) -> list:
    """Os textos aprovados (2.7 e complementos de 13 e 14/10), palavra por palavra."""
    out = []
    if not c["sumario_legivel"]:
        out.append("O sumário do EIA não pôde ser lido. Sem ele, a skill não consegue conferir "
                   "se faltam volumes ou anexos. Continuar mesmo assim?")
    partes = []
    if c["lista_paginas_nao_lidas"]:
        n = sum(len(x["paginas"]) for x in c["lista_paginas_nao_lidas"])
        lista = "; ".join(f"{x['rotulo']} {faixas_txt(x['paginas'])} ({x['motivo']})"
                          for x in c["lista_paginas_nao_lidas"])
        partes.append(f"{n} páginas do EIA não puderam ser lidas: {lista}." if n != 1 else
                      f"1 página do EIA não pôde ser lida: {lista}.")
    if c["lista_itens_faltam"]:
        m = len(c["lista_itens_faltam"])
        lista = "; ".join(f"{x['item']} ({x['titulo']})" for x in c["lista_itens_faltam"])
        partes.append(f"O sumário do EIA lista {m} itens que não estão nos arquivos recebidos "
                      f"ou não abrem: {lista}." if m != 1 else
                      f"O sumário do EIA lista 1 item que não está nos arquivos recebidos "
                      f"ou não abre: {lista}.")
    if partes:
        out.append(" ".join(partes) + " Continuar mesmo assim?")
    return out


def relatorio_md(c, perg) -> str:
    L = [f"Total de páginas dos PDFs que abrem: **{c['total_paginas']}** — lidas "
         f"{c['lidas']}, que não puderam ser lidas {c['nao_puderam_ser_lidas']}, excluídas com "
         f"motivo {c['excluidas_com_motivo']}, sem explicação {c['sem_explicacao']}. "
         + ("**A soma fecha.**" if c["soma_fecha"] else "**A SOMA NÃO FECHA — a geração falhou.**"),
         "", "| Arquivo | Rótulo | Páginas | Lidas | Não puderam ser lidas | Excluídas (motivo) |",
         "|---|---|---|---|---|---|"]
    for r in c["por_arquivo"]:
        if not r.get("abre", True) and r["paginas"] == 0 and "classe" not in r:
            L.append(f"| `{r['arquivo']}` | — | não abre: {r['motivo']} | | | |")
            continue
        exc = "; ".join(f"{e['paginas']}: {e['motivo']}" for e in r["excluidas"])
        L.append(f"| `{r['arquivo']}` | {r['rotulo']} | {r['paginas']} | {r['lidas'] or '—'} | "
                 f"{r['nao_lidas'] or '—'} | {exc or '—'} |")
    L += ["", "**Primeira lista — páginas que não puderam ser lidas:**"]
    L += [f"- {x['rotulo']} {faixas_txt(x['paginas'])} ({x['motivo']})"
          for x in c["lista_paginas_nao_lidas"]] or ["- nenhuma"]
    L += ["", "**Segunda lista — itens do sumário que não estão nos arquivos recebidos ou não abrem:**"]
    L += [f"- {x['item']} ({x['titulo']}): {x['motivo']}" for x in c["lista_itens_faltam"]] or ["- nenhum"]
    L += ["", "**Itens do sumário que a skill não leu (para a pendência da 9.2):**"]
    L += [f"- {x['item']} ({x['titulo']}): {x['motivo']}" for x in c["itens_nao_lidos_92"]] or ["- nenhum"]
    if c["paginas_sem_explicacao"]:
        L += ["", "**Páginas sem explicação (fazem a geração falhar):**"]
        L += [f"- {x['rotulo']} {faixas_txt(x['paginas'])}: {x['motivo']}"
              for x in c["paginas_sem_explicacao"]]
    if c["nome_engana"]:
        L += ["", "**Arquivos cujo conteúdo não bate com o nome:**"]
        L += [f"- `{a['arquivo']}`: {a['nome_engana']}" for a in c["nome_engana"]]
    if c["nao_pdf"]:
        L += ["", f"**Arquivos que não são PDF** (não contam páginas): {len(c['nao_pdf'])} — "
              + "; ".join(f"`{x}`" for x in c["nao_pdf"])]
    L += ["", "**Perguntas da Fase 0:**"] + ([f"> {q}" for q in perg] or ["- nenhuma"])
    return "\n".join(L)


def conferir(pp) -> int:
    provas = carregar(pp, "fase0-provas.json")
    cls = carregar(pp, "classificacao-fase0.json")
    erros = conferir_classificacao(provas, cls)
    if erros:
        print("FALHOU — classificação da Fase 0 incompleta:")
        for e in erros:
            print(f"  — {e}")
        return 1
    manifesto = json.loads(pp.manifesto.read_text(encoding="utf-8")) if pp.manifesto.exists() \
        else {"volumes": []}
    c = prestar_contas(provas, cls, manifesto)
    perg = perguntas(c)
    c["perguntas"] = perg
    (pp.trabalho / "prestacao-de-contas-fase0.json").write_text(
        json.dumps(c, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    pasta_projeto.registrar_no_relatorio(pp, "Fase 0 — prestação de contas", relatorio_md(c, perg))
    print(f"Fase 0: {c['total_paginas']} páginas — lidas {c['lidas']}, não puderam ser lidas "
          f"{c['nao_puderam_ser_lidas']}, excluídas com motivo {c['excluidas_com_motivo']}, "
          f"sem explicação {c['sem_explicacao']}.")
    if not c["soma_fecha"]:
        print("FALHOU — a soma das páginas não fecha com o total dos PDFs. Páginas sem explicação:")
        for x in c["paginas_sem_explicacao"]:
            print(f"  — {x['rotulo']} {faixas_txt(x['paginas'])}: {x['motivo']}")
        return 1
    if perg:
        print("PERGUNTA ao engenheiro (texto aprovado; registrado no relatório da execução):")
        for q in perg:
            print(f"  {q}")
        import tempo                                   # 2.12: quem pergunta marca o comeco da espera
        tempo.anotar(pp, "espera", texto=" ".join(perg))
        return 3
    print("OK — todas as páginas lidas ou excluídas com motivo; nenhuma pergunta.")
    return 0


# --------------------------------------------------------------------------- #
# autoteste (PDFs sinteticos; nada do EIA)
# --------------------------------------------------------------------------- #
def autoteste() -> int:
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        eia = td / "eia"
        eia.mkdir()

        def pdf(nome, textos):
            d = fitz.open()
            for t in textos:
                pg = d.new_page()
                if t:
                    pg.insert_text((72, 72), t)
            d.save(eia / nome)

        pdf("vol1.pdf", ["SUMARIO\nAnexo I - Estudo de fauna\nAnexo II - Espeleologia",
                         "Capitulo 1 texto do volume com bastante conteudo",
                         "", "Capitulo 2 texto do volume com bastante conteudo"])
        pdf("anexo-I.pdf", ["Anexo I Estudo de fauna texto corrido longo"] * 2)
        (eia / "nulo.pdf").write_bytes(b"\x00" * 2048)
        pp = pasta_projeto.PastaProjeto(td / "proj")
        pp.trabalho.mkdir(parents=True)
        provas = juntar(eia, pp)
        ok = True

        def caso(nome, cond):
            nonlocal ok
            ok &= bool(cond)
            print(f"[{'PASS' if cond else 'FAIL'}] {nome}")

        caso("nulo detectado como 'não abre'",
             any(not r["abre"] and "nulo" in r["motivo_nao_abre"] for r in provas["arquivos"]))
        caso("página de sumário encontrada", provas["sumario"])
        cls = {"sumario": {"legivel": True},
               "itens": [{"item": "Anexo I", "titulo": "Estudo de fauna", "arquivos": ["anexo-I.pdf"]},
                         {"item": "Anexo II", "titulo": "Espeleologia", "arquivos": []},
                         {"item": "Anexo III", "titulo": "Laudos", "arquivos": ["nulo.pdf"]}],
               "arquivos": [{"arquivo": "vol1.pdf", "classe": "volume_texto", "rotulo": "Vol I",
                             "motivo": "volume de texto"},
                            {"arquivo": "anexo-I.pdf", "classe": "estudo",
                             "rotulo": "Anexo I", "motivo": "estudo"},
                            {"arquivo": "nulo.pdf", "item": "Anexo III"}]}
        caso("classificação sem motivo é recusada",
             conferir_classificacao(provas, dict(cls, arquivos=[dict(cls["arquivos"][0], motivo="")]
                                                 + cls["arquivos"][1:])))
        man = {"volumes": [{"arquivo": "vol1.pdf", "paginas_escritas": [[1, 2]],
                            "paginas_excluidas": []},
                           {"arquivo": "anexo-I.pdf", "paginas_escritas": [[1, 2]],
                            "paginas_excluidas": []}]}
        c = prestar_contas(provas, cls, man)
        caso("página sem destino faz a soma NÃO fechar (vol1 pp. 3–4)",
             not c["soma_fecha"] and c["paginas_sem_explicacao"][0]["paginas"] == [3, 4])
        man["volumes"][0]["paginas_escritas"] = [[1, 4]]
        c = prestar_contas(provas, cls, man)
        caso("com tudo escrito a soma fecha", c["soma_fecha"])
        caso("página vazia lida vai à 1ª lista (vol1 p. 3)",
             c["lista_paginas_nao_lidas"] and c["lista_paginas_nao_lidas"][0]["paginas"] == [3])
        caso("item ausente e item nulo vão à 2ª lista",
             {x["item"] for x in c["lista_itens_faltam"]} == {"Anexo II", "Anexo III"})
        q = perguntas(c)
        caso("texto da pergunta com as duas partes",
             q and q[-1].startswith("1 página do EIA não pôde ser lida: Vol I p. 3 "
                                    "(sem texto selecionável). O sumário do EIA lista 2 itens")
             and q[-1].endswith("Continuar mesmo assim?"))
        c2 = prestar_contas(provas, dict(cls, sumario={"legivel": False}), man)
        caso("sumário ilegível gera a pergunta própria",
             perguntas(c2)[0].startswith("O sumário do EIA não pôde ser lido."))
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("passo", nargs="?", choices=["juntar", "plano", "conferir"])
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--eia-dir", help="pasta do EIA (so leitura)")
    ap.add_argument("--incluir", action="append",
                    help="(testes) so os arquivos cujo caminho relativo casa com o padrao glob")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    if not args.passo:
        ap.error("informe o passo: juntar, plano ou conferir")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    if args.passo == "juntar":
        if not args.eia_dir:
            ap.error("juntar exige --eia-dir")
        provas = juntar(Path(args.eia_dir), pp, args.incluir)
        n = len(provas["arquivos"])
        print(f"OK provas de {n} PDF(s): trabalho/fase0-provas.json e .md; "
              f"{len(provas['sumario'])} página(s) de sumário em trabalho/fase0-sumario.md")
        return 0
    if args.passo == "plano":
        leitura = plano(pp)
        print(f"OK plano de leitura: {len(leitura['ler'])} arquivo(s) para ler, "
              f"{len(leitura['administrativos'])} administrativo(s) só para a página de "
              "identificação -> trabalho/fase0-leitura.json")
        print(f"Próximo: python .claude/skills/rima/scripts/preprocessar.py --plano-fase0 "
              f"--pasta-projeto {args.pasta_projeto}")
        return 0
    return conferir(pp)


if __name__ == "__main__":
    sys.exit(main())
