#!/usr/bin/env python3
"""Confere o ambiente da maquina contra o ambiente FIXADO da skill rima.

Fonte da verdade: `ambiente/requirements.txt` (pacotes Python, com versao exata) e
`ambiente/ambiente.json` (Python, pandoc, Pango e as fontes com sha256). As versoes
fixadas sao as da maquina que produziu o resultado conhecido: versao de dependencia ja
mudou uma decisao deste projeto (pandoc 3.1 x 3.9), e ambiente nao declarado produz
resultado sutilmente diferente em cada maquina — o erro silencioso.

O que confere, item a item (OK | DIVERGENTE | AUSENTE):
  - versao do Python;
  - cada pacote do requirements.txt (versao exata);
  - pandoc no PATH e a versao;
  - o WeasyPrint IMPORTAVEL no Python (o gerar_pdf.py o importa; o executavel `weasyprint` nunca e
    chamado — ja teve a execucao negada no Git Bash);
  - a versao do Pango que o WeasyPrint carrega (a biblioteca que quebra as linhas);
  - as fontes vendorizadas em assets/fontes/ (sha256) e o fonts.conf hermetico;
  - PROVA DE FONTE: gera um PDF minimo com o fonts.conf hermetico e confere que as
    fontes embutidas sao SO Source Serif 4, Source Serif 4 Display e Source Sans 3. Com o fontconfig
    hermetico, uma familia ausente cairia noutra fonte do diretorio sem erro — por isso
    a conferencia e feita aqui, antes, e nao depois no pdffonts.

A maquina de REFERENCIA e o container de docker/Dockerfile (decisoes-arquitetura 10.1); a saida diz
em que ambiente a conferencia rodou (o container de referencia ou a maquina de quem roda). Dentro do
container: `.claude/skills/rima/docker/render.sh python .claude/skills/rima/scripts/verificar_ambiente.py`.

NAO instala nada. Para cada item fora do fixado, imprime a versao exata exigida e o
comando/origem para instalar — quem instala e o usuario, ou o Claude depois de mostrar a
lista e ouvir o "sim" (SKILL.md, gate de ambiente).

Saida: 0 se tudo OK; 1 se algum item diverge ou falta.

Uso:
    python verificar_ambiente.py            # tabela + o que instalar
    python verificar_ambiente.py --json     # o mesmo, em JSON
"""
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata
from pathlib import Path

SKILL_DIR = Path(__file__).resolve().parent.parent
AMBIENTE_DIR = SKILL_DIR / "ambiente"
REQUIREMENTS = AMBIENTE_DIR / "requirements.txt"
AMBIENTE_JSON = AMBIENTE_DIR / "ambiente.json"

OK, DIVERGENTE, AUSENTE = "OK", "DIVERGENTE", "AUSENTE"

# como obter cada coisa na versao exata (mostrado so para o que falta/diverge)
COMO_INSTALAR = {
    "python": "Python {v}: https://www.python.org/downloads/release/python-{vsp}/",
    "pip": "python -m pip install -r .claude/skills/rima/ambiente/requirements.txt",
    "pandoc": "pandoc {v}: https://github.com/jgm/pandoc/releases/tag/{v} "
              "(instalador do sistema; confira `pandoc --version`)",
    "weasyprint_import": "python -m pip install -r .claude/skills/rima/ambiente/requirements.txt; "
                         "no Windows, WEASYPRINT_DLL_DIRECTORIES apontando a pasta bin do MSYS2 "
                         "(onde esta o Pango)",
    "pango": "Pango {v} (biblioteca nativa do WeasyPrint). Windows: MSYS2 "
             "`pacman -S mingw-w64-ucrt-x86_64-pango` + WEASYPRINT_DLL_DIRECTORIES; "
             "macOS: `brew install pango`; Debian/Ubuntu: `apt-get install libpango-1.0-0 "
             "libpangoft2-1.0-0`. A versao exata depende do gerenciador — divergencia de "
             "Pango muda quebra de linha e paginacao",
    "fontes": "baixe das releases oficiais da Adobe (ambiente.json > fontes > origem), "
              "extraia so os TTF listados e as licencas OFL para assets/fontes/ "
              "(ver assets/fontes/README.md)",
}


def carregar_fixado():
    amb = json.loads(AMBIENTE_JSON.read_text(encoding="utf-8"))
    pacotes = {}
    for ln in REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        ln = ln.split("#", 1)[0].strip()
        m = re.match(r'^([A-Za-z0-9_.\-]+)==([^\s;]+)$', ln)
        if m:
            pacotes[m.group(1)] = m.group(2)
    return amb, pacotes


