#!/usr/bin/env python3
"""Fase 0 do fluxo EIA->RIMA: pre-processamento deterministico.

Fatia o(s) PDF(s) do EIA por capitulo e extrai o texto com marcadores de pagina
[[p. N]], detecta paginas essencialmente visuais e gera trabalho/manifesto.json
com o mapa completo do documento.

Segmentacao (nesta ordem de preferencia):
  0. faixas_manuais    — faixas de capitulo dadas pelo usuario via --faixas (JSON);
                         prioridade maxima, para PDFs em que bookmarks e heuristica
                         falham (o escape que os alertas de segmentacao pedem);
  1. bookmarks         — sumario/TOC do PDF (nivel 1);
  2. heuristica_titulos — quando nao ha bookmarks: deteccao de titulos por tamanho
                          de fonte (>= 1,3x a mediana do corpo) no primeiro terco
                          da pagina, casando numeracao "N." ou palavras-chave de EIA;
  3. blocos_fixos      — ultimo recurso: blocos fixos de N paginas (com alerta).

Tambem detecta blocos de paginas DUPLICADOS (ex.: um volume que repete um trecho):
gera alerta_duplicata no manifesto. A flag --excluir-duplicatas remove a segunda
ocorrencia de cada bloco, registrando a exclusao.

Prestacao de contas (decisao 2.7): para cada PDF lido, o manifesto registra
`paginas_escritas` (as que viraram capitulo) e `paginas_excluidas` (cada faixa com o motivo
escrito: duplicata, ou exclusao dada pelo usuario nas faixas). Pagina que nao virou capitulo
e nao tem motivo aparece em `paginas_excluidas` com motivo vazio — o
`prestar_contas_fase0.py conferir` faz a geracao falhar por ela.

Uso (etapa 1 do GERAR: o plano vem do prestar_contas_fase0.py):
    python preprocessar.py --plano-fase0 --pasta-projeto projetos/<caso> [--excluir-duplicatas]
Uso direto (ex.: o RIMA no ANALISAR):
    python preprocessar.py arquivo.pdf [outro.pdf ...] --pasta-projeto projetos/<caso>
        [--rotulos "..."] [--destino trabalho/analisar/<nome>]

Grava em <pasta>/trabalho/capitulos/ e <pasta>/trabalho/manifesto.json (decisao 2.9).

Projetado para PDFs grandes: processa pagina a pagina, guarda apenas texto (nao
rasteriza nada aqui).
"""

import argparse
import hashlib
import json
import re
import statistics
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

try:
    import fitz  # PyMuPDF
except ImportError:
    sys.exit("PyMuPDF nao instalado. Rode: pip install pymupdf")

# Limiares (ajustaveis por flag)
CHARS_PAGINA_VISUAL = 150   # abaixo disso, pagina e considerada visual
CHARS_PAGINA_VAZIA = 20     # abaixo disso, pagina sem camada de texto
FRACAO_ALERTA_ESCANEADO = 0.60
PAGINAS_POR_BLOCO_FALLBACK = 40
TOKENS_POR_CHAR = 1 / 3.4   # aproximacao para portugues tecnico

# Heuristica de titulos
FATOR_FONTE_TITULO = 1.3            # titulo tem fonte >= 1,3x a mediana do corpo
MIN_CAPS_HEURISTICA = 3            # menos que isso -> heuristica invalida
MAX_CAPS_HEURISTICA = 60          # mais que isso -> heuristica invalida
PADRAO_TITULO_NUM = re.compile(r'^\s*\d{1,2}[\.\)]?\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ]')
PALAVRAS_TITULO = ("DIAGNOSTICO", "IMPACTO", "MEDIDAS", "PROGRAMAS", "PROGNOSTICO",
                   "CARACTERIZACAO", "ALTERNATIVA", "CONCLUS")

# Deteccao de duplicatas
MIN_PAGINAS_DUPLICATA = 5          # janela minima de paginas repetidas


def slugify(texto: str, max_len: int = 60) -> str:
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    texto = re.sub(r"[^a-zA-Z0-9]+", "-", texto).strip("-").lower()
    return texto[:max_len] or "sem-titulo"


