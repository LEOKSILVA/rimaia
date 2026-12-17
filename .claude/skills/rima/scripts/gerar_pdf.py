#!/usr/bin/env python3
"""O PDF do RIMA: HTML de acabamento -> `RIMA.pdf` (+ `RIMA.pdf.log`), pelo WeasyPrint DENTRO do processo.

Usado pela etapa 2 (render de conferencia) e pela etapa 3 e pela previa do editor (o `RIMA.pdf`).
Tudo forma; nada de conteudo. O que decide (decisoes-arquitetura 8.1, 8.3, 10.1; design 9.3):

  1. Sem motor alternativo. Sem o WeasyPrint: para com "WeasyPrint nao instalado" (8.3). O
     executavel `weasyprint` nunca e chamado (ja teve a execucao negada no Git Bash): o motor e
     importado, com o `FONTCONFIG_FILE` posto ANTES do import (o fontconfig le a variavel ao
     iniciar) e apontando o `fonts.conf` hermetico da skill. Sem o `fonts.conf`: falha.
  2. QUALQUER falha em gerar o PDF faz a geracao falhar, com a mensagem e o log gravado — inclusive
     quando nasce de ajuste do engenheiro no HTML (8.3, complemento de 12/10). Nada de "HTML
     preservado" com saida 0.
  3. Ambiente (8.3, complemento de 12/10): arquivo de fonte com SHA-256 diferente do fixado (ou
     ausente) FALHA, dizendo qual; as outras divergencias (ex.: versao do Pango) so AVISAM — na
     saida final e no log, nao so no meio do processo.
  4. Log do motor (8.1): o registro COMPLETO do WeasyPrint vai para `<pdf>.log`, sempre, com o
     ambiente em que o PDF saiu (maquina de quem roda ou container — 10.1, complemento de 21/10);
     a saida final diz quantos avisos o motor deu; AVISO DE ANCORA (link interno sem destino, ou
     ancora definida duas vezes) FALHA a geracao — falha sempre, ate na etapa 3 (5.3, item 3).
  5. Imagens (design 9.3): so no PDF, cada imagem e reduzida a 200 dpi pelo tamanho que ocupa na
     pagina (a opcao `dpi` do WeasyPrint 70: mede o tamanho desenhado e so reduz, nunca amplia).
     O HTML e a pasta de imagens ficam com a original.
  6. A skill que gerou o PDF (13.4, complemento de 22/10, b): a versao e a impressao digital da skill
     (pasta_projeto.identificacao_skill()) vao no log de todo PDF; na etapa 3, tambem nas
     propriedades do proprio RIMA.pdf (RimaSkillVersaoEtapa3, RimaSkillImpressaoEtapa3), invisiveis
     ao leitor.

O documento renderizado (o layout que o motor paginou) e devolvido a quem chama, para as
conferencias sobre o documento real (`conferir_documento.py`) usarem o MESMO layout que virou PDF,
sem renderizar duas vezes.

`--container` (10.1, complemento de 21/10): o RIMA.pdf sai na maquina de quem roda; o container de
referencia (docker/Dockerfile, imagem `rima-referencia`) REPRODUZ o PDF do mesmo HTML em
`trabalho/container/RIMA.pdf` (com o log, que diz "container de referencia") e o compara com o
`RIMA.pdf` da raiz, pagina a pagina: numero de paginas, tamanho de cada pagina e cada linha de texto
(a quebra de linha e a paginacao sao o que muda de um ambiente para outro).

Uso:
    python gerar_pdf.py --pasta-projeto projetos/<caso>          # RIMA-acabamento.html -> RIMA.pdf
    python gerar_pdf.py --pasta-projeto projetos/<caso> --container
    python gerar_pdf.py <arquivo.html> -o <arquivo.pdf>
    python gerar_pdf.py --autoteste
Saida: 0 = PDF gravado (com --container: o container reproduz o RIMA.pdf); 1 = a geracao falhou, ou
o PDF do container difere (a mensagem diz por que e onde; o log fica ao lado do PDF).
"""
from __future__ import annotations

import argparse
import datetime
import io
import logging
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import traceback
from pathlib import Path

