#!/usr/bin/env python3
"""Pasta do projeto (decisoes-arquitetura 2.9): cada caso tem a sua pasta, ex. projetos/S11D/.

Modulo comum aos scripts da skill. Todo script que GRAVA recebe `--pasta-projeto` e deriva
dela os caminhos; sem ela, falha. Nenhum programa da skill grava fora da pasta do projeto:
nem temporarios (vao para `trabalho/tmp/`), nem `__pycache__` (desligado aqui, e cada
script desliga antes de importar os vizinhos). Os PDFs do EIA ficam onde estao e sao so
lidos.

Caminhos derivados (os nomes vem das decisoes 2.4, 2.5, 2.9 e 6.3):
    <pasta>/RIMA-rascunho.docx            o Word auditavel e editavel (o unico .docx editavel)
    <pasta>/relatorio-execucao.md         relatorio da execucao (regravado a cada rodada)
    <pasta>/metricas.md                   metricas da execucao (regravadas a cada rodada)
    <pasta>/versao-da-IA/                 copias intocadas (gerar/, reescrever-N/)
    <pasta>/imagens-do-EIA/               pasta de imagens do EIA
    <pasta>/rodadas-anteriores/<data>/    rodada anterior movida (2.1, complementos de 19/10 e 21/10)
    <pasta>/RIMA-rascunho-limpo.docx      o .docx limpo, so para consulta (etapa 2; 2.3)
    <pasta>/RIMA-acabamento.html          o HTML de acabamento (etapa 2), com as imagens em
    <pasta>/RIMA-acabamento-imagens/      ... esta pasta, ao lado (5.2)
    <pasta>/RIMA.pdf (+ RIMA.pdf.log)     o RIMA (etapa 3)
    <pasta>/trabalho/acabamento/          texto limpo, midia, HTML gerado intocado, render de conferencia
    <pasta>/trabalho/previa/              o PDF da previa do editor
    <pasta>/trabalho/                     estado da execucao (capitulos, fichas, rima, ...)
    <pasta>/trabalho/RIMA-rascunho.md     texto montado
    <pasta>/trabalho/tmp/                 temporarios
"""
from __future__ import annotations

import datetime
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True

SKILL_MD = Path(__file__).resolve().parent.parent / "SKILL.md"
RE_VERSAO = re.compile(r"\*\*Vers[aã]o da skill:\s*([^*\s][^*]*?)\*\*")


def versao_skill(skill_md: Path = SKILL_MD) -> str:
    """Numero escrito no SKILL.md (13.3), ex. '4.0'. Sem ele, falha. So o verificador de versao o
    usa: o que se GRAVA nos arquivos sai de `identificacao_skill()` (13.4), nunca daqui."""
    m = RE_VERSAO.search(Path(skill_md).read_text(encoding="utf-8"))
    if not m:
        raise SystemExit(f"versao da skill nao encontrada em {skill_md}")
    return m.group(1).strip()


# --------------------------------------------------------------------------- #
# Impressao digital da skill e registro de versoes (decisoes-arquitetura 13.4)
# --------------------------------------------------------------------------- #
# A impressao digital da skill e o SHA-256 da LISTA POR ARQUIVO: uma linha
# `<sha256 do conteudo>  <caminho>` por arquivo de .claude/skills/rima/ e .claude/agents/, no
# formato do sha256sum, com o caminho relativo a .claude/ e as linhas na ordem dos bytes UTF-8 do
# caminho. Texto entra com \r\n trocado por \n (o checkout em CRLF do Windows da o mesmo numero);
# binario entra byte a byte. Fica fora o que nao e a skill (__pycache__, lixo de sistema) e o
# proprio registro (VERSOES.md e versoes/), que contem a impressao digital. Nao depende do Git:
# o container e quem nao tem Git calculam o mesmo numero.
CLAUDE_DIR = SKILL_MD.parent.parent.parent
BASES_SKILL = ("skills/rima", "agents")
EXT_TEXTO = (".md", ".py", ".js", ".css", ".html", ".json", ".txt", ".conf", ".sh")
NOMES_TEXTO = ("Dockerfile",)
EXT_BINARIO = (".ttf", ".otf", ".docx", ".png")
LIXO_NOMES = ("Thumbs.db", "desktop.ini", ".DS_Store")
LIXO_EXT = (".pyc", ".tmp", ".bak", ".swp")
REGISTRO_MD = "skills/rima/VERSOES.md"
REGISTRO_LISTAS = "skills/rima/versoes"
RE_VERSAO_NUM = re.compile(r"^(\d+)\.(\d+)$")
RE_HEX64 = re.compile(r"^[0-9a-f]{64}$")
RE_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def fora_da_impressao(rel: str) -> bool:
    """O caminho (relativo a .claude/) fica fora da impressao digital?"""
    partes = rel.split("/")
    nome = partes[-1]
    return ("__pycache__" in partes or nome in LIXO_NOMES or nome.startswith("~$")
            or Path(nome).suffix in LIXO_EXT or rel == REGISTRO_MD
            or rel.startswith(REGISTRO_LISTAS + "/"))


