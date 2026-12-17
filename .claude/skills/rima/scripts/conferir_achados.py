#!/usr/bin/env python3
"""ANALISAR: confere e consolida os achados dos subagentes e grava a analise (decisoes 11.2,
11.5, 11.6, 11.7, 9.2 e 6.4).

Cada subagente (`conferente-rima`, uma conferencia; `leitor-rima`, uma lente) grava os seus
achados na pasta da rodada, trabalho/analisar/<nome>-<carimbo>/achados-<conferencia-ou-lente>.json:
uma lista de achados, ou {"achados": [...], "registro": "<md>"} (o registro e publicado na
analise, ex.: inciso presente -> pagina do RIMA, 11.3). Cada achado:

    {"conferencia": "fidelidade ao EIA" | "lente: morador da área diretamente afetada" | ...,
     "severidade": "grave" | "moderado" | "leve",
     "compara_com": "EIA" | "EIA, ausência" | "lei" | "RIMA",
     "descricao": "o que esta errado",
     "trechos_rima": [{"texto": "copiado literalmente", "pagina": 12, "parte": "Parte 3"}],
     "trechos_eia": [{"texto": "copiado literalmente", "rotulo": "Vol I-A", "pagina": 432}],
     "busca_no_eia": ["comunidade X", "comunidades X"],   (EIA, ausencia: os termos procurados)
     "inciso": "art. 9º, VI",                 (compara com a lei)
     "busca_documentada": "procurei em ...",  (falta no RIMA)
     "marca": "lacuna declarada pelo próprio RIMA",       (9.2, opcional)
     "item_nao_lido": "Anexo XVI",            (9.2, lacuna por item do sumario que a skill nao leu)
     "onde_se_resolve": "não se resolve no RIMA: ...",    (9.2, opcional)
     "anotacao": "há aviso de inserção"}                  (6.4, opcional)

O script (11.6, com os complementos de 14 e 19/10):
  - confere TODO trecho: a pagina existe e o trecho esta nela, por IGUALDADE EXATA depois de
    normalizar so o que o PDF estraga (espacos e quebras de linha; hifen de fim de linha;
    ligaduras; aspas e travessoes; forma Unicode). Nada de comparacao aproximada;
  - confere a prova exigida pelo que o achado compara: EIA -> trecho do RIMA (ou a busca, se e
    falta) E trecho do EIA; lei -> o inciso e o trecho do RIMA (ou a busca); RIMA -> o trecho do
    RIMA. Todo achado que MENCIONA o EIA traz o trecho do EIA — exceto o achado cuja prova e a
    AUSENCIA no EIA ("compara com: EIA, ausência": aviso sem base, dado sem fonte; complemento
    de 20/10), que traz a busca documentada no EIA. O script REFAZ a busca de cada termo no texto
    inteiro do EIA (sem diferenca de maiuscula e de acento, com a mesma normalizacao); achou
    qualquer um -> descartado, com o motivo "a busca documentada acha o termo no EIA". O achado
    mostra as partes do EIA sem texto para buscar (da prestacao de contas da Fase 0);
  - lacuna da 9.2 por item do sumario nao lido: o item tem de estar na lista da Fase 0;
  - o que falha NAO SOME: vai para "Descartados pela conferencia", com o motivo;
  - junta os achados sobre o MESMO TRECHO (trechos do RIMA que se sobrepoem na mesma pagina)
    num so, com as etiquetas dos dois e a severidade mais alta; ordena por severidade;
  - grava analise-<nome do RIMA>-<AAAA-MM-DD>-<HH>h<MM>.md na pasta do projeto, com o
    cabecalho (RIMA, arquivos e SHA-256 de cada um, data e hora, versao e impressao digital da
    skill (13.4), rotulos das
    partes; no RIMA da skill, o SHA-256 do .docx recebido) e o resumo "N achados; M descartados
    pela conferencia", por gravidade, com SEPARADOS os graves da lacuna declarada pelo proprio
    RIMA (9.2) e os achados por ausencia no EIA ("N achados por ausência no EIA, conferidos pela
    busca, não por trecho"), e os descartados por motivo.

Uso:
    python conferir_achados.py --pasta-projeto projetos/<caso> --nome <nome-do-RIMA> \\
        --carimbo AAAA-MM-DD-HHhMM --rima <pdf> [--rima <pdf> ...] [--partes "Parte 1,..."] \\
        [--docx <rima-da-skill.docx>]
    python conferir_achados.py --autoteste
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import tempfile
import unicodedata
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

SEVERIDADES = ["grave", "moderado", "leve"]
AUSENCIA = "EIA, ausência"
COMPARA = ("EIA", AUSENCIA, "lei", "RIMA")
MARCA_LACUNA = "lacuna declarada pelo próprio RIMA"
MOTIVO_BUSCA = "a busca documentada acha o termo no EIA"
RE_MARCA_PAG = re.compile(r"\[\[p\. (?:(.+?):)?(\d+)\]\]")

ASPAS = {"“": '"', "”": '"', "„": '"', "‟": '"', "«": '"', "»": '"', "″": '"',
         "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'"}
TRACOS = {"–": "-", "—": "-", "―": "-", "‐": "-", "‑": "-", "−": "-"}


def normalizar(s: str, juntar_hifen=True) -> str:
    """So o que o PDF estraga (19/10): forma Unicode (NFKC desfaz as ligaduras), aspas e
    travessoes, hifen de fim de linha, espacos e quebras de linha."""
    s = re.sub(r"­[ \t]*\n?[ \t]*", "", s)          # hifen invisivel de fim de linha
    s = unicodedata.normalize("NFKC", s)
    s = "".join(ASPAS.get(c, TRACOS.get(c, c)) for c in s)
    if juntar_hifen:
        s = re.sub(r"(\w)-[ \t]*\n[ \t]*(\w)", r"\1\2", s)
    return re.sub(r"\s+", " ", s).strip()


def ler_paginas(dir_capitulos: Path) -> dict:
    """{(rotulo, pagina): texto} dos capitulos com marcadores [[p. <rotulo>:N]]."""
    pags = {}
    for f in sorted(dir_capitulos.rglob("*.txt")):
        txt = f.read_text(encoding="utf-8")
        ms = list(RE_MARCA_PAG.finditer(txt))
        for i, m in enumerate(ms):
            fim = ms[i + 1].start() if i + 1 < len(ms) else len(txt)
            pags[((m.group(1) or "").strip(), int(m.group(2)))] = txt[m.end():fim]
    return pags


def sem_acento(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def chave_busca(s: str, juntar_hifen=True) -> str:
    """Busca no EIA (20/10): a normalizacao de 19/10, sem maiuscula/minuscula e sem acento."""
    return sem_acento(normalizar(s, juntar_hifen)).casefold()


class TextoEIA:
    """O texto inteiro do EIA lido, nas duas formas da normalizacao (hifen juntado ou nao)."""

    def __init__(self, pags_eia: dict):
        self.itens = [(k, chave_busca(v, True), chave_busca(v, False)) for k, v in pags_eia.items()]

    def onde(self, termo: str):
        t = chave_busca(termo, False)
        if not t:
            return None
        for (rot, pag), a, b in self.itens:
            if t in a or t in b:
                return f"{rot + ' ' if rot else ''}p. {pag}"
        return None


def trecho_na_pagina(trecho: str, pagina: str) -> bool:
    t = normalizar(trecho, juntar_hifen=False)
    return bool(t) and (t in normalizar(pagina, True) or t in normalizar(pagina, False))


def conferir_um(a: dict, pags_rima: dict, pags_eia: dict, texto_eia=None,
                itens_nao_lidos=None) -> list:
    """Motivos de descarte (vazio = passou)."""
    motivos = []
    texto_eia = texto_eia or TextoEIA(pags_eia)
    if a.get("severidade") not in SEVERIDADES:
        motivos.append(f"severidade fora da escala: {a.get('severidade')!r}")
    cc = a.get("compara_com")
    if cc not in COMPARA:
        motivos.append(f"não diz com o que compara o RIMA (EIA, lei ou RIMA): {cc!r}")
    tr_r, tr_e = a.get("trechos_rima") or [], a.get("trechos_eia") or []
    busca = str(a.get("busca_documentada", "")).strip()
    termos = [str(t).strip() for t in (a.get("busca_no_eia") or []) if str(t).strip()]
    if cc == "EIA" and not tr_e:
        motivos.append("compara com o EIA sem trazer o trecho do EIA")
    if cc == AUSENCIA:
        # a prova e a ausencia: o trecho do RIMA e obrigatorio; no lugar do trecho do EIA, os
        # termos procurados, e a busca e refeita aqui no texto inteiro do EIA (20/10)
        if not tr_r:
            motivos.append("achado por ausência no EIA sem o trecho do RIMA")
        if not termos:
            motivos.append("achado por ausência no EIA sem a busca documentada no EIA")
        for t in termos:
            onde = texto_eia.onde(t)
            if onde:
                motivos.append(f'{MOTIVO_BUSCA}: "{t}" em EIA {onde}')
    elif cc in ("EIA", "lei", "RIMA") and not tr_r and not (busca and cc != "RIMA"):
        motivos.append("sem o trecho do RIMA nem a busca documentada")
    if cc == "lei" and not str(a.get("inciso", "")).strip():
        motivos.append("compara com a lei sem dizer o inciso do art. 9º")
    if re.search(r"\bEIA\b", a.get("descricao", "")) and not tr_e and cc != AUSENCIA:
        motivos.append("menciona o EIA sem trazer o trecho")
    item = str(a.get("item_nao_lido", "")).strip()
    if item and itens_nao_lidos is not None and item not in {x.get("item") for x in itens_nao_lidos}:
        motivos.append(f"o item não lido citado não está na prestação de contas da Fase 0: {item}")
    for t in tr_r:
        chave = ((t.get("parte") or "").strip(), int(t.get("pagina", 0) or 0))
        if chave not in pags_rima:
            motivos.append(f"a página citada não existe: RIMA {chave[0] + ' ' if chave[0] else ''}p. {chave[1]}")
        elif not trecho_na_pagina(t.get("texto", ""), pags_rima[chave]):
            motivos.append(f"o trecho não está na página citada: RIMA {chave[0] + ' ' if chave[0] else ''}p. {chave[1]}")
    for t in tr_e:
        chave = ((t.get("rotulo") or "").strip(), int(t.get("pagina", 0) or 0))
        if chave not in pags_eia:
            motivos.append(f"a página citada não existe: EIA {chave[0]} p. {chave[1]}")
        elif not trecho_na_pagina(t.get("texto", ""), pags_eia[chave]):
            motivos.append(f"o trecho não está na página citada: EIA {chave[0]} p. {chave[1]}")
    return motivos


def mesmo_trecho(a, b) -> bool:
    """Trechos do RIMA que se sobrepoem na mesma pagina (11.7, complemento de 14/10, b)."""
    for x in a.get("trechos_rima") or []:
        for y in b.get("trechos_rima") or []:
            if (x.get("parte"), x.get("pagina")) != (y.get("parte"), y.get("pagina")):
                continue
            nx, ny = normalizar(x.get("texto", "")), normalizar(y.get("texto", ""))
            if nx and ny and (nx in ny or ny in nx or _sobrepoe(nx, ny)):
                return True
    return False


def _sobrepoe(a, b, minimo=30):
    for k in range(min(len(a), len(b)), minimo - 1, -1):
        if a.endswith(b[:k]) or b.endswith(a[:k]):
            return True
    return False


def consolidar(validos: list) -> list:
    grupos = []
    for a in validos:
        for g in grupos:
            if any(mesmo_trecho(a, b) for b in g):
                g.append(a)
                break
        else:
            grupos.append([a])
    out = []
    for g in grupos:
        base = dict(min(g, key=lambda x: SEVERIDADES.index(x["severidade"])))
        base["etiquetas"] = sorted({x["conferencia"] for x in g})
        base["severidade"] = min((x["severidade"] for x in g), key=SEVERIDADES.index)
        base["juntados"] = len(g)
        out.append(base)
    return sorted(out, key=lambda x: SEVERIDADES.index(x["severidade"]))


def cit_rima(t):
    return f"[RIMA {t['parte']} p. {t['pagina']}]" if t.get("parte") else f"[RIMA p. {t['pagina']}]"


def render(a) -> str:
    rot = " / ".join(a.get("etiquetas") or [a["conferencia"]])
    lin = [f"[ACHADO {rot} | {a['severidade']} | compara com: {a['compara_com']}] {a['descricao']}"]
    for t in a.get("trechos_rima") or []:
        lin.append(f'  — "{t["texto"]}" {cit_rima(t)}')
    if a.get("busca_documentada"):
        lin.append(f"  — busca documentada: {a['busca_documentada']}")
    if a.get("inciso"):
        lin.append(f"  — exigência: Resolução CONAMA 01/86, {a['inciso']}")
    for t in a.get("trechos_eia") or []:
        lin.append(f'  × "{t["texto"]}" [EIA {t["rotulo"]} p. {t["pagina"]}]')
    if a.get("compara_com") == AUSENCIA:
        termos = ", ".join(f'"{t}"' for t in a.get("busca_no_eia") or [])
        lin.append(f"  × busca no EIA (refeita pelo script): {termos} — nenhuma ocorrência")
        if a.get("sem_texto_para_buscar"):
            lin.append(f"  — sem texto para buscar: {a['sem_texto_para_buscar']}")
    for k in ("marca", "onde_se_resolve", "anotacao"):
        if a.get(k):
            lin.append(f"  — {a[k]}")
    return "\n".join(lin)


def sem_texto_do_eia(fase0: dict) -> str:
    """As partes do EIA sem texto para buscar (20/10, item 4): paginas que a Fase 0 registra sem
    texto legivel e estudos sem texto legivel (escaneados)."""
    partes = [f"{x['rotulo']} pp. {', '.join(str(p) for p in x['paginas'])}"
              for x in fase0.get("lista_paginas_nao_lidas", [])]
    partes += [f"{x['item']} ({x['titulo']})" for x in fase0.get("itens_nao_lidos_92", [])
               if "texto legível" in x.get("motivo", "")]
    return "; ".join(partes)


def classe(a) -> str:
    """Contagem separada (11.5, 11.6 e 9.2, complementos de 20/10): a marca da lacuna vem
    primeiro (precedencia da 9.2); depois o achado por ausencia no EIA; o resto e comprovado
    por trecho."""
    if a.get("marca") == MARCA_LACUNA:
        return "lacuna"
    if a.get("compara_com") == AUSENCIA:
        return "ausencia"
    return "trecho"


def resumo_fase0(c) -> str:
    if not c:
        return ""
    return (f"Páginas do EIA: {c['total_paginas']} — lidas {c['lidas']}, não puderam ser lidas "
            f"{c['nao_puderam_ser_lidas']}, excluídas com motivo {c['excluidas_com_motivo']}.\n\n"
            "Itens do sumário que a skill não leu:\n\n"
            + ("\n".join(f"- {x['item']} ({x['titulo']}): {x['motivo']}" for x in c["itens_nao_lidos_92"])
               or "- nenhum"))


def gravar_analise(pp, nome, rimas, partes, carimbo, achados_brutos, mapa_md, fase0,
                   registros=None, docx=None):
    dir_a = pp.dir_analise(nome, carimbo)
    pags_rima = ler_paginas(dir_a / "capitulos")
    pags_eia = ler_paginas(pp.capitulos)
    texto_eia = TextoEIA(pags_eia)
    sem_texto = sem_texto_do_eia(fase0 or {})
    validos, descartados = [], []
    for a in achados_brutos:
        m = conferir_um(a, pags_rima, pags_eia, texto_eia,
                        (fase0 or {}).get("itens_nao_lidos_92") if fase0 else None)
        if a.get("compara_com") == AUSENCIA and sem_texto:
            a = dict(a, sem_texto_para_buscar=sem_texto)
        (descartados if m else validos).append((a, m))
    achados = consolidar([a for a, _ in validos])
    por_sev = {s: sum(1 for a in achados if a["severidade"] == s) for s in SEVERIDADES}
    graves_lacuna = sum(1 for a in achados if a["severidade"] == "grave" and classe(a) == "lacuna")
    n_ausencia = sum(1 for a in achados if classe(a) == "ausencia")
    graves_ausencia = sum(1 for a in achados if a["severidade"] == "grave" and classe(a) == "ausencia")
    por_motivo = {}
    for _a, ms in descartados:
        for m in ms:
            chave = re.sub(r":.*$", "", m)
            por_motivo[chave] = por_motivo.get(chave, 0) + 1
    cab = ["# Análise de RIMA", ""]
    if docx:
        h = hashlib.sha256(Path(docx).read_bytes()).hexdigest()
        cab += [f"- **RIMA analisado:** {nome} — RIMA da skill em .docx",
                f"  - `{Path(docx).name}` (.docx recebido): SHA-256 `{h}`",
                f"  - convertido em PDF sem design, só para fixar as páginas: "
                f"`{Path(rimas[0]).name}` (as páginas citadas são as dele)"]
    else:
        cab.append(f"- **RIMA analisado:** {nome} — {len(rimas)} arquivo(s)")
        for r, rot in zip(rimas, partes or [""] * len(rimas)):
            h = hashlib.sha256(Path(r).read_bytes()).hexdigest()
            cab.append(f"  - `{Path(r).name}`{' (' + rot + ')' if rot else ''}: SHA-256 `{h}`")
    ident = pasta_projeto.identificacao_skill()
    if ident["aviso"]:
        print(ident["aviso"])
    cab += [f"- **Data e hora:** {carimbo}",
            f"- **Versão da skill:** {ident['versao']} — impressão digital da skill `{ident['impressao']}`",
            f"- **Rótulos das partes (confirmados pelo usuário):** {', '.join(partes) if partes else 'RIMA num arquivo só'}",
            "", "## Resumo", "",
            f"**{len(achados)} achados; {len(descartados)} descartados pela conferência.**", "",
            f"- grave: {por_sev['grave']} — comprovados por trecho: "
            f"{por_sev['grave'] - graves_lacuna - graves_ausencia}; lacuna declarada pelo próprio RIMA "
            f"(falta da avaliação no EIA recebido, não é falha do RIMA): {graves_lacuna}; por ausência "
            f"no EIA: {graves_ausencia}",
            f"- moderado: {por_sev['moderado']}", f"- leve: {por_sev['leve']}", "",
            f"**{n_ausencia} achados por ausência no EIA, conferidos pela busca, não por trecho.** "
            "O script refez a busca dos termos que a IA listou no texto inteiro do EIA lido; não "
            "confere as palavras que ela não procurou.", ""]
    if por_motivo:
        cab += ["Descartados por motivo: " + "; ".join(f"{k} ({v})" for k, v in sorted(por_motivo.items())), ""]
    corpo = ["## Mapa de grupos afetados (do EIA) e tipo de cada grupo", "", mapa_md.strip() or "(não gravado)", "",
             "## Fase 0 — o que a skill leu do EIA", "", resumo_fase0(fase0) or "(ver relatorio-execucao.md)", ""]
    if registros:
        corpo += ["## Registro das conferências", ""]
        for rot, txt in registros:
            corpo += [f"### {rot}", "", txt.strip(), ""]
    corpo += ["## Achados (por severidade)", ""]
    corpo += [render(a) + "\n" for a in achados] or ["(nenhum)", ""]
    corpo += ["## Descartados pela conferência", "",
              "**Não são achados:** não passaram na conferência mecânica (página citada, trecho na "
              "página, prova exigida). Estão aqui para conferência do leitor e não entram nas contagens "
              "nem no REESCREVER.", ""]
    for a, ms in descartados:
        corpo.append(f"- [{a.get('conferencia')} | {a.get('severidade')}] {a.get('descricao', '')}")
        corpo.append(f"  - motivo: {'; '.join(ms)}")
    saida = pp.raiz / f"analise-{nome}-{carimbo}.md"
    if saida.exists():
        raise SystemExit(f"já existe {saida.name}: uma análise nunca apaga a anterior")
    # tempo de cada fase (2.12): a ultima fase acaba agora, quando a analise e gravada
    import tempo
    reg = pp.tempo / f"analisar-{carimbo}.jsonl"
    md_tempo = tempo.fechar(pp, reg) if reg.exists() else "(não houve registro de tempo nesta rodada)\n"
    corpo = ["## Tempo de cada fase", "", md_tempo.rstrip(), ""] + corpo
    saida.write_text("\n".join(cab + corpo) + "\n", encoding="utf-8", newline="\n")
    (dir_a / "achados-consolidados.json").write_text(json.dumps(
        {"analise": saida.name, "carimbo": carimbo,
         "achados": achados, "descartados": [{"achado": a, "motivos": m} for a, m in descartados]},
        ensure_ascii=False, indent=1), encoding="utf-8", newline="\n")
    return saida, len(achados), len(descartados)


# --------------------------------------------------------------------------- #
def autoteste() -> int:
    ok = True

    def caso(n, c):
        nonlocal ok
        ok &= bool(c)
        print(f"[{'PASS' if c else 'FAIL'}] {n}")

    pr = {("Parte 3", 12): "O empreendimento ocupará 2.722 hec-\ntares de “área” diretamente afetada."}
    pe = {("Vol I-A", 458): "A ADA totaliza 2.721,60 ha, conforme o arranjo."}
    bom = {"conferencia": "fidelidade ao EIA", "severidade": "grave", "compara_com": "EIA",
           "descricao": "o RIMA arredonda a área do EIA",
           "trechos_rima": [{"texto": 'ocupará 2.722 hectares de "área"', "pagina": 12, "parte": "Parte 3"}],
           "trechos_eia": [{"texto": "A ADA totaliza 2.721,60 ha", "rotulo": "Vol I-A", "pagina": 458}]}
    caso("achado certo passa (hífen de fim de linha e aspas normalizados)", conferir_um(bom, pr, pe) == [])
    caso("página que não existe vai aos descartados",
         any("não existe" in m for m in conferir_um(dict(bom, trechos_rima=[dict(bom["trechos_rima"][0], pagina=99)]), pr, pe)))
    caso("trecho que não está na página vai aos descartados",
         any("não está na página" in m for m in conferir_um(dict(bom, trechos_rima=[{"texto": "ocupará 3.000 hectares", "pagina": 12, "parte": "Parte 3"}]), pr, pe)))
    caso("menciona o EIA sem o trecho vai aos descartados",
         any("sem trazer o trecho" in m for m in conferir_um(dict(bom, compara_com="RIMA", trechos_eia=[], descricao="contradiz o EIA"), pr, pe)))
    caso("comparação aproximada não passa (uma palavra trocada)",
         conferir_um(dict(bom, trechos_eia=[{"texto": "A ADA soma 2.721,60 ha", "rotulo": "Vol I-A", "pagina": 458}]), pr, pe))
    caso("achado de linguagem só com o RIMA passa",
         conferir_um({"conferencia": "comunicação", "severidade": "leve", "compara_com": "RIMA",
                      "descricao": "termo técnico sem explicação",
                      "trechos_rima": [{"texto": "diretamente afetada", "pagina": 12, "parte": "Parte 3"}]}, pr, pe) == [])
    # achado por ausencia no EIA (11.6, complemento de 20/10)
    sem_base = {"conferencia": "populações", "severidade": "grave", "compara_com": "EIA, ausência",
                "descricao": "o RIMA diz que o EIA não avalia a comunidade Vila Nova, mas ela não aparece no EIA",
                "trechos_rima": [{"texto": "diretamente afetada", "pagina": 12, "parte": "Parte 3"}],
                "busca_no_eia": ["Vila Nova", "comunidade Vila Nova"]}
    caso("ausência no EIA: termo que não está no EIA passa (sem exigir trecho do EIA)",
         conferir_um(sem_base, pr, pe) == [])
    m = conferir_um(dict(sem_base, busca_no_eia=["Vila Nova", "ARRANJO"]), pr, pe)
    caso("ausência no EIA: termo que EXISTE no EIA (outra caixa) vai aos descartados com o motivo",
         any(x.startswith(MOTIVO_BUSCA) and "Vol I-A p. 458" in x for x in m))
    m = conferir_um(dict(sem_base, busca_no_eia=["diretamente"]),
                    pr, {("Vol I-A", 3): "Área Diretamente Afe-\ntada"})
    caso("ausência no EIA: a busca ignora acento e junta o hífen de fim de linha",
         any(x.startswith(MOTIVO_BUSCA) for x in conferir_um(dict(sem_base, busca_no_eia=["area diretamente afetada"]),
                                                             pr, {("Vol I-A", 3): "Área Diretamente Afe-\ntada"})) and bool(m))
    caso("ausência no EIA sem os termos buscados vai aos descartados",
         any("sem a busca documentada no EIA" in x for x in conferir_um(dict(sem_base, busca_no_eia=[]), pr, pe)))
    caso("ausência no EIA sem o trecho do RIMA vai aos descartados",
         any("sem o trecho do RIMA" in x for x in conferir_um(dict(sem_base, trechos_rima=[]), pr, pe)))
    lac = dict(sem_base, marca=MARCA_LACUNA, item_nao_lido="Anexo XVI",
               onde_se_resolve="não se resolve no RIMA: depende de obter e ler o Anexo XVI")
    caso("lacuna por item não lido: item fora da prestação de contas vai aos descartados",
         any("prestação de contas" in x for x in conferir_um(lac, pr, pe, None, [{"item": "Anexo XV"}])))
    caso("lacuna por item não lido: item da lista passa e conta como lacuna, não como ausência",
         conferir_um(lac, pr, pe, None, [{"item": "Anexo XVI"}]) == [] and classe(lac) == "lacuna"
         and classe(sem_base) == "ausencia" and classe(bom) == "trecho")
    b2 = dict(bom, conferencia="lente: morador da ADA", severidade="moderado",
              trechos_rima=[{"texto": "2.722 hectares", "pagina": 12, "parte": "Parte 3"}])
    c = consolidar([bom, b2])
    caso("mesmo trecho vira um achado com as duas etiquetas e a severidade mais alta",
         len(c) == 1 and c[0]["severidade"] == "grave" and len(c[0]["etiquetas"]) == 2)
    # tempo de cada fase (2.12, complemento de 27/10, b): dentro da propria analise
    import tempfile
    import tempo
    with tempfile.TemporaryDirectory() as td:
        pp = pasta_projeto.PastaProjeto(Path(td))
        car = tempo.abrir(pp, "analisar")
        tempo.anotar(pp, "fase", nome="Preparação — texto do RIMA")
        tempo.anotar(pp, "fase", nome="Leitura — conferências e lentes", subagentes=6, simultaneos=6)
        tempo.anotar(pp, "fase", nome="Conferência e consolidação")
        d = pp.dir_analise("R", car) / "capitulos"
        d.mkdir(parents=True)
        (d / "01.txt").write_text("[[p. 12]]\nO empreendimento ocupará 2.722 hectares.\n", encoding="utf-8", newline="\n")
        rima = Path(td) / "r.pdf"
        rima.write_bytes(b"%PDF-1 teste")
        saida, _n, _m = gravar_analise(pp, "R", [rima], None, car, [], "", {})
        txt = saida.read_text(encoding="utf-8")
        sec = txt.split("## Tempo de cada fase\n", 1)[1].split("\n## ", 1)[0] if "## Tempo de cada fase\n" in txt else ""
        caso("tempo (2.12): seção 'Tempo de cada fase' na análise, uma linha por fase, o registro fechado",
             all(f"| {f}" in sec for f in ("Abertura", "Preparação — texto do RIMA", "Leitura — conferências e lentes (6 subagentes",
                                          "Conferência e consolidação")) and tempo.aberto(pp) is None)
        d2 = pp.dir_analise("R", "2000-01-01-00h00") / "capitulos"
        d2.mkdir(parents=True)
        (d2 / "01.txt").write_text("[[p. 12]]\nTexto.\n", encoding="utf-8", newline="\n")
        saida2, _n, _m = gravar_analise(pp, "R", [rima], None, "2000-01-01-00h00", [], "", {})
        caso("sem registro de tempo da rodada: a seção diz que não houve",
             "(não houve registro de tempo nesta rodada)" in saida2.read_text(encoding="utf-8"))
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--nome")
    ap.add_argument("--rima", action="append", default=[])
    ap.add_argument("--partes", default="")
    ap.add_argument("--carimbo", help="o da rodada, fixado no comeco do modo (AAAA-MM-DD-HHhMM)")
    ap.add_argument("--docx", help="RIMA da skill: o .docx recebido (o --rima e o PDF convertido)")
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    if not args.nome or not args.rima or not args.carimbo:
        ap.error("informe --nome, --carimbo e --rima")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    dir_a = pp.dir_analise(args.nome, args.carimbo)
    if not dir_a.is_dir():
        raise SystemExit(f"não existe a pasta da rodada {pp.relativo(dir_a) if dir_a.is_relative_to(pp.raiz) else dir_a}")
    brutos, registros = [], []
    for f in sorted(dir_a.glob("achados-*.json")):
        if f.name == "achados-consolidados.json":
            continue
        dados = json.loads(f.read_text(encoding="utf-8"))
        if isinstance(dados, list):
            brutos += dados
        else:
            brutos += dados.get("achados", [])
            if str(dados.get("registro", "")).strip():
                registros.append((f.stem.removeprefix("achados-"), dados["registro"]))
    mapa = (dir_a / "mapa-de-grupos.md")
    fase0_p = pp.trabalho / "prestacao-de-contas-fase0.json"
    fase0 = json.loads(fase0_p.read_text(encoding="utf-8")) if fase0_p.exists() else None
    partes = [p.strip() for p in args.partes.split(",") if p.strip()]
    saida, n, m = gravar_analise(pp, args.nome, args.rima, partes, args.carimbo, brutos,
                                 mapa.read_text(encoding="utf-8") if mapa.exists() else "", fase0,
                                 registros, args.docx)
    print(f"OK análise: {pp.relativo(saida)} — {n} achados; {m} descartados pela conferência")
    return 0


if __name__ == "__main__":
    sys.exit(main())
