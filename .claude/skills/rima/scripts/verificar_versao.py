#!/usr/bin/env python3
"""Trava de versao da skill rima (decisoes-arquitetura 13.4): falha se a skill mudou e a versao
nao subiu.

A versao sobe uma vez por leva, no commit que fecha a leva. Junto com o numero, o registro
(`VERSOES.md`, uma linha por versao, e `versoes/<versao>.sha256`, a lista por arquivo) guarda a
IMPRESSAO DIGITAL da skill: o SHA-256 da lista por arquivo de .claude/skills/rima/ e
.claude/agents/ (a conta esta em `pasta_projeto.py`, "Impressao digital da skill"). Quem grava um
arquivo usa `pasta_projeto.identificacao_skill()`, que decide o que gravar so pela impressao
digital; este script confere que a skill de agora e uma versao registrada.

Falha (saida 1) quando:
  a. o registro falta ou esta fora do formato: seis colunas; versao N.N; data AAAA-MM-DD;
     impressao digital de 64 hex; versao ou impressao digital repetida; versoes fora da ordem
     crescente (4.10 > 4.9); falta a lista por arquivo de uma linha, ou o SHA-256 dela nao e a
     impressao digital da linha;
  b. o numero do SKILL.md nao e o da ULTIMA linha do registro;
  c. a impressao digital calculada nao e a da linha da versao do SKILL.md: a skill mudou e a versao
     nao subiu. Lista os arquivos mudados, os novos e os que sairam, pela lista por arquivo;
  d. ha arquivo com extensao que nao esta classificada como texto nem binario;
  e. ha nome de arquivo fora do ASCII (o macOS grava o acento decomposto e o numero mudaria);
  f. com Git: arquivo que entra na impressao digital e nao esta no Git (um clone nao o teria), ou
     arquivo do Git que fica fora dela. Sem Git (ex.: no container), a conferencia e pulada e a
     saida diz isso.

No MEIO de uma leva o verificador falha de proposito (item c): a skill ja mudou e a versao ainda
nao subiu. No commit que fecha a leva ele tem de dar 0.

Na saida 1, a ultima linha e a `PERGUNTA —` que o gate de ambiente do SKILL.md mostra ao usuario,
palavra por palavra, antes de seguir (13.4, complemento de 22/10, b).

Uso:
    python verificar_versao.py                 # confere a skill (saida 0 ou 1)
    python verificar_versao.py --raiz <dir>    # confere a skill de outra pasta que contem .claude/
    python verificar_versao.py --lista [--raiz <dir>]   # imprime a lista por arquivo e a impressao
    python verificar_versao.py --registrar     # fechamento da leva: grava versoes/<versao>.sha256
                                               # da versao do SKILL.md (so se for nova e maior)
    python verificar_versao.py --autoteste
"""
from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto as pp  # noqa: E402


def _ler_lista(texto: str) -> dict:
    d = {}
    for ln in texto.splitlines():
        if ln.strip():
            h, _, rel = ln.partition("  ")
            d[rel] = h
    return d


def diferencas(lista_registrada: str, lista_atual: str) -> tuple:
    """(mudados, novos, sairam) entre duas listas por arquivo."""
    a, b = _ler_lista(lista_registrada), _ler_lista(lista_atual)
    mudados = sorted(r for r in a if r in b and a[r] != b[r])
    return mudados, sorted(set(b) - set(a)), sorted(set(a) - set(b))


def conferir_git(claude: Path, arquivos: list):
    """(erros, mensagem). Sem Git ou fora de um repositorio: ([], 'nao conferido ...')."""
    git = shutil.which("git")
    if not git:
        return [], "Git: não conferido (o git não está instalado aqui)"
    r = subprocess.run([git, "-C", str(claude), "-c", "core.quotepath=off", "ls-files", "-z", "--",
                        *pp.BASES_SKILL], capture_output=True)
    if r.returncode != 0:
        return [], "Git: não conferido (a pasta não está num repositório Git)"
    no_git = {x for x in r.stdout.decode("utf-8").split("\0") if x}
    na_impressao = {rel for rel, _ in arquivos}
    erros = [f"(f) arquivo da skill fora do Git (um clone não o teria): {rel}"
             for rel in sorted(na_impressao - no_git)]
    # o registro esta no Git e fica fora de proposito; qualquer outro (um .pyc comitado, um
    # arquivo apagado da pasta e nao do indice) e erro
    erros += [f"(f) arquivo do Git que fica fora da impressão digital: {rel}"
              for rel in sorted(no_git - na_impressao)
              if not (rel == pp.REGISTRO_MD or rel.startswith(pp.REGISTRO_LISTAS + "/"))]
    return erros, "Git: conferido"


