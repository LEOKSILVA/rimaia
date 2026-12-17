#!/usr/bin/env python3
"""Fase 1.5: triagem automatica das paginas a rasterizar.

Varre as fichas (trabalho/fichas/*.md) atras de (a) paginas do bloco "Paginas
visuais relevantes" e (b) pendencias do tipo figura/tabela/quadro. Agrupa as
paginas por volume e imprime as linhas prontas de rasterizar.py (uma por volume).
Se houver indice_figuras (extrair_imagens_eia.py), resolve as "Figura X.Y.Z" citadas
nas pendencias para os arquivos de figura separados.

Registro obrigatorio (decisao 2.8): a Fase 1.5 SEMPRE grava o que fez, mesmo que nao ache
nada — o plano (trabalho/rasterizar-plano.txt), as paginas rasterizadas (o rasterizar.py
anota cada uma) e os dados extraidos (o orquestrador anota com --registrar-dados). Sem o
registro completo, `--conferir-registro` sai com 1 e a geracao falha (o consolidar.py chama).

Uso:
    python coletar_visuais.py --pasta-projeto projetos/<caso>
        grava o plano e abre trabalho/registro-fase-1-5.md
    python coletar_visuais.py --pasta-projeto projetos/<caso> --registrar-dados "<texto>"
        grava a secao "Dados extraidos" (ex.: "nenhum dado extraido"; ou um por linha)
    python coletar_visuais.py --pasta-projeto projetos/<caso> --conferir-registro

Le <pasta>/trabalho/fichas/, <pasta>/trabalho/manifesto.json, trabalho/fase0-leitura.json
(caminho de cada volume) e trabalho/indice_figuras.json (extrair_imagens_eia.py); as linhas
impressas gravam em <pasta>/trabalho/rasters/ (decisao 2.9).
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

# numero de pagina apos "p." (tolera rotulo colado: "p. Vol V-A:198" ou "p. 198")
PAG = re.compile(r'p\.\s*(?:[A-Za-z][\w ()-]{0,19}:)?(\d+)')
FIG_ID = re.compile(r'(?:Figura|FIGURA|Mapa|Carta|Quadro)\s+(\d+(?:\.\d+)+)')
PEND_VISUAL = re.compile(r'figura|tabela|quadro|rasteriz|embaralhad|coluna|c[eé]lula', re.I)


def bloco(texto, titulo_regex):
    """Extrai o corpo de uma secao '## <titulo>' ate o proximo '## '."""
    linhas = texto.split('\n')
    out, dentro = [], False
    for ln in linhas:
        if re.match(r'^##\s', ln):
            dentro = bool(re.search(titulo_regex, ln, re.I))
            continue
        if dentro:
            out.append(ln)
    return "\n".join(out)


def volume_da_ficha(texto):
    m = re.search(r'paginas:\s*"?\s*([A-Za-z][\w .\-]*?):\d', texto)
    if m:
        return m.group(1).strip()
    m = re.search(r'\[EIA\s+([A-Za-z][\w .\-]*?)\s+p\.', texto)
    return m.group(1).strip() if m else "(volume?)"


REGISTRO = "registro-fase-1-5.md"
SECOES = ("Plano", "Páginas rasterizadas", "Dados extraídos")
A_PREENCHER = "(a preencher pelo orquestrador)"


def _secoes(texto):
    out, atual = {}, None
    for ln in texto.split("\n"):
        m = re.match(r"^## (.+)$", ln)
        if m:
            atual = m.group(1).strip()
            out[atual] = []
        elif atual:
            out[atual].append(ln)
    return {k: "\n".join(v).strip() for k, v in out.items()}


def gravar_registro(pp, secoes):
    txt = ["# Registro da Fase 1.5 (dados presos em figura ou tabela)", "",
           "Gravado sempre, mesmo que nada seja rasterizado (decisão 2.8).", ""]
    for s in SECOES:
        txt += [f"## {s}", "", secoes.get(s, "") or "(nenhuma)", ""]
    (pp.trabalho / REGISTRO).write_text("\n".join(txt), encoding="utf-8", newline="\n")


def ler_registro(pp):
    p = pp.trabalho / REGISTRO
    return _secoes(p.read_text(encoding="utf-8")) if p.exists() else None


def anotar_rasterizada(pp, linha):
    """Chamado pelo rasterizar.py: uma linha por pagina rasterizada."""
    sec = ler_registro(pp) or {s: "" for s in SECOES}
    atual = sec.get("Páginas rasterizadas", "")
    atual = "" if atual in ("", "(nenhuma)") else atual + "\n"
    sec["Páginas rasterizadas"] = atual + f"- {linha}"
    gravar_registro(pp, sec)


def conferir_registro(pp):
    """Lista de problemas (vazia = registro completo)."""
    sec = ler_registro(pp)
    if sec is None:
        return [f"falta trabalho/{REGISTRO}: a Fase 1.5 não deixou registro (decisão 2.8)"]
    erros = [f"o registro da Fase 1.5 não tem a seção \"{s}\"" for s in SECOES if s not in sec]
    if sec.get("Dados extraídos", "") in ("", A_PREENCHER):
        erros.append("o registro da Fase 1.5 não diz que dados foram extraídos "
                     "(grave com --registrar-dados, mesmo que seja \"nenhum dado extraído\")")
    return erros


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap)
    ap.add_argument("--registrar-dados", help="texto da secao 'Dados extraídos' do registro")
    ap.add_argument("--conferir-registro", action="store_true")
    args = ap.parse_args()
    pp = pasta_projeto.abrir(args.pasta_projeto)

    if args.conferir_registro:
        erros = conferir_registro(pp)
        for e in erros:
            print(f"FALHOU — {e}")
        if not erros:
            print("OK registro da Fase 1.5 completo")
        return 1 if erros else 0
    if args.registrar_dados is not None:
        sec = ler_registro(pp)
        if sec is None:
            raise SystemExit("falta o registro: rode primeiro coletar_visuais.py (o plano)")
        sec["Dados extraídos"] = args.registrar_dados.strip() or "(nenhum)"
        gravar_registro(pp, sec)
        print(f"OK registro: {pp.relativo(pp.trabalho / REGISTRO)}")
        return 0

    fichas = sorted(pp.fichas.glob("*.md"))
    if not fichas:
        raise SystemExit(f"Nenhuma ficha em {pp.fichas}")

    # rotulo -> caminho do PDF (plano da Fase 0) e indice de figuras (pasta de imagens)
    vol_arquivo, indice_fig = {}, {}
    plano = pp.trabalho / "fase0-leitura.json"
    if plano.exists():
        for e in json.loads(plano.read_text(encoding="utf-8")).get("ler", []):
            vol_arquivo[e["rotulo"]] = e["caminho"]
    elif pp.manifesto.exists():
        for v in json.loads(pp.manifesto.read_text(encoding="utf-8")).get("volumes", []):
            if v.get("rotulo"):
                vol_arquivo[v["rotulo"]] = v.get("volume", "")
    idx = pp.trabalho / "indice_figuras.json"
    if idx.exists():
        indice_fig = json.loads(idx.read_text(encoding="utf-8"))

    por_volume = {}       # rotulo -> set(paginas)
    figuras_sep = {}      # id_figura -> [ocorrencias]
    for f in fichas:
        txt = f.read_text(encoding="utf-8")
        vol = volume_da_ficha(txt)
        visuais = bloco(txt, r'P[aá]ginas visuais')
        pend = bloco(txt, r'Pend[eê]ncias')
        paginas = set()
        for m in PAG.finditer(visuais):
            paginas.add(int(m.group(1)))
        for ln in pend.split('\n'):
            if PEND_VISUAL.search(ln):
                for m in PAG.finditer(ln):
                    paginas.add(int(m.group(1)))
                for fm in FIG_ID.finditer(ln):
                    fid = fm.group(1)
                    if fid in indice_fig:
                        figuras_sep.setdefault(fid, indice_fig[fid])
        if paginas:
            por_volume.setdefault(vol, set()).update(paginas)

    out = ["# Fase 1.5 — paginas candidatas a rasterizacao (confira antes de rodar)", ""]
    total = 0
    for vol in sorted(por_volume):
        pags = sorted(por_volume[vol])
        total += len(pags)
        arq = vol_arquivo.get(vol, f"<pdf do volume {vol}>")
        specs = ",".join(str(p) for p in pags)
        out += [f"## {vol}  ({len(pags)} paginas)",
                f'python .claude/skills/rima/scripts/rasterizar.py "{arq}" '
                f'--paginas {specs} --pasta-projeto {args.pasta_projeto} --dpi 150', ""]
    if figuras_sep:
        out.append("# Figuras em OUTRO ARQUIVO (resolvidas pelo indice_figuras da pasta de imagens):")
        for fid, ocs in sorted(figuras_sep.items()):
            out.append(f"#   {ocs[0].get('tipo', 'Figura')} {fid} -> "
                       + "; ".join(f"{o['arquivo']} p. {o['pagina']}" for o in ocs))
    out.append(f"# Total: {total} paginas em {len(por_volume)} volume(s)"
               + (f" + {len(figuras_sep)} figura(s) em outro arquivo" if figuras_sep else ""))
    plano_txt = "\n".join(out) + "\n"
    (pp.trabalho / "rasterizar-plano.txt").write_text(plano_txt, encoding="utf-8", newline="\n")
    print(plano_txt)
    resumo = (f"{total} página(s) candidata(s) em {len(por_volume)} volume(s); plano em "
              "trabalho/rasterizar-plano.txt" if total or figuras_sep else
              "nenhuma página candidata a rasterização nas fichas")
    gravar_registro(pp, {"Plano": resumo, "Páginas rasterizadas": "(nenhuma)",
                         "Dados extraídos": A_PREENCHER})
    print(f"# registro aberto: {pp.relativo(pp.trabalho / REGISTRO)} — anote os dados extraídos "
          "com --registrar-dados (mesmo que nenhum)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
