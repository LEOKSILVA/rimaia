#!/usr/bin/env python3
"""Rasteriza paginas especificas do EIA (mapas, cartas, quadros) para analise visual.

Uso:
    python rasterizar.py eia.pdf --paginas 12,47,300-305 --pasta-projeto projetos/<caso> [--dpi 110]

Grava em <pasta>/trabalho/rasters/ (decisao 2.9).

Aceita numeros de pagina simples e faixas (300-305). Para EIAs em multiplos
volumes, rode uma vez por volume (numeros de pagina sao do PDF informado; se o
manifesto rotulou "V2:47", use o volume 2 e a pagina 47).
"""

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

try:
    import fitz
except ImportError:
    sys.exit("PyMuPDF nao instalado. Rode: pip install pymupdf")


def expandir(spec: str) -> list:
    paginas, invalidos = [], []
    for parte in spec.split(","):
        parte = parte.strip().split(":")[-1]  # tolera prefixo "V2:47" ou "Vol I-A:47"
        if not parte:
            continue
        try:
            if "-" in parte:
                a, b = (int(x) for x in parte.split("-", 1))
                lo, hi = (a, b) if a <= b else (b, a)  # tolera faixa invertida
                paginas.extend(range(lo, hi + 1))
            else:
                paginas.append(int(parte))
        except ValueError:
            invalidos.append(parte)
    for tok in invalidos:
        print(f"AVISO token de pagina invalido ignorado: {tok!r}")
    return sorted(set(paginas))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("pdf")
    ap.add_argument("--paginas", required=True, help="ex.: 12,47,300-305")
    pasta_projeto.adicionar_argumento(ap)
    ap.add_argument("--dpi", type=int, default=110,
                    help="110 e suficiente para mapas; nao exceda 150 (custo de tokens)")
    args = ap.parse_args()

    try:
        doc = fitz.open(args.pdf)
    except Exception as e:
        sys.exit(f"Nao foi possivel abrir {args.pdf}: {e} (arquivo corrompido?)")
    if doc.needs_pass:
        sys.exit(f"PDF protegido por senha: {args.pdf} (descriptografar antes)")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    dir_saida = pp.rasters
    dir_saida.mkdir(parents=True, exist_ok=True)
    import coletar_visuais  # registro da Fase 1.5 (decisao 2.8)
    zoom = args.dpi / 72

    gerados = []
    for n in expandir(args.paginas):
        if not (1 <= n <= doc.page_count):
            print(f"AVISO pagina {n} fora do documento (1-{doc.page_count}); pulada")
            continue
        pix = doc.load_page(n - 1).get_pixmap(matrix=fitz.Matrix(zoom, zoom))
        destino = dir_saida / f"{Path(args.pdf).stem}-p{n:04d}.png"
        pix.save(destino)
        gerados.append(str(destino))
        print(f"OK  p.{n} -> {destino} ({pix.width}x{pix.height})")
        coletar_visuais.anotar_rasterizada(pp, f"{Path(args.pdf).name} p. {n} -> "
                                               f"{pp.relativo(destino)} ({args.dpi} dpi)")

    if not gerados:
        sys.exit("Nenhuma pagina rasterizada.")
    doc.close()


if __name__ == "__main__":
    main()
