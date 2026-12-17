# Modo GERAR — EIA → RIMA

Tudo o que é gerar o RIMA fica neste modo, em **três etapas**, escolhidas **pelo arquivo que
entra** (decisão 2.1):

| Etapa | Entra | Sai |
|---|---|---|
| 1 | PDF(s) do EIA | `RIMA-rascunho.docx` (auditável e editável) + `imagens-do-EIA/` + `versao-da-IA/gerar/` (cópia intocada) |
| — | *(o engenheiro edita o `.docx` no Word: conteúdo)* | |
| 2 | o `.docx` editado | HTML de acabamento + `.docx` limpo |
| 3 | o HTML | PDF final (o RIMA) |

As etapas 2 e 3, e o editor do HTML de acabamento entre elas, estão no fim deste arquivo. A
etapa 1 **não** gera cartilha nem `.docx` limpo.

**As três regras do despacho por etapa:** (1) o arquivo que entra decide a etapa; (2) entrada
ambígua → **pare e pergunte**, nunca adivinhe (ex.: EIA e `.docx` juntos; `.docx` sem a
identificação da skill — confira com `scripts/ler_identificacao.py <docx>`); (3) **anuncie a
leitura antes de começar** (ex.: "Recebi os PDFs do EIA. Vou rodar a etapa 1 do GERAR na pasta
projetos/S11D/.").

Todo estado vive na **pasta do projeto** `projetos/<caso>/` (decisão 2.9): todo comando abaixo
recebe `--pasta-projeto projetos/<caso>`; nada é gravado fora dela; os PDFs do EIA ficam onde
estão e são só lidos. Se uma fase falhar, retome dela sem repetir as anteriores.

> Antes de começar, leia `requisitos/estrutura-rima.md` (as 10 seções e o mapa inciso → seção)
> e `CONVENCOES.md` (citação, marcações, destaques, títulos e numeração, regra de re-auditoria).

## Abertura da etapa 1 — a pasta do projeto

1. O nome da pasta (`projetos/<caso>/`) é o que o usuário der; se não der, **pergunte**.
2. Confira se a pasta já tem uma rodada anterior:
   ```bash
   python .claude/skills/rima/scripts/preparar_pasta_projeto.py --pasta-projeto projetos/<caso> --etapa1
   ```
   Saída **3**: a pasta já tem `RIMA-rascunho.docx`, `versao-da-IA/gerar/` ou um `trabalho/` (até
   de rodada interrompida). **Pare e pergunte**, mostrando o que o script listou: rodar a etapa 1
   de novo substitui isso. **Nunca apague nada.** Só com o "sim", rode de novo com
   `--mover-rodada-anterior`: tudo vai para `rodadas-anteriores/<AAAA-MM-DD>-<HH>h<MM>/`.
3. **Abra o relógio** (decisão 2.12), só depois da saída 0 do passo 2 (a pergunta da rodada anterior
   fica fora do relógio):
   ```bash
   python .claude/skills/rima/scripts/tempo.py abrir --modo gerar-etapa1 --fase "Fase 0 — leitura do EIA" --pasta-projeto projetos/<caso>
   ```

## Tempo de cada fase (decisão 2.12)

O `tempo.py` lê o relógio; **você nunca escreve uma hora**. Abaixo, `tempo.py <comando>` abrevia
`python .claude/skills/rima/scripts/tempo.py <comando> --pasta-projeto projetos/<caso>`.
- **No começo de cada fase**, a linha `tempo.py fase "…"` indicada nela — também quando a fase é
  pulada ("sem correções", "sem revisão"). Fase de subagentes em paralelo: uma linha só, com
  `--subagentes <quantos> --simultaneos <quantos ao mesmo tempo>`.
- **Toda pergunta ao usuário** (alertas, órgão, paradas): `tempo.py espera "<a pergunta, palavra por
  palavra>"` logo antes. O script que para com saída 3 já anota o começo da espera.
- **Depois da resposta**, antes de tudo: `tempo.py retoma`.
- A Fase 0.5 (segundo plano) anota o próprio começo e fim; não a marque.
- No fim da Fase 4, `tempo.py fechar` grava a tabela no `relatorio-execucao.md` ("Tempo de cada fase —
  etapa 1 do GERAR").

## Fase 0 — Leitura do EIA e prestação de contas de toda página (script → IA → script)

Todos os comandos recebem `--pasta-projeto projetos/<caso>` (decisão 2.9); os PDFs do EIA ficam
onde estão e são só lidos. A Fase 0 lê os volumes de texto **e os anexos que são estudos**; laudos e
dados de campo, mapas e cartas e documentos administrativos não são lidos como texto, cada um com
o motivo escrito (2.6). Os documentos administrativos ficam disponíveis **só** para a página de
identificação (`trabalho/capitulos/administrativos/`).

1. **Provas (script):**
   ```bash
   python .claude/skills/rima/scripts/prestar_contas_fase0.py juntar --eia-dir <pasta-do-eia> --pasta-projeto projetos/<caso>
   ```
2. **Classificação (IA):** invoque o subagente `classificador-eia` com a pasta do projeto. Ele grava
   `trabalho/classificacao-fase0.json`: cada item do sumário ligado aos arquivos **pelo conteúdo**,
   cada PDF com classe e motivo, e o rótulo de citação (`Vol I-A`, `Anexo XVIII-E`, `Anexo III-A (2)`).
   Faixas manuais de capítulo, se o usuário der, vão nesse arquivo (com motivo para cada faixa excluída).
3. **Plano e leitura (script):**
   ```bash
   python .claude/skills/rima/scripts/prestar_contas_fase0.py plano --pasta-projeto projetos/<caso>
   python .claude/skills/rima/scripts/preprocessar.py --plano-fase0 --pasta-projeto projetos/<caso> [--excluir-duplicatas]
   ```
   Trate os alertas do manifesto (`alerta_heuristica`, `alerta_sem_sumario`, `alerta_duplicata`:
   confirme com o usuário, com `tempo.py espera` antes e `tempo.py retoma` depois; capítulo com mais
   de ~150k tokens: divida a extração).
4. **Prestação de contas (script):**
   ```bash
   python .claude/skills/rima/scripts/prestar_contas_fase0.py conferir --pasta-projeto projetos/<caso>
   ```
   - saída **1**: a soma das páginas não fecha (páginas sem motivo) ou a classificação está
     incompleta — **a geração para**, dizendo quais páginas;
   - saída **3**: **pare e faça ao engenheiro a pergunta impressa, palavra por palavra** (páginas
     que não puderam ser lidas; itens do sumário ausentes ou que não abrem; sumário ilegível). O
     script já anotou o começo da espera; depois da resposta, `tempo.py retoma`. Só siga com
     "continuar";
   - saída **0**: siga.
   As listas ficam no `relatorio-execucao.md` ("Fase 0 — prestação de contas"); os itens que a
   skill não leu vão para o redator (pendência da 9.2) em `trabalho/prestacao-de-contas-fase0.json`.

## Fase 0.5 — Pasta de imagens do EIA (script, em segundo plano)

Logo depois da Fase 0, rode em segundo plano (não depende do texto do RIMA; leva minutos). O script
anota o próprio começo e fim no relógio (2.12); não marque esta fase:

```bash
python .claude/skills/rima/scripts/extrair_imagens_eia.py --eia-dir <pasta-do-eia> --pasta-projeto projetos/<caso>
```

Grava `imagens-do-EIA/` (todas as imagens do EIA, `<TIPO>_<número>.<ext>`, com `indice.html`) e
`trabalho/indice_figuras.json`. A IA **não** escolhe nem inventaria imagem (decisões 6.1 e 6.3):
quem insere imagem no RIMA é o engenheiro, no Word, a partir desta pasta. Saída 1 = a soma das
colocações de imagem não fecha: reporte ao usuário com a linha do critério de aceite.

## Fase 1 — Extração (subagentes em paralelo)

`tempo.py fase "Fase 1 — extração" --subagentes <nº de capítulos> --simultaneos 5`

Para CADA capítulo do manifesto, invoque o subagente `extrator-capitulo` (em paralelo — até 5 simultâneos). O prompt de cada invocação deve conter, explicitamente:
- Caminho do arquivo de texto do capítulo
- Título do capítulo e faixa de páginas
- Caminho do template: `.claude/skills/rima/templates/ficha-capitulo.md`
- Caminho de saída: `projetos/<caso>/trabalho/fichas/NN-titulo.md`
- Lista de páginas visuais do capítulo (do manifesto), para que o subagente indique quais merecem rasterização

**Checkpoint**: ao final, confira que existe uma ficha por capítulo e que nenhuma está vazia. Reprocesse apenas as que falharem.

## Fase 1.5 — Dados presos em figura ou tabela (uma rodada; registro obrigatório)

`tempo.py fase "Fase 1.5 — dados presos em figura ou tabela"`

A Fase 1.5 **sempre** deixa registro do que fez — plano, páginas rasterizadas, dados extraídos —,
mesmo que não ache nada (decisão 2.8). Sem o registro completo, a consolidação falha.

1. **Triagem automática** — varre as fichas (bloco "Páginas visuais relevantes" e pendências de
   figura/tabela/quadro), grava o plano em `trabalho/rasterizar-plano.txt` e abre
   `trabalho/registro-fase-1-5.md`:
   ```bash
   python .claude/skills/rima/scripts/coletar_visuais.py --pasta-projeto projetos/<caso>
   ```
2. Confira o plano e rasterize EM LOTE (as linhas já vêm prontas; cada página rasterizada é anotada
   no registro):
   ```bash
   python .claude/skills/rima/scripts/rasterizar.py <pdf> --paginas 12,47 --pasta-projeto projetos/<caso>
   ```
3. Para cada capítulo afetado, **reinvoque o `extrator-capitulo` no modo de atualização**: ele
   ATUALIZA a ficha (preenche o dado da figura, resolve a pendência) com o sufixo ` · fig` na
   citação — nunca recria nem apaga o que havia.
4. **Anote os dados extraídos** (um por linha, com ficha e citação; ou "nenhum dado extraído"):
   ```bash
   python .claude/skills/rima/scripts/coletar_visuais.py --pasta-projeto projetos/<caso> --registrar-dados "<texto>"
   ```
5. É **uma única rodada**. O que continuar irrecuperável segue como `[PENDÊNCIA: ...]` legítima.

## Fase 2 — Redação (subagente redator, seção por seção)

`tempo.py fase "Fase 2 — redação" --subagentes <nº de invocações> --simultaneos <quantos ao mesmo tempo>`

Invoque o subagente `redator-rima`, **modo redação**, UMA VEZ POR SEÇÃO do RIMA (as **10 seções** de `requisitos/estrutura-rima.md`; a Seção 5 em três partes: `05a-`, `05b-`, `05c-`). Cada invocação recebe:
- o número e nome da seção (na Seção 5, a parte: 5.1, 5.2 ou 5.3);
- os caminhos de `requisitos/estrutura-rima.md`, `requisitos/linguagem-acessivel.md`, `CONVENCOES.md` e do arquivo do órgão em `orgaos/` (pergunte ao usuário qual — com `tempo.py espera` antes e `tempo.py retoma` depois —, ou use `generico.md`);
- o diretório `projetos/<caso>/trabalho/fichas/`;
- a lista de itens do sumário do EIA que a skill não leu: `trabalho/prestacao-de-contas-fase0.json`, campo `itens_nao_lidos_92` (decisão 9.2);
- o caminho de saída: `projetos/<caso>/trabalho/rima/NN-nome-da-secao.md`.

**Pré-textuais** (também pelo `redator-rima`):
- `trabalho/rima/00-capa.md` — os campos da capa, do EIA com citação ou `[PENDÊNCIA]`; mês e ano sempre `[PENDÊNCIA]` (6.5);
- `trabalho/rima/00-identificacao.md` — da folha de rosto e do capítulo de equipe técnica; pode consultar `trabalho/capitulos/administrativos/` só para nome e registro profissional, ART, CNPJ e CTF, com página citada (2.6). **Regra dura**: esses dados nunca são inferidos — ou citados com página, ou `[PENDÊNCIA]`.

## Fase 2.5 — Glossário unificado (decisão 4.9)

`tempo.py fase "Fase 2.5 — glossário unificado"`

1. Junte os termos que as seções explicaram:
   ```bash
   python .claude/skills/rima/scripts/glossario.py juntar --pasta-projeto projetos/<caso>
   ```
2. Invoque o subagente `unificador-glossario`: ele grava `trabalho/glossario.json`, com **uma
   definição por termo**, tirada do EIA e com citação (ou a pendência com sugestão), e as formas
   que contam como ocorrência.
3. Reinvoque o `redator-rima`, **modo encaixe do glossário**, uma vez por seção (a 5.1, a 5.2 e a
   5.3 contam separado): ele põe a definição unificada, palavra por palavra, na primeira ocorrência
   de cada termo e na primeira frase de cada box de conceito. **Não conta como volta** da 4.10.

## Fase 2.7 — Conferências por script, antes da auditoria (decisões 4.6, 4.7, 4.8, 4.9, 7.4, 4.10)

`tempo.py fase "Fase 2.7 — conferências por script"`

```bash
python .claude/skills/rima/scripts/conferir_secoes.py --pasta-projeto projetos/<caso>
```

- Saída **2**: há trechos a devolver. Para cada arquivo listado, reinvoque o `redator-rima`,
  **modo correção**, com a lista do que falhou; para o `glossario.json`, o `unificador-glossario`.
  Depois, rode a conferência de novo.
- Saída **1**: **pare** — algum trecho não passou depois de **2 voltas**; reporte a lista ao usuário
  (`tempo.py espera "<o que você reportou>"` antes; `tempo.py retoma` quando ele responder).
- Saída **0**: siga. O número de voltas de cada trecho fica no `relatorio-execucao.md`.

## Fase 3 — Auditoria (subagente auditor)

`tempo.py fase "Fase 3 — auditoria"`

Invoque o subagente `auditor-rima` com:
- Diretório `trabalho/rima/`
- Diretório `trabalho/capitulos/` (fonte primária para conferência; os anexos de estudo estão lá; os documentos administrativos, em `capitulos/administrativos/`)
- A lista `itens_nao_lidos_92` de `trabalho/prestacao-de-contas-fase0.json`
- Caminho do checklist: `requisitos/checklist-auditoria.md`
- Saída: `trabalho/auditoria.md`

## Fase 3.5 — Aplicação verificada de correções (até 2 ciclos)

`tempo.py fase "Fase 3.5 — correções verificadas"`

O auditor reporta; aqui as correções **evidenciadas na fonte** são aplicadas e reconferidas. Antes de cada ciclo, registre-o (o 3º é recusado):

```bash
python .claude/skills/rima/scripts/conferir_secoes.py --pasta-projeto projetos/<caso> --ciclo-3-5
```

1. Para cada DIVERGENTE/SEM FONTE de `trabalho/auditoria.md` que traga a correção evidenciada (página/valor corretos), aplique-a na seção correspondente de `trabalho/rima/` e registre em `trabalho/correcoes.md` **uma linha por correção: antes → depois → fonte (`[EIA p. N]` conferida)**.
   - **A correção varre TODAS as seções, não só a do achado.** O redator reaproveita frase e citação entre seções, e o auditor reporta cada achado na seção onde o viu. Antes de dar a correção por aplicada, procure o trecho errado (a frase e a citação, e as variações óbvias de grafia) em **todos** os arquivos de `trabalho/rima/`, inclusive os `00-`, e corrija cada ocorrência, com **uma linha por ocorrência** em `correcoes.md`. Se o trabalho estiver dividido entre agentes por arquivo, a varredura é do orquestrador, não de cada agente. (Na execução do S11D, "serão totalmente suprimidas ao final da operação" estava em três seções; dois agentes corrigiram e o terceiro manteve o erro, e só a re-auditoria pegou.)
   - **Antes de aplicar um SEM FONTE ou uma ausência, confira na fonte.** Se o auditor não registrou "não localizado após busca por …" com as grafias e páginas percorridas, refaça a busca (variantes de grafia, notas de rodapé, todas as ocorrências). Achado de ausência não conferido não remove fato do RIMA.
2. Não corrija no escuro: se a auditoria não trouxe a página/valor corretos, deixe como pendência para o responsável técnico.
3. **Reinvoque o `auditor-rima` APENAS sobre os claims corrigidos** (passe a lista de trechos alterados, **com as ocorrências de todas as seções**), gravando `trabalho/auditoria-reexecucao.md`.
4. Só avance com a reexecução **limpa**. Se ainda houver divergência, repita 1–3. **Máximo de 2 ciclos**; persistindo, PARE e reporte ao usuário as divergências remanescentes (`tempo.py espera "<o que você reportou>"` antes; `tempo.py retoma` quando ele responder) — não consolide silenciosamente.

> **Regra de re-auditoria de alteração de conteúdo:** qualquer alteração de **conteúdo** feita pela IA (fato, número,
> cobertura) volta a esta fase e re-audita. A partir daqui, só se opera sobre **forma**.
> A regra **não vale para as edições do engenheiro** no Word: ele assina a ART e pode mudar
> tudo; a etapa que recebe o trabalho dele não audita nem julga conteúdo (`CONVENCOES.md`).

Se a auditoria não apontou divergências corrigíveis, pule esta fase (registre "sem correções" em `trabalho/correcoes.md`).

## Fase 3.7 — Revisão de português (forma-linguagem, guardada pelo diff-gate)

`tempo.py fase "Fase 3.7 — revisão de português"`

O conteúdo já está fixado e auditado. Aqui só se corrige a **língua** — ortografia,
pontuação, regência, concordância — sem tocar em nada que o auditor conferiu.

1. **Cópia antes** (para o diff-gate; falha se já existir, em vez de copiar para dentro dela):
   ```bash
   python .claude/skills/rima/scripts/preparar_pasta_projeto.py --pasta-projeto projetos/<caso> --snapshot-revisao
   ```
2. Invoque o subagente `revisor-portugues` sobre `trabalho/rima/` (passe também `trabalho/rima-antes-revisao/`). Ele corrige a língua unidade a unidade e nunca funde/parte parágrafos, linhas de tabela ou itens de lista.
3. **Diff-gate por arquivo** — para cada seção revisada:
   ```bash
   python .claude/skills/rima/scripts/verificar_revisao.py projetos/<caso>/trabalho/rima-antes-revisao/NN-nome.md projetos/<caso>/trabalho/rima/NN-nome.md
   ```
   Se algum arquivo ABORTAR, a revisão tocou em conteúdo: desfaça a alteração indicada e rode de novo. **Nenhum arquivo avança para a Fase 4 sem o diff-gate OK.**

Se não houver o que corrigir, pule (registre "sem revisão" e siga).

## Fase 4 — Montagem, conferências do documento e o `.docx` auditável

`tempo.py fase "Fase 4 — montagem e o .docx auditável"`

1. **Monte** o texto em `trabalho/RIMA-rascunho.md` (script): concatena as 10 seções, monta a
   capa (de `00-capa.md`, com a frase fixa de rascunho), a página de identificação e o sumário,
   publica o glossário unificado, normaliza as citações e grava cada marcação como elemento
   identificado (7.2). Falha sem o registro da Fase 1.5 (2.8) ou sem o glossário (4.9). Regrava
   `trabalho/estatisticas.json` e `metricas.md`:
   ```bash
   python .claude/skills/rima/scripts/consolidar.py --pasta-projeto projetos/<caso>
   ```
2. **Conferências sobre o documento** (todas têm de dar saída 0; senão a geração para):
   ```bash
   python .claude/skills/rima/scripts/conferir_secoes.py --pasta-projeto projetos/<caso> --montado
   python .claude/skills/rima/scripts/verificar_marcadores.py --rima-dir projetos/<caso>/trabalho/rima
   python .claude/skills/rima/scripts/verificar_paleta.py
   ```
   A primeira pega título apagado ou inserido na montagem (4.8); a segunda, marcação não
   declarada no RIMA real (8.1).
3. **Exporte o `.docx` auditável** (`RIMA-rascunho.docx`, na raiz da pasta do projeto):
   ```bash
   python .claude/skills/rima/scripts/exportar_docx.py --pasta-projeto projetos/<caso>
   python .claude/skills/rima/scripts/verificar_marcadores.py --docx projetos/<caso>/RIMA-rascunho.docx
   ```
   O exportador põe a página de instruções antes da capa, grava a identificação nas propriedades
   e **falha** com lista dentro de box ou sintaxe interna impressa (4.1, 4.3); a segunda linha
   confere que cada marcação nasceu com o estilo do tipo (7.1).
4. **Guarde a cópia intocada da versão da IA** (somente-leitura, com `SHA256.txt`):
   ```bash
   python .claude/skills/rima/scripts/guardar_versao_ia.py --pasta-projeto projetos/<caso> --gerar
   ```
5. **Imagens:** as imagens do EIA estão em `imagens-do-EIA/` (Fase 0.5); a IA não insere
   imagem no RIMA. O **crédito de fonte some na cartilha** e viaja na **legenda pronta** de cada
   figura da pasta de imagens (`Fonte: EIA <VOL>, <TIPO> <número>, p. <N>`; decisão 6.3, item 11).
6. **Complete as métricas** em `metricas.md` (o `consolidar.py` regravou o esqueleto): as invocações de subagentes por fase e as divergências encontradas/corrigidas. Ao final, instrua o usuário a rodar `/cost` e colar o valor.
7. **Feche o relógio:** `tempo.py fechar` (a tabela vai ao `relatorio-execucao.md`, "Tempo de cada fase —
   etapa 1 do GERAR"; os avisos dela — fase sem marca, espera sem fim — repasse ao usuário).
8. Apresente ao usuário: (a) os entregáveis da etapa 1 — `RIMA-rascunho.docx`, `imagens-do-EIA/` (abra o `indice.html`) e `versao-da-IA/gerar/`; (b) `trabalho/auditoria.md`, `correcoes.md`, `auditoria-reexecucao.md`; (c) `relatorio-execucao.md` e `metricas.md`. Diga que o próximo passo é o engenheiro editar o Word (a página de instruções explica como) e devolvê-lo à skill pedindo o GERAR (a etapa 2, abaixo).

**NUNCA apresente o rascunho como documento final.** Sempre encerre lembrando que o RIMA exige revisão e aprovação de profissional habilitado (com ART) antes de qualquer protocolo. As marcações de rastreabilidade só saem na limpeza da etapa 2.

---

# Etapa 2 — o Word editado → HTML de acabamento + `.docx` limpo

Entra o `RIMA-rascunho.docx` que o engenheiro editou no Word. **Nenhum subagente, nenhuma
auditoria de conteúdo** (decisão 1.1): a etapa só confere se a transformação saiu tecnicamente
íntegra, pergunta onde a decisão manda perguntar e recusa onde manda recusar. Tudo num comando:

1. **Anuncie a leitura**, palavra por palavra: **"Recebi o Word editado. Vou limpar e gerar o HTML,
   sem auditar o conteúdo."** (o script imprime a mesma linha).
2. Rode:
   ```bash
   python .claude/skills/rima/scripts/gerar_etapa2.py --pasta-projeto projetos/<caso>
   ```
   (`--docx <arquivo>` se o Word devolvido não estiver como `RIMA-rascunho.docx` na pasta).
3. **Pela saída do script:**
   - **3 — pergunta** (`PERGUNTA [<chave>]` e o texto): repasse ao engenheiro **o texto impresso,
     palavra por palavra**, e espere a resposta. Se ele **continuar**, rode de novo acrescentando a
     chave a `--continuar` (separadas por vírgula; as chaves já respondidas continuam). Se ele não
     continuar, ele corrige no Word e devolve. As perguntas vêm uma por vez, nesta ordem
     (decisão 3.4): comentários não resolvidos; imagens sem legenda; capa com mais de uma imagem;
     pendências (com os mapas obrigatórios que faltam); colunas sem nome; seções com título
     diferente do padrão ou sem número de seção válido.
   - **2 — recusa ou parada** (`RECUSA —` / `PARA —`): repasse a mensagem como está (alterações
     propostas pendentes; duas seções com o mesmo número; o `.docx` limpo devolvido; `.docx` sem a
     identificação da skill ou de outro projeto). Nada é gerado.
   - **1 — falha** (`FALHOU —`): perda técnica da conversão (3.1), tabela que nenhum degrau da
     cascata comporta (design 2.3), construção de tabela que o formato não comporta (3.2, item 2),
     defeito de forma nas conferências sobre o documento (5.3: na etapa 2 todo defeito falha) ou
     falha do PDF de conferência (8.3). Repasse a mensagem; o que é do Word o engenheiro corrige no
     Word; o que é defeito da skill não se contorna.
   - **Tempo** (2.12): o script cronometra os próprios passos (conversão, HTML, `.docx` limpo, PDF de
     conferência, conferências) e grava a tabela no `relatorio-execucao.md` ("Tempo de cada fase —
     etapa 2 do GERAR"); a pergunta abre a espera, e a rodada com `--continuar` a fecha. Nada a marcar.
   - **0 — pronto:** o script publicou `RIMA-acabamento.html` (com `RIMA-acabamento-imagens/` ao
     lado) e `RIMA-rascunho-limpo.docx` na raiz da pasta do projeto, e diz o que mais aconteceu
     (rodada anterior movida para `rodadas-anteriores/`, conceitos que viraram texto, tabelas em
     8 pt ou deitadas, trecho com estilo de marcação que ficou como texto, avisos de ambiente).
4. **Entregue** os dois arquivos repetindo, palavra por palavra: **"Para mudar conteúdo, edite
   sempre o `RIMA-rascunho.docx`. O `RIMA-rascunho-limpo.docx` é só para consulta: edições nele
   não voltam para a cartilha."** (decisão 2.3). Voltar uma etapa é só devolver o Word de novo: o
   HTML é regerado do zero, e os ajustes feitos nele se perdem (5.2, item 1). Diga que o próximo
   passo é o acabamento no editor (abaixo) e, depois, devolver o HTML pedindo o GERAR (etapa 3).

---

# O acabamento — o editor do HTML (entre as etapas 2 e 3)

O engenheiro faz o acabamento num programa local, em qualquer navegador e sem internet
(decisões 5.1 e 5.2; design 6.1). Dê a ele o comando (ou rode-o, se ele pedir, em segundo plano):

```bash
python .claude/skills/rima/scripts/editor_acabamento.py --pasta-projeto projetos/<caso>
```

O programa imprime um endereço `http://127.0.0.1:<porta>/<chave>/` (só nesta máquina) e fica
rodando até Ctrl+C. Na tela: no topo, **"Se você voltar ao Word, os ajustes feitos aqui serão
perdidos."**, os botões **Salvar** e **Atualizar prévia**; à esquerda o documento; à direita o PDF
da última prévia, que só é gerado pelo botão. O que o engenheiro pode fazer ali, e só isso:
- **clicar num elemento** e escolher no menu: tamanho e posição da imagem, lado de um box, quebra de
  página (título, parágrafo, imagem, tabela) e tamanho da tabela; "automático" tira o ajuste. Cada
  ajuste fica guardado no próprio elemento, como exceção ao sistema de design;
- **corrigir texto** dentro de parágrafo, item de lista, célula, legenda ou texto de box. Título,
  capa e estrutura (criar, apagar ou reordenar) são no Word.
O programa grava só pelas mudanças feitas na tela e confere a estrutura contra o HTML que a etapa 2
publicou; a prévia vai para `trabalho/previa/` e mostra falhas (o PDF final não sairia assim) e
avisos (vêm dos ajustes; o PDF sai). Se o programa disser `PARA —` ao abrir, repasse a mensagem.
O acabamento fica fora do relógio (2.12): é trabalho do engenheiro, entre as etapas 2 e 3.

---

# Etapa 3 — o HTML de acabamento → o PDF do RIMA

Entra o `RIMA-acabamento.html` da pasta do projeto (com `RIMA-acabamento-imagens/` ao lado).
**Nenhum subagente, nenhuma auditoria de conteúdo.** Tudo num comando:

1. **Anuncie a leitura**, palavra por palavra: **"Recebi o HTML de acabamento. Vou gerar o PDF do
   RIMA."** (o script imprime a mesma linha).
2. Rode:
   ```bash
   python .claude/skills/rima/scripts/gerar_etapa3.py --pasta-projeto projetos/<caso>
   ```
3. **Pela saída do script:**
   - **2 — parada** (`PARA —`): HTML sem a identificação da skill, de outro projeto, ou **mudado
     fora do editor** (decisão 5.1): repasse a mensagem como está — criar, apagar ou reordenar é no
     Word, e o HTML é gerado de novo pela etapa 2.
   - **1 — falha** (`FALHOU —`): falha do PDF ou fonte fora da fixada (8.3), aviso de âncora
     (8.1), tabela que não cabe no tamanho escolhido no menu (design 6.1), paleta (design 4.4) ou
     imagem que falta na pasta ao lado do HTML. Repasse a mensagem; nada é gravado na raiz.
   - **Tempo** (2.12): o script cronometra os próprios passos (guarda de estrutura, PDF,
     conferências) e grava a tabela no `relatorio-execucao.md` ("Tempo de cada fase — etapa 3 do
     GERAR"), em qualquer saída. Nada a marcar.
   - **0 — pronto:** `RIMA.pdf` e `RIMA.pdf.log` na raiz da pasta do projeto (rodar de novo
     sobrescreve: o PDF deriva do HTML, que não é tocado). As linhas `AVISO (ajuste do engenheiro;
     o PDF sai)` são defeitos que os ajustes do HTML criaram (decisão 5.3): repasse cada uma.
4. **Entregue** o `RIMA.pdf` lembrando que o RIMA exige revisão e aprovação de profissional
   habilitado (com ART) antes de qualquer protocolo; o aviso de rascunho da capa só sai se o
   engenheiro o apagou no Word.
5. **Conferência de reprodutibilidade (opcional, decisão 10.1):** se o usuário pedir, e houver o
   Docker com a imagem construída (`docker/render.sh build`), rode
   `python .claude/skills/rima/scripts/gerar_pdf.py --pasta-projeto projetos/<caso> --container`:
   o container de referência gera o PDF do mesmo HTML em `trabalho/container/` e o compara com o
   `RIMA.pdf`, página a página (saída 0 = reproduz; 1 = diz onde difere). O `RIMA.pdf` entregue é
   sempre o da máquina de quem roda.