def onde_roda() -> str:
    """O container de referencia (a imagem marca RIMA_CONTAINER) ou a maquina de quem roda (10.1)."""
    if os.environ.get("RIMA_CONTAINER") or Path("/.dockerenv").exists():
        return f"container de referência ({platform.platform()})"
    return f"máquina de quem roda ({platform.platform()})"


def item(comp, fixado, encontrado, estado, instalar=None, detalhe=None):
    d = {"componente": comp, "fixado": fixado, "encontrado": encontrado, "estado": estado}
    if estado != OK and instalar:
        d["instalar"] = instalar
    if detalhe:
        d["detalhe"] = detalhe
    return d


def versao_pandoc():
    exe = shutil.which("pandoc")
    if not exe:
        return None
    r = subprocess.run([exe, "--version"], capture_output=True, text=True)
    m = re.match(r'pandoc(?:\.exe)?\s+(\S+)', r.stdout or "")
    return m.group(1) if m else (r.stdout or "?").splitlines()[0]


def versao_pango():
    """Versao do Pango que o WeasyPrint carrega, ou (None, erro)."""
    try:
        from weasyprint.text.ffi import pango  # noqa: WPS433
        n = pango.pango_version()
        return f"{n // 10000}.{(n // 100) % 100}.{n % 100}", None
    except Exception as e:  # sem weasyprint, ou sem a biblioteca nativa
        return None, f"{type(e).__name__}: {e}"


def sha256(p: Path):
    return hashlib.sha256(p.read_bytes()).hexdigest()


# PDF minimo: as tres familias, nos pesos/estilos que a cartilha usa (400, 400i, 700, 700i;
# 800 cai no Black do Sans; a Display so em negrito, no numero de abertura de secao — design 8.1). Roda em subprocesso para o FONTCONFIG_FILE valer desde
# a inicializacao do fontconfig.
_PROVA = r'''
import sys, weasyprint, pymupdf
html = """<html><body style="font-family:'Source Serif 4'">
<p>Serifa regular <i>italico</i> <b>negrito</b> <b><i>negrito italico</i></b></p>
<p style="font-family:'Source Sans 3'">Sem serifa <i>it</i> <b>negrito</b>
<b><i>bi</i></b> <span style="font-weight:800">800</span></p>
<p style="font-family:'Source Serif 4 Display';font-weight:700;font-size:88pt">5</p></body></html>"""
pdf = weasyprint.HTML(string=html).write_pdf()
doc = pymupdf.open(stream=pdf, filetype="pdf")
nomes = sorted({f[3] for p in doc for f in p.get_fonts()})
print("\n".join(nomes))
'''


def prova_de_fonte(conf: Path):
    env = dict(os.environ, FONTCONFIG_FILE=str(conf))
    r = subprocess.run([sys.executable, "-c", _PROVA], capture_output=True, text=True,
                       env=env)
    if r.returncode != 0:
        return None, (r.stderr or r.stdout).strip().splitlines()[-1:]
    nomes = [n for n in r.stdout.split("\n") if n.strip()]
    return nomes, None