def conferir(raiz: Path, usar_git: bool = True) -> tuple:
    """Confere a skill que esta em <raiz>/.claude. Devolve (erros, linhas de resultado)."""
    claude = Path(raiz) / ".claude"
    arquivos = pp.arquivos_skill(claude)
    erros = []
    for rel, _ in arquivos:
        if pp.tipo_arquivo(rel) is None:
            erros.append(f"(d) extensão não classificada (texto ou binário em pasta_projeto.py): {rel}")
        if not rel.isascii():
            erros.append(f"(e) nome de arquivo fora do ASCII: {rel}")
    linhas, erros_reg = pp.ler_registro(claude)
    erros += [f"(a) {e}" for e in erros_reg]
    versao = pp.versao_skill(claude / "skills" / "rima" / "SKILL.md")
    lista = pp.lista_por_arquivo(claude)
    imp = pp.impressao_de_lista(lista)
    if linhas and linhas[-1]["versao"] != versao:
        erros.append(f"(b) o SKILL.md diz {versao}, mas a última linha do registro é a "
                     f"{linhas[-1]['versao']}")
    linha = next((x for x in linhas if x["versao"] == versao), None)
    if linhas and linha is None:
        erros.append(f"(b) a versão {versao} do SKILL.md não tem linha no registro")
    if linha and linha["impressao"] != imp:
        txt = f"(c) a skill mudou depois da {versao} e a versão não subiu (impressão digital " \
              f"{imp}, registrada {linha['impressao']})"
        reg = claude / pp.REGISTRO_LISTAS / f"{versao}.sha256"
        if reg.exists():
            mud, nov, sai = diferencas(pp.ler_lista_registrada(reg), lista)
            txt += "".join(f"\n      mudou: {r}" for r in mud) + "".join(f"\n      novo: {r}" for r in nov) \
                + "".join(f"\n      saiu: {r}" for r in sai)
        erros.append(txt)
    msg_git = "Git: não conferido (--sem-git)"
    if usar_git:
        eg, msg_git = conferir_git(claude, arquivos)
        erros += eg
    res = [f"versão no SKILL.md: {versao}", f"impressão digital da skill: {imp} ({len(arquivos)} arquivos)",
           msg_git]
    return erros, res


def registrar(claude: Path = pp.CLAUDE_DIR) -> int:
    """Fechamento da leva: grava versoes/<versao do SKILL.md>.sha256. A linha do VERSOES.md e
    escrita a mao (data, commits, o que mudou, entradas), com a impressao digital impressa aqui."""
    versao = pp.versao_skill(Path(claude) / "skills" / "rima" / "SKILL.md")
    linhas, erros = pp.ler_registro(claude)
    k = pp.chave_versao(versao)
    if not k:
        print(f"FALHOU — a versão '{versao}' do SKILL.md não está no formato N.N")
        return 1
    if linhas and (any(x["versao"] == versao for x in linhas) or k <= pp.chave_versao(linhas[-1]["versao"])):
        print(f"FALHOU — a versão {versao} do SKILL.md não é nova nem maior que a última "
              f"registrada ({linhas[-1]['versao']}): suba o número antes de registrar")
        return 1
    destino = Path(claude) / pp.REGISTRO_LISTAS / f"{versao}.sha256"
    if destino.exists():
        print(f"FALHOU — {pp.REGISTRO_LISTAS}/{versao}.sha256 já existe")
        return 1
    lista = pp.lista_por_arquivo(claude)
    destino.parent.mkdir(parents=True, exist_ok=True)
    destino.write_bytes(lista.encode("utf-8"))
    print(f"OK — lista por arquivo da {versao} gravada em {pp.REGISTRO_LISTAS}/{versao}.sha256 "
          f"({lista.count(chr(10))} arquivos)")
    print(f"    impressão digital da {versao}: {pp.impressao_de_lista(lista)}")
    print("    falta a linha do VERSOES.md (versão, data, impressão digital, commits, o que mudou, entradas)")
    return 0


