#!/usr/bin/env python3
"""ANALISAR: os mapas obrigatorios achados PELA LEGENDA, nunca pelo desenho (decisao 6.4,
complemento de 14/10, b; checklist, bloco A, "Paragrafo unico (ilustracao)").

Procura, em todas as paginas do RIMA (um ou varios PDFs), linha de texto PERTO de uma imagem
ou de um desenho (a mesma prova pelo conteudo da pasta de imagens, 6.3, item 5) que contenha
"mapa", "localização" ou "área(s) de influência" — sem diferenca de maiuscula nem de plural.
Legenda solta, sem figura ao lado, NAO conta (e listada a parte). Qual mapa e qual:
"localização" -> mapa de localizacao; "área(s) de influência" -> mapa das areas de influencia;
so "mapa" -> indeterminado (o conferente decide pelo trecho ao redor). Num rascunho da propria
skill, o aviso de insercao NAO conta como mapa: a saida anota "há aviso de inserção".

Grava trabalho/analisar/<nome>-<carimbo>/mapas.json (a pasta da rodada). So le o RIMA.

Uso:
    python achar_mapas_rima.py --pasta-projeto projetos/<caso> --nome <nome> \\
        --carimbo AAAA-MM-DD-HHhMM --rima <pdf> [--rima <pdf> ...] [--partes "Parte 1,..."]
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402
import extrair_imagens_eia as ext  # noqa: E402

fitz = ext.fitz
RE_LOC = re.compile(r"localiza[cç][aã]o", re.I)
RE_AREAS = re.compile(r"[aá]reas?\s+de\s+influ[eê]ncia", re.I)
RE_MAPA = re.compile(r"\bmapas?\b", re.I)
RE_AVISO = re.compile(r"INSERIR AQUI O MAPA (DE LOCALIZAÇÃO|DAS ÁREAS DE INFLUÊNCIA)")
# o que e LEGENDA (e nao texto corrido perto de uma figura): linha que comeca com tipo +
# numero ("FIGURA 1.1:", "Mapa 3 –"), com "Mapa" ou com "Legenda:" (os jeitos da 3.2, item 7)
RE_E_LEGENDA = re.compile(r"^\s*(?:(?:figura|foto|mapa|carta|quadro|gr[aá]fico|prancha|desenho)s?\s+\d|"
                          r"mapas?\b|legenda\s*:)", re.I)


def tipo_da_legenda(txt):
    if RE_LOC.search(txt):
        return "localização"
    if RE_AREAS.search(txt):
        return "áreas de influência"
    if RE_MAPA.search(txt):
        return "indeterminado (só 'mapa')"
    return None


def achar(pdfs, partes):
    achados, soltas, avisos = [], [], []
    for pdf, parte in zip(pdfs, partes):
        doc = fitz.open(pdf)
        for pno in range(doc.page_count):
            pg = doc.load_page(pno)
            ims = [i for i in ext.imagens_da_pagina(doc, pg)
                   if max(i["bbox"].width, i["bbox"].height) >= ext.LADO_MINIMO_PT]
            regioes = [g for g, _ in ext.agrupar([i["bbox"] for i in ims])] + ext.desenhos_da_pagina(pg)
            regioes = [r for r in regioes if r.get_area() >= ext.AREA_MINIMA_DESENHO]
            d = pg.get_text("dict")
            for b in d.get("blocks", []):
                if b.get("type") != 0:
                    continue
                for ln in b.get("lines", []):
                    txt = "".join(s["text"] for s in ln.get("spans", [])).strip()
                    if RE_AVISO.search(txt):
                        avisos.append({"parte": parte, "pagina": pno + 1, "texto": txt})
                        continue
                    tipo = tipo_da_legenda(txt)
                    if not tipo or len(txt) > 200 or not RE_E_LEGENDA.match(txt):
                        continue
                    r = fitz.Rect(ln["bbox"])
                    perto = [g for g in regioes if ext.distancia(g, r) <= ext.DISTANCIA_MAXIMA]
                    reg = {"parte": parte, "pagina": pno + 1, "legenda": txt, "tipo": tipo}
                    (achados if perto else soltas).append(reg)
        doc.close()
    return achados, soltas, avisos


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap)
    ap.add_argument("--nome", required=True)
    ap.add_argument("--carimbo", required=True, help="o da rodada, fixado no comeco do modo")
    ap.add_argument("--rima", action="append", required=True)
    ap.add_argument("--partes", default="")
    args = ap.parse_args()
    pp = pasta_projeto.abrir(args.pasta_projeto)
    partes = [p.strip() for p in args.partes.split(",") if p.strip()] or [""] * len(args.rima)
    achados, soltas, avisos = achar(args.rima, partes)
    out = {"com_figura_ao_lado": achados, "legenda_solta_sem_figura": soltas,
           "avisos_de_insercao": avisos,
           "anotacao": "há aviso de inserção" if avisos else ""}
    d = pp.dir_analise(args.nome, args.carimbo)
    d.mkdir(parents=True, exist_ok=True)
    (d / "mapas.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    por = {}
    for a in achados:
        por[a["tipo"]] = por.get(a["tipo"], 0) + 1
    print(f"OK mapas pela legenda: {por or 'nenhum'}; {len(soltas)} legenda(s) solta(s) sem figura; "
          f"{len(avisos)} aviso(s) de inserção -> {pp.relativo(d / 'mapas.json')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
