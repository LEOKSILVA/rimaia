#!/usr/bin/env python3
"""Conferente das gravacoes de texto da skill (decisoes-arquitetura 11.10, complemento de 27/10, b).

No Windows, o Python em modo texto troca cada "\\n" por "\\r\\n" ao gravar, a menos que a chamada
diga newline="\\n"; o pandoc grava com a quebra do sistema quando escreve num arquivo (-o), a menos
que receba --eol=lf. O arquivo abre e funciona do mesmo jeito, e o esquecimento passa calado — por
isso este conferente le o CODIGO dos scripts da skill (a arvore do Python, sem rodar nada) e FALHA,
com arquivo e linha, em cada:
  - write_text(...) sem newline;
  - open(...), Path.open(...), os.fdopen(...) ou tempfile.NamedTemporaryFile(...) em modo texto de
    gravacao ("w", "a", "x", sem "b") sem newline;
  - lista de comando do pandoc com -o/--output e sem --eol.

Ficam fora: o que esta dentro de uma funcao `autoteste` (pasta temporaria, apagada no fim) e as
EXCECOES abaixo, cada uma com o motivo (o arquivo nao entra no Git num projeto real, e temporario
ou e binario; 11.10, item 3 do complemento). A excecao e casada pelo arquivo, pela funcao e pelo
alvo da gravacao, nunca pela linha; excecao que nao casa com nenhuma gravacao tambem FALHA (lista
velha esconde defeito novo).

Uso:
    python verificar_gravacoes.py                 # confere scripts/*.py da skill
    python verificar_gravacoes.py --autoteste
Saidas: 0 = toda gravacao de texto grava LF; 1 = ha gravacao sem LF (ou excecao velha).
"""
from __future__ import annotations

import argparse
import ast
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True

SCRIPTS = Path(__file__).resolve().parent

# (arquivo, funcao, alvo) -> motivo. alvo = ast.unparse do que recebe a gravacao ("*" = qualquer).
EXCECOES = {
    ("preprocessar.py", "processar_volume", "arquivo"):
        "capitulos/*.txt — fora do Git (/projetos/**/capitulos/)",
    ("extrair_imagens_eia.py", "extrair", "destino / 'indice.json'"):
        "imagens-do-EIA/ — fora do Git",
    ("extrair_imagens_eia.py", "extrair", "destino / 'indice.html'"):
        "imagens-do-EIA/ — fora do Git",
    ("converter_docx_pdf.py", "converter", "css"): "temporario, apagado no fim",
    ("converter_docx_pdf.py", "converter", "pandoc"): "HTML temporario, apagado no fim",
    ("exportar_cartilha.py", "construir", "cab"): "temporario, apagado no fim",
    ("exportar_cartilha.py", "construir", "ant"): "temporario, apagado no fim",
    ("exportar_docx.py", "gerar_docx", "NamedTemporaryFile"): "temporario em trabalho/tmp/ — fora do Git",
    ("exportar_docx.py", "gerar_docx", "pandoc"): "grava .docx (binario)",
    ("converter_docx_texto.py", "_exportar_fixture", "*"): "so os autotestes usam (pasta temporaria)",
    ("verificar_marcadores.py", "saidas_reais", "*"): "so os autotestes usam (pasta temporaria)",
}

MODOS_ABERTURA = {"open": 1, "fdopen": 1, "NamedTemporaryFile": 0, "TemporaryFile": 0,
                  "SpooledTemporaryFile": 0}


def _nome(func) -> str | None:
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    return None


def _modo(no: ast.Call, nome: str):
    """Modo de abertura escrito na chamada (None = nao escrito ou nao literal)."""
    for k in no.keywords:
        if k.arg == "mode" and isinstance(k.value, ast.Constant):
            return k.value.value
    pos = MODOS_ABERTURA[nome]
    if nome == "open" and isinstance(no.func, ast.Attribute):
        pos = 0                                   # Path.open(modo)
    if len(no.args) > pos and isinstance(no.args[pos], ast.Constant):
        return no.args[pos].value
    return None


def _texto_gravacao(modo) -> bool:
    return isinstance(modo, str) and any(c in modo for c in "wax") and "b" not in modo


def gravacoes(caminho: Path) -> list:
    """[(linha, funcao, tipo, alvo)] das gravacoes de texto SEM LF, fora de `autoteste`."""
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    achados = []

    def visitar(no, funcao, em_teste):
        if isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)):
            em_teste = em_teste or no.name == "autoteste"
            if not em_teste:
                funcao = no.name if funcao == "<módulo>" else funcao
        if not em_teste:
            if isinstance(no, ast.Call):
                nome = _nome(no.func)
                kws = {k.arg for k in no.keywords}
                if nome == "write_text" and "newline" not in kws:
                    achados.append((no.lineno, funcao, "write_text sem newline", ast.unparse(no.func.value)))
                elif nome in MODOS_ABERTURA and "newline" not in kws and _texto_gravacao(_modo(no, nome)):
                    alvo = nome if nome != "open" and nome != "fdopen" else (
                        ast.unparse(no.func.value) if isinstance(no.func, ast.Attribute) and nome == "open"
                        else ast.unparse(no.args[0]) if no.args else nome)
                    achados.append((no.lineno, funcao, f"{nome}(modo texto) sem newline", alvo))
            if isinstance(no, ast.List) and no.elts and isinstance(no.elts[0], ast.Constant) \
                    and no.elts[0].value == "pandoc":
                consts = [e.value for e in no.elts if isinstance(e, ast.Constant) and isinstance(e.value, str)]
                if any(c in ("-o", "--output") or c.startswith("--output=") for c in consts) \
                        and not any(c.startswith("--eol") for c in consts):
                    achados.append((no.lineno, funcao, "pandoc -o sem --eol", "pandoc"))
        for filho in ast.iter_child_nodes(no):
            visitar(filho, funcao, em_teste)

    visitar(arvore, "<módulo>", False)
    return sorted(set(achados))


