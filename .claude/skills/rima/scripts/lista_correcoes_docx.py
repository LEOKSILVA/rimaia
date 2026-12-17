#!/usr/bin/env python3
"""REESCREVER, RIMA de terceiros: a lista de correcoes `correcoes-do-rima.docx` (decisao 12.1,
complemento de 08/10, c; 11.6 e 9.2).

A consultoria que fez o RIMA aplica as correcoes no arquivo dela; o visual continua o dela.
  - no topo: o resumo com o numero de correcoes por severidade (11.5);
  - uma linha por correcao, EM ORDEM DE PAGINA do RIMA (na ordem das partes), com os campos
    No | Pagina do RIMA | Tipo | Trecho original | Trecho reescrito | Fonte no EIA | Motivo;
    no tipo "acrescentar", o trecho original e aquele DEPOIS DO QUAL o texto novo entra;
  - parte final "Achados não corrigidos" (trecho, pagina, motivo): a lacuna declarada pelo
    proprio RIMA, o trecho nao encontrado, o que a auditoria nao aprovou — nunca some.
So entram correcoes ja auditadas e revisadas (o modo REESCREVER garante a ordem das fases).

Grava <pasta>/correcoes-do-rima.docx (substitui a da passagem anterior, cuja copia intocada
fica em versao-da-IA/reescrever-N/). Depois: guardar_versao_ia.py --reescrever.

Uso:
    python lista_correcoes_docx.py --pasta-projeto projetos/<caso> --carimbo <da passagem>
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402
import preparar_reescrita as pr  # noqa: E402

CAMPOS = ["Nº", "Página do RIMA", "Tipo", "Trecho original", "Trecho reescrito", "Fonte no EIA", "Motivo"]


def gravar(pp, carimbo: str) -> Path:
    from docx import Document
    d = pr.dir_passagem(pp, carimbo)
    c = pr.carregar(pp, d)
    if c["dados"]["rima"] != "terceiros":
        raise SystemExit("este RIMA é da skill: as correções vão como alterações propostas no "
                         ".docx (escrever_alteracoes_docx.py)")
    corr, nao = c["correcoes"], c["nao_corrigidos"]
    doc = Document()
    doc.add_heading("Correções do RIMA", level=1)
    ident = pasta_projeto.identificacao_skill()
    if ident["aviso"]:
        print(ident["aviso"])
    doc.add_paragraph(f"RIMA: {c['dados']['nome']}. Análise de origem: {c['dados']['analise']}. "
                      f"Versão da skill: {ident['versao']} (impressão digital da skill {ident['impressao']}).")
    sev = pr.contagem_por_severidade(corr)
    doc.add_paragraph(f"{len(corr)} correções — grave: {sev['grave']}; moderado: {sev['moderado']}; "
                      f"leve: {sev['leve']}. {len(nao)} achados não corrigidos (no fim).")
    doc.add_paragraph("Cada trecho reescrito foi auditado contra o EIA antes de entrar nesta lista. "
                      "As linhas estão em ordem de página do RIMA: aplique de cima para baixo. No tipo "
                      "\"acrescentar\", o trecho original é aquele depois do qual o texto novo entra.")
    t = doc.add_table(rows=1, cols=len(CAMPOS))
    t.style = "Table Grid"
    for i, nome in enumerate(CAMPOS):
        t.rows[0].cells[i].text = nome
    for k, x in enumerate(corr, start=1):
        cel = t.add_row().cells
        valores = [str(k), pr.local(x), x["tipo"], x["trecho_original"], x["reescrito"],
                   x["fontes"], pr.motivo_achado(x["achado"])]
        for i, v in enumerate(valores):
            cel[i].text = v
    doc.add_heading("Achados não corrigidos", level=2)
    if not nao:
        doc.add_paragraph("Nenhum.")
    else:
        t2 = doc.add_table(rows=1, cols=4)
        t2.style = "Table Grid"
        for i, nome in enumerate(["Achado", "Trecho", "Página do RIMA", "Motivo"]):
            t2.rows[0].cells[i].text = nome
        for x in nao:
            a = x["achado"]
            tr = x.get("trecho") or ((a.get("trechos_rima") or [{}])[0].get("texto")
                                      or a.get("busca_documentada") or "—")
            cel = t2.add_row().cells
            for i, v in enumerate([pr.motivo_achado(a), tr, pr.local(x), x["motivo"]]):
                cel[i].text = v
    saida = pp.raiz / "correcoes-do-rima.docx"
    doc.save(saida)
    print(f"OK lista de correções: {pp.relativo(saida)} — {len(corr)} correções; {len(nao)} não corrigidos")
    return saida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap)
    ap.add_argument("--carimbo", required=True)
    args = ap.parse_args()
    gravar(pasta_projeto.abrir(args.pasta_projeto), args.carimbo)
    return 0


if __name__ == "__main__":
    sys.exit(main())
