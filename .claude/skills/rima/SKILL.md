---
name: rima
description: Gera, analisa ou reescreve um RIMA (Relatório de Impacto Ambiental) a partir de um EIA (Estudo de Impacto Ambiental) em PDF, com rastreabilidade de página para cada afirmação. Use esta skill SEMPRE que o usuário mencionar RIMA, EIA, relatório de impacto ambiental, licenciamento ambiental, resumo de estudo ambiental, ou pedir para processar/resumir/converter/criticar/reescrever um estudo de impacto ambiental, mesmo que não use a palavra "skill". Também use quando o usuário fornecer um PDF grande de estudo ambiental e pedir qualquer derivado dele.
---

# Skill RIMA — EIA → RIMA (gerar, analisar, reescrever)

**Versão da skill: 4.4** — as duas ondas da 4.0 (conteúdo e forma) estão implementadas: as três
etapas do GERAR, o ANALISAR e o REESCREVER; a 4.1 acrescenta a trava de versão; a 4.2, o tempo de
cada fase, a recusa do Word com alterações pendentes no ANALISAR, as lentes que julgam só o RIMA e
o texto gravado em LF; a 4.3, os rótulos de irreversibilidade sem hífen e as conferências de
pendências (contra o que a cartilha imprime, bloco a bloco) e de colchetes (rótulo dividido no
espaço, também na virada de página) da etapa 2; a 4.4, o empacotamento como plugin do Claude Code
(RIMAia), sem mudança no que a skill faz. A versão sobe **uma vez por leva** de mudanças, no
commit que fecha a leva (decisão 13.4). O registro é o `VERSOES.md`, uma linha por versão, com a
**impressão digital da skill**: o SHA-256 do conteúdo dos arquivos da skill e dos agentes. Todo
arquivo que a skill grava leva a versão e a impressão digital: a identificação do `.docx` e do HTML
de acabamento (com a skill que fez a etapa 2), o `RIMA.pdf` e o log dele, o cabeçalho de cada
análise. O que se grava depende **só da impressão digital**: uma skill alterada depois da última
versão registrada grava `alterada depois da <versão>`, nunca um número.

Transforma um EIA (documento técnico de centenas ou milhares de páginas) no RIMA — o
relatório em linguagem acessível exigido pela Resolução CONAMA 01/86 (art. 9º), com toda
afirmação rastreável à página de origem no EIA.

**Princípio inviolável**: o RIMA reflete o EIA — nunca inventa, extrapola ou suaviza.
Toda informação quantitativa (áreas, vazões, empregos, número de impactos) carrega
referência de página `[EIA <VOL> p. N]`. Informação obrigatória não encontrada no EIA
vira `[PENDÊNCIA: descrição]`, nunca é preenchida por conhecimento geral.

**As travas de honestidade valem só para o que a IA produz.** O engenheiro que assina a ART
pode mudar tudo no conteúdo; a responsabilidade é dele. A regra de re-auditoria de alteração
de conteúdo vale para o que a IA altera (Fases 3.5 e 3.7, modo REESCREVER), nunca para as
edições do engenheiro; a etapa que recebe o trabalho dele não audita nem julga conteúdo.

## Onde estão os arquivos da skill — leia antes de qualquer comando

A skill pode estar instalada como plugin (RIMAia) ou dentro da pasta em que o Claude Code foi
aberto. Nos dois casos, a pasta que contém o `.claude/` da skill é:

```
${CLAUDE_SKILL_DIR}/../../..
```

Chame essa pasta de **RAIZ DA SKILL**. Regras:

1. **Todo caminho que começa com `.claude/`** neste arquivo, nos arquivos dos modos, no
   `CONVENCOES.md`, nos requisitos e nas instruções dos subagentes é **relativo à RAIZ DA SKILL**,
   e não à pasta de trabalho. Ex.: `python .claude/skills/rima/scripts/verificar_ambiente.py`
   roda como `python "<RAIZ DA SKILL>/.claude/skills/rima/scripts/verificar_ambiente.py"`.