def tipo_arquivo(rel: str):
    """'texto', 'binario' ou None (extensao nao classificada: o verificador falha)."""
    p = Path(rel)
    if p.suffix in EXT_TEXTO or p.name in NOMES_TEXTO:
        return "texto"
    return "binario" if p.suffix in EXT_BINARIO else None


def arquivos_skill(claude: Path = CLAUDE_DIR) -> list:
    """[(caminho relativo a .claude/, Path)] dos arquivos que entram na impressao digital, na
    ordem da lista por arquivo."""
    claude = Path(claude)
    saida = []
    for base in BASES_SKILL:
        for p in (claude / base).rglob("*"):
            if p.is_file():
                rel = p.relative_to(claude).as_posix()
                if not fora_da_impressao(rel):
                    saida.append((rel, p))
    return sorted(saida, key=lambda x: x[0].encode("utf-8"))


def conteudo_normalizado(rel: str, p: Path) -> bytes:
    b = Path(p).read_bytes()
    return b.replace(b"\r\n", b"\n") if tipo_arquivo(rel) == "texto" else b


def lista_por_arquivo(claude: Path = CLAUDE_DIR) -> str:
    """A lista por arquivo (formato do sha256sum) da skill que esta em `claude`."""
    import hashlib
    return "".join(f"{hashlib.sha256(conteudo_normalizado(rel, p)).hexdigest()}  {rel}\n"
                   for rel, p in arquivos_skill(claude))


def impressao_de_lista(lista: str) -> str:
    import hashlib
    return hashlib.sha256(lista.encode("utf-8")).hexdigest()


def impressao_skill(claude: Path = CLAUDE_DIR) -> str:
    """A impressao digital da skill (64 hex): o SHA-256 da lista por arquivo."""
    return impressao_de_lista(lista_por_arquivo(claude))


def ler_lista_registrada(caminho: Path) -> str:
    """A lista por arquivo gravada no registro, com \\r\\n trocado por \\n: o checkout em CRLF do
    Windows (core.autocrlf=true) converte tambem o versoes/*.sha256, que e texto, e sem isto o
    registro passaria por adulterado num clone."""
    return Path(caminho).read_bytes().replace(b"\r\n", b"\n").decode("utf-8")


def chave_versao(v: str):
    m = RE_VERSAO_NUM.match(v)
    return (int(m.group(1)), int(m.group(2))) if m else None


def ler_registro(claude: Path = CLAUDE_DIR):
    """Le o VERSOES.md e confere cada linha contra a sua lista por arquivo.
    Devolve (linhas, erros); cada linha e {versao, data, impressao, commits, mudou, entradas}.
    Registro ausente, fora do formato ou com lista adulterada = erros (registro ilegivel)."""
    claude = Path(claude)
    md = claude / REGISTRO_MD
    if not md.exists():
        return [], [f"o registro de versões {REGISTRO_MD} não existe"]
    linhas, erros, cabecalho = [], [], False
    for n, ln in enumerate(md.read_text(encoding="utf-8").splitlines(), start=1):
        if not ln.startswith("|"):
            continue
        celulas = [c.strip() for c in ln.strip().strip("|").split("|")]
        if celulas and celulas[0] == "Versão":
            cabecalho = True
            continue
        if not cabecalho or set(ln.replace("|", "").strip()) <= set("-: "):
            continue
        if len(celulas) != 6:
            erros.append(f"VERSOES.md, linha {n}: {len(celulas)} colunas (são 6)")
            continue
        v, data, imp, commits, mudou, entradas = celulas
        imp = imp.strip("`")
        if not chave_versao(v):
            erros.append(f"VERSOES.md, linha {n}: versão '{v}' fora do formato N.N")
        if not RE_DATA.match(data):
            erros.append(f"VERSOES.md, linha {n}: data '{data}' fora do formato AAAA-MM-DD")
        if not RE_HEX64.match(imp):
            erros.append(f"VERSOES.md, linha {n}: impressão digital '{imp}' não tem 64 hex")
        linhas.append({"versao": v, "data": data, "impressao": imp, "commits": commits,
                       "mudou": mudou, "entradas": entradas, "linha": n})
    if not cabecalho:
        erros.append("VERSOES.md sem a tabela (cabeçalho '| Versão | …')")
    if cabecalho and not linhas:
        erros.append("VERSOES.md sem nenhuma versão")
    vistos_v, vistos_i, anterior = set(), set(), None
    for x in linhas:
        k = chave_versao(x["versao"])
        if x["versao"] in vistos_v:
            erros.append(f"VERSOES.md: versão {x['versao']} repetida")
        if x["impressao"] in vistos_i:
            erros.append(f"VERSOES.md: impressão digital da {x['versao']} repetida")
        if k and anterior and k <= anterior:
            erros.append(f"VERSOES.md: versão {x['versao']} fora da ordem crescente")
        vistos_v.add(x["versao"]); vistos_i.add(x["impressao"])
        anterior = k or anterior
        lista = claude / REGISTRO_LISTAS / f"{x['versao']}.sha256"
        if not lista.exists():
            erros.append(f"falta a lista por arquivo da {x['versao']}: {REGISTRO_LISTAS}/{x['versao']}.sha256")
        elif impressao_de_lista(ler_lista_registrada(lista)) != x["impressao"]:
            erros.append(f"o SHA-256 de {REGISTRO_LISTAS}/{x['versao']}.sha256 não é a impressão "
                         f"digital da linha {x['versao']} (lista ou linha adulterada)")
    return linhas, erros


