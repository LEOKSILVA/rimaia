#!/usr/bin/env python3
"""Copia intocada da versao da IA (decisoes-arquitetura 2.4, 2.5, 2.2).

Etapa 1 do GERAR (`--gerar`): versao-da-IA/gerar/ recebe
    RIMA-rascunho-IA.md    o texto auditado (copia de trabalho/RIMA-rascunho.md)
    RIMA-rascunho-IA.docx  a copia do .docx auditavel (RIMA-rascunho.docx)
    SHA256.txt             a impressao digital dos dois, no formato do sha256sum
os dois primeiros em modo SOMENTE-LEITURA (atributo do sistema, engenharia 6). Na pasta
principal fica so um .docx: o editavel. A impressao digital do .md e a mesma gravada na
identificacao do .docx (rima-sha256-texto-ia).

REESCREVER (`--reescrever`): versao-da-IA/reescrever-N/ (N = o proximo), com os arquivos que
o modo REESCREVER passar em --arquivo (os tres da 2.4 + trechos-da-IA.md, no RIMA da skill; a
lista de correcoes correcoes-do-rima.docx, no RIMA de terceiros) e o SHA256.txt.

`--conferir [subpasta]`: confere cada copia contra o SHA256.txt e o atributo de somente-
leitura; sai com 1 se algo mudou.

Uso:
    python guardar_versao_ia.py --pasta-projeto projetos/<caso> --gerar
    python guardar_versao_ia.py --pasta-projeto projetos/<caso> --reescrever --arquivo X [--arquivo Y]
    python guardar_versao_ia.py --pasta-projeto projetos/<caso> --conferir [gerar|reescrever-N]
"""
from __future__ import annotations

import argparse
import hashlib
import os
import shutil
import stat
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402


def sha256(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def somente_leitura(p: Path):
    os.chmod(p, stat.S_IREAD | stat.S_IRGRP | stat.S_IROTH)


def e_somente_leitura(p: Path) -> bool:
    return not os.access(p, os.W_OK)


def gravar(destino: Path, arquivos: list) -> Path:
    if destino.exists():
        raise SystemExit(f"já existe {destino}: a cópia intocada nunca é sobrescrita")
    destino.mkdir(parents=True)
    linhas = []
    for origem, nome in arquivos:
        alvo = destino / nome
        shutil.copy2(origem, alvo)
        somente_leitura(alvo)
        linhas.append(f"{sha256(alvo)}  {nome}")
    (destino / "SHA256.txt").write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="\n")
    somente_leitura(destino / "SHA256.txt")
    return destino


def conferir(pasta: Path) -> list:
    erros = []
    sha = pasta / "SHA256.txt"
    if not sha.exists():
        return [f"falta {sha}"]
    for ln in sha.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        h, nome = ln.split(None, 1)
        p = pasta / nome.strip()
        if not p.exists():
            erros.append(f"{p.name}: não existe")
            continue
        if sha256(p) != h:
            erros.append(f"{p.name}: a impressão digital mudou (a cópia intocada foi alterada)")
        if not e_somente_leitura(p):
            erros.append(f"{p.name}: deixou de ser somente-leitura")
    return erros


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap)
    ap.add_argument("--gerar", action="store_true")
    ap.add_argument("--reescrever", action="store_true")
    ap.add_argument("--arquivo", action="append", default=[])
    ap.add_argument("--conferir", nargs="?", const="gerar")
    args = ap.parse_args()
    pp = pasta_projeto.abrir(args.pasta_projeto)
    if args.conferir:
        erros = conferir(pp.versao_ia / args.conferir)
        for e in erros:
            print(f"FALHOU — {e}")
        print("OK cópia intocada confere" if not erros else "")
        return 1 if erros else 0
    if args.gerar:
        for p in (pp.rascunho_md, pp.rascunho_docx):
            if not p.exists():
                raise SystemExit(f"falta {p}")
        d = gravar(pp.versao_ia / "gerar", [(pp.rascunho_md, "RIMA-rascunho-IA.md"),
                                           (pp.rascunho_docx, "RIMA-rascunho-IA.docx")])
        print(f"OK cópia intocada: {pp.relativo(d)}/ (somente-leitura; SHA256.txt)")
        return 0
    if args.reescrever:
        n = 1
        while (pp.versao_ia / f"reescrever-{n}").exists():
            n += 1
        arqs = [(Path(a), Path(a).name) for a in args.arquivo]
        for a, _ in arqs:
            pp.dentro(a)
            if not a.exists():
                raise SystemExit(f"falta {a}")
        d = gravar(pp.versao_ia / f"reescrever-{n}", arqs)
        print(f"OK cópia intocada: {pp.relativo(d)}/")
        return 0
    ap.error("informe --gerar, --reescrever ou --conferir")


if __name__ == "__main__":
    sys.exit(main())
