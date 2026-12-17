# Modo REESCREVER — corrige um RIMA a partir da análise do ANALISAR

Recebe o EIA, um RIMA e a **análise do ANALISAR sobre aquele mesmo RIMA** e corrige **só os
trechos dos achados**. O que o REESCREVER escreve passa pela **auditoria completa**, como todo
texto da IA; o que entrou e não foi mexido já foi conferido antes, pelo ANALISAR (decisão 12.1).
Vale igual para RIMA de terceiros, RIMA gerado pela skill e RIMA da skill editado pelo
engenheiro; muda só a entrega:

| RIMA | Entrega |
|---|---|
| de terceiros (PDF) | **`correcoes-do-rima.docx`**: a lista de correções que a consultoria aplica no arquivo dela |
| da skill (`.docx` com a identificação) | as correções como **alterações propostas do Word** no próprio `RIMA-rascunho.docx`, mais `achados-nao-corrigidos-<carimbo>.md` |

Todo estado vive na **pasta do projeto** `projetos/<caso>/` (decisão 2.9): todo comando recebe
`--pasta-projeto projetos/<caso>`; os PDFs ficam onde estão e são só lidos. Caminhos de script:
`.claude/skills/rima/scripts/`.

## Entrada e abertura (decisões 12.1, 11.6, 2.2)

1. **Sem a análise:** não pare — rode o ANALISAR primeiro (`modos/analisar.md`) sobre este RIMA,
   na mesma pasta do projeto, e volte. **Lista de correções feita à mão:** diga, palavra por
   palavra, **"A lista de correções recebida não será usada: ela não tem o formato que a skill
   consegue conferir. Vou rodar o ANALISAR sobre este RIMA."** — e rode. Sem o EIA, **pare**
   (11.1). RIMA da skill com alterações propostas pendentes (de uma passagem anterior): o ANALISAR
   recusa (11.11) até o engenheiro aceitá-las ou rejeitá-las no Word.
2. **Pasta do projeto:** a da análise. RIMA da skill em `.docx`: confirme com
   `ler_identificacao.py <arquivo.docx>` e proponha a pasta que a identificação indica.
3. **Nome do RIMA:** o mesmo da análise (`analise-<nome>-…`). **Relógio e carimbo desta passagem**
   (decisão 2.12), logo depois da pasta: o `tempo.py` abre o registro de tempo e imprime, na
   primeira linha, o carimbo (`AAAA-MM-DD-HHhMM`):
   ```bash
   python .claude/skills/rima/scripts/tempo.py abrir --modo reescrever --pasta-projeto projetos/<caso>
   ```
   **Tempo de cada fase:** você nunca escreve uma hora. Abaixo, `tempo.py <comando>` abrevia
   `python .claude/skills/rima/scripts/tempo.py <comando> --pasta-projeto projetos/<caso>`. Cada passo
   começa com a linha `tempo.py fase "…"` indicada nele. Toda pergunta ao usuário: `tempo.py espera
   "<a pergunta>"` logo antes (o script que para com saída 3 já anota); depois da resposta, antes de
   tudo, `tempo.py retoma`. Na Saída, `tempo.py fechar`.