def identificacao_skill(claude: Path = CLAUDE_DIR) -> dict:
    """O que GRAVAR como versao da skill (13.4): depende SO da impressao digital, nunca do numero
    escrito no SKILL.md, para nunca gravar uma versao que a skill nao e.
      - bate com uma linha do registro -> o numero dessa linha;
      - nao bate com nenhuma -> 'alterada depois da <ultima versao registrada>', com aviso;
      - registro ausente ou ilegivel -> 'sem versao registrada', com aviso.
    Devolve {versao, impressao, registrada, aviso}."""
    imp = impressao_skill(claude)
    linhas, erros = ler_registro(claude)
    if erros:
        return {"versao": "sem versão registrada", "impressao": imp, "registrada": False,
                "aviso": "AVISO — o registro de versões da skill falta ou está ilegível; o arquivo "
                         "sai marcado 'sem versão registrada'"}
    for x in linhas:
        if x["impressao"] == imp:
            return {"versao": x["versao"], "impressao": imp, "registrada": True, "aviso": None}
    ultima = linhas[-1]["versao"]
    return {"versao": f"alterada depois da {ultima}", "impressao": imp, "registrada": False,
            "aviso": f"AVISO — a skill foi alterada depois da {ultima} e não tem versão; o arquivo "
                     "sai marcado assim"}


def carimbo(agora: datetime.datetime | None = None) -> str:
    """Data e hora no formato dos nomes de arquivo da skill: AAAA-MM-DD-HHhMM (11.6)."""
    agora = agora or datetime.datetime.now()
    return agora.strftime("%Y-%m-%d-%Hh%M")


