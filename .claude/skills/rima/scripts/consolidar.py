#!/usr/bin/env python3
"""Fase 4 do fluxo EIA->RIMA: consolida as secoes redigidas em UM rascunho.

Entrada: trabalho/rima/NN-*.md (uma por secao; a Secao 5 — Diagnostico ambiental —
pode vir dividida em 05a/05b/05c; o pre-textual 00-identificacao.md, se existir,
vira a Pagina de identificacao — sem ele, sai um bloco com [PENDENCIA]). Saida:
trabalho/RIMA-rascunho.md (fonte auditavel e entrada do exportar_docx.py e da
cartilha), trabalho/estatisticas.json e um esqueleto do metricas.md (na raiz do caso).

O que faz (deterministico — nao usa LLM):
  1. concatena as secoes na ordem canonica das 10 secoes (estrutura-rima.md v0.5;
     resolvida pelo mapa inciso->secao), agrupando subsecoes 05a/05b/05c sob a Secao 5;
  2. monta os pre-textuais (capa + pagina de identificacao + sumario). A CAPA vem de
     trabalho/rima/00-capa.md, escrito pelo redator: cada campo do EIA com citacao, ou
     [PENDENCIA] (decisao 6.5); mes e ano sempre [PENDENCIA]; nenhum valor provisorio. O
     unico aviso de rascunho e a frase fixa da 6.6;
  2b. grava cada marcacao como ELEMENTO IDENTIFICADO POR TIPO (decisao 7.2,
     scripts/marcacoes.py): `[[PENDENCIA: ...]]{custom-style="Pendencia"}`, com os colchetes
     balanceados; tira o par de crases colado a uma marcacao (4.3);
  3. tira de cada secao o bloco "## Termos para o glossario" e publica o GLOSSARIO a partir
     do glossario unificado (trabalho/glossario.json, decisao 4.9): uma definicao por termo,
     com citacao. Sem ele, a montagem falha;
  4. NORMALIZA citacoes: colapsa "[EIA <vol> p. <rotulo>:N]" -> "[EIA <vol> p. N]"
     e reporta marcadores malformados;
  5. CONTA COBERTURA E LACUNAS nas tabelas, como o redator as escreveu (antes de
     qualquer faxina): "nao se aplica" (holofote — concentracao suspeita indica
     tabela mal construida) e celulas VAZIAS na autoria (o que a cartilha marca como
     "nao informado no EIA");
  6. emite estatisticas.json (maquina) e um esqueleto de metricas.md (humano;
     faltam so as invocacoes de subagentes e o /cost).

Caminhos: todos derivados da pasta do projeto (decisao 2.9) — le <pasta>/trabalho/rima/,
grava <pasta>/trabalho/RIMA-rascunho.md, <pasta>/trabalho/estatisticas.json e
<pasta>/metricas.md (este REGRAVADO a cada rodada; antes so era escrito se nao existisse e
guardava as metricas da primeira rodada).

Uso:
    python consolidar.py --pasta-projeto projetos/<caso>


NAO e documento final: exige revisao e aprovacao de profissional habilitado (ART).
"""
import argparse
import glob
import json
import re
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402
import marcacoes  # noqa: E402
import glossario as glossario_unificado  # noqa: E402

AVISO_RASCUNHO = ("Este documento é um rascunho e exige revisão e aprovação de profissional "
                  "habilitado, com ART, antes de qualquer protocolo.")
# campos da capa (decisao 6.5), na ordem da estrutura-rima.md
CAMPOS_CAPA = ["Empreendimento", "Empreendedor", "Empresa elaboradora do estudo",
               "Município/UF", "Órgão licenciador", "Mês e ano"]
PENDENCIA_DATA = "[PENDÊNCIA: mês e ano de emissão do RIMA, a preencher pelo engenheiro]"

# Titulos das 10 secoes da v0.5 (estrutura-rima.md). Numero da secao != inciso do
# art. 9o; a correspondencia legal esta no "Mapa inciso -> secao" da estrutura-rima.md.
SECOES_CANONICAS = {
    1: "Apresentação",
    2: "Objetivos e justificativas do empreendimento",
    3: "Caracterização do empreendimento",
    4: "Áreas de influência",
    5: "Diagnóstico ambiental",
    6: "Avaliação dos impactos ambientais",
    7: "Medidas mitigadoras e compensatórias",
    8: "Programas de monitoramento ambiental",
    9: "Prognóstico ambiental",
    10: "Conclusões e recomendação",
}
# rotulos de subsecao comuns da Secao 5 — Diagnostico ambiental (a partir do slug do arquivo)
SUB_SLUG = {
    "meio-fisico": "Meio Físico", "fisico": "Meio Físico",
    "meio-biotico": "Meio Biótico", "biotico": "Meio Biótico",
    "meio-socioeconomico": "Meio Socioeconômico", "socioeconomico": "Meio Socioeconômico",
}