# =========================================================================== #
# autoteste: skills de mentira numa pasta temporaria
# =========================================================================== #
def autoteste() -> int:
    import tempfile
    ok_total = True

    def caso(nome, cond, detalhe=""):
        nonlocal ok_total
        ok_total &= bool(cond)
        print(f"  {'PASS' if cond else 'FALHA'} — {nome}" + ("" if cond else f"\n        {detalhe}"))

    def montar(raiz: Path, versao="1.0"):
        c = raiz / ".claude"
        (c / "skills/rima/scripts").mkdir(parents=True)
        (c / "skills/rima/assets").mkdir(parents=True)
        (c / "agents").mkdir(parents=True)
        (c / "skills/rima/SKILL.md").write_bytes(f"# x\n\n**Versão da skill: {versao}** — teste\n".encode())
        (c / "skills/rima/scripts/a.py").write_bytes(b"print('a')\nprint('b')\n")
        (c / "skills/rima/assets/f.ttf").write_bytes(b"\x00\x01\r\n\x02")
        (c / "skills/rima/docker").mkdir()
        (c / "skills/rima/docker/Dockerfile").write_bytes(b"FROM x\n")
        (c / "agents/ag.md").write_bytes(b"agente\n")
        return c

    def registrar_linha(c: Path, versao, data="2026-10-22", extra=""):
        lista = pp.lista_por_arquivo(c)
        (c / pp.REGISTRO_LISTAS).mkdir(exist_ok=True)
        (c / pp.REGISTRO_LISTAS / f"{versao}.sha256").write_bytes(lista.encode())
        md = c / pp.REGISTRO_MD
        if not md.exists():
            md.write_text("# Registro\n\n| Versão | Data | Impressão digital da skill | Commits | O que mudou "
                          "| Entradas de decisão |\n|---|---|---|---|---|---|\n", encoding="utf-8")
        with md.open("a", encoding="utf-8") as f:
            f.write(f"| {versao} | {data} | `{pp.impressao_de_lista(lista)}` | `abc1234` | teste{extra} | 13.4 |\n")
        return pp.impressao_de_lista(lista)

    def rodar(raiz):
        e, _r = conferir(raiz, usar_git=False)
        return e

    def tem(erros, trecho):
        return any(trecho in e for e in erros)

    with tempfile.TemporaryDirectory() as td:
        td = Path(td)
        # base registrada
        r = td / "ok"; c = montar(r); imp = registrar_linha(c, "1.0")
        e = rodar(r)
        caso("skill registrada: nenhum erro", not e, e)
        ide = pp.identificacao_skill(c)
        caso("identificação: grava '1.0' e a impressão digital", ide["versao"] == "1.0" and ide["impressao"] == imp
             and ide["registrada"] and ide["aviso"] is None, ide)
        # conta conferida por fora: sha256 de cada arquivo, CRLF -> LF so no texto
        import hashlib
        esperado = "".join(f"{hashlib.sha256(b).hexdigest()}  {n}\n" for n, b in sorted([
            ("agents/ag.md", b"agente\n"), ("skills/rima/SKILL.md", "# x\n\n**Versão da skill: 1.0** — teste\n".encode()),
            ("skills/rima/assets/f.ttf", b"\x00\x01\r\n\x02"), ("skills/rima/docker/Dockerfile", b"FROM x\n"),
            ("skills/rima/scripts/a.py", b"print('a')\nprint('b')\n")], key=lambda x: x[0].encode()))
        caso("lista por arquivo igual à conta feita à mão (binário byte a byte, ordem por bytes)",
             pp.lista_por_arquivo(c) == esperado, pp.lista_por_arquivo(c))
        # 1 byte num .py
        (c / "skills/rima/scripts/a.py").write_bytes(b"print('A')\nprint('b')\n")
        e = rodar(r)
        caso("um byte mudado num .py: falha (c) nomeando o arquivo",
             tem(e, "(c) a skill mudou depois da 1.0 e a versão não subiu") and tem(e, "mudou: skills/rima/scripts/a.py"), e)
        ide = pp.identificacao_skill(c)
        caso("identificação fora de versão: 'alterada depois da 1.0' + aviso, impressão real",
             ide["versao"] == "alterada depois da 1.0" and not ide["registrada"]
             and ide["impressao"] == pp.impressao_skill(c)
             and ide["aviso"] == "AVISO — a skill foi alterada depois da 1.0 e não tem versão; o arquivo sai marcado assim", ide)
        (c / "skills/rima/scripts/a.py").write_bytes(b"print('a')\nprint('b')\n")
        # CRLF no texto, CRLF no binario
        (c / "skills/rima/scripts/a.py").write_bytes(b"print('a')\r\nprint('b')\r\n")
        (c / "agents/ag.md").write_bytes(b"agente\r\n")
        caso("CRLF nos arquivos de texto: mesma impressão digital", pp.impressao_skill(c) == imp and not rodar(r))
        # o checkout em CRLF converte tambem a lista do registro (achado no fechamento da 4.1)
        lista10 = c / pp.REGISTRO_LISTAS / "1.0.sha256"
        lf = lista10.read_bytes()
        lista10.write_bytes(lf.replace(b"\n", b"\r\n"))
        caso("lista do registro em CRLF (checkout do Windows): registro válido, identificação '1.0'",
             not rodar(r) and pp.identificacao_skill(c)["versao"] == "1.0", rodar(r))
        lista10.write_bytes(lf)
        (c / "agents/ag.md").write_bytes(b"agente\n")
        (c / "skills/rima/scripts/a.py").write_bytes(b"print('a')\nprint('b')\n")
        (c / "skills/rima/assets/f.ttf").write_bytes(b"\x00\x01\n\x02")
        caso("CRLF trocado num binário: impressão diferente", pp.impressao_skill(c) != imp)
        (c / "skills/rima/assets/f.ttf").write_bytes(b"\x00\x01\r\n\x02")
        # lixo e __pycache__
        (c / "skills/rima/scripts/__pycache__").mkdir()
        (c / "skills/rima/scripts/__pycache__/a.cpython-313.pyc").write_bytes(b"\x00pyc")
        (c / "skills/rima/scripts/__pycache__/notas.txt").write_bytes(b"nao e .pyc\n")  # sai pela pasta
        (c / "skills/rima/b.pyc").write_bytes(b"x")
        for n in ("Thumbs.db", "desktop.ini", ".DS_Store", "~$rascunho.docx", "x.tmp", "x.bak", "x.swp"):
            (c / "skills/rima" / n).write_bytes(b"lixo")
        caso("__pycache__, .pyc e lixo de sistema: mesma impressão, nenhum erro",
             pp.impressao_skill(c) == imp and not rodar(r), rodar(r))
        # renomear
        (c / "skills/rima/scripts/a.py").rename(c / "skills/rima/scripts/b.py")
        e = rodar(r)
        caso("arquivo renomeado: falha (c) com 'novo' e 'saiu'",
             tem(e, "novo: skills/rima/scripts/b.py") and tem(e, "saiu: skills/rima/scripts/a.py"), e)
        (c / "skills/rima/scripts/b.py").rename(c / "skills/rima/scripts/a.py")
        # extensao nova, nome com acento
        (c / "skills/rima/notas.xyz").write_bytes(b"x")
        e = rodar(r)
        caso("extensão não classificada: falha (d) nomeando o arquivo",
             tem(e, "(d) extensão não classificada (texto ou binário em pasta_projeto.py): skills/rima/notas.xyz"), e)
        (c / "skills/rima/notas.xyz").unlink()
        (c / "skills/rima/ação.md").write_bytes(b"x\n")
        e = rodar(r)
        caso("nome com acento: falha (e)", tem(e, "(e) nome de arquivo fora do ASCII: skills/rima/ação.md"), e)
        (c / "skills/rima/ação.md").unlink()
        caso("de volta ao registrado: nenhum erro", not rodar(r), rodar(r))
        # SKILL.md subido sem linha (meio do fechamento)
        sk = c / "skills/rima/SKILL.md"
        sk.write_bytes("# x\n\n**Versão da skill: 1.1** — teste\n".encode())
        e = rodar(r)
        caso("número subido sem linha no registro: falha (b)",
             tem(e, "(b) o SKILL.md diz 1.1, mas a última linha do registro é a 1.0")
             and tem(e, "(b) a versão 1.1 do SKILL.md não tem linha no registro"), e)
        caso("meio do fechamento: a identificação grava 'alterada depois da 1.0', nunca '1.1'",
             pp.identificacao_skill(c)["versao"] == "alterada depois da 1.0")
        # --registrar e a linha da 1.1
        caso("--registrar aceita versão nova e maior", registrar(c) == 0 and (c / pp.REGISTRO_LISTAS / "1.1.sha256").exists())
        caso("--registrar recusa a mesma versão de novo", registrar(c) == 1)
        imp11 = pp.impressao_de_lista((c / pp.REGISTRO_LISTAS / "1.1.sha256").read_text(encoding="utf-8"))
        with (c / pp.REGISTRO_MD).open("a", encoding="utf-8") as f:
            f.write(f"| 1.1 | 2026-10-23 | `{imp11}` | `def5678` | teste | 13.4 |\n")
        caso("linha da 1.1 gravada: nenhum erro; identificação '1.1'",
             not rodar(r) and pp.identificacao_skill(c)["versao"] == "1.1", rodar(r))
        # conteudo da 1.0 de volta (SKILL.md e tudo): a identificacao acha a 1.0 pela impressao digital
        sk.write_bytes("# x\n\n**Versão da skill: 1.0** — teste\n".encode())
        caso("conteúdo igual ao da 1.0: a identificação grava '1.0' (pela impressão digital)",
             pp.identificacao_skill(c)["versao"] == "1.0")
        e = rodar(r)
        caso("... e o verificador falha (b): o SKILL.md não é a última linha", tem(e, "(b) o SKILL.md diz 1.0"), e)
        sk.write_bytes("# x\n\n**Versão da skill: 0.9** — teste\n".encode())
        caso("--registrar recusa versão menor que a última", registrar(c) == 1)

        # registro quebrado, um caso por vez
        def com_registro(nome, mexer, trecho):
            rr = td / nome; cc = montar(rr); registrar_linha(cc, "1.0")
            mexer(cc)
            ee = rodar(rr)
            caso(f"registro: {nome} — falha com '{trecho}'", tem(ee, trecho), ee)
            caso(f"registro: {nome} — a identificação grava 'sem versão registrada'",
                 pp.identificacao_skill(cc)["versao"] == "sem versão registrada")

        def trocar(cc, a, b):
            md = cc / pp.REGISTRO_MD
            md.write_text(md.read_text(encoding="utf-8").replace(a, b), encoding="utf-8")

        com_registro("sem-registro", lambda cc: (cc / pp.REGISTRO_MD).unlink(), "não existe")
        com_registro("colunas", lambda cc: trocar(cc, "| 13.4 |", "|"), "5 colunas (são 6)")
        com_registro("hex", lambda cc: trocar(cc, "| `", "| `zz"), "não tem 64 hex")
        com_registro("data", lambda cc: trocar(cc, "2026-10-22", "22/10/2026"), "fora do formato AAAA-MM-DD")
        com_registro("versao-formato", lambda cc: trocar(cc, "| 1.0 |", "| v1 |"), "fora do formato N.N")
        com_registro("sem-lista", lambda cc: (cc / pp.REGISTRO_LISTAS / "1.0.sha256").unlink(), "falta a lista por arquivo da 1.0")
        com_registro("lista-adulterada", lambda cc: (cc / pp.REGISTRO_LISTAS / "1.0.sha256").write_bytes(
            (cc / pp.REGISTRO_LISTAS / "1.0.sha256").read_bytes().replace(b"agents/ag.md", b"agents/outro.md")),
            "lista ou linha adulterada")

        def repetir(cc):
            md = cc / pp.REGISTRO_MD
            t = md.read_text(encoding="utf-8")
            md.write_text(t + t.splitlines()[-1] + "\n", encoding="utf-8")
        com_registro("versao-repetida", repetir, "versão 1.0 repetida")

        def fora_de_ordem(cc):
            (cc / "agents/novo.md").write_bytes(b"n\n")
            registrar_linha(cc, "0.9")
        com_registro("fora-de-ordem", fora_de_ordem, "versão 0.9 fora da ordem crescente")

        # ordem numerica: 4.10 > 4.9
        caso("4.10 é maior que 4.9 (comparação numérica)", pp.chave_versao("4.10") > pp.chave_versao("4.9"))

        # conferencia do Git (f), se houver git
        git = shutil.which("git")
        if git:
            rg = td / "git"; cg = montar(rg); registrar_linha(cg, "1.0")
            env = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "core.autocrlf=false"]
            subprocess.run([git, "-C", str(rg), "init", "-q"], check=True)
            subprocess.run([git, "-C", str(rg), *env, "add", "-A"], check=True)
            e, res = conferir(rg)
            caso("Git: tudo comitável e no índice — nenhum erro", not e and "Git: conferido" in res, e)
            (cg / "skills/rima/scripts/fora.py").write_bytes(b"x\n")
            (rg / ".gitignore").write_text("fora.py\n", encoding="utf-8")
            e, _ = conferir(rg)
            caso("Git: arquivo ignorado pelo Git na skill — falha (f) nomeando-o",
                 tem(e, "(f) arquivo da skill fora do Git (um clone não o teria): skills/rima/scripts/fora.py"), e)
            (cg / "skills/rima/scripts/fora.py").unlink()
            (cg / "skills/rima/scripts/__pycache__").mkdir()
            (cg / "skills/rima/scripts/__pycache__/x.pyc").write_bytes(b"x")
            subprocess.run([git, "-C", str(cg), *env, "add", "-f", "skills/rima/scripts/__pycache__/x.pyc"],
                           check=True)
            e, _ = conferir(rg)
            caso("Git: .pyc comitado — falha (f) 'fica fora da impressão digital'",
                 tem(e, "(f) arquivo do Git que fica fora da impressão digital: skills/rima/scripts/__pycache__/x.pyc"), e)
        else:
            print("  (git ausente: os casos da conferência (f) não rodaram)")
        e, res = conferir(td / "ok", usar_git=False)
        caso("sem Git: a saída diz que não conferiu", any("não conferido" in x for x in res), res)
        # a linha do gate do SKILL.md (texto decidido)
        caso("PERGUNTA do gate, fora de versão: o texto decidido",
             pergunta({"versao": "alterada depois da 4.1", "registrada": False}) ==
             "PERGUNTA — a skill foi alterada depois da 4.1 e não tem versão; os arquivos sairão "
             "marcados 'alterada depois da 4.1'")
        caso("PERGUNTA do gate, registro ilegível: diz 'sem versão registrada'",
             "'sem versão registrada'" in pergunta({"versao": "sem versão registrada", "registrada": False}))

    print("AUTOTESTE: TODOS PASS" if ok_total else "AUTOTESTE: HA FALHAS")
    return 0 if ok_total else 1


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--raiz", help="pasta que contém .claude/ (padrão: a desta skill)")
    ap.add_argument("--lista", action="store_true", help="imprime a lista por arquivo e a impressão digital")
    ap.add_argument("--registrar", action="store_true", help="grava versoes/<versão>.sha256 (fechamento da leva)")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    raiz = Path(args.raiz).resolve() if args.raiz else pp.CLAUDE_DIR.parent
    if args.lista:
        lista = pp.lista_por_arquivo(raiz / ".claude")
        sys.stdout.buffer.write(lista.encode("utf-8"))
        print(f"# impressão digital da skill: {pp.impressao_de_lista(lista)} ({lista.count(chr(10))} arquivos)",
              file=sys.stderr)
        return 0
    if args.registrar:
        return registrar(raiz / ".claude")
    erros, res = conferir(raiz)
    for ln in res:
        print(ln)
    if erros:
        print(f"FALHOU — {len(erros)} problema(s):")
        for e in erros:
            print(f"  — {e}")
        print(pergunta(pp.identificacao_skill(raiz / ".claude")))
        return 1
    print("OK — a skill é a versão registrada")
    return 0


def pergunta(ident: dict) -> str:
    """A linha que o gate do SKILL.md mostra ao usuario, palavra por palavra (13.4, complemento de
    22/10, b — "avisa e pergunta")."""
    v = ident["versao"]
    if v.startswith("alterada depois da "):
        base = v[len("alterada depois da "):]
        return (f"PERGUNTA — a skill foi alterada depois da {base} e não tem versão; os arquivos "
                f"sairão marcados 'alterada depois da {base}'")
    if not ident["registrada"]:
        return ("PERGUNTA — o registro de versões da skill falta ou está ilegível; os arquivos sairão "
                "marcados 'sem versão registrada'")
    return (f"PERGUNTA — a skill é a versão {v} registrada, mas a trava de versão achou o problema acima; "
            "continuar mesmo assim?")


if __name__ == "__main__":
    sys.exit(main())