class PastaProjeto:
    """Caminhos de um caso. `dentro()` recusa qualquer caminho fora da pasta."""

    def __init__(self, raiz):
        self.raiz = Path(raiz).resolve()

    # --- raiz do caso ---
    @property
    def rascunho_docx(self) -> Path:
        return self.raiz / "RIMA-rascunho.docx"

    @property
    def relatorio(self) -> Path:
        return self.raiz / "relatorio-execucao.md"

    @property
    def metricas(self) -> Path:
        return self.raiz / "metricas.md"

    @property
    def versao_ia(self) -> Path:
        return self.raiz / "versao-da-IA"

    @property
    def imagens(self) -> Path:
        return self.raiz / "imagens-do-EIA"

    @property
    def rodadas_anteriores(self) -> Path:
        return self.raiz / "rodadas-anteriores"

    # --- etapas 2 e 3 do GERAR (2.3, 2.5; 5.2, complemento de 21/10) ---
    @property
    def limpo_docx(self) -> Path:
        return self.raiz / "RIMA-rascunho-limpo.docx"

    @property
    def acabamento_html(self) -> Path:
        return self.raiz / "RIMA-acabamento.html"

    @property
    def acabamento_imagens(self) -> Path:
        return self.raiz / "RIMA-acabamento-imagens"

    @property
    def rima_pdf(self) -> Path:
        return self.raiz / "RIMA.pdf"

    @property
    def acabamento(self) -> Path:
        """trabalho/acabamento/: texto limpo, midia, o HTML gerado INTOCADO, o render de conferencia."""
        return self.raiz / "trabalho" / "acabamento"

    @property
    def acabamento_intocado(self) -> Path:
        """O HTML que a etapa 2 PUBLICOU, intocado: a guarda de estrutura do editor e da etapa 3 (5.1).
        Copiado so na publicacao (uma etapa 2 que para numa pergunta nao o troca)."""
        return self.acabamento / "RIMA-acabamento-etapa2.html"

    @property
    def conversao_publicada(self) -> Path:
        """O conversao.json da etapa 2 publicada (pendencias e colchetes da entrada, para as
        conferencias da previa e da etapa 3)."""
        return self.acabamento / "conversao-etapa2.json"

    @property
    def previa(self) -> Path:
        return self.raiz / "trabalho" / "previa"

    # --- trabalho/ ---
    @property
    def trabalho(self) -> Path:
        return self.raiz / "trabalho"

    @property
    def capitulos(self) -> Path:
        return self.trabalho / "capitulos"

    @property
    def fichas(self) -> Path:
        return self.trabalho / "fichas"

    @property
    def rima(self) -> Path:
        return self.trabalho / "rima"

    @property
    def rima_antes_revisao(self) -> Path:
        return self.trabalho / "rima-antes-revisao"

    @property
    def rasters(self) -> Path:
        return self.trabalho / "rasters"

    @property
    def tmp(self) -> Path:
        return self.trabalho / "tmp"

    @property
    def tempo(self) -> Path:
        """trabalho/tempo/: o registro de tempo de cada execucao, <modo>-<carimbo>.jsonl (2.12)."""
        return self.trabalho / "tempo"

    @property
    def manifesto(self) -> Path:
        return self.trabalho / "manifesto.json"

    @property
    def rascunho_md(self) -> Path:
        return self.trabalho / "RIMA-rascunho.md"

    @property
    def estatisticas(self) -> Path:
        return self.trabalho / "estatisticas.json"

    def dir_analise(self, nome: str, carimbo: str) -> Path:
        """Intermediarios de UMA rodada do ANALISAR (texto do RIMA, mapas, mapa de grupos,
        achados de cada subagente): trabalho/analisar/<nome>-<carimbo>/. Uma rodada nunca
        mexe nos de outra; o par com analise-<nome>-<carimbo>.md e direto."""
        return self.trabalho / "analisar" / f"{nome}-{carimbo}"

    def dentro(self, caminho) -> Path:
        """Devolve o caminho absoluto se ele estiver dentro da pasta do projeto; senao falha."""
        p = Path(caminho)
        p = (p if p.is_absolute() else self.raiz / p).resolve()
        try:
            p.relative_to(self.raiz)
        except ValueError:
            raise SystemExit(f"recusado: {p} fica fora da pasta do projeto {self.raiz} "
                             "(nenhum programa da skill grava fora dela — decisao 2.9)")
        return p

    def relativo(self, caminho) -> str:
        """Caminho relativo a pasta do projeto, com barra normal (6.3, complemento de 13/10)."""
        return Path(caminho).resolve().relative_to(self.raiz).as_posix()


def adicionar_argumento(ap, obrigatorio=True):
    ap.add_argument("--pasta-projeto", required=obrigatorio,
                    help="pasta do caso, ex.: projetos/S11D (decisao 2.9). Tudo o que o "
                         "script grava fica dentro dela.")


def abrir(caminho, precisa_existir=True) -> PastaProjeto:
    if not caminho:
        raise SystemExit("informe --pasta-projeto (ex.: projetos/S11D) — decisao 2.9")
    pp = PastaProjeto(caminho)
    if precisa_existir and not pp.raiz.is_dir():
        raise SystemExit(f"pasta do projeto nao existe: {pp.raiz} — crie-a com "
                         "preparar_pasta_projeto.py")
    return pp


# --------------------------------------------------------------------------- #
# relatorio-execucao.md: secoes regravadas (2.9, item 4; 2.7, 4.10, 9.2)
# --------------------------------------------------------------------------- #
RE_SECAO = re.compile(r"^## (.+)$", re.M)


def registrar_no_relatorio(pp: PastaProjeto, titulo: str, corpo: str) -> Path:
    """Grava (ou regrava) a secao `## <titulo>` do relatorio-execucao.md.

    Cada script so mexe na propria secao: rodar de novo substitui a secao inteira, sem
    deixar o numero da rodada anterior (o defeito do metricas.md que so era escrito se
    nao existisse). As outras secoes ficam como estao."""
    rel = pp.relatorio
    texto = rel.read_text(encoding="utf-8") if rel.exists() else (
        "# Relatório da execução\n\n"
        "Gravado pelos scripts e pelo orquestrador da skill; cada seção é regravada a cada "
        "rodada.\n")
    secoes = list(RE_SECAO.finditer(texto))
    novo_bloco = f"## {titulo}\n\n{corpo.rstrip()}\n"
    for i, m in enumerate(secoes):
        if m.group(1).strip() == titulo:
            fim = secoes[i + 1].start() if i + 1 < len(secoes) else len(texto)
            texto = texto[:m.start()] + novo_bloco + ("\n" if fim < len(texto) else "") + texto[fim:]
            break
    else:
        texto = texto.rstrip() + "\n\n" + novo_bloco
    rel.parent.mkdir(parents=True, exist_ok=True)
    rel.write_text(texto, encoding="utf-8", newline="\n")
    return rel