# dentro de uma citacao, remove rotulo de volume colado ao numero da pagina, tanto
# apos "p." quanto apos ";"/"," (ex.: "p. Vol I-A:432" e "; Vol V-A:312" -> "p. 432" / "; 312")
CIT_QUALQUER = re.compile(r'\[EIA[^\]]*\]')
# rotulo vazado = separador + rotulo CURTO (<=20 chars, sem quebra de linha, para
# nao varrer prosa) + ":numero". Ex.: "p. Vol I-A:432", "; Vol V-A:312", " a V1:355".
# o rotulo pode ser de anexo, com o numero do arquivo entre parenteses: "Anexo III-A (2)" (2.6)
LABEL_LEAK = re.compile(r'(p\.\s*|[;,]\s*|\s+a\s+)([A-Za-z][\w ()-]{0,19}):(\d+)')
# citacao bem formada (whitespace ja normalizado): [EIA <vol> p. N] com listas/faixas
CIT_OK = re.compile(r'\[EIA [^\]:]+ p\. \d+(?:\s*[-–a;,]\s*\d+)*\]')


def normaliza_citacoes(texto: str) -> str:
    """Colapsa rotulos de volume vazados (p. Vol X:N -> p. N) em citacoes [EIA ...]
    E em referencias 'fonte EIA ...' dentro de [PENDENCIA]. O padrao
    (separador + rotulo-com-letra + :numero) e especifico o bastante para ser global."""
    prev = None
    while prev != texto:
        prev = texto
        texto = LABEL_LEAK.sub(r'\1\3', texto)
    return texto

# --- contagens de cobertura, medidas nas TABELAS COMO O REDATOR AS ESCREVEU ---
# "nao se aplica" e conteudo editorial (fica no .docx e na cartilha); aqui ele so
# e CONTADO, para servir de holofote: concentracao suspeita = tabela mal construida.
NAO_SE_APLICA = re.compile(r'n[ãa]o\s+se\s+aplica', re.I)
LINHA_ALINHAMENTO = re.compile(r'^[\s|:-]+$')
HEADING = re.compile(r'^#{1,6}\s+(.*\S)\s*$')


def celulas_da_linha(linha: str):
    """Celulas de UMA linha de tabela markdown, sem os vazios das bordas."""
    ln = linha.strip()
    partes = re.split(r'(?<!\\)\|', ln)[1:]      # descarta o que vem antes do 1o '|'
    if ln.endswith('|') and partes:
        partes = partes[:-1]                      # e o que vem depois do ultimo
    return partes


def varrer_tabelas(nome, num, texto):
    """Varre as tabelas de UMA secao e devolve (nao_se_aplica, lacunas).

    Duas listas com UM registro por tabela em que houve ocorrencia:
      nao_se_aplica -> {..., "ocorrencias": N}   (holofote de tabela mal construida)
      lacunas       -> {..., "celulas_vazias": N} (o que a cartilha marca como
                       "nao informado no EIA")
    Conta so o CORPO da tabela (fora o cabecalho e a linha de alinhamento) e opera
    sobre o .md da secao ANTES de qualquer normalizacao ou faxina."""
    nsa, lac = [], []
    titulo, i_tab, i_linha = "", 0, 0
    em_tab, i_row, n_nsa, n_vaz, linha_ini = False, 0, 0, 0, 0

    def fechar():
        base = {"secao": nome, "num": num, "tabela": i_tab,
                "titulo": titulo or "(sem título acima)", "linha": linha_ini}
        if n_nsa:
            nsa.append(dict(base, ocorrencias=n_nsa))
        if n_vaz:
            lac.append(dict(base, celulas_vazias=n_vaz))

    for linha in texto.split('\n'):
        i_linha += 1
        s_ln = linha.strip()
        h = HEADING.match(s_ln)
        if h:
            titulo = h.group(1)
        if s_ln.startswith('|'):
            if not em_tab:
                em_tab, i_row, n_nsa, n_vaz = True, 0, 0, 0
                i_tab += 1
                linha_ini = i_linha
            if i_row > 0 and not LINHA_ALINHAMENTO.match(s_ln):   # so o corpo
                for cel in celulas_da_linha(s_ln):
                    n_nsa += len(NAO_SE_APLICA.findall(cel))
                    if not cel.strip():
                        n_vaz += 1
            i_row += 1
        elif em_tab:
            fechar()
            em_tab = False
    if em_tab:
        fechar()
    return nsa, lac