sys.dont_write_bytecode = True   # nada gravado fora da pasta do projeto (2.9)
AQUI = Path(__file__).resolve().parent
if str(AQUI) not in sys.path:
    sys.path.insert(0, str(AQUI))
FONTES_CONF = AQUI.parent / "assets" / "fontes" / "fonts.conf"
# o fontconfig le a variavel ao iniciar: tem de existir ANTES do primeiro import do weasyprint
os.environ.setdefault("FONTCONFIG_FILE", str(FONTES_CONF))

import pasta_projeto  # noqa: E402
from medir_layout import fonts_conf_hermetico  # noqa: E402

DPI_IMAGENS = 200                                 # design 9.3
MSG_SEM_WEASYPRINT = "WeasyPrint não instalado"   # 8.3, texto decidido
ANCORA = ("No anchor #", "Anchor defined twice")  # as duas mensagens de ancora do WeasyPrint 70
IMAGEM_REFERENCIA = "rima-referencia"            # docker/render.sh build
DOCKER_WINDOWS = Path(r"C:\Program Files\Docker\Docker\resources\bin\docker.exe")
REPOSITORIO = AQUI.parent.parent.parent.parent    # .claude/skills/rima/scripts -> raiz do repositorio


class FalhaPDF(Exception):
    """A geracao do PDF falhou: a mensagem diz por que (8.3)."""


def ambiente_em_que_roda() -> str:
    """Onde o PDF saiu (10.1, complemento de 21/10): o container de referencia ou a maquina de quem roda."""
    if os.environ.get("RIMA_CONTAINER") or Path("/.dockerenv").exists():
        return f"container de referência ({platform.platform()})"
    return f"máquina de quem roda ({platform.platform()})"


def checar_ambiente(itens: list) -> tuple[list, list]:
    """(falhas, avisos) a partir dos itens do `verificar_ambiente.conferir()` (8.3, complemento de
    12/10): arquivo de fonte (.ttf/.otf) fora do fixado e o fonts.conf ausente FALHAM; o resto avisa."""
    falhas, avisos = [], []
    for r in itens:
        if r["estado"] == "OK":
            continue
        comp = r["componente"]
        enc = r["encontrado"] if r["encontrado"] is not None else "ausente"
        linha = f"{comp}: fixado {r['fixado']}, encontrado {enc}"
        if comp.startswith("fonte:") and comp.lower().endswith((".ttf", ".otf")):
            falhas.append(f"a fonte {comp[6:]} é diferente da fixada no ambiente da skill "
                          f"({'ausente' if r['encontrado'] is None else 'SHA-256 ' + str(enc)[7:]} × "
                          f"{r['fixado']}). Com outra fonte, a paginação e o desenho do RIMA mudam.")
        elif comp == "fonts.conf hermetico":
            falhas.append("o fonts.conf da skill (assets/fontes/fonts.conf) não existe: sem ele o "
                          "motor usaria as fontes do sistema.")
        else:
            avisos.append(linha + (f" — {r['detalhe']}" if r.get("detalhe") else ""))
    return falhas, avisos


def importar_weasyprint():
    """O motor, importado no processo. Sem ele: 'WeasyPrint nao instalado' (8.3). Sem o fonts.conf
    hermetico (ou com o FONTCONFIG_FILE apontando outro arquivo): falha."""
    if not FONTES_CONF.exists():
        raise FalhaPDF("o fonts.conf da skill (assets/fontes/fonts.conf) não existe: sem ele o motor "
                       "usaria as fontes do sistema.")
    if not fonts_conf_hermetico():
        raise FalhaPDF(f"FONTCONFIG_FILE aponta {os.environ.get('FONTCONFIG_FILE')!r}, e não o fonts.conf "
                       f"da skill ({FONTES_CONF}): o PDF sairia com outras fontes.")
    try:
        import weasyprint
    except ImportError as e:
        raise FalhaPDF(f"{MSG_SEM_WEASYPRINT} ({e}).") from e
    except OSError as e:      # o pacote existe, mas falta a biblioteca nativa (Pango)
        raise FalhaPDF(f"{MSG_SEM_WEASYPRINT}: o pacote existe, mas a biblioteca nativa não carregou "
                       f"({e}). No Windows: WEASYPRINT_DLL_DIRECTORIES apontando o MSYS2.") from e
    return weasyprint


