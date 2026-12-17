#!/usr/bin/env python3
"""Cria e confere a pasta do projeto (decisoes-arquitetura 2.9 e 2.1).

Usos:
    python preparar_pasta_projeto.py --pasta-projeto projetos/S11D
        cria a pasta e o trabalho/ (sem tocar no que ja existe).

    python preparar_pasta_projeto.py --pasta-projeto projetos/S11D --etapa1
        antes da etapa 1 do GERAR: se a pasta ja tem RIMA-rascunho.docx, versao-da-IA/gerar/
        ou um trabalho/ com conteudo (inclusive de rodada interrompida), LISTA o que seria
        substituido e sai com 3 — o orquestrador pergunta ao engenheiro. Nunca apaga.

    python preparar_pasta_projeto.py --pasta-projeto projetos/S11D --etapa1 --mover-rodada-anterior
        so depois do "sim" do engenheiro: MOVE tudo isso para
        rodadas-anteriores/<AAAA-MM-DD>-<HH>h<MM>/, dentro da pasta. Nada e apagado nem
        sobrescrito (2.1, complemento de 19/10).

    python preparar_pasta_projeto.py --pasta-projeto projetos/S11D --snapshot-revisao
        Fase 3.7: copia trabalho/rima/ para trabalho/rima-antes-revisao/. Se o destino ja
        existe, FALHA (o `cp -r` antigo copiava para DENTRO da pasta antiga, em silencio).

Saidas: 0 = pronto; 3 = ha rodada anterior (perguntar); 1 = erro.
"""
import argparse
import shutil
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
import pasta_projeto  # noqa: E402

PRECISA_PERGUNTAR = 3


def _tem_conteudo(pasta: Path) -> bool:
    return pasta.is_dir() and any(pasta.iterdir())


def rodada_anterior(pp) -> list:
    """O que a etapa 1 substituiria. Lista de (caminho, descricao)."""
    achados = []
    if pp.rascunho_docx.exists():
        achados.append((pp.rascunho_docx, "o Word que o engenheiro edita (RIMA-rascunho.docx)"))
    gerar = pp.versao_ia / "gerar"
    if gerar.exists():
        achados.append((gerar, "a cópia intocada da versão da IA (versao-da-IA/gerar/)"))
    if _tem_conteudo(pp.trabalho):
        so_tmp = all(p.name == "tmp" for p in pp.trabalho.iterdir())
        if not so_tmp:
            achados.append((pp.trabalho, "o estado da execução anterior (trabalho/)"
                            + ("" if achados else " — rodada interrompida, sem .docx nem versao-da-IA/")))
    return achados


def mover(pp, achados) -> Path:
    destino = pp.rodadas_anteriores / pasta_projeto.carimbo()
    if destino.exists():
        raise SystemExit(f"já existe {destino}: espere um minuto e rode de novo "
                         "(nada é sobrescrito)")
    for origem, _ in achados:
        alvo = destino / origem.relative_to(pp.raiz)
        alvo.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(origem), str(alvo))     # rename no mesmo disco; somente-leitura preservado
    return destino


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    pasta_projeto.adicionar_argumento(ap)
    ap.add_argument("--etapa1", action="store_true",
                    help="confere se a pasta tem rodada anterior antes da etapa 1 do GERAR")
    ap.add_argument("--mover-rodada-anterior", action="store_true",
                    help="com --etapa1, depois do 'sim': move a rodada anterior")
    ap.add_argument("--snapshot-revisao", action="store_true",
                    help="Fase 3.7: copia trabalho/rima para trabalho/rima-antes-revisao")
    args = ap.parse_args()

    pp = pasta_projeto.abrir(args.pasta_projeto, precisa_existir=False)

    if args.snapshot_revisao:
        if not pp.rima.is_dir():
            raise SystemExit(f"não há seções em {pp.rima}")
        if pp.rima_antes_revisao.exists():
            raise SystemExit(f"FALHOU: {pp.rima_antes_revisao} já existe. A cópia não é feita "
                             "por cima nem para dentro dela; confira de que revisão ela é.")
        shutil.copytree(pp.rima, pp.rima_antes_revisao)
        print(f"OK cópia antes da revisão: {pp.relativo(pp.rima_antes_revisao)}")
        return 0

    if args.etapa1:
        achados = rodada_anterior(pp)
        if achados and not args.mover_rodada_anterior:
            print("A pasta do projeto já tem uma rodada anterior. Rodar a etapa 1 de novo "
                  "substituiria:")
            for caminho, desc in achados:
                print(f"  — {pp.relativo(caminho)}: {desc}")
            print("Se o engenheiro concordar, tudo isso vai para rodadas-anteriores/"
                  "<data-hora>/ (nada é apagado). Rode de novo com --mover-rodada-anterior.")
            return PRECISA_PERGUNTAR
        if achados:
            destino = mover(pp, achados)
            print(f"OK rodada anterior movida para {pp.relativo(destino)}/:")
            for caminho, _ in achados:
                print(f"  — {pp.relativo(destino / caminho.relative_to(pp.raiz))}")

    for d in (pp.raiz, pp.trabalho, pp.tmp):
        d.mkdir(parents=True, exist_ok=True)
    print(f"OK pasta do projeto: {pp.raiz}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