def conferir(pasta: Path, excecoes: dict) -> tuple:
    """(defeitos, excecoes_usadas, excecoes_velhas)."""
    defeitos, usadas = [], set()
    for arq in sorted(pasta.glob("*.py")):
        for linha, funcao, tipo, alvo in gravacoes(arq):
            chave = next((k for k in ((arq.name, funcao, alvo), (arq.name, funcao, "*")) if k in excecoes), None)
            if chave:
                usadas.add(chave)
            else:
                defeitos.append(f"{arq.name}:{linha} ({funcao}): {tipo} — {alvo}")
    velhas = [f"{a} ({f}): {alvo}" for (a, f, alvo) in excecoes if (a, f, alvo) not in usadas]
    return defeitos, usadas, velhas


def relatar(defeitos, usadas, velhas, excecoes) -> int:
    for d in defeitos:
        print(f"FALHOU — {d}")
    for v in velhas:
        print(f"FALHOU — exceção que não casa com nenhuma gravação (lista velha): {v}")
    if defeitos or velhas:
        print(f"{len(defeitos)} gravação(ões) de texto sem LF; {len(velhas)} exceção(ões) velha(s).")
        return 1
    print(f"OK — toda gravação de texto fora dos autotestes grava LF; {len(usadas)} exceção(ões) com motivo:")
    for k in sorted(usadas):
        print(f"  - {k[0]} ({k[1]}): {k[2]} — {excecoes[k]}")
    return 0


# --------------------------------------------------------------------------- #
PLANTADO = '''
import os, subprocess, tempfile
from pathlib import Path

def grava(p, d):
    p.write_text("a\\nb\\n", encoding="utf-8")                      # ERRO 1
    p.write_text("a\\n", encoding="utf-8", newline="\\n")           # ok
    with open(p, "w", encoding="utf-8") as f:                      # ERRO 2
        f.write("x")
    with open(p, "wb") as f:                                       # ok (binario)
        f.write(b"x")
    with open(p, encoding="utf-8") as f:                           # ok (leitura)
        f.read()
    with p.open("a", encoding="utf-8") as f:                       # ERRO 3
        f.write("x")
    with tempfile.NamedTemporaryFile("w", suffix=".md") as f:      # ERRO 4
        f.write("x")
    with tempfile.NamedTemporaryFile(suffix=".md") as f:           # ok (padrao binario)
        f.write(b"x")
    subprocess.run(["pandoc", "a.docx", "-t", "markdown", "-o", "a.md"])                 # ERRO 5
    subprocess.run(["pandoc", "a.docx", "-t", "markdown", "--eol=lf", "-o", "a.md"])     # ok
    cmd = ["pandoc", "a.md", "--output", "b.html"]                                       # ERRO 6
    subprocess.run(["pandoc", "-f", "json", "-t", "html5"], input="{}")                  # ok (stdout)
    (d / "temp.txt").write_text("x\\n", encoding="utf-8")                               # excecao

def autoteste():
    Path("x").write_text("a\\n")                                   # ignorado (autoteste)
    def interno():
        open("y", "w").write("b")                                  # ignorado (dentro do autoteste)
'''


def autoteste() -> int:
    ok = True

    def caso(n, c, extra=""):
        nonlocal ok
        ok &= bool(c)
        print(f"[{'PASS' if c else 'FAIL'}] {n}" + (f" — {extra}" if not c and extra else ""))

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        (td / "plantado.py").write_text(PLANTADO, encoding="utf-8", newline="\n")
        exc = {("plantado.py", "grava", "d / 'temp.txt'"): "temporario"}
        defeitos, usadas, velhas = conferir(td, exc)
        linhas = sorted(int(d.split(":")[1].split()[0]) for d in defeitos)
        esperadas = [i + 1 for i, ln in enumerate(PLANTADO.splitlines()) if "# ERRO" in ln]
        caso("pega os 6 erros plantados, nas linhas certas", linhas == esperadas, f"{linhas} != {esperadas}")
        caso("os tipos: write_text, open, Path.open, NamedTemporaryFile, pandoc -o, pandoc --output",
             sum("write_text" in d for d in defeitos) == 1 and sum("open(modo" in d for d in defeitos) == 2
             and sum("NamedTemporaryFile" in d for d in defeitos) == 1
             and sum("pandoc" in d for d in defeitos) == 2, "\n".join(defeitos))
        caso("nada dentro de autoteste (nem de função aninhada nele)", not any("autoteste" in d for d in defeitos))
        caso("a exceção com motivo é usada e não vira defeito", usadas == set(exc) and not velhas)
        _, _, velhas2 = conferir(td, {**exc, ("plantado.py", "grava", "outra"): "x"})
        caso("exceção que não casa com nada falha (lista velha)", velhas2 == ["plantado.py (grava): outra"])
        caso("saída 1 com defeito", relatar(defeitos, usadas, velhas, exc) == 1)
        (td / "plantado.py").write_text("from pathlib import Path\n\ndef f(p):\n    p.write_text('x', newline='\\n')\n",
                                        encoding="utf-8", newline="\n")
        d2, u2, v2 = conferir(td, {})
        caso("saída 0 sem defeito", relatar(d2, u2, v2, {}) == 0)
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    return relatar(*conferir(SCRIPTS, EXCECOES), EXCECOES)


if __name__ == "__main__":
    sys.exit(main())