class _Coletor(logging.Handler):
    def __init__(self):
        super().__init__(level=logging.DEBUG)
        self.registros = []

    def emit(self, record):
        try:
            msg = record.getMessage()
        except Exception:   # noqa: BLE001 — mensagem mal formada nao derruba o log
            msg = str(record.msg)
        self.registros.append((record.levelname, record.name, msg))


#: propriedades do RIMA.pdf com a skill que fez a etapa 3 (13.4, complemento de 22/10, b). O WeasyPrint
#: 70 grava `metadata.custom` no dicionario Info do PDF (write_pdf(custom_metadata=True)) e tira das
#: chaves tudo o que nao e letra ou numero: por isso os nomes sem hifen.
META_VERSAO_ETAPA3 = "RimaSkillVersaoEtapa3"
META_IMPRESSAO_ETAPA3 = "RimaSkillImpressaoEtapa3"


def ler_metadados_skill(pdf: Path) -> dict:
    """As propriedades da skill gravadas no dicionario Info de um PDF (lidas do arquivo, com o PyMuPDF)."""
    import pymupdf
    out = {}
    with pymupdf.open(str(pdf)) as d:
        tipo, ref = d.xref_get_key(-1, "Info")
        if tipo != "xref":
            return out
        xref = int(ref.split()[0])
        for k in (META_VERSAO_ETAPA3, META_IMPRESSAO_ETAPA3):
            t, v = d.xref_get_key(xref, k)
            if t == "string":
                out[k] = v
    return out


def gerar(html: Path, pdf: Path, ambiente: bool = True, itens_ambiente=None, base_url=None,
          metadados_etapa3: bool = False) -> dict:
    """Renderiza `html`, grava `pdf` e `<pdf>.log`. `base_url`: a pasta de onde vem as imagens, quando o
    HTML nao esta nela (a previa do editor, em trabalho/previa/, le as imagens da raiz do projeto). Devolve um dict com `ok`, `falhas`, `avisos_motor`,
    `ancoras`, `avisos_ambiente`, `paginas`, `log`, `skill` (a versao e a impressao digital da skill que
    gerou o PDF, 13.4; vai sempre no log) e `documento` (o layout do WeasyPrint, para as
    conferencias). `metadados_etapa3`: grava a skill tambem nas propriedades do proprio PDF (etapa 3).
    Nunca levanta: toda falha vem em `falhas`, com o log gravado."""
    html, pdf = Path(html), Path(pdf)
    log_path = pdf.with_name(pdf.name + ".log")
    res = {"ok": False, "pdf": pdf, "log": log_path, "falhas": [], "avisos_motor": [], "ancoras": [],
           "avisos_ambiente": [], "paginas": 0, "documento": None, "ambiente": ambiente_em_que_roda(),
           "skill": pasta_projeto.identificacao_skill()}
    col = _Coletor()
    loggers = [logging.getLogger("weasyprint"), logging.getLogger("weasyprint.progress")]
    antes = [(lg, lg.level) for lg in loggers]
    erro_motor = None
    try:
        if ambiente:
            import verificar_ambiente
            itens = itens_ambiente if itens_ambiente is not None else verificar_ambiente.conferir()
            falhas, avisos = checar_ambiente(itens)
            res["avisos_ambiente"] = avisos
            if falhas:
                raise FalhaPDF("; ".join(falhas))
        weasyprint = importar_weasyprint()
        for lg in loggers:
            lg.addHandler(col)
            lg.setLevel(logging.DEBUG)
        if not html.exists():
            raise FalhaPDF(f"o HTML {html} não existe.")
        doc = weasyprint.HTML(filename=str(html), base_url=str(base_url) if base_url else None).render(dpi=DPI_IMAGENS)
        pdf.parent.mkdir(parents=True, exist_ok=True)
        tmp = pdf.with_name(pdf.name + ".parcial")
        if metadados_etapa3:
            doc.metadata.custom = {META_VERSAO_ETAPA3: res["skill"]["versao"],
                                   META_IMPRESSAO_ETAPA3: res["skill"]["impressao"]}
            doc.write_pdf(str(tmp), custom_metadata=True)
        else:
            doc.write_pdf(str(tmp))
        import pymupdf
        with pymupdf.open(str(tmp)) as d:
            res["paginas"] = len(d)
        if not res["paginas"]:
            raise FalhaPDF("o motor gravou um PDF sem páginas.")
        os.replace(tmp, pdf)
        res["documento"] = doc
    except FalhaPDF as e:
        res["falhas"].append(str(e))
    except Exception as e:  # noqa: BLE001 — falha do motor na conversao (8.3, item 1)
        erro_motor = traceback.format_exc()
        res["falhas"].append(f"o motor de PDF falhou na conversão: {type(e).__name__}: {e}")
    finally:
        for lg, nivel in antes:
            lg.removeHandler(col)
            lg.setLevel(nivel)
        parcial = pdf.with_name(pdf.name + ".parcial")
        if parcial.exists():
            parcial.unlink()
    res["avisos_motor"] = [(n, m) for n, _lg, m in col.registros if n in ("WARNING", "ERROR", "CRITICAL")]
    res["ancoras"] = [m for _n, m in res["avisos_motor"] if m.startswith(ANCORA)]
    if res["ancoras"]:
        res["falhas"].append(f"{len(res['ancoras'])} aviso(s) de âncora do motor (link interno quebrado ou "
                             f"âncora repetida); o primeiro: {res['ancoras'][0]}")
    res["ok"] = not res["falhas"]     # com aviso de ancora o PDF fica gravado (para ver o defeito), mas falha
    _gravar_log(log_path, html, res, col.registros, erro_motor)
    return res