def ler_capa(arqs):
    """Campos da capa: {campo: valor}. Vem de 00-capa.md (linhas '- Campo: valor').
    Campo ausente vira [PENDENCIA] honesta; mes e ano e SEMPRE [PENDENCIA] (6.5)."""
    valores = {}
    for p in arqs:
        for ln in p.read_text(encoding="utf-8").split("\n"):
            m = re.match(r"^\s*[-*]\s*\**([^:*]+?)\**\s*:\s*(.+?)\s*$", ln)
            if m and m.group(1).strip() in CAMPOS_CAPA:
                valores[m.group(1).strip()] = normaliza_citacoes(m.group(2).strip())
    for c in CAMPOS_CAPA:
        if not valores.get(c):
            valores[c] = (f"[PENDÊNCIA: {c.lower()} não fornecido ao consolidador — extrair do "
                          "EIA, com página]")
    valores["Mês e ano"] = PENDENCIA_DATA
    return valores


GLOSS_HDR = re.compile(r'^#+\s*Termos?\s+(para\s+o\s+)?gloss[aá]rio.*$', re.I)


def strip_glossary(txt):
    """Retorna (corpo_sem_glossario, [linhas_do_glossario])."""
    out, termos, in_g = [], [], False
    for ln in txt.split('\n'):
        if GLOSS_HDR.match(ln.strip()):
            in_g = True
            continue
        if in_g:
            if re.match(r'^#{1,3}\s', ln):
                in_g = False
                out.append(ln)
            elif ln.strip():
                termos.append(ln.rstrip())
            continue
        out.append(ln)
    return '\n'.join(out).strip(), termos


def parse_glossario(linhas):
    """Agrupa linhas em entradas (bullet + continuacoes)."""
    entries, cur = [], None
    for ln in linhas:
        if re.match(r'^\s*[-*]\s+\S', ln):
            if cur:
                entries.append(cur)
            cur = re.sub(r'^\s*[-*]\s+', '- ', ln.strip())
        elif cur is not None and ln.strip():
            cur += ' ' + ln.strip()
    if cur:
        entries.append(cur)
    return entries


def termo_chave(entry, canonico=False):
    """Chave do verbete. `canonico=True` agrupa VARIANTES do mesmo termo.

    Cada redator cunha o cabecalho do verbete do seu jeito, e a deduplicacao por
    string exata deixava o mesmo termo aparecer varias vezes seguidas no glossario
    do documento publico (medido no S11D: 'ADA (area diretamente afetada)',
    'ADA - Area Diretamente Afetada' e 'ADA, AID e AII', tres verbetes em tres
    linhas consecutivas). A forma canonica descarta a GLOSA — parenteses no fim e
    aposto apos travessao — e mantem so a cabeca do termo.

    NAO mexe na politica de qual definicao sobrevive (continua a primeira): so
    reconhece que as variantes sao o mesmo verbete. As divergencias vao inteiras
    para `glossario-divergencias.md` — agrupar nao pode virar esconder."""
    m = re.match(r'^[-*]\s*\*{0,2}\s*([^:*]+)', entry.strip())
    if not m:
        return ""
    k = m.group(1).strip().lower()
    if not canonico:
        return k
    k = re.sub(r'\s*\([^)]*\)\s*$', '', k)        # glosa entre parenteses no fim
    k = re.split(r'\s+[\u2014\u2013-]\s+', k)[0]   # aposto apos travessao/hifen isolado
    return k.strip()


def sub_titulo(slug):
    s = re.sub(r'^\d+[a-z]?-', '', slug)
    s = re.sub(r'^diagnostico-', '', s)
    for k, v in SUB_SLUG.items():
        if k in s:
            return v
    return s.replace('-', ' ').title()


def _chave(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s).split()


