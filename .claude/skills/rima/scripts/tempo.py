#!/usr/bin/env python3
"""Tempo de cada fase (decisoes-arquitetura 2.12, complementos de 27/10, b).

Em todos os modos a skill anota a data e a hora de comeco e de fim de cada fase, separando o tempo
em que trabalhou do tempo em que esperou a resposta do usuario. Este script LE O RELOGIO ELE MESMO:
a IA nunca escreve uma hora, nem num comando (E1).

Registro bruto: um arquivo por execucao, trabalho/tempo/<modo>-<carimbo>.jsonl — uma linha por
acontecimento, com data, hora e fuso da maquina; so acrescenta, nunca regrava; LF; entra no Git. A
tabela e feita so dele e pode ser refeita (E2, E3). Modos: gerar-etapa1, gerar-etapa2, gerar-etapa3,
analisar, reescrever.

Comandos (a IA, seguindo o modos/*.md):
    tempo.py abrir   --pasta-projeto P --modo <modo> [--fase "<1a fase>"]
        abre o registro (a 1a fase e "Abertura", se nao disser outra); imprime o carimbo da rodada
        (AAAA-MM-DD-HHhMM) na 1a linha. Um registro do MESMO modo ainda aberto na pasta fica
        marcado como interrompido; o de outro modo segue aberto (o ANALISAR que roda dentro do
        REESCREVER tem o seu registro, E10). As marcas vao ao registro aberto mais recente.
    tempo.py fase    --pasta-projeto P "<nome>" [--subagentes N --simultaneos K]
        fecha a fase anterior e abre esta (subagentes em paralelo: uma linha por fase).
    tempo.py espera  --pasta-projeto P "<a pergunta>"     logo antes de perguntar ao usuario
    tempo.py retoma  --pasta-projeto P                    primeira coisa depois da resposta
    tempo.py fechar  --pasta-projeto P                    fecha e grava a tabela
Os scripts que perguntam (saida 3) anotam o comeco da espera sozinhos; o extrair_imagens_eia.py
anota o proprio comeco e fim (segundo plano); as etapas 2 e 3 do GERAR se cronometram por dentro;
no ANALISAR, quem fecha e o conferir_achados.py, ao gravar a analise.

Onde vai a tabela: GERAR e REESCREVER, no relatorio-execucao.md ("Tempo de cada fase — etapa N do
GERAR", "Tempo de cada fase — REESCREVER <carimbo>"); ANALISAR, na propria analise ("Tempo de cada
fase"). Espera sem retoma fecha no acontecimento seguinte, e a tabela marca (E6). Fase do modo sem
marca, espera sem fim e registro nao fechado viram AVISO na tabela; nada disto faz a execucao falhar
(E7). Saidas: 0 (inclusive com aviso); 1 = uso errado.

Uso:
    python tempo.py <comando> --pasta-projeto projetos/<caso> ...
    python tempo.py --autoteste
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
import tempfile
import time
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

MODOS = ("gerar-etapa1", "gerar-etapa2", "gerar-etapa3", "analisar", "reescrever")
TITULOS = {"gerar-etapa1": "Tempo de cada fase — etapa 1 do GERAR",
           "gerar-etapa2": "Tempo de cada fase — etapa 2 do GERAR",
           "gerar-etapa3": "Tempo de cada fase — etapa 3 do GERAR",
           "reescrever": "Tempo de cada fase — REESCREVER {carimbo}",
           "analisar": "Tempo de cada fase"}
# fases que o modos/*.md manda marcar: a que faltar vira AVISO (a etapa 2 e a 3 marcam por dentro)
FASES_ESPERADAS = {
    "gerar-etapa1": ("Fase 0", "Fase 0.5", "Fase 1", "Fase 1.5", "Fase 2", "Fase 2.5", "Fase 2.7", "Fase 3",
                     "Fase 3.5", "Fase 3.7", "Fase 4"),
    "analisar": ("Abertura", "Preparação", "Leitura", "Conferência e consolidação"),
    "reescrever": ("Abertura", "Passo 1", "Passo 2", "Passo 3", "Passo 4", "Passo 5", "Passo 6"),
}
FIM_DE_EXECUCAO = ("fechar", "interrompido")


def _agora(agora=None) -> datetime.datetime:
    return (agora or datetime.datetime.now()).astimezone().replace(microsecond=0)


def _gravar(registro: Path, evento: dict):
    with open(registro, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(evento, ensure_ascii=False) + "\n")


def ler(registro) -> list:
    if not registro or not Path(registro).exists():
        return []
    return [json.loads(x) for x in Path(registro).read_text(encoding="utf-8").splitlines() if x.strip()]


def _abertos(pp, modo=None) -> list:
    """[(quando do abrir, registro)] dos registros ainda abertos, do mais antigo ao mais novo."""
    out = []
    if not pp.tempo.is_dir():
        return out
    for r in pp.tempo.glob("*.jsonl"):
        ev = ler(r)
        if ev and ev[0].get("evento") == "abrir" and ev[-1].get("evento") not in FIM_DE_EXECUCAO \
                and (modo is None or ev[0].get("modo") == modo):
            out.append((ev[0]["quando"], r))
    return sorted(out)


def aberto(pp, modo=None):
    """O registro aberto mais recente da pasta (do modo, se dito), ou None."""
    ab = _abertos(pp, modo)
    return ab[-1][1] if ab else None


def abrir(pp, modo, fase=None, agora=None, numerar=False) -> str:
    """Abre o registro de uma execucao e devolve o carimbo da rodada. O mesmo modo no mesmo minuto
    e recusado (o carimbo e o da rodada); com `numerar` (etapas 2 e 3, que nao usam o carimbo), o
    registro ganha -2, -3... no nome, para a anotacao do tempo nunca parar a etapa (E7)."""
    if modo not in MODOS:
        raise SystemExit(f"modo desconhecido: {modo} (são {', '.join(MODOS)})")
    t = _agora(agora)
    carimbo = pasta_projeto.carimbo(t)
    reg, n = pp.tempo / f"{modo}-{carimbo}.jsonl", 1
    while reg.exists() and numerar:
        n += 1
        reg = pp.tempo / f"{modo}-{carimbo}-{n}.jsonl"
    if reg.exists():
        raise SystemExit(f"já existe {pp.relativo(reg)}: espere um minuto e rode de novo (nada é sobrescrito)")
    for _, r in _abertos(pp, modo):            # so o do mesmo modo: o ANALISAR dentro do REESCREVER (E10)
        _gravar(r, {"quando": t.isoformat(), "evento": "interrompido"})      # tem o seu, e o outro segue
    pp.tempo.mkdir(parents=True, exist_ok=True)
    _gravar(reg, {"quando": t.isoformat(), "evento": "abrir", "modo": modo, "carimbo": carimbo,
                  "fase": fase or "Abertura"})
    return carimbo


def anotar(pp, evento, agora=None, modo=None, **campos):
    """Acrescenta um acontecimento ao registro aberto; sem registro aberto, nao grava nada (None)."""
    reg = aberto(pp, modo)
    if reg is None:
        return None
    _gravar(reg, {"quando": _agora(agora).isoformat(), "evento": evento,
                  **{k: v for k, v in campos.items() if v is not None}})
    return reg


def continuar_etapa(pp, modo, continuar, agora=None):
    """Etapas 2 e 3 (E8): com --continuar e uma espera aberta no registro do modo, continua esse
    registro e marca o fim da espera; senao, abre um registro novo. Devolve o registro."""
    reg = aberto(pp, modo)
    if continuar and reg is not None:
        ev = ler(reg)
        if ev[-1].get("evento") == "espera":
            _gravar(reg, {"quando": _agora(agora).isoformat(), "evento": "retoma"})
            return reg
    abrir(pp, modo, fase="Conversão do Word" if modo == "gerar-etapa2" else "Guarda de estrutura", agora=agora,
          numerar=True)
    return aberto(pp, modo)


# --------------------------------------------------------------------------- #
# a tabela (D1)
# --------------------------------------------------------------------------- #
def _dt(s) -> datetime.datetime:
    return datetime.datetime.fromisoformat(s)


def duracao(segundos) -> str:
    s = max(0, int(round(segundos)))
    h, r = divmod(s, 3600)
    m, s = divmod(r, 60)
    if h:
        return f"{h} h {m:02d} min {s:02d} s"
    if m:
        return f"{m} min {s:02d} s"
    return f"{s} s"


def _data(t: datetime.datetime) -> str:
    return t.strftime("%d/%m/%Y %H:%M:%S")


def _fuso(t: datetime.datetime) -> str:
    off = t.utcoffset() or datetime.timedelta(0)
    sinal = "−" if off < datetime.timedelta(0) else "+"
    m = abs(int(off.total_seconds())) // 60
    return f"UTC{sinal}{m // 60:02d}:{m % 60:02d}"


def _nome_fase(ev) -> str:
    nome = ev.get("nome") or ev.get("fase") or "?"
    if ev.get("subagentes"):
        nome += f" ({ev['subagentes']} subagentes"
        nome += f", até {ev['simultaneos']} ao mesmo tempo)" if ev.get("simultaneos") else ")"
    return nome


def tabela(eventos) -> str:
    """O markdown da tabela de um registro (sem o titulo da secao)."""
    if not eventos or eventos[0].get("evento") != "abrir":
        return "(registro de tempo vazio ou sem a abertura)"
    ev = sorted(eventos, key=lambda e: _dt(e["quando"]))       # o segundo plano grava de outro processo
    abre = eventos[0]
    modo = abre.get("modo")
    inicio = _dt(abre["quando"])
    avisos, fases, esperas, fundo = [], [], [], {}
    atual = {"nome": _nome_fase(abre), "inicio": inicio, "fim": None}
    espera = None
    fim = None

    def fecha_espera(t, como):
        nonlocal espera
        if espera is not None:
            espera.update(fim=t, como=como)
            esperas.append(espera)
            espera = None

    for e in ev[1:]:
        t, tipo = _dt(e["quando"]), e.get("evento")
        if tipo == "fase":
            fecha_espera(t, "anotação seguinte")
            atual["fim"] = t
            fases.append(atual)
            atual = {"nome": _nome_fase(e), "inicio": t, "fim": None}
        elif tipo == "espera":
            fecha_espera(t, "anotação seguinte")
            espera = {"fase": atual["nome"], "idx": len(fases), "inicio": t, "texto": e.get("texto", "")}
        elif tipo == "retoma":
            fecha_espera(t, "retoma")
        elif tipo == "bg_inicio":
            fundo[e.get("nome", "?")] = {"nome": e.get("nome", "?"), "inicio": t, "fim": None}
        elif tipo == "bg_fim":
            fundo.setdefault(e.get("nome", "?"), {"nome": e.get("nome", "?"), "inicio": None})["fim"] = t
        elif tipo in FIM_DE_EXECUCAO:
            if espera is not None:
                avisos.append(f"espera sem fim: \"{espera['texto']}\" (fechada no fim da execução)")
            fecha_espera(t, "fim")
            if tipo == "interrompido":
                avisos.append("execução interrompida: outra execução foi aberta na pasta antes de esta fechar")
            fim = t
            break
    if fim is None:
        fim = _dt(ev[-1]["quando"])
        avisos.append("o registro não foi fechado: o fim é o último acontecimento anotado")
        if espera is not None:
            avisos.append(f"espera sem fim: \"{espera['texto']}\" (fechada no último acontecimento)")
        fecha_espera(fim, "fim")
    atual["fim"] = fim
    fases.append(atual)

    linhas = []
    for i, f in enumerate(fases):
        d = (f["fim"] - f["inicio"]).total_seconds()
        w = sum((x["fim"] - x["inicio"]).total_seconds() for x in esperas if x["idx"] == i)
        linhas.append((f["inicio"], f"| {f['nome']} | {_data(f['inicio'])} | {_data(f['fim'])} | {duracao(d)} | "
                                    f"{duracao(d - w)} | {duracao(w) if w else '—'} |"))
    for b in fundo.values():
        if b["inicio"] is None or b["fim"] is None:
            avisos.append(f"fase em segundo plano sem {'começo' if b['inicio'] is None else 'fim'}: {b['nome']}")
            continue
        d = (b["fim"] - b["inicio"]).total_seconds()
        linhas.append((b["inicio"], f"| {b['nome']} (em segundo plano) | {_data(b['inicio'])} | {_data(b['fim'])} | "
                                    f"{duracao(d)} | {duracao(d)} | — |"))
    marcadas = [f["nome"] for f in fases] + [b["nome"] for b in fundo.values()]
    for k in FASES_ESPERADAS.get(modo, ()):
        if not any(n == k or n.startswith(k + " ") for n in marcadas):
            avisos.append(f"fase sem marca: {k}")

    total = (fim - inicio).total_seconds()
    esp = sum((x["fim"] - x["inicio"]).total_seconds() for x in esperas)
    dias = inicio.date() != fim.date()
    hora = _data if dias else (lambda t: t.strftime("%H:%M:%S"))
    out = [f"Horário da máquina ({_fuso(inicio)}). Do começo ao fim: {duracao(total)} — trabalho "
           f"{duracao(total - esp)}; espera pela resposta do usuário {duracao(esp)}.", "",
           "| Fase | Começo | Fim | Duração | Trabalho | Espera |", "|---|---|---|---|---|---|"]
    out += [ln for _, ln in sorted(linhas, key=lambda x: x[0])]
    out.append("")
    if esperas:
        out.append("Esperas:")
        for x in esperas:
            marca = " (fim marcado pela anotação seguinte)" if x["como"] == "anotação seguinte" else ""
            out.append(f"- {x['fase']}, {hora(x['inicio'])} → {hora(x['fim'])} "
                       f"({duracao((x['fim'] - x['inicio']).total_seconds())}) — \"{x['texto']}\"{marca}")
    else:
        out.append("Esperas: nenhuma.")
    if avisos:
        out.append("")
        out += [f"AVISO — {a}" for a in avisos]
    return "\n".join(out) + "\n"


def publicar(pp, registro, md):
    """Grava a tabela no relatorio da execucao (GERAR e REESCREVER); no ANALISAR, quem grava e o
    conferir_achados.py, dentro da analise."""
    ev = ler(registro)
    if not ev:
        return None
    modo = ev[0].get("modo")
    if modo == "analisar":
        return None
    return pasta_projeto.registrar_no_relatorio(pp, TITULOS[modo].format(carimbo=ev[0].get("carimbo")), md)


def fechar(pp, registro, agora=None) -> str:
    """Fecha o registro (se ainda aberto), grava a tabela onde o modo manda e a devolve."""
    if registro is None:
        return ""
    ev = ler(registro)
    if ev and ev[-1].get("evento") not in FIM_DE_EXECUCAO:
        _gravar(registro, {"quando": _agora(agora).isoformat(), "evento": "fechar"})
    md = tabela(ler(registro))
    publicar(pp, registro, md)
    return md


# --------------------------------------------------------------------------- #
def autoteste() -> int:
    ok = True

    def caso(n, c, extra=""):
        nonlocal ok
        ok &= bool(c)
        print(f"[{'PASS' if c else 'FAIL'}] {n}" + (f" — {extra}" if not c and extra else ""))

    def seg(txt, rotulo):
        """segundos da celula 'rotulo' (Duracao/Trabalho/Espera) de uma linha da tabela."""
        m = re.findall(r"(?:(\d+) h )?(?:(\d+) min )?(\d+) s", txt or "")
        return [int(h or 0) * 3600 + int(mi or 0) * 60 + int(s) for h, mi, s in m]

    def linha(md, nome):
        return next((ln for ln in (md or "").splitlines() if ln.startswith(f"| {nome}")), "")

    with tempfile.TemporaryDirectory() as td:
        # 1. medicao contra numero conhecido: pausas reais
        pp = pasta_projeto.PastaProjeto(Path(td) / "real")
        pp.raiz.mkdir()
        car = abrir(pp, "reescrever", fase="Passo 1 — A")
        caso("abrir imprime/devolve o carimbo AAAA-MM-DD-HHhMM", bool(re.fullmatch(r"\d{4}-\d\d-\d\d-\d\dh\d\d", car or "")),
             str(car))
        t0 = time.monotonic()

        def ate(s):
            time.sleep(max(0.0, t0 + s - time.monotonic()))
        ate(0.5); anotar(pp, "espera", texto="Rodar o ANALISAR de novo?")
        ate(1.0); anotar(pp, "bg_inicio", nome="Fase 0.5 — pasta de imagens")
        ate(2.5); anotar(pp, "retoma")
        ate(3.0); anotar(pp, "fase", nome="Passo 2 — B"); anotar(pp, "bg_fim", nome="Fase 0.5 — pasta de imagens")
        ate(4.0)
        reg = aberto(pp)
        md = fechar(pp, reg)
        a, b, g = linha(md, "Passo 1"), linha(md, "Passo 2"), linha(md, "Fase 0.5")
        da, db, dg = seg(a, ""), seg(b, ""), seg(g, "")
        perto = lambda x, y: abs(x - y) <= 1
        caso("fase A: duração 3 s, trabalho 1 s, espera 2 s (±1 s)",
             len(da) == 3 and perto(da[0], 3) and perto(da[1], 1) and perto(da[2], 2), a)
        caso("fase B: duração 1 s, sem espera (±1 s)", len(db) == 2 and perto(db[0], 1) and perto(db[1], 1), b)
        caso("segundo plano: 2 s, marcado '(em segundo plano)', espera '—'",
             "(em segundo plano)" in g and len(dg) == 2 and perto(dg[0], 2) and g.rstrip().endswith("| — |"), g)
        cab = next((ln for ln in (md or "").splitlines() if ln.startswith("Horário da máquina")), "")
        dc = seg(cab, "")
        caso("total 4 s = trabalho 2 s + espera 2 s; o segundo plano não conta duas vezes (±1 s)",
             len(dc) == 3 and perto(dc[0], 4) and perto(dc[1], 2) and perto(dc[2], 2), cab)
        caso("a lista das esperas traz a pergunta", 'Rodar o ANALISAR de novo?' in (md or ""))
        bruto = (reg.read_bytes() if reg else b"")
        linhas = bruto.decode("utf-8").splitlines() if bruto else []
        caso("registro: LF, uma linha por acontecimento, com data, hora e fuso",
             bruto.count(b"\r\n") == 0 and len(linhas) == 7
             and all(re.match(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d[+-]\d\d:\d\d$", json.loads(x)["quando"]) for x in linhas),
             f"{len(linhas)} linhas")
        caso("fechado: anotar depois não grava nada", anotar(pp, "fase", nome="X") is None
             and (reg.read_bytes() if reg else b"x") == bruto)

        # 2. o formato (relogio simulado)
        pp2 = pasta_projeto.PastaProjeto(Path(td) / "forma")
        pp2.raiz.mkdir()
        fuso = datetime.timezone(datetime.timedelta(hours=-3))
        h = lambda hh, mm, ss: datetime.datetime(2026, 11, 3, hh, mm, ss, tzinfo=fuso)
        abrir(pp2, "gerar-etapa1", fase="Fase 0 — leitura do EIA", agora=h(14, 30, 5))
        anotar(pp2, "espera", texto="12 páginas do EIA não puderam ser lidas… Continuar mesmo assim?", agora=h(14, 52, 10))
        anotar(pp2, "retoma", agora=h(15, 4, 35))
        anotar(pp2, "fase", nome="Fase 1 — extração", subagentes=23, simultaneos=5, agora=h(15, 12, 40))
        anotar(pp2, "espera", texto="Qual é o órgão?", agora=h(15, 20, 0))
        anotar(pp2, "fase", nome="Fase 2 — redação", agora=h(15, 20, 45))      # sem retoma: fecha aqui
        anotar(pp2, "espera", texto="Pergunta sem resposta anotada", agora=h(16, 0, 0))
        md2 = fechar(pp2, aberto(pp2), agora=h(17, 2, 5))
        caso("cabeçalho: horário da máquina com o fuso",
             (md2 or "").startswith("Horário da máquina (UTC−03:00). Do começo ao fim: 2 h 32 min 00 s"), (md2 or "")[:90])
        caso("colunas Fase | Começo | Fim | Duração | Trabalho | Espera",
             "| Fase | Começo | Fim | Duração | Trabalho | Espera |" in (md2 or ""))
        caso("datas 03/11/2026 14:30:05 e durações por extenso",
             "| Fase 0 — leitura do EIA | 03/11/2026 14:30:05 | 03/11/2026 15:12:40 | 42 min 35 s | 30 min 10 s | 12 min 25 s |"
             in (md2 or ""), linha(md2, "Fase 0"))
        caso("hora cheia: 1 h 02 min 05 s", "1 h 02 min 05 s" in (md2 or ""), linha(md2, "Fase 2"))
        caso("subagentes em paralelo: uma linha, com quantos e quantos ao mesmo tempo",
             "| Fase 1 — extração (23 subagentes, até 5 ao mesmo tempo) |" in (md2 or ""))
        caso("esperas embaixo: fase, começo → fim, duração e a pergunta",
             '- Fase 0 — leitura do EIA, 14:52:10 → 15:04:35 (12 min 25 s) — "12 páginas do EIA não puderam ser '
             'lidas… Continuar mesmo assim?"' in (md2 or ""))
        caso("espera sem retoma: fechada pela anotação seguinte, e a tabela marca",
             "15:20:00 → 15:20:45 (45 s) — \"Qual é o órgão?\" (fim marcado pela anotação seguinte)" in (md2 or ""))
        caso("espera aberta no fim: aviso", "AVISO — espera sem fim" in (md2 or ""))
        caso("fase do modo sem marca: aviso, sem falhar",
             "AVISO — fase sem marca: Fase 2.5" in (md2 or "") and "AVISO — fase sem marca: Fase 1.5" in (md2 or ""))
        caso("fechar grava a seção no relatório (etapa 1)",
             pp2.relatorio.exists() and "## Tempo de cada fase — etapa 1 do GERAR" in pp2.relatorio.read_text(encoding="utf-8"))

        # 3. abrir, registro aberto, --continuar da etapa 2
        pp3 = pasta_projeto.PastaProjeto(Path(td) / "abrir")
        pp3.raiz.mkdir()
        caso("sem registro aberto, anotar não grava nada", anotar(pp3, "fase", nome="X") is None
             and not pp3.tempo.exists())
        c1 = abrir(pp3, "gerar-etapa2", fase="Conversão do Word", agora=h(9, 0, 0))
        anotar(pp3, "espera", texto="PERGUNTA [comentarios]", agora=h(9, 1, 0))
        r1 = continuar_etapa(pp3, "gerar-etapa2", True, agora=h(9, 3, 0))
        caso("--continuar: a etapa 2 continua o registro com a espera aberta, e marca o fim dela",
             r1 is not None and r1.name == f"gerar-etapa2-{c1}.jsonl"
             and json.loads(r1.read_text(encoding="utf-8").splitlines()[-1])["evento"] == "retoma")
        r2 = continuar_etapa(pp3, "gerar-etapa2", False, agora=h(9, 10, 0))
        caso("sem --continuar: registro novo, e o anterior fica marcado como interrompido",
             r2 is not None and r2 != r1
             and json.loads(r1.read_text(encoding="utf-8").splitlines()[-1])["evento"] == "interrompido")
        try:
            abrir(pp3, "gerar-etapa2", agora=h(9, 10, 30))
            mesma = False
        except SystemExit:
            mesma = True
        caso("abrir duas vezes no mesmo minuto, mesmo modo: recusa (nada é sobrescrito)", mesma)
        pp4 = pasta_projeto.PastaProjeto(Path(td) / "aninhado")
        pp4.raiz.mkdir()
        abrir(pp4, "reescrever", agora=h(11, 0, 0))
        anotar(pp4, "fase", nome="Passo 1 — a análise certa", agora=h(11, 0, 5))
        abrir(pp4, "analisar", agora=h(11, 1, 0))
        anotar(pp4, "fase", nome="Leitura — conferências e lentes", agora=h(11, 2, 0))
        fechar(pp4, aberto(pp4, "analisar"), agora=h(11, 30, 0))
        anotar(pp4, "fase", nome="Passo 2 — as fichas", agora=h(11, 31, 0))
        ev_r = ler(aberto(pp4, "reescrever"))
        caso("ANALISAR dentro do REESCREVER (E10): cada um com o seu registro; depois, as marcas voltam ao REESCREVER",
             bool(ev_r) and ev_r[-1].get("nome") == "Passo 2 — as fichas"
             and not any(e["evento"] == "interrompido" for e in ev_r), str(ev_r[-2:]))
        r3 = continuar_etapa(pp3, "gerar-etapa2", False, agora=h(9, 10, 40))
        caso("etapa 2 de novo no mesmo minuto: registro com -2 no nome, a etapa não para",
             r3 is not None and r3.name == f"gerar-etapa2-{pasta_projeto.carimbo(h(9, 10, 40))}-2.jsonl", str(r3))
        c4 = abrir(pp3, "reescrever", agora=h(10, 0, 0))
        publicar(pp3, aberto(pp3), fechar(pp3, aberto(pp3), agora=h(10, 0, 9)))
        caso("REESCREVER: seção 'Tempo de cada fase — REESCREVER <carimbo>' no relatório",
             f"## Tempo de cada fase — REESCREVER {c4}" in (pp3.relatorio.read_text(encoding="utf-8")
                                                           if pp3.relatorio.exists() else ""))
    print("AUTOTESTE: TODOS PASS" if ok else "AUTOTESTE: HA FALHAS")
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("comando", nargs="?", choices=("abrir", "fase", "espera", "retoma", "fechar"))
    ap.add_argument("texto", nargs="?", help="o nome da fase (fase) ou a pergunta (espera)")
    pasta_projeto.adicionar_argumento(ap, obrigatorio=False)
    ap.add_argument("--modo", choices=MODOS)
    ap.add_argument("--fase", help="abrir: o nome da 1a fase (padrão: Abertura)")
    ap.add_argument("--subagentes", type=int)
    ap.add_argument("--simultaneos", type=int)
    ap.add_argument("--autoteste", action="store_true")
    args = ap.parse_args()
    if args.autoteste:
        return autoteste()
    if not args.comando:
        ap.error("informe o comando (abrir, fase, espera, retoma, fechar)")
    pp = pasta_projeto.abrir(args.pasta_projeto)
    if args.comando == "abrir":
        if not args.modo:
            ap.error("abrir: informe --modo")
        car = abrir(pp, args.modo, fase=args.fase)
        print(car)
        print(f"registro de tempo: {pp.relativo(pp.tempo / f'{args.modo}-{car}.jsonl')}")
        return 0
    if args.comando in ("fase", "espera") and not args.texto:
        ap.error(f"{args.comando}: informe {'o nome da fase' if args.comando == 'fase' else 'a pergunta'}")
    if args.comando == "fechar":
        reg = aberto(pp)
        if reg is None:
            print("AVISO — nenhum registro de tempo aberto nesta pasta: nada a fechar.")
            return 0
        md = fechar(pp, reg)
        print(md)
        print(f"registro fechado: {pp.relativo(reg)}")
        return 0
    campos = {"fase": {"nome": args.texto, "subagentes": args.subagentes, "simultaneos": args.simultaneos},
              "espera": {"texto": args.texto}, "retoma": {}}[args.comando]
    reg = anotar(pp, args.comando, **campos)
    if reg is None:
        print("AVISO — nenhum registro de tempo aberto nesta pasta (rode tempo.py abrir): nada anotado.")
    else:
        print(f"anotado: {args.comando}{' — ' + args.texto if args.texto else ''}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