4. **Anuncie a leitura** (ex.: "Recebi o EIA, o RIMA oficial em 8 PDFs e a análise de
   03/11/2026, 14h30. Vou rodar o REESCREVER na pasta projetos/S11D/.").

## Passo 1 — A análise certa, pela impressão digital, e a pasta da passagem

`tempo.py fase "Passo 1 — a análise certa e a pasta da passagem"`

```bash
python .claude/skills/rima/scripts/preparar_reescrita.py --pasta-projeto projetos/<caso> --nome <nome> --carimbo <carimbo> (--rima "<parte 1>.pdf" … | --docx <RIMA-rascunho.docx>)
```

O script recalcula o SHA-256 do RIMA recebido (os PDFs; no RIMA da skill, o `.docx`) e usa a
**análise mais recente cuja impressão digital bate** com a do cabeçalho.
- Saída **2**: não há análise deste RIMA → rode o ANALISAR (item 1 acima).
- Saída **3** (o script já anotou o começo da espera; depois da resposta, `tempo.py retoma`):
  **pare e faça a pergunta impressa**, palavra por palavra: **"Este RIMA mudou
  depois da análise de <data>, <hora>. Rodar o ANALISAR de novo?"** Só siga com uma análise cuja
  impressão digital bate.
- Saída **0**: grava `trabalho/reescrever-<carimbo>/achados.json` — os achados a corrigir,
  numerados (os descartados pela conferência não entram), os que **não se tocam** (o achado da
  **lacuna declarada pelo próprio RIMA** vai direto para "Achados não corrigidos", com o motivo
  da linha de onde se resolve — o RIMA não pode suprir uma avaliação que o EIA não fez; 9.2) e os
  capítulos do EIA que os achados a corrigir citam.

## Passo 2 — As fichas (Fases 0, 1 e 1.5)

`tempo.py fase "Passo 2 — as fichas"` (com `--subagentes <quantos> --simultaneos 5` quando a Fase 1
roda)

- **RIMA da skill:** as fichas do GERAR (`trabalho/fichas/`) já existem; use-as.
- **RIMA de terceiros:** a Fase 0 do EIA já foi feita pelo ANALISAR na mesma pasta. Rode a
  **Fase 1** (`extrator-capitulo`, como em `modos/gerar.md`) **só nos capítulos de
  `capitulos_citados`** do `achados.json` — sem fichas do EIA inteiro.
- **Fase 1.5**, como no GERAR (`coletar_visuais.py` → `rasterizar.py` → extrator em modo de
  atualização → `--registrar-dados`), com o registro obrigatório.

## Passo 3 — Redação: só o trecho de cada achado

`tempo.py fase "Passo 3 — redação" --subagentes <nº de achados a corrigir> --simultaneos 5`

Para cada achado de `a_corrigir`, invoque o `redator-rima` em **modo reescrita** (em paralelo, até
5 simultâneos), passando: o achado inteiro, o número `N`, a pasta da passagem, o diretório das
fichas, o texto do RIMA analisado (`trabalho/analisar/<nome>-<carimbo da análise>/capitulos/`,
indicado em `achados.json`, campo `dir_analise`), os requisitos (`estrutura-rima.md`,
`linguagem-acessivel.md`, `CONVENCOES.md`, o arquivo do órgão) e a lista `itens_nao_lidos_92`.
Ele grava `trechos/NN.json` (tipo — substituir, acrescentar ou remover —, trecho original
copiado literalmente, página e parte) e `trechos/NN.md` (só o texto reescrito), ou só
`NN.json` com `{"nao_corrigido": "<motivo>"}` quando não dá para corrigir com base nas fichas.
Confira que há um `NN.json` por achado.

## Passo 4 — Auditoria e correção (Fases 3 e 3.5), até 2 ciclos

`tempo.py fase "Passo 4 — auditoria e correção"`

O que o REESCREVER escreve é alteração de conteúdo feita pela IA: **volta à auditoria** (regra de
re-auditoria de alteração de conteúdo).
1. Invoque o `auditor-rima` em **modo reescrita** com a pasta da passagem, `trabalho/capitulos/`,
   o checklist e a lista `itens_nao_lidos_92`. Ele grava `auditoria.md` na pasta da passagem.
2. Para cada divergência com a correção evidenciada, reinvoque o `redator-rima` (modo correção da
   reescrita) só naquele `NN.md` e registre em `correcoes.md` da pasta da passagem: antes →
   depois → fonte. Reaudite **só** os trechos corrigidos (`auditoria-reexecucao.md`).
3. **Máximo de 2 ciclos.** Trecho que ainda não passa **não entra**: troque o seu `NN.json` por
   `{"nao_corrigido": "a correção não passou na auditoria depois de 2 ciclos"}` — ele vai para
   "Achados não corrigidos", nunca some.

## Passo 5 — Revisão de português (Fase 3.7), com o diff-gate

`tempo.py fase "Passo 5 — revisão de português"`

Como no GERAR, sobre os trechos já auditados (só língua; nada de conteúdo):
```bash
python .claude/skills/rima/scripts/preparar_reescrita.py --pasta-projeto projetos/<caso> --carimbo <carimbo> --snapshot-revisao
```
Invoque o `revisor-portugues` sobre `trabalho/reescrever-<carimbo>/trechos/` (cópia-antes:
`trechos-antes-revisao/`) e rode o diff-gate em cada trecho:
```bash
python .claude/skills/rima/scripts/verificar_revisao.py projetos/<caso>/trabalho/reescrever-<carimbo>/trechos-antes-revisao/NN.md projetos/<caso>/trabalho/reescrever-<carimbo>/trechos/NN.md
```
Se algum ABORTAR, desfaça a alteração indicada. Nenhum trecho segue sem o diff-gate OK.

## Passo 6 — Entrega e cópia intocada (decisões 12.1, 2.4, 2.2)

`tempo.py fase "Passo 6 — entrega e cópia intocada"`

**RIMA de terceiros:**
```bash
python .claude/skills/rima/scripts/lista_correcoes_docx.py --pasta-projeto projetos/<caso> --carimbo <carimbo>
python .claude/skills/rima/scripts/guardar_versao_ia.py --pasta-projeto projetos/<caso> --reescrever --arquivo projetos/<caso>/correcoes-do-rima.docx
```
`correcoes-do-rima.docx`: no topo, o número de correções por severidade; uma linha por correção,
**em ordem de página do RIMA** (Nº, Página do RIMA, Tipo, Trecho original, Trecho reescrito,
Fonte no EIA, Motivo); no fim, **"Achados não corrigidos"** com o motivo de cada um. O script
confere que cada trecho original está na página citada do RIMA analisado; senão, o achado vai
para os não corrigidos com o motivo "trecho não encontrado no documento; pode já ter sido
editado".

**RIMA da skill:**
```bash
python .claude/skills/rima/scripts/escrever_alteracoes_docx.py --pasta-projeto projetos/<caso> --carimbo <carimbo>
python .claude/skills/rima/scripts/guardar_versao_ia.py --pasta-projeto projetos/<caso> --reescrever --arquivo projetos/<caso>/trabalho/reescrever-<carimbo>/RIMA-rascunho-IA.md --arquivo projetos/<caso>/trabalho/reescrever-<carimbo>/RIMA-rascunho-IA.docx --arquivo projetos/<caso>/trabalho/reescrever-<carimbo>/trechos-da-IA.md
```
- Cada trecho é achado no `.docx` **pelo texto transcrito**, nunca pela página (as páginas do PDF
  convertido e as do Word não batem); trecho que não está (o engenheiro pode já tê-lo editado) ou
  que aparece em mais de um lugar → `achados-nao-corrigidos-<carimbo>.md`, com o trecho, a
  página e o motivo. As alterações saem com o autor "Skill RIMA (IA)": o engenheiro aceita ou
  rejeita cada uma no Word. Alteração proposta pendente de uma passagem anterior não conta como
  texto do documento: peça ao engenheiro que a aceite ou rejeite antes.
- O `.docx` recebido fica copiado em `trabalho/reescrever-<carimbo>/RIMA-recebido.docx`.
- A cópia intocada desta passagem (`versao-da-IA/reescrever-N/`, uma nova a cada passagem, sem
  apagar as anteriores) guarda o `RIMA-rascunho-IA.md` — conversão **crua** do `.docx` pelo pandoc,
  com as alterações propostas visíveis como marcação, sem limpeza —, a cópia do `.docx` entregue e
  o `trechos-da-IA.md` (o que a IA escreveu nesta passagem; só isso foi auditado). A identificação
  do `.docx` passa a ter a impressão digital desse `.md`.

Confira a cópia: `guardar_versao_ia.py --pasta-projeto projetos/<caso> --conferir reescrever-N`.

## Saída

Feche o relógio: `tempo.py fechar` (a tabela vai ao `relatorio-execucao.md`, "Tempo de cada fase —
REESCREVER <carimbo>"; os avisos dela, repasse ao usuário).

Apresente ao usuário: a entrega (`correcoes-do-rima.docx`, ou o `RIMA-rascunho.docx` com as
alterações propostas e o `achados-nao-corrigidos-<carimbo>.md`), o número de correções e de
achados não corrigidos, e `auditoria.md`/`correcoes.md` da pasta da passagem. No RIMA da skill,
diga que o engenheiro revisa as alterações propostas no Word (a etapa 2 do GERAR recusa o `.docx`
enquanto houver alteração proposta pendente).

**NUNCA apresente o resultado como documento final.** Encerre lembrando que o RIMA exige revisão e
aprovação de profissional habilitado (com ART) antes de qualquer protocolo.