def repete_a_secao(linha, num):
    """True so para o titulo que repete a PROPRIA SECAO — numero E nome (ou 'Seção N').

    Decisao 4.8, complemento de 19/10: nunca um titulo N.M. O limpar_topo antigo apagava
    todo titulo que comecava com o numero da secao, e com ele o '## 1.1' da Secao 1."""
    m = re.match(r"^#{1,6}\s+(.*\S)\s*$", linha)
    if not m:
        return False
    txt = m.group(1)
    if num == 0:
        return _chave(txt)[:3] == ["pagina", "de", "identificacao"]
    if re.match(r"^\d+\.\d", txt):                     # N.M, N.M.P: subsecao, nunca apaga
        return False
    mm = re.match(r"^(?:se[cç][aã]o\s*)?" + str(num) + r"\b\s*[.)—–\-:]?\s*(.*)$", txt, re.I)
    if not mm:
        return False
    if re.match(r"^se[cç][aã]o\s*" + str(num) + r"\b", txt, re.I):
        return True
    nome = _chave(mm.group(1))
    canon = _chave(SECOES_CANONICAS.get(num, ""))
    return bool(nome) and nome[:2] == canon[:2]


def limpar_topo(body, num, sub=None):
    """Remove, no topo do corpo, o titulo que repete a propria secao (numero e nome)."""
    body = body.lstrip('\n')
    while True:
        b2 = body.lstrip()
        first = b2.split('\n', 1)[0].strip()
        if repete_a_secao(first, num):
            body = b2.split('\n', 1)[1] if '\n' in b2 else ''
        else:
            break
    return body.strip()


def titulo_da_parte(corpo):
    """Primeiro titulo numerado de uma parte da Secao 5 ('### 5.1 Meio fisico')."""
    m = re.search(r"^#{1,6}\s+(5\.\d+\b.*\S)\s*$", corpo, re.M)
    return m.group(1) if m else None