def _sem_acento_maiusc(s: str) -> str:
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return s.upper()


# ---------------------------------------------------------------- segmentacao

def capitulos_do_sumario(doc) -> list:
    """Extrai capitulos dos bookmarks de nivel 1. Retorna [(titulo, pag_inicio_0based)]."""
    toc = doc.get_toc(simple=True)  # [[nivel, titulo, pagina_1based], ...]
    nivel1 = [(t.strip(), max(p - 1, 0)) for nivel, t, p in toc if nivel == 1 and p > 0]
    vistos, resultado = set(), []
    for titulo, pag in sorted(nivel1, key=lambda x: x[1]):
        if pag not in vistos:
            vistos.add(pag)
            resultado.append((titulo, pag))
    return resultado


def mediana_fonte_corpo(doc, amostra: int = 50) -> float:
    """Mediana do tamanho de fonte dos spans com texto, amostrando ~amostra paginas."""
    tamanhos = []
    passo = max(1, doc.page_count // max(amostra, 1))
    for p in range(0, doc.page_count, passo):
        d = doc.load_page(p).get_text("dict")
        for bloco in d.get("blocks", []):
            for linha in bloco.get("lines", []):
                for span in linha.get("spans", []):
                    if span["text"].strip():
                        tamanhos.append(round(span["size"], 1))
    return statistics.median(tamanhos) if tamanhos else 10.0


def titulos_heuristica(doc, mediana: float) -> list:
    """Detecta titulos por fonte grande no primeiro terco da pagina.
    Retorna [(titulo, pag_0based)]."""
    marcos, ultima_pag = [], -1
    limite = FATOR_FONTE_TITULO * mediana
    for p in range(doc.page_count):
        page = doc.load_page(p)
        altura = page.rect.height or 1
        d = page.get_text("dict")
        achou = None
        for bloco in d.get("blocks", []):
            for linha in bloco.get("lines", []):
                spans = linha.get("spans", [])
                if not spans:
                    continue
                y = linha["bbox"][1]
                if y > altura / 3:            # somente primeiro terco
                    continue
                txt = "".join(s["text"] for s in spans).strip()
                if not txt or len(txt) > 90:
                    continue
                tam = max(s["size"] for s in spans)
                if tam < limite:
                    continue
                up = _sem_acento_maiusc(txt)
                if PADRAO_TITULO_NUM.match(txt) or any(k in up for k in PALAVRAS_TITULO):
                    achou = txt
                    break
            if achou:
                break
        if achou and p != ultima_pag:
            marcos.append((achou, p))
            ultima_pag = p
    return marcos


def capitulos_fallback(n_paginas: int) -> list:
    """Sem sumario nem heuristica: blocos fixos de paginas."""
    return [
        (f"Bloco paginas {i + 1}-{min(i + PAGINAS_POR_BLOCO_FALLBACK, n_paginas)}", i)
        for i in range(0, n_paginas, PAGINAS_POR_BLOCO_FALLBACK)
    ]


# ---------------------------------------------------------------- duplicatas

def _hash_pagina(texto: str, i: int) -> str:
    """sha1 do texto normalizado; paginas esparsas recebem hash unico (nunca casam)."""
    norm = re.sub(r"\s+", " ", texto).strip().lower()
    if len(norm) < CHARS_PAGINA_VISUAL:
        return f"__sparse_{i}"
    return hashlib.sha1(norm.encode("utf-8")).hexdigest()


def detectar_duplicatas(hashes: list, min_run: int = MIN_PAGINAS_DUPLICATA) -> list:
    """Encontra janelas >= min_run de paginas consecutivas repetidas na mesma ordem.
    Retorna [{'primeira':[a,b], 'segunda':[c,d]}] em indices 0-based."""
    n = len(hashes)
    pos = defaultdict(list)
    for idx, h in enumerate(hashes):
        pos[h].append(idx)
    coberto = [False] * n
    blocos, i = [], 0
    while i < n:
        if coberto[i] or hashes[i].startswith("__sparse_"):
            i += 1
            continue
        melhor = None
        for j in pos[hashes[i]]:
            if j <= i:
                continue
            L = 0
            while (i + L < j and j + L < n and hashes[i + L] == hashes[j + L]
                   and not coberto[j + L]):
                L += 1
            if L >= min_run and (melhor is None or L > melhor[1]):
                melhor = (j, L)
        if melhor:
            j, L = melhor
            blocos.append({"primeira": [i, i + L - 1], "segunda": [j, j + L - 1]})
            for k in range(j, j + L):
                coberto[k] = True
            i += L
        else:
            i += 1
    return blocos


# ---------------------------------------------------------------- volume

def limites_de_faixas(faixas_vol, n):
    """Converte faixas manuais [{titulo, ini, fim}] (1-based, inclusive) em
    limites [(titulo, ini_0based, fim_0based)], clampando ao intervalo do PDF.
    Paginas fora de qualquer faixa nao sao extraidas (ex.: bloco duplicado omitido).
    Entradas {"excluir": true, ini, fim, motivo} nao viram capitulo: dao o motivo."""
    limites = []
    for f in faixas_vol:
        if f.get("excluir"):
            continue
        ini = max(0, int(f["ini"]) - 1)
        fim = min(n - 1, int(f["fim"]) - 1)
        if fim >= ini:
            limites.append((f.get("titulo") or f"Bloco paginas {ini + 1}-{fim + 1}", ini, fim))
    return limites


def _faixas_1based(paginas0):
    """Indices 0-based -> [[ini, fim]] 1-based."""
    out = []
    for p in sorted(paginas0):
        if out and p + 1 == out[-1][1] + 1:
            out[-1][1] = p + 1
        else:
            out.append([p + 1, p + 1])
    return out


def processar_volume(caminho: Path, prefixo_pag: str, rotulo_vol: str, dir_capitulos: Path,
                     idx_global: int, excluir_dup: bool, faixas_vol=None,
                     arquivo_rel=None) -> tuple:
    """Processa um PDF. Retorna (capitulos, estat, idx_global, alertas_volume)."""
    doc = fitz.open(caminho)
    if doc.needs_pass:
        doc.close()
        raise ValueError("PDF protegido por senha (descriptografar antes do processamento)")
    n = doc.page_count
    textos = [doc.load_page(p).get_text("text").strip() for p in range(n)]

    # --- segmentacao (faixas manuais > bookmarks > heuristica > blocos fixos) ---
    if faixas_vol:
        # faixas explicitas do usuario: maxima prioridade, fim explicito por capitulo.
        limites = limites_de_faixas(faixas_vol, n)
        segmentacao = "faixas_manuais"
    else:
        marcos = capitulos_do_sumario(doc)
        if marcos:
            segmentacao = "bookmarks"
        else:
            med = mediana_fonte_corpo(doc)
            heur = titulos_heuristica(doc, med)
            if MIN_CAPS_HEURISTICA <= len(heur) <= MAX_CAPS_HEURISTICA:
                marcos, segmentacao = heur, "heuristica_titulos"
            else:
                marcos, segmentacao = capitulos_fallback(n), "blocos_fixos"

        # limites: fim de cada capitulo = inicio do proximo - 1
        limites = [
            (titulo, ini, (marcos[i + 1][1] - 1) if i + 1 < len(marcos) else n - 1)
            for i, (titulo, ini) in enumerate(marcos)
        ]
        if limites and limites[0][1] > 0:
            limites.insert(0, ("Preambulo (capa, sumario)", 0, limites[0][1] - 1))

    # --- duplicatas ---
    hashes = [_hash_pagina(textos[p], p) for p in range(n)]
    dup_blocos = detectar_duplicatas(hashes)
    excluidas = set()
    if excluir_dup:
        for b in dup_blocos:
            excluidas.update(range(b["segunda"][0], b["segunda"][1] + 1))

    alertas_volume = []
    for b in dup_blocos:
        pa, pb = b["primeira"]
        sa, sb = b["segunda"]
        alertas_volume.append({
            "tipo": "alerta_duplicata",
            "volume": caminho.name,
            "primeira_faixa": f"{prefixo_pag}{pa + 1}-{prefixo_pag}{pb + 1}",
            "segunda_faixa": f"{prefixo_pag}{sa + 1}-{prefixo_pag}{sb + 1}",
            "n_paginas": pb - pa + 1,
            "excluida": excluir_dup,
            "mensagem": (f"Bloco de {pb - pa + 1} paginas repetido: "
                         f"{prefixo_pag}{pa + 1}-{prefixo_pag}{pb + 1} == "
                         f"{prefixo_pag}{sa + 1}-{prefixo_pag}{sb + 1}. "
                         + ("Segunda ocorrencia EXCLUIDA (--excluir-duplicatas)."
                            if excluir_dup else
                            "Confirme com o usuario e reprocesse com --excluir-duplicatas.")),
        })

    # --- motivos de exclusao (2.7): duplicata ou faixa excluida pelo usuario ---
    rot_leg = rotulo_vol or caminho.name
    motivo_de = {}
    for b in dup_blocos:
        pa, pb = b["primeira"]
        for k in range(b["segunda"][0], b["segunda"][1] + 1):
            motivo_de[k] = f"duplicata de {rot_leg} pp. {pa + 1}–{pb + 1}"
    for f in (faixas_vol or []):
        if f.get("excluir"):
            for k in range(max(0, int(f["ini"]) - 1), min(n - 1, int(f["fim"]) - 1) + 1):
                motivo_de[k] = str(f.get("motivo", "")).strip()

    # --- escreve capitulos ---
    capitulos, paginas_vazias_total = [], 0
    todas_escritas = set()
    for titulo, ini, fim in limites:
        partes, chars_cap, visuais, vazias, escritas = [], 0, [], 0, []
        for p in range(ini, fim + 1):
            if p in excluidas:
                continue
            texto = textos[p]
            rotulo = f"{prefixo_pag}{p + 1}"
            partes.append(f"[[p. {rotulo}]]\n{texto}\n")
            escritas.append(p)
            chars_cap += len(texto)
            if len(texto) < CHARS_PAGINA_VAZIA:
                vazias += 1
            if len(texto) < CHARS_PAGINA_VISUAL:
                visuais.append(rotulo)
        if not escritas:
            continue  # capitulo inteiro caiu em bloco duplicado excluido
        todas_escritas.update(escritas)
        paginas_vazias_total += vazias
        idx_global += 1
        arquivo = dir_capitulos / f"{idx_global:02d}-{slugify(titulo)}.txt"
        arquivo.write_text("".join(partes), encoding="utf-8")
        capitulos.append({
            "indice": idx_global,
            "titulo": titulo,
            "volume": caminho.name,
            "segmentacao": segmentacao,
            "pagina_inicio": f"{prefixo_pag}{escritas[0] + 1}",
            "pagina_fim": f"{prefixo_pag}{escritas[-1] + 1}",
            "n_paginas": len(escritas),
            "arquivo_texto": arquivo.as_posix(),
            "chars": chars_cap,
            "tokens_estimados": int(chars_cap * TOKENS_POR_CHAR),
            "paginas_visuais": visuais,
        })

    nao_escritas = sorted(set(range(n)) - todas_escritas)
    excl = []
    for p in nao_escritas:
        mot = motivo_de.get(p, "")
        if excl and excl[-1]["ate"] == p and excl[-1]["motivo"] == mot:
            excl[-1]["ate"] = p + 1
        else:
            excl.append({"de": p + 1, "ate": p + 1, "motivo": mot})
    estat = {
        "volume": caminho.name,
        "arquivo": arquivo_rel or caminho.name,
        "rotulo": rotulo_vol,
        "paginas_escritas": _faixas_1based(todas_escritas),
        "paginas_excluidas": excl,
        "n_paginas": n,
        "segmentacao": segmentacao,
        "sem_sumario": segmentacao != "bookmarks",
        "n_paginas_excluidas": len(excluidas),
        "fracao_paginas_sem_texto": round(paginas_vazias_total / max(n, 1), 3),
    }
    doc.close()
    return capitulos, estat, idx_global, alertas_volume


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdfs", nargs="*", help="PDF(s), na ordem dos volumes (sem --plano-fase0)")
    ap.add_argument("--plano-fase0", action="store_true",
                    help="le trabalho/fase0-leitura.json (prestar_contas_fase0.py plano): "
                         "arquivos, rotulos e faixas definidos na Fase 0")
    ap.add_argument("--destino", default="",
                    help="subpasta da pasta do projeto para a saida (padrao: trabalho/); "
                         "ex.: trabalho/analisar/<nome> para o RIMA no ANALISAR")
    pasta_projeto.adicionar_argumento(ap)
    ap.add_argument("--excluir-duplicatas", action="store_true",
                    help="remove a segunda ocorrencia de cada bloco duplicado detectado")
    ap.add_argument("--rotulos", default="",
                    help="rotulos legiveis por volume, na ordem dos PDFs, separados por virgula "
                         "(ex.: 'Vol I-A,Vol II-A'). Aparecem nos marcadores [[p. <rotulo>:N]] e "
                         "nas citacoes. Sem isso: V1:,V2:... (multi-volume) ou sem prefixo (unico).")
    ap.add_argument("--faixas", default="",
                    help="JSON de faixas manuais de capitulo por volume, para quando nao ha "
                         "bookmarks e a heuristica de titulos falha (o que os alertas pedem). "
                         'Formato: {"<arquivo.pdf>": [{"titulo": "...", "ini": <1based>, '
                         '"fim": <1based>}, ...]}. Prioridade maxima; paginas fora de qualquer '
                         "faixa nao sao extraidas (util para omitir bloco duplicado).")
    args = ap.parse_args()

    pp = pasta_projeto.abrir(args.pasta_projeto)
    dir_saida = pp.dentro(args.destino) if args.destino else pp.trabalho
    dir_capitulos = dir_saida / "capitulos"
    dir_capitulos.mkdir(parents=True, exist_ok=True)

    faixas_map = {}
    if args.faixas:
        fp = Path(args.faixas)
        if not fp.exists():
            sys.exit(f"Arquivo de faixas nao encontrado: {fp}")
        faixas_map = json.loads(fp.read_text(encoding="utf-8"))

    # entradas: (caminho, rotulo, arquivo_rel, faixas)
    entradas, administrativos = [], []
    if args.plano_fase0:
        plano_p = pp.trabalho / "fase0-leitura.json"
        if not plano_p.exists():
            sys.exit("falta trabalho/fase0-leitura.json — rode prestar_contas_fase0.py plano")
        plano = json.loads(plano_p.read_text(encoding="utf-8"))
        entradas = [(Path(e["caminho"]), e["rotulo"], e["arquivo"],
                     e.get("faixas") or faixas_map.get(e["arquivo"])) for e in plano["ler"]]
        administrativos = [(Path(e["caminho"]), e["rotulo"], e["arquivo"], None)
                           for e in plano.get("administrativos", [])]
    else:
        if not args.pdfs:
            ap.error("informe os PDFs ou use --plano-fase0")
        multiplos = len(args.pdfs) > 1
        rotulos_cli = [r.strip() for r in args.rotulos.split(",") if r.strip()]
        for i, caminho in enumerate(args.pdfs, start=1):
            p = Path(caminho)
            if rotulos_cli and i - 1 < len(rotulos_cli):
                rotulo = rotulos_cli[i - 1]
            elif multiplos:
                rotulo = f"V{i}"
            else:
                rotulo = ""
            entradas.append((p, rotulo, p.name, faixas_map.get(p.name)))

    todos_caps, estats, alertas = [], [], []
    idx = 0
    for p, rotulo, rel, faixas_vol in entradas:
        if not p.exists():
            sys.exit(f"Arquivo nao encontrado: {p}")
        prefixo = f"{rotulo}:" if rotulo else ""
        try:
            caps, estat, idx, alertas_vol = processar_volume(
                p, prefixo, rotulo, dir_capitulos, idx, args.excluir_duplicatas,
                faixas_vol, rel)
        except Exception as e:
            alertas.append({
                "tipo": "alerta_erro_volume",
                "volume": p.name,
                "mensagem": f"Falha ao abrir/processar {p.name}: {e}. Volume PULADO — "
                            "confira se o PDF esta corrompido ou protegido por senha.",
            })
            continue
        todos_caps.extend(caps)
        estats.append(estat)
        alertas.extend(alertas_vol)
        if estat["segmentacao"] == "heuristica_titulos":
            alertas.append({
                "tipo": "alerta_heuristica",
                "volume": p.name,
                "mensagem": "PDF sem bookmarks; capitulos detectados por HEURISTICA de "
                            "titulos (fonte grande). Confira as faixas de pagina no "
                            "manifesto; se estiverem erradas, indique as faixas dos "
                            "capitulos manualmente.",
            })
        elif estat["segmentacao"] == "blocos_fixos":
            alertas.append({
                "tipo": "alerta_sem_sumario",
                "volume": p.name,
                "mensagem": "PDF sem bookmarks e sem titulos detectaveis; dividido em "
                            f"blocos fixos de {PAGINAS_POR_BLOCO_FALLBACK} paginas. A "
                            "extracao melhora se o usuario indicar as faixas dos capitulos.",
            })
        if estat["fracao_paginas_sem_texto"] >= FRACAO_ALERTA_ESCANEADO:
            alertas.append({
                "tipo": "alerta_escaneado",
                "volume": p.name,
                "mensagem": f"{estat['fracao_paginas_sem_texto']:.0%} das paginas sem "
                            "camada de texto. Provavel PDF escaneado: requer OCR (ex.: "
                            "ocrmypdf) ANTES do processamento. NAO prosseguir sem "
                            "confirmacao do usuario.",
            })

    # documentos administrativos: so para a pagina de identificacao (2.6, complemento de 19/10)
    caps_ident = []
    if administrativos:
        dir_adm = dir_capitulos / "administrativos"
        dir_adm.mkdir(parents=True, exist_ok=True)
        j = 0
        for p, rotulo, rel, _ in administrativos:
            try:
                c, _e, j, _a = processar_volume(p, f"{rotulo}:", rotulo, dir_adm, j, False,
                                                [{"titulo": rotulo, "ini": 1, "fim": 10 ** 6}], rel)
                caps_ident.extend(c)
            except Exception as e:  # noqa: BLE001
                alertas.append({"tipo": "alerta_erro_volume", "volume": p.name,
                                "mensagem": f"Falha ao abrir {p.name}: {e}"})

    manifesto = {
        "volumes": estats,
        "capitulos": todos_caps,
        "capitulos_identificacao": caps_ident,
        "totais": {
            "n_capitulos": len(todos_caps),
            "n_paginas": sum(e["n_paginas"] for e in estats),
            "tokens_estimados_texto": sum(c["tokens_estimados"] for c in todos_caps),
            "n_paginas_visuais": sum(len(c["paginas_visuais"]) for c in todos_caps),
        },
        "alertas": alertas,
    }
    caminho_manifesto = dir_saida / "manifesto.json"
    caminho_manifesto.write_text(
        json.dumps(manifesto, ensure_ascii=False, indent=2), encoding="utf-8", newline="\n")

    t = manifesto["totais"]
    print(f"OK  manifesto: {caminho_manifesto}")
    print(f"    {t['n_capitulos']} capitulos | {t['n_paginas']} paginas | "
          f"~{t['tokens_estimados_texto']:,} tokens de texto | "
          f"{t['n_paginas_visuais']} paginas visuais")
    for e in estats:
        print(f"    {e['volume']}: segmentacao={e['segmentacao']}"
              + (f", {e['n_paginas_excluidas']} paginas excluidas" if e['n_paginas_excluidas'] else ""))
    for a in alertas:
        print(f"ATENCAO [{a['tipo']}] {a.get('volume','')}: {a['mensagem']}")


if __name__ == "__main__":
    main()