def _gravar_log(log_path: Path, html: Path, res: dict, registros: list, erro_motor):
    linhas = [f"# log do motor de PDF — {datetime.datetime.now().isoformat(timespec='seconds')}",
              f"HTML: {html}", f"PDF: {res['pdf']}", f"ambiente: {res['ambiente']}",
              f"skill: versão {res['skill']['versao']}; impressão digital da skill {res['skill']['impressao']}",
              f"motor: WeasyPrint dentro do processo; FONTCONFIG_FILE={os.environ.get('FONTCONFIG_FILE')}",
              f"imagens reduzidas a {DPI_IMAGENS} dpi pelo tamanho na página (design 9.3)", ""]
    linhas.append(f"## resultado: {'OK' if res['ok'] else 'FALHOU'}; páginas: {res['paginas']}; "
                  f"avisos do motor: {len(res['avisos_motor'])}; âncora: {len(res['ancoras'])}")
    for f in res["falhas"]:
        linhas.append(f"FALHA: {f}")
    if res["avisos_ambiente"]:
        linhas.append("")
        linhas.append(f"## ambiente fora do fixado ({len(res['avisos_ambiente'])} aviso(s); não bloqueia)")
        linhas += [f"AVISO: {a}" for a in res["avisos_ambiente"]]
    linhas.append("")
    linhas.append("## registro completo do motor")
    linhas += [f"{n} {lg}: {m}" for n, lg, m in registros]
    if erro_motor:
        linhas += ["", "## erro do motor", erro_motor]
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        log_path.write_text("\n".join(linhas) + "\n", encoding="utf-8", newline="\n")
    except OSError as e:
        res["falhas"].append(f"não consegui gravar o log {log_path}: {e}")
        res["ok"] = False


def resumo(res: dict, relativo=str) -> list:
    """As linhas da saida final: avisos de ambiente e do motor NO FIM, nao so no meio (8.3, 8.1)."""
    out = []
    if res["ok"]:
        out.append(f"OK PDF: {relativo(res['pdf'])} ({res['paginas']} páginas; {res['ambiente']})")
    else:
        out += [f"FALHOU — {f}" for f in res["falhas"]]
    out.append(f"    o motor deu {len(res['avisos_motor'])} aviso(s); log completo em {relativo(res['log'])}")
    for a in res["avisos_ambiente"]:
        out.append(f"    AVISO de ambiente (não bloqueia): {a}")
    return out


# =========================================================================== #
# o container de referencia reproduz e confere (10.1)
# =========================================================================== #
def _linhas(pagina) -> list:
    return [" ".join(l.split()) for l in pagina.get_text().split("\n") if l.strip()]