def build_identificacao(arqs, all_gloss):
    """Pre-textual 'Pagina de identificacao'. Corpo vem de 00-identificacao.md
    (redigido na Fase 2 a partir da folha de rosto / capitulo de equipe do EIA).
    Ausente, emite a estrutura com [PENDENCIA] — honesta quanto ao vazio: pela Regra
    dura da v0.5, razao social, CNPJ, registro e ART nunca sao inferidos aqui."""
    if arqs:
        corpos = []
        for _letra, p in sorted(arqs, key=lambda x: x[0]):
            raw = normaliza_citacoes(p.read_text(encoding="utf-8"))
            body, termos = strip_glossary(raw)
            all_gloss.extend(termos)
            corpos.append(limpar_topo(body, 0, None))
        corpo = "\n\n".join(c for c in corpos if c)
    else:
        corpo = (
            "**Identificação do empreendimento e do empreendedor**\n\n"
            "[PENDÊNCIA: razão social, CNPJ, endereço e representante legal não "
            "fornecidos ao consolidador — extrair da folha de rosto do EIA, com página]\n\n"
            "**Empresa responsável pela elaboração do EIA e equipe técnica**\n\n"
            "[PENDÊNCIA: equipe técnica, formação, registro profissional e ART não "
            "fornecidos — extrair do capítulo de equipe técnica do EIA, com página]"
        )
    return "## Página de identificação\n\n" + corpo + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap)
    args = ap.parse_args()
    pp = pasta_projeto.abrir(args.pasta_projeto)
    # a Fase 1.5 sempre deixa registro; sem ele, a geracao falha (decisao 2.8)
    import coletar_visuais
    erros_15 = coletar_visuais.conferir_registro(pp)
    if erros_15:
        raise SystemExit("FALHOU — " + "; ".join(erros_15))
    args.saida = str(pp.rascunho_md)
    args.manifesto = str(pp.manifesto)
    args.fichas_dir = str(pp.fichas)

    rima_dir = pp.rima
    arquivos = sorted(glob.glob(str(rima_dir / "*.md")))
    if not arquivos:
        raise SystemExit(f"Nenhuma secao em {rima_dir}")

    # agrupa por numero de secao
    secoes = {}
    for f in arquivos:
        nome = Path(f).name
        m = re.match(r'(\d+)([a-z]?)-', nome)
        if not m:
            continue
        secoes.setdefault(int(m.group(1)), []).append((m.group(2), Path(f)))

    # num 0 = pre-textual "Pagina de identificacao" (redigida na Fase 2 a partir da
    # folha de rosto / capitulo de equipe do EIA); nao entra na numeracao 1..10.
    zeros = secoes.pop(0, [])
    capa_arqs = [p for _l, p in zeros if "capa" in p.stem]
    ident_arqs = [(l, p) for l, p in zeros if "capa" not in p.stem]

    partes, all_gloss, stats_secoes = [], [], []
    tot_cit = tot_pend = tot_fig = 0
    malformadas = []
    nsa_onde, lacunas_onde = [], []          # cobertura: medida na AUTORIA

    # a pagina de identificacao tambem e autoria (e costuma ser so tabela)
    for _letra, pid in sorted(ident_arqs, key=lambda x: x[0]):
        n1, l1 = varrer_tabelas(pid.name, 0, pid.read_text(encoding="utf-8"))
        nsa_onde += n1
        lacunas_onde += l1

    for num in sorted(secoes):
        titulo = SECOES_CANONICAS.get(num, f"Seção {num}")
        arqs = sorted(secoes[num], key=lambda x: x[0])
        subdividida = len(arqs) > 1 or (arqs and arqs[0][0])
        partes.append(f"\n\n---\n\n## {num}. {titulo}\n")
        for letra, p in arqs:
            raw = p.read_text(encoding="utf-8")
            n1, l1 = varrer_tabelas(p.name, num, raw)  # ANTES de normalizar/faxinar
            nsa_onde += n1
            lacunas_onde += l1
            raw = normaliza_citacoes(raw)                          # colapsa rotulos vazados
            sub = titulo_da_parte(raw) if subdividida else None
            body, termos = strip_glossary(raw)
            all_gloss.extend(termos)
            # 4.8 (19/10): o titulo numerado de cada parte da Secao 5 e do redator; a
            # montagem nao insere titulo proprio e so tira o que repete a secao
            body = limpar_topo(body, num)
            partes.append("\n" + body + "\n")
            ncit = len(CIT_QUALQUER.findall(raw))
            tipos_raw = [m[2] for m in marcacoes.marcacoes(raw)]
            npend = tipos_raw.count("pendencia")
            nfig = tipos_raw.count("sugestao_imagem")
            tot_cit += ncit; tot_pend += npend; tot_fig += nfig
            stats_secoes.append({"secao": p.name, "num": num, "sub": sub,
                                 "citacoes": ncit, "pendencias": npend,
                                 "sugestoes_imagem": nfig})
            for c in CIT_QUALQUER.findall(raw):
                c_norm = re.sub(r'\s+', ' ', c).strip()   # tolera quebras de linha (wrap)
                if not CIT_OK.fullmatch(c_norm):
                    malformadas.append(c_norm)

    # pre-textual: pagina de identificacao (corpo do 00- ou placeholder com [PENDENCIA])
    identificacao = build_identificacao(ident_arqs, all_gloss)

    # glossario: o unificado (4.9), nunca "a primeira definicao" das secoes
    glos = glossario_unificado.carregar(pp)
    if glos is None:
        raise SystemExit("FALHOU — falta trabalho/glossario.json: o passo do glossário "
                         "(decisão 4.9) vem antes da auditoria")
    glossario = {glossario_unificado.chave(x["termo"]): x for x in glos.get("termos", [])}
    conflitos, variantes = [], {}
    gloss_txt = ["\n\n---\n\n## Glossário\n",
                 "*Termos técnicos usados neste RIMA, em linguagem simples. A explicação de "
                 "cada termo é a mesma em todo o documento.*\n"]
    gloss_txt += glossario_unificado.glossario_md(glos)

    # sumario (o exportador regenera pelo --toc na diagramacao; este e o textual)
    sumario = ["## Sumário\n", "Página de identificação"]
    for num in sorted(secoes):
        sumario.append(f"{num}. {SECOES_CANONICAS.get(num, 'Seção ' + str(num))}")
        for letra, p in sorted(secoes[num], key=lambda x: x[0]):
            if len(secoes[num]) > 1:
                sumario.append(f"    - {titulo_da_parte(p.read_text(encoding='utf-8')) or p.stem}")
    sumario.append("- Glossário")

    campos = ler_capa(capa_arqs)
    linhas_capa = "\n".join(f"- **{c}:** {campos[c]}" for c in CAMPOS_CAPA if c != "Empreendimento")
    capa = f"""# RIMA — Relatório de Impacto Ambiental
## {campos["Empreendimento"]}

{linhas_capa}

{AVISO_RASCUNHO}

---

{identificacao}
---

{chr(10).join(sumario)}
"""
    conteudo = capa + "".join(partes) + "\n".join(gloss_txt) + "\n"
    conteudo = marcacoes.identificar(conteudo)          # 7.2: elementos por tipo
    saida = Path(args.saida)
    saida.parent.mkdir(parents=True, exist_ok=True)
    saida.write_text(conteudo, encoding="utf-8", newline="\n")

    # estatisticas
    n_nsa = sum(d["ocorrencias"] for d in nsa_onde)
    n_lacunas = sum(d["celulas_vazias"] for d in lacunas_onde)
    man = json.loads(Path(args.manifesto).read_text(encoding="utf-8")) if Path(args.manifesto).exists() else {}
    tot = man.get("totais", {})
    n_fichas = len(glob.glob(str(Path(args.fichas_dir) / "*.md")))
    stats = {
        "arquivo": pp.relativo(saida),
        "paginas_eia_processadas": tot.get("n_paginas"),
        "capitulos_extraidos": tot.get("n_capitulos"),
        "fichas": n_fichas,
        "secoes": len(secoes),
        "citacoes_fonte": tot_cit,
        "pendencias": tot_pend,
        "sugestoes_imagem": tot_fig,
        "termos_glossario": len(glossario),
        "glossario_conflitos": sorted(set(conflitos)),
        "citacoes_malformadas": sorted(set(malformadas)),
        "palavras_rima_aprox": len(conteudo.split()),
        # --- cobertura e lacunas (medidas nas tabelas, na autoria) ---
        "nao_se_aplica": n_nsa,
        "nao_se_aplica_onde": nsa_onde,
        "lacunas": n_lacunas,
        "lacunas_onde": lacunas_onde,
    }
    pp.estatisticas.write_text(
        json.dumps({"stats": stats, "por_secao": stats_secoes}, ensure_ascii=False, indent=2),
        encoding="utf-8", newline="\n")

    # esqueleto de metricas.md (faltam invocacoes de subagentes e /cost). REGRAVADO a cada
    # rodada (2.9, item 4): o "so se nao existir" de antes guardava as metricas velhas.
    metr = pp.metricas
    if True:
        metr.write_text(f"""# Métricas de execução — {pp.raiz.name} — {pasta_projeto.carimbo()}

## Documento-fonte (EIA)
- Páginas processadas: {stats['paginas_eia_processadas']}
- Capítulos extraídos: {stats['capitulos_extraidos']}
- Fichas: {stats['fichas']}

## Rastreabilidade e volume
- Citações `[EIA Vol X p. N]`: {stats['citacoes_fonte']}
- Pendências abertas: {stats['pendencias']} | Sugestões de imagem: {stats['sugestoes_imagem']}
- Termos de glossário: {stats['termos_glossario']} | Palavras: ~{stats['palavras_rima_aprox']}
- Citações malformadas: {len(stats['citacoes_malformadas'])} | Glossário conflitante: {len(stats['glossario_conflitos'])}

## Cobertura e lacunas
*Medidas nas tabelas como o redator as escreveu (antes de qualquer faxina).*
- Células com "não se aplica": {n_nsa} em {len(nsa_onde)} tabela(s) — concentração alta acende holofote: tabela provavelmente mal construída
- Lacunas (células vazias na autoria): {n_lacunas} em {len(lacunas_onde)} tabela(s) — é o que a cartilha marca como "não informado no EIA"

## Invocações de subagentes por fase (PREENCHER)
| Fase | Subagente | Invocações |
|---|---|---|
| 1 — Extração | extrator-capitulo | ____ |
| 1.5 — Pendências visuais | extrator-capitulo | ____ |
| 2 — Síntese | redator-rima | ____ |
| 3 — Auditoria | auditor-rima | ____ |
| 3.5 — Reexecução | auditor-rima | ____ |
| 3.7 — Revisão de português | revisor-portugues | ____ |

## Custo em tokens (US$)
- **PENDENTE** — rode `/cost` e cole: `Custo total desta execução: US$ ____`
""", encoding="utf-8", newline="\n")

    print(f"OK consolidado: {saida}")
    print(f"    {len(secoes)} seções | {tot_cit} citações | {tot_pend} pendências | "
          f"{len(glossario)} termos de glossário | ~{stats['palavras_rima_aprox']} palavras")
    print(f"    cobertura: \"não se aplica\" {n_nsa} (em {len(nsa_onde)} tabela(s)) | "
          f"lacunas — células vazias na autoria {n_lacunas} (em {len(lacunas_onde)} "
          f"tabela(s))")
    if malformadas:
        print(f"ATENCAO {len(set(malformadas))} citação(ões) malformada(s) — conferir: "
              f"{sorted(set(malformadas))[:3]}")
    if conflitos:
        print(f"ATENCAO {len(set(conflitos))} termo(s) de glossário com definições divergentes: "
              f"{sorted(set(conflitos))[:3]}")


if __name__ == "__main__":
    main()