2. **Todo outro caminho** (`projetos/<caso>/`, os PDFs do EIA e do RIMA) é relativo à **pasta de
   trabalho**, onde o usuário abriu o Claude Code. A skill nunca grava na RAIZ DA SKILL: no
   plugin, essa pasta é trocada a cada atualização.
3. **Ao chamar um subagente**, ponha no começo do prompt, com o caminho por extenso: "Os caminhos
   que começam com `.claude/` nas tuas instruções são relativos a `<RAIZ DA SKILL>`; os outros, à
   pasta de trabalho." Os subagentes não veem esta seção.
4. **Nome dos subagentes:** instalada como plugin, cada subagente se chama `rimaia:<nome>`
   (ex.: `rimaia:redator-rima`); dentro da pasta de trabalho, só `<nome>`. Use o que estiver na
   lista de subagentes disponíveis.
5. Se um comando falhar por arquivo da skill não encontrado, a causa é o caminho: refaça pela
   regra 1. Nunca copie arquivos da skill para a pasta de trabalho.

## Gate de despacho — o modo é dito pelo usuário; se não for, pergunte

| Modo | Para quê | Exige | Arquivo |
|---|---|---|---|
| **GERAR** | do EIA, o rascunho do RIMA | o arquivo da etapa: etapa 1, PDF(s) do EIA; etapa 2, o `.docx` da skill editado pelo engenheiro; etapa 3, o HTML de acabamento | `modos/gerar.md` |
| **ANALISAR** | crítica de um RIMA pronto contra o EIA | o EIA **e** o RIMA em PDF (um ou vários arquivos) — ou, se o RIMA for **da skill**, o `.docx` | `modos/analisar.md` |
| **REESCREVER** | o RIMA corrigido a partir da análise | o EIA, o RIMA e a análise do ANALISAR sobre aquele mesmo RIMA | `modos/reescrever.md` |

1. **Se o pedido não disser explicitamente qual modo o usuário quer, pergunte.** Na dúvida,
   pergunte. **Nunca deduza o modo pelos arquivos** que recebeu (decisão 2.2).
2. **Pasta do projeto** (decisão 2.9): cada caso tem a sua, `projetos/<caso>/`; nenhum programa
   da skill grava fora dela. No começo de **qualquer modo**, se o usuário não disser o nome,
   pergunte. Se o RIMA for **da skill** (um `.docx` com a identificação), proponha a pasta que a
   identificação indica e peça só confirmação:
   ```bash
   python .claude/skills/rima/scripts/ler_identificacao.py <arquivo.docx>
   ```
   (saída 2 = o `.docx` não tem a identificação: não é da skill). Crie a pasta com
   `scripts/preparar_pasta_projeto.py --pasta-projeto projetos/<caso>`.
3. **Conferência de entrada:** com o modo definido, confira se recebeu tudo o que ele exige
   (tabela acima); se faltar algo, **pare e diga o que falta**. Exemplos: ANALISAR sem o EIA
   (o modo não roda sem o EIA: sem ele, nenhum achado consegue citar página — decisão 11.1);
   RIMA de terceiros em `.docx` no ANALISAR (para RIMA de terceiros, só PDF — 11.2).
   **Exceção:** REESCREVER **sem a análise** não para: rode o ANALISAR primeiro (12.1). Se o
   usuário trouxer uma lista de correções feita à mão, diga, palavra por palavra: **"A lista de
   correções recebida não será usada: ela não tem o formato que a skill consegue conferir. Vou
   rodar o ANALISAR sobre este RIMA."**