def comparar_pdfs(a: Path, b: Path, limite: int = 8) -> list:
    """Diferencas entre dois PDFs, pagina a pagina: numero de paginas, tamanho de cada pagina e cada
    linha de texto. [] = iguais."""
    import pymupdf
    out = []
    with pymupdf.open(str(a)) as da, pymupdf.open(str(b)) as db:
        if len(da) != len(db):
            out.append(f"número de páginas: {len(da)} × {len(db)}")
        for i in range(min(len(da), len(db))):
            pa, pb = da[i], db[i]
            ta = (round(pa.rect.width, 1), round(pa.rect.height, 1))
            tb = (round(pb.rect.width, 1), round(pb.rect.height, 1))
            if ta != tb:
                out.append(f"p. {i + 1}: tamanho {ta[0]}×{ta[1]} pt × {tb[0]}×{tb[1]} pt")
                continue
            la, lb = _linhas(pa), _linhas(pb)
            if la != lb:
                k = next((j for j, (x, y) in enumerate(zip(la, lb)) if x != y), min(len(la), len(lb)))
                xa = la[k] if k < len(la) else "(fim da página)"
                xb = lb[k] if k < len(lb) else "(fim da página)"
                out.append(f"p. {i + 1}, linha {k + 1}: '{xa[:70]}' × '{xb[:70]}'")
    if len(out) > limite:
        out = out[:limite] + [f"e mais {len(out) - limite} diferença(s)"]
    return out


def no_container(pp) -> int:
    """Reproduz o RIMA.pdf no container de referencia e compara com o da maquina."""
    docker = shutil.which("docker") or (str(DOCKER_WINDOWS) if DOCKER_WINDOWS.exists() else None)
    if not docker:
        print("FALHOU — o Docker não foi encontrado: o container de referência precisa do Docker (10.1).")
        return 1
    if subprocess.run([docker, "image", "inspect", IMAGEM_REFERENCIA], capture_output=True).returncode != 0:
        print(f"FALHOU — a imagem {IMAGEM_REFERENCIA} não existe: construa-a com "
              ".claude/skills/rima/docker/render.sh build")
        return 1
    if not pp.acabamento_html.exists() or not pp.rima_pdf.exists():
        print("FALHOU — o container reproduz o RIMA.pdf da raiz a partir do RIMA-acabamento.html: "
              "gere o RIMA.pdf antes (etapa 3).")
        return 1
    try:
        rel = pp.raiz.relative_to(REPOSITORIO.resolve()).as_posix()
    except ValueError:
        print(f"FALHOU — a pasta do projeto precisa estar dentro do repositório ({REPOSITORIO}), que é o que o "
              "container monta.")
        return 1
    destino = pp.trabalho / "container" / "RIMA.pdf"
    destino.parent.mkdir(parents=True, exist_ok=True)
    cmd = [docker, "run", "--rm", "-v", f"{REPOSITORIO.resolve()}:/work", "-w", "/work"]
    if hasattr(os, "getuid"):
        cmd += ["--user", f"{os.getuid()}:{os.getgid()}"]
    cmd += [IMAGEM_REFERENCIA, "python", ".claude/skills/rima/scripts/gerar_pdf.py",
            f"{rel}/RIMA-acabamento.html", "-o", f"{rel}/trabalho/container/RIMA.pdf"]
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
    for linha in (r.stdout + r.stderr).splitlines():
        if linha.strip():
            print(f"    [container] {linha}")
    if r.returncode != 0 or not destino.exists():
        print(f"FALHOU — o PDF não saiu no container (saída {r.returncode}); log em {pp.relativo(destino)}.log")
        return 1
    dif = comparar_pdfs(pp.rima_pdf, destino)
    if dif:
        linhas = [f"DIFERENTE — o PDF do container ({pp.relativo(destino)}) não reproduz o {pp.relativo(pp.rima_pdf)}:"]
        linhas += [f"  — {d}" for d in dif]
        for ln in linhas:
            print(ln)
        pasta_projeto.registrar_no_relatorio(pp, "Conferência no container de referência (10.1)", "\n".join(linhas))
        return 1
    import pymupdf
    with pymupdf.open(str(destino)) as d:
        n = len(d)
    linha = (f"OK — o container de referência reproduz o {pp.relativo(pp.rima_pdf)}: {n} páginas, com o mesmo "
             f"tamanho e as mesmas linhas de texto em todas ({pp.relativo(destino)}).")
    print(linha)
    pasta_projeto.registrar_no_relatorio(pp, "Conferência no container de referência (10.1)", linha)
    return 0