def conferir():
    amb, pacotes = carregar_fixado()
    res = []

    # Python
    v = platform.python_version()
    fx = amb["python"]
    res.append(item("python", fx, v, OK if v == fx else DIVERGENTE,
                    COMO_INSTALAR["python"].format(v=fx, vsp=fx.replace(".", ""))))

    # pacotes Python
    for nome, fx in pacotes.items():
        try:
            v = metadata.version(nome)
            est = OK if v == fx else DIVERGENTE
        except metadata.PackageNotFoundError:
            v, est = None, AUSENTE
        res.append(item(f"pip:{nome}", fx, v, est, COMO_INSTALAR["pip"]))

    # pandoc
    v = versao_pandoc()
    fx = amb["pandoc"]
    res.append(item("pandoc", fx, v, AUSENTE if v is None else (OK if v == fx else DIVERGENTE),
                    COMO_INSTALAR["pandoc"].format(v=fx)))

    # weasyprint importavel (o gerar_pdf.py o importa dentro do processo; 8.3)
    try:
        import weasyprint  # noqa: F401
        imp, erro_imp = "importável", None
    except Exception as e:  # sem o pacote, ou sem a biblioteca nativa
        imp, erro_imp = None, f"{type(e).__name__}: {e}"
    res.append(item("weasyprint (importável)", "importável", imp, OK if imp else AUSENTE,
                    COMO_INSTALAR["weasyprint_import"], detalhe=erro_imp))

    # Pango
    v, erro = versao_pango()
    fx = amb["pango"]
    res.append(item("pango (nativo do weasyprint)", fx, v,
                    AUSENTE if v is None else (OK if v == fx else DIVERGENTE),
                    COMO_INSTALAR["pango"].format(v=fx), detalhe=erro))

    # fontes vendorizadas + fonts.conf
    fon = amb["fontes"]
    fdir = (AMBIENTE_DIR / fon["diretorio"]).resolve()
    for nome, h in fon["arquivos_sha256"].items():
        p = fdir / nome
        if not p.exists():
            res.append(item(f"fonte:{nome}", "sha256 " + h[:12], None, AUSENTE,
                            COMO_INSTALAR["fontes"]))
        else:
            hh = sha256(p)
            res.append(item(f"fonte:{nome}", "sha256 " + h[:12], "sha256 " + hh[:12],
                            OK if hh == h else DIVERGENTE, COMO_INSTALAR["fontes"]))
    conf = fdir / fon["fonts_conf"]
    res.append(item("fonts.conf hermetico", str(conf), str(conf) if conf.exists() else None,
                    OK if conf.exists() else AUSENTE, COMO_INSTALAR["fontes"]))

    # prova de fonte: so faz sentido com weasyprint + pymupdf + fonts.conf presentes
    if conf.exists() and all(r["estado"] != AUSENTE for r in res
                             if r["componente"] in ("pip:weasyprint", "pip:pymupdf",
                                                    "pango (nativo do weasyprint)")):
        nomes, erro = prova_de_fonte(conf)
        familias = fon["familias"] + fon.get("familias_display", [])
        esperado = " + ".join(familias)
        if nomes is None:
            res.append(item("prova de fonte (PDF minimo)", esperado, None, AUSENTE,
                            COMO_INSTALAR["fontes"], detalhe=" ".join(erro)))
        else:
            chaves = [f.replace(" ", "") for f in familias]   # SourceSerif4, SourceSans3, SourceSerif4Display
            limpo = [n.split("+", 1)[-1].replace("-", "").replace(",", "") for n in nomes]
            intrusas = [n for n, l in zip(nomes, limpo) if not any(l.startswith(c) for c in chaves)]
            faltam = [f for f, c in zip(familias, chaves)
                      if not any(l.startswith(c) for l in limpo)]
            ok = not intrusas and not faltam
            det = None if ok else (f"intrusas: {intrusas}" if intrusas else "") + \
                (f" faltam: {faltam}" if faltam else "")
            res.append(item("prova de fonte (PDF minimo)", esperado, ", ".join(nomes),
                            OK if ok else DIVERGENTE, COMO_INSTALAR["fontes"], detalhe=det))
    else:
        res.append(item("prova de fonte (PDF minimo)", " + ".join(fon["familias"]), None,
                        AUSENTE, "resolva antes os itens acima (weasyprint, pymupdf, pango, "
                        "fonts.conf)"))
    return res


def divergencias():
    """Itens fora do fixado (o gerar_pdf.py usa `conferir()`: fonte diferente falha, o resto avisa — 8.3)."""
    return [r for r in conferir() if r["estado"] != OK]


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--json", action="store_true", help="saida em JSON")
    args = ap.parse_args()

    res = conferir()
    ruins = [r for r in res if r["estado"] != OK]
    if args.json:
        print(json.dumps({"ok": not ruins, "ambiente": onde_roda(), "itens": res}, ensure_ascii=False, indent=1))
        return 0 if not ruins else 1

    print("verificar_ambiente.py — maquina x ambiente fixado da skill rima")
    print(f"fixado em: {REQUIREMENTS.relative_to(SKILL_DIR)} + {AMBIENTE_JSON.relative_to(SKILL_DIR)}")
    print(f"rodando em: {onde_roda()}\n")
    larg = max(len(r["componente"]) for r in res)
    for r in res:
        enc = r["encontrado"] if r["encontrado"] is not None else "—"
        print(f"  [{r['estado']:<10}] {r['componente']:<{larg}}  fixado: {r['fixado']}"
              f"   encontrado: {enc}")
        if r.get("detalhe"):
            print(f"  {'':<12} {'':<{larg}}  {r['detalhe']}")
    if not ruins:
        print("\nRESULTADO: OK — ambiente identico ao fixado.")
        return 0
    print(f"\nRESULTADO: {len(ruins)} item(ns) fora do fixado. NADA foi instalado.")
    print("Para ficar identico ao fixado (mostre ao usuario e confirme antes de instalar):")
    vistos = set()
    for r in ruins:
        cmd = r.get("instalar")
        if cmd and cmd not in vistos:
            vistos.add(cmd)
            print(f"  - {cmd}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
