#!/usr/bin/env python3
"""Medicao isolada no layout do WeasyPrint, antes de montar a cartilha (design 1.3, 1.4, 2.3).

Cada elemento e medido SOZINHO, numa caixa da largura-alvo, numa passagem so (um render para
todos): a altura de um box depende so da largura e do texto, nao da posicao na pagina (design 1.3,
item 4). Mede-se com o mesmo CSS e as mesmas fontes da cartilha (o fonts.conf hermetico), dentro do
processo, pelo layout que o motor usa para paginar — nunca por estimativa.

Uso (como modulo):
    from medir_layout import medir
    caixas = medir([("id-1", "<div ...>...</div>", largura_mm), ...], css)
    -> {"id-1": {"largura_pt": ..., "altura_pt": ...}, ...}
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
FONTES_CONF = AQUI.parent / "assets" / "fontes" / "fonts.conf"
# o fontconfig le a variavel ao iniciar: ela tem de existir ANTES do primeiro import do weasyprint
os.environ.setdefault("FONTCONFIG_FILE", str(FONTES_CONF))

PT_POR_PX = 0.75


def fonts_conf_hermetico() -> bool:
    """O FONTCONFIG_FILE aponta o fonts.conf da skill? Compara o CAMINHO, nao o texto: o CLAUDE.md
    manda escrever `C:/TCC/...` (barras normais), e o Python escreve `C:\\TCC\\...`."""
    v = os.environ.get("FONTCONFIG_FILE")
    try:
        return bool(v) and Path(v).resolve() == FONTES_CONF.resolve()
    except OSError:
        return False


def _caixas(pagina_box):
    pilha = [pagina_box]
    while pilha:
        b = pilha.pop()
        yield b
        pilha.extend(getattr(b, "children", None) or [])


def medir(itens: list, css: str, largura_pagina_mm=420) -> dict:
    """Mede o border box de cada elemento com `id` dentro dos fragmentos. `itens`: (fragmento HTML,
    largura da caixa em mm). A pagina de medicao e alta o bastante para nada quebrar entre paginas.
    Devolve {id: {"largura_pt", "altura_pt"}} para todo elemento com id."""
    if not fonts_conf_hermetico():
        raise SystemExit("FONTCONFIG_FILE tem de apontar o fonts.conf hermético da skill antes de "
                         "medir (senão a medida sai com as fontes do sistema)")
    import weasyprint
    corpo = "".join(f'<div class="medida" style="width:{w}mm">{frag}</div>' for frag, w in itens)
    html = (f"<!doctype html><html lang='pt-BR'><head><meta charset='utf-8'><style>{css}\n"
            f"@page{{size:{largura_pagina_mm}mm 5000mm;margin:0}}"
            ".medida{display:block;clear:both;margin:0 0 20mm 0;overflow:visible}"
            "</style></head><body>" + corpo + "</body></html>")
    doc = weasyprint.HTML(string=html, base_url=str(AQUI)).render()
    out = {}
    for pg in doc.pages:
        for b in _caixas(pg._page_box):
            el = getattr(b, "element", None)
            if el is None:
                continue
            i = el.get("id")
            if not i or not hasattr(b, "border_width"):
                continue
            # o mesmo elemento aparece em mais de uma caixa (a do bloco e, no inline-block, a da
            # linha; na tabela, o invólucro e a tabela): vale a maior
            m = out.setdefault(i, {"largura_pt": 0.0, "altura_pt": 0.0})
            m["largura_pt"] = max(m["largura_pt"], b.border_width() * PT_POR_PX)
            m["altura_pt"] = max(m["altura_pt"], b.border_height() * PT_POR_PX)
    return out