# =========================================================================== #
# autoteste
# =========================================================================== #
def autoteste() -> int:
    ok_total = True

    def caso(nome, cond, det=""):
        nonlocal ok_total
        ok_total &= bool(cond)
        print(f"[{'PASS' if cond else 'FAIL'}] {nome}" + ("" if cond else f"  {det}"))

    from PIL import Image
    import pymupdf
    fam = "font-family:'Source Serif 4'"
    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        Image.new("RGB", (2000, 1000), (40, 90, 140)).save(td / "grande.png")
        Image.new("RGB", (100, 50), (140, 90, 40)).save(td / "pequena.png")
        (td / "ok.html").write_text(
            f"<html><body style=\"{fam}\"><p id='a'>Texto <a href='#a'>link</a>.</p>"
            "<img src='grande.png' style='width:50mm'><img src='pequena.png' style='width:100mm'></body></html>",
            encoding="utf-8")
        r = gerar(td / "ok.html", td / "ok.pdf", ambiente=False)
        caso("HTML bom: PDF gravado, log ao lado, documento devolvido", r["ok"] and (td / "ok.pdf").exists()
             and (td / "ok.pdf.log").exists() and r["documento"] is not None, r["falhas"])
        log = (td / "ok.pdf.log").read_text(encoding="utf-8")
        caso("log completo: ambiente e o registro do motor", "ambiente:" in log and "Step" in log)
        with pymupdf.open(td / "ok.pdf") as d:
            larg = sorted(i["width"] for i in d[0].get_image_info())
        # 50 mm a 200 dpi = 394 px; a pequena (100 px em 100 mm = 25 dpi) nunca e ampliada
        caso("imagem reduzida a 200 dpi pelo tamanho na página; a pequena não é ampliada (design 9.3)",
             larg == [100, 394], larg)

        (td / "ancora.html").write_text(f"<html><body style=\"{fam}\"><p><a href='#nao-existe'>x</a></p></body></html>",
                                        encoding="utf-8")
        r = gerar(td / "ancora.html", td / "ancora.pdf", ambiente=False)
        caso("link interno sem destino: a geração FALHA (8.1)", not r["ok"] and r["ancoras"]
             and "âncora" in r["falhas"][0], r["falhas"])

        # o motor caindo na conversao: a queda real da consulta de 02/10 (box flutuante em
        # display:grid, AttributeError em float.py) nao se reproduz num HTML minimo; o motor de
        # mentira levanta a mesma excecao, e o que se testa e o caminho da falha
        class _MotorQueCai:
            class HTML:
                def __init__(self, **_k):
                    pass

                def render(self, **_k):
                    raise AttributeError("'NoneType' object has no attribute 'position_y' (float.py)")
        salvo = sys.modules.get("weasyprint")
        sys.modules["weasyprint"] = _MotorQueCai
        try:
            r = gerar(td / "ok.html", td / "grid.pdf", ambiente=False)
        finally:
            sys.modules["weasyprint"] = salvo
        caso("motor que cai na conversão: falha com a mensagem e o log (8.3)",
             not r["ok"] and "motor de PDF falhou" in r["falhas"][0]
             and "erro do motor" in (td / "grid.pdf.log").read_text(encoding="utf-8")
             and not (td / "grid.pdf").exists(), r["falhas"])

        r = gerar(td / "nao-existe.html", td / "x.pdf", ambiente=False)
        caso("HTML que não existe: falha", not r["ok"])

        itens = [{"componente": "fonte:SourceSerif4-Regular.ttf", "fixado": "sha256 e5a4ee6a3d87",
                  "encontrado": "sha256 000000000000", "estado": "DIVERGENTE"},
                 {"componente": "pango (nativo do weasyprint)", "fixado": "1.57.1", "encontrado": "1.50.14",
                  "estado": "DIVERGENTE"}]
        r = gerar(td / "ok.html", td / "fonte.pdf", itens_ambiente=itens)
        caso("fonte com SHA-256 diferente: falha dizendo qual (8.3)", not r["ok"]
             and "SourceSerif4-Regular.ttf" in r["falhas"][0], r["falhas"])
        r = gerar(td / "ok.html", td / "pango.pdf", itens_ambiente=itens[1:])
        caso("Pango diferente: só avisa, na saída final e no log", r["ok"] and r["avisos_ambiente"]
             and any("AVISO de ambiente" in l for l in resumo(r))
             and "AVISO: pango" in (td / "pango.pdf.log").read_text(encoding="utf-8"), r["falhas"])
        r = gerar(td / "ok.html", td / "conf.pdf", itens_ambiente=[
            {"componente": "fonts.conf hermetico", "fixado": "x", "encontrado": None, "estado": "AUSENTE"}])
        caso("fonts.conf ausente: falha (8.3)", not r["ok"] and "fonts.conf" in r["falhas"][0])

        salvo = sys.modules.get("weasyprint")
        sys.modules["weasyprint"] = None          # import falha como se o pacote nao existisse
        try:
            r = gerar(td / "ok.html", td / "sem.pdf", ambiente=False)
        finally:
            if salvo is not None:
                sys.modules["weasyprint"] = salvo
            else:
                del sys.modules["weasyprint"]
        caso("sem o WeasyPrint: 'WeasyPrint não instalado', sem motor alternativo (8.3)",
             not r["ok"] and r["falhas"][0].startswith(MSG_SEM_WEASYPRINT), r["falhas"])

        conf = os.environ["FONTCONFIG_FILE"]
        os.environ["FONTCONFIG_FILE"] = str(td / "outro.conf")
        try:
            r = gerar(td / "ok.html", td / "outro.pdf", ambiente=False)
        finally:
            os.environ["FONTCONFIG_FILE"] = conf
        caso("FONTCONFIG_FILE apontando outro arquivo: falha", not r["ok"] and "FONTCONFIG_FILE" in r["falhas"][0])

        # a comparacao do --container: o mesmo PDF e igual; uma linha a mais aparece, com a pagina
        caso("comparar_pdfs: o mesmo PDF não tem diferença", comparar_pdfs(td / "ok.pdf", td / "ok.pdf") == [])
        (td / "outro.html").write_text(f"<html><body style=\"{fam}\"><p id='a'>Texto <a href='#a'>link</a>.</p>"
                                       "<p>Uma linha a mais.</p></body></html>", encoding="utf-8")
        gerar(td / "outro.html", td / "outro2.pdf", ambiente=False)
        dif = comparar_pdfs(td / "ok.pdf", td / "outro2.pdf")
        caso("comparar_pdfs: a linha que muda aparece, com a página", dif and dif[0].startswith("p. 1, linha 2"), dif)
    print("AUTOTESTE: TODOS PASS" if ok_total else "AUTOTESTE: HA FALHAS")
    return 0 if ok_total else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("html", nargs="?", help="HTML de entrada (padrão: <pasta>/RIMA-acabamento.html)")
    ap.add_argument("-o", "--saida", help="PDF de saída (padrão: <pasta>/RIMA.pdf)")
    ap.add_argument("--container", action="store_true",
                    help="reproduz o RIMA.pdf no container de referência e compara (10.1)")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        sys.exit(autoteste())
    if args.container:
        if not args.pasta_projeto:
            ap.error("--container precisa de --pasta-projeto")
        sys.exit(no_container(pasta_projeto.abrir(args.pasta_projeto)))
    if args.pasta_projeto:
        pp = pasta_projeto.abrir(args.pasta_projeto)
        html = Path(args.html) if args.html else pp.raiz / "RIMA-acabamento.html"
        pdf = Path(args.saida) if args.saida else pp.raiz / "RIMA.pdf"
        rel = pp.relativo
    elif args.html and args.saida:
        html, pdf, rel = Path(args.html), Path(args.saida), str
    else:
        ap.error("informe --pasta-projeto, ou o HTML e -o <pdf>")
    r = gerar(html, pdf)
    for linha in resumo(r, rel):
        print(linha)
    sys.exit(0 if r["ok"] else 1)


if __name__ == "__main__":
    main()