4. **Dentro do GERAR, o arquivo que entra escolhe a etapa** (`modos/gerar.md`): os PDFs do EIA,
   a etapa 1; o `.docx` da skill editado pelo engenheiro, a etapa 2 (HTML de acabamento e `.docx`
   limpo); o HTML de acabamento (`RIMA-acabamento.html`), a etapa 3 (o `RIMA.pdf`). Confira a
   identificação do HTML com `scripts/ler_identificacao.py <html>`.
5. **Anuncie a leitura antes de começar** (ex.: "Recebi o EIA e o RIMA oficial em 8 PDFs. Vou
   rodar o ANALISAR na pasta projetos/S11D/."), para que um despacho errado apareça na primeira
   linha.

Depois de escolhido, **leia o arquivo do modo por inteiro** e siga as fases nele.

> Antes de operar qualquer modo, conheça os insumos compartilhados:
> `requisitos/estrutura-rima.md` (as **10 seções** e o **mapa inciso → seção**, que é a régua
> legal) e `CONVENCOES.md` (pasta do projeto, citação, marcações, destaques, títulos, a regra de
> re-auditoria de alteração de conteúdo — conteúdo × forma).

## Gate de ambiente — antes de qualquer modo

O ambiente é **fixado**: versões exatas em `ambiente/requirements.txt` (pacotes Python) e
`ambiente/ambiente.json` (Python, pandoc, Pango e as fontes, com sha256). São as versões
que produziram o resultado conhecido — versão de dependência já mudou uma decisão deste
projeto, e ambiente não declarado produz resultado sutilmente diferente em cada máquina.

1. Ao ser acionada, **antes de produzir qualquer coisa**, rode:
   ```bash
   python .claude/skills/rima/scripts/verificar_ambiente.py
   ```
2. Saída 0 → siga para a trava de versão (item 5).
3. Saída 1 → **apresente ao usuário a lista** do que falta ou diverge, **com a versão exata
   exigida** e o comando/origem de cada item (o script imprime), e **ofereça-se para
   instalar**. **Nada de instalação silenciosa:** mostre o que vai instalar, de onde vem e o
   tamanho quando souber, e só instale depois do "sim" explícito. Software baixado por conta
   própria contraria a regra de "nada entra sem origem declarada".
4. Se o usuário decidir seguir com versão divergente, registre a divergência no
   `metricas.md` da pasta do projeto — o resultado pode não ser comparável ao conhecido.
5. Rode também a trava de versão (decisão 13.4):
   ```bash
   python .claude/skills/rima/scripts/verificar_versao.py
   ```
   Saída 0 → siga para o gate de despacho. Saída 1 → a skill está fora de versão registrada:
   mostre ao usuário a linha `PERGUNTA —` que o script imprime, palavra por palavra (**"a skill
   foi alterada depois da <versão> e não tem versão; os arquivos sairão marcados 'alterada depois
   da <versão>'"**), e só siga para o gate de despacho se ele responder **sim** — o mesmo padrão
   do item 3.

O `gerar_pdf.py` (que faz todo PDF do RIMA) repete a conferência a cada PDF: arquivo de fonte
diferente do fixado **faz a geração falhar**, dizendo qual; as outras divergências (ex.: versão do
Pango) só avisam, na saída final e no `RIMA.pdf.log` (decisões-arquitetura 8.3).

## Pré-requisitos

- O ambiente fixado acima: Python, os pacotes do `requirements.txt` (PyMuPDF, Pillow,
  python-docx, WeasyPrint e as dependências do WeasyPrint que mudam o PDF), o pandoc e a
  biblioteca nativa Pango do WeasyPrint. Os exportadores falham com mensagem clara se o
  pandoc não estiver no PATH.
- As fontes da cartilha (Source Serif 4, Source Serif 4 Display e Source Sans 3, OFL) em `assets/fontes/`, lidas por
  um `fonts.conf` **hermético** que não enxerga as fontes do sistema — ver
  `assets/fontes/README.md`.
- O(s) PDF(s) do EIA acessível(is) no filesystem.

## Arquivos de referência

- `modos/` — um arquivo por modo: `gerar.md`, `analisar.md`, `reescrever.md`.
- `CONVENCOES.md` — contratos compartilhados de engenharia (pasta do projeto, citação, marcações e os nomes dos tipos, destaques, títulos e numeração, regra de re-auditoria de alteração de conteúdo, estrutura-vs-prosa). Não regulado.
- `requisitos/estrutura-rima.md` — as 10 seções (CONAMA 01/86, art. 9º) e o mapa inciso→seção. CONTEÚDO REGULADO: codifica exigência legal — alterar com cuidado e registrar o motivo.
- `requisitos/linguagem-acessivel.md` — regras de redação para público leigo. CONTEÚDO REGULADO.
- `requisitos/checklist-auditoria.md` — verificações da Fase 3 (por inciso; cobertura de populações; trava do aviso de grupo não avaliado), régua também do ANALISAR. CONTEÚDO REGULADO.
- `orgaos/` — exigências específicas por órgão licenciador. Um arquivo por órgão; `_template.md` para criar novos.
- `templates/ficha-capitulo.md` — formato das fichas da Fase 1. `templates/pagina-instrucoes.md` — o texto da página de instruções do `.docx` auditável.
- Pasta do projeto: `scripts/pasta_projeto.py` (caminhos comuns; nada gravado fora) e `scripts/preparar_pasta_projeto.py` (cria a pasta; rodada anterior → `rodadas-anteriores/`; cópia antes da revisão).
- Fase 0: `scripts/prestar_contas_fase0.py` (provas de cada PDF, plano de leitura, prestação de contas de toda página e as perguntas; com o subagente `classificador-eia` no meio) e `scripts/preprocessar.py` (`--plano-fase0`: capítulos com marcadores `[[p. N]]`, páginas escritas e excluídas com motivo; também lê o RIMA no ANALISAR).
- Fase 0.5: `scripts/extrair_imagens_eia.py` — a pasta de imagens do EIA (`imagens-do-EIA/`, com `indice.html`).
- Fase 1.5: `scripts/coletar_visuais.py` (plano e registro obrigatório) e `scripts/rasterizar.py`.
- Fase 2.5 e 2.7: `scripts/glossario.py` (glossário unificado) e `scripts/conferir_secoes.py` (conferências por script da etapa 1, voltas, ciclos da 3.5, texto montado).
- Fase 4: `scripts/marcacoes.py` (as marcações com colchetes balanceados; fonte única), `scripts/consolidar.py` (texto montado `trabalho/RIMA-rascunho.md`), `scripts/exportar_docx.py` (o `.docx` auditável), `scripts/guardar_versao_ia.py` (cópia intocada) e `scripts/ler_identificacao.py` (lê a identificação de um `.docx` ou de um HTML de acabamento).
- Etapa 2 do GERAR: `scripts/gerar_etapa2.py` (a etapa inteira, num comando), que chama
  `scripts/converter_docx_texto.py` (conversor `.docx` → texto limpo: recusas, perguntas,
  limpeza pela estrutura, integridade), `scripts/exportar_cartilha.py` (o HTML de acabamento, com
  `scripts/medir_layout.py`), `scripts/exportar_docx.py` (modo limpo), `scripts/gerar_pdf.py` (o
  PDF, com o log) e `scripts/conferir_documento.py` (as conferências sobre o documento real).
- Acabamento: `scripts/editor_acabamento.py` (o programa local do editor do HTML, com a página em
  `scripts/editor/`; grava os ajustes como exceção e gera a prévia).
- Etapa 3 do GERAR: `scripts/gerar_etapa3.py` (o HTML de acabamento → `RIMA.pdf`, num comando: guarda
  de estrutura, `gerar_pdf.py` e `conferir_documento.py` com a régua da etapa 3).
- `scripts/verificar_paleta.py` — verificador da paleta: as 20 cores oficiais e a **função geradora** dos tons de subseção.
- `scripts/verificar_marcadores.py` — tabela `marcador → some | fica`, a varredura de marcação não declarada no RIMA (`--rima-dir`) e a forma identificada no `.docx` auditável (`--docx`).
- `scripts/verificar_revisao.py` — Fase 3.7. Diff-gate do revisor de português (colchetes balanceados). `--autoteste` embutido.
- `scripts/tempo.py` — o tempo de cada fase em todos os modos (decisão 2.12): lê o relógio, separa trabalho e espera, grava a tabela no `relatorio-execucao.md` (GERAR, REESCREVER) ou na análise (ANALISAR).
- `scripts/verificar_gravacoes.py` — confere no código que todo texto que a skill grava sai em LF (decisão 11.10).
- `assets/paleta-oficial-hex.txt` — fonte canônica da paleta (não há outra).
- `ambiente/` — o ambiente fixado: `requirements.txt` + `ambiente.json`. `scripts/verificar_ambiente.py` confere a máquina contra ele (gate de ambiente).
- `assets/fontes/` — Source Serif 4, Source Serif 4 Display e Source Sans 3 (TTF, com as licenças OFL) e o `fonts.conf` hermético que o motor de PDF usa.
- `VERSOES.md` e `versoes/<versão>.sha256` — o registro de versões (uma linha por versão; a lista por arquivo de cada uma, cujo SHA-256 é a impressão digital da skill). `scripts/verificar_versao.py` — a trava de versão (decisão 13.4): falha se a skill mudou e a versão não subiu; `--registrar` no fechamento da leva.
- `docker/` — o container de referência (decisão 10.1): `Dockerfile` (python:3.13.15-slim-trixie com o
  Pango 1.57.1 compilado do código-fonte; impressões digitais no `ambiente.json`) e `render.sh`
  (`build` e qualquer comando dentro do container). Opcional para quem usa a skill: o `RIMA.pdf` sai na
  máquina de quem roda; o container só reproduz e confere (`gerar_pdf.py --container`).
- `scripts/construir_modelo_docx.py` — aplica ao `assets/modelo-referencia.docx` os estilos da skill (marcações, página de instruções, títulos, rodapé).
- `assets/modelo-referencia.docx` — ARTEFATO GOVERNADO: a identidade visual do `.docx`.
- ANALISAR: `scripts/converter_docx_pdf.py` (RIMA da skill em `.docx` → PDF sem design; recusa o Word com alterações propostas pendentes, 11.11), `scripts/achar_mapas_rima.py` (mapas obrigatórios pela legenda) e `scripts/conferir_achados.py` (confere e consolida os achados, grava a análise).
- REESCREVER: `scripts/preparar_reescrita.py` (a análise certa pela impressão digital; a pasta da passagem; cópia antes da revisão), `scripts/lista_correcoes_docx.py` (RIMA de terceiros: `correcoes-do-rima.docx`) e `scripts/escrever_alteracoes_docx.py` (RIMA da skill: alterações propostas no `.docx`, achados não corrigidos, cópia intocada da passagem).
- Subagentes (`.claude/agents/`): `classificador-eia` (Fase 0), `extrator-capitulo` (Fase 1/1.5), `redator-rima` (Fase 2, encaixe do glossário, correção e reescrita), `unificador-glossario` (Fase 2.5), `auditor-rima` (Fases 3/3.5), `revisor-portugues` (Fase 3.7); no ANALISAR, `conferente-rima` (mapa de grupos e uma das quatro conferências por invocação) e `leitor-rima` (uma lente de leitor por invocação).

**NUNCA apresente o rascunho como documento final.** Em qualquer modo, encerre lembrando
que o RIMA exige revisão e aprovação de profissional habilitado (com ART) antes de
qualquer protocolo. As marcações de rastreabilidade só saem na limpeza da etapa 2 do GERAR,
depois da revisão do engenheiro.
