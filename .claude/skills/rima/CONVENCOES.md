# Convenções da skill `rima` — referência única

Documento de engenharia (não regulado). Fixa os contratos que TODOS os scripts e
agentes seguem, para não divergirem. Consolidado das rodadas de desenho.

## Pasta do projeto
Cada caso tem a sua pasta, `projetos/<caso>/` (decisão 2.9). Todo script que grava recebe
`--pasta-projeto` e não grava fora dela; os PDFs do EIA ficam onde estão e são só lidos.
Na raiz do caso: `RIMA-rascunho.docx` (o único Word editável), `relatorio-execucao.md`,
`metricas.md`, `versao-da-IA/`, `imagens-do-EIA/`, as análises e `rodadas-anteriores/`. O
estado da execução fica em `trabalho/` (capítulos, fichas, seções, `RIMA-rascunho.md`…).

## Versão e impressão digital da skill (decisão 13.4)
- **O número** mora só no `SKILL.md` (`**Versão da skill: N.N**`) e no registro `VERSOES.md`, uma
  linha por versão (versão, data, impressão digital, commits, o que mudou, entradas de decisão).
  Sobe uma vez por leva, no commit que fecha a leva; 5.0 só por decisão do autor.
- **A impressão digital da skill** é o SHA-256 da lista por arquivo `versoes/<versão>.sha256`:
  uma linha `<sha256>  <caminho>` (formato do `sha256sum`) por arquivo de `.claude/skills/rima/` e
  `.claude/agents/`, caminho relativo a `.claude/`, ordem dos bytes UTF-8 do caminho. Texto
  (`.md .py .js .css .html .json .txt .conf .sh`, `Dockerfile`) entra com `\r\n` → `\n`; binário
  (`.ttf .otf .docx .png`) byte a byte. Ficam fora `__pycache__/`, `*.pyc`, lixo de sistema e de
  editor e o próprio registro (`VERSOES.md`, `versoes/`). Não depende do Git. Extensão nova tem de
  ser classificada em `pasta_projeto.py`.
- **O que se grava** sai de `pasta_projeto.identificacao_skill()` e depende só da impressão
  digital: a versão cuja linha tem a impressão digital de agora; se nenhuma tem,
  `alterada depois da <última versão registrada>`; registro ausente ou ilegível,
  `sem versão registrada` — sempre com a impressão digital real e um `AVISO —` na saída.
- **Onde se grava:**

  | Arquivo | Origem (copiada do `.docx` de entrada) | A skill desta etapa |
  |---|---|---|
  | `RIMA-rascunho.docx` (etapa 1) | `rima-skill-versao`, `rima-skill-impressao` | — |
  | HTML de acabamento (`<meta>`) e `.docx` limpo (etapa 2) | as mesmas | `rima-skill-versao-etapa2`, `rima-skill-impressao-etapa2` |
  | `RIMA.pdf` (etapa 3) | — | propriedades `RimaSkillVersaoEtapa3`, `RimaSkillImpressaoEtapa3` (o WeasyPrint tira o hífen); o `RIMA.pdf.log` (todo PDF) e a seção da etapa 3 do `relatorio-execucao.md` |
  | `RIMA-rascunho.docx` reescrito (REESCREVER da skill) | as da origem, intocadas | `rima-skill-versao-reescrever`, `rima-skill-impressao-reescrever`; e o cabeçalho do `trechos-da-IA.md` |
  | análise; lista de correções (terceiros) | — | a linha "Versão da skill: … — impressão digital da skill …" |

  A impressão digital não é chave obrigatória da identificação (`ler_identificacao.py`): um
  arquivo da 4.0 não a tem e continua sendo da skill.
- **A trava:** `scripts/verificar_versao.py` falha se a skill mudou e a versão não subiu (e se o
  registro, a extensão, o nome ou o Git estiverem fora da regra). No meio de uma leva falha de
  propósito; no fechamento tem de dar 0. Roda no gate de ambiente do `SKILL.md` e no fechamento da
  leva; não é gancho do Git.

## Tempo de cada fase (decisão 2.12)
- `scripts/tempo.py` lê o relógio; a IA nunca escreve uma hora. Registro bruto por execução:
  `trabalho/tempo/<modo>-<carimbo>.jsonl` (uma linha por acontecimento, com fuso; só acrescenta; LF).
- A IA marca: `abrir` (imprime o carimbo da rodada no ANALISAR e no REESCREVER), `fase` no começo de
  cada fase (subagentes em paralelo: uma linha, com `--subagentes`/`--simultaneos`), `espera` antes
  de cada pergunta, `retoma` depois da resposta, `fechar` no fim. O script que pergunta (saída 3)
  anota o começo da espera; a Fase 0.5 anota o próprio começo e fim; as etapas 2 e 3 se cronometram
  por dentro.
- A tabela (Fase | Começo | Fim | Duração | Trabalho | Espera; datas `03/11/2026 14:30:05`; durações
  `1 h 02 min 05 s`; a lista das esperas embaixo) vai ao `relatorio-execucao.md` (GERAR; REESCREVER,
  "… — REESCREVER <carimbo>") ou à própria análise (ANALISAR). Esquecimento vira `AVISO —` na
  tabela; nunca faz a execução falhar.

## Arquivos de texto em LF (decisão 11.10)
Todo texto que a skill grava sai em LF: `write_text(..., newline="\n")`, `open(..., newline="\n")`,
`--eol=lf` no pandoc com `-o`. `scripts/verificar_gravacoes.py` confere o código e falha na gravação
que esquecer; a exceção (arquivo fora do Git, temporário ou binário) vai na lista dele, com o motivo.

## Estrutura do RIMA (10 seções)
Pré-textuais: Capa · Página de identificação · Sumário.
Seções: 1 Apresentação · 2 Objetivos e justificativas · 3 Caracterização do
empreendimento (3.1 Localização, 3.2 Alt. tecnológicas, 3.3 Alt. locacionais,
3.4 Descrição operacional por alternativa e fase) · 4 Áreas de influência ·
5 Diagnóstico ambiental (5.1 físico, 5.2 biótico, 5.3 socioeconômico) ·
6 Avaliação de impactos (6.1 implantação, 6.2 operação, 6.3 desativação) ·
7 Medidas mitigadoras e compensatórias · 8 Programas de monitoramento ·
9 Prognóstico (9.1 com, 9.2 sem, 9.3 com alternativas) · 10 Conclusões e recomendação.
Transversais: Glossário; Apresentação visual (mapas obrigatórios 3.1 e 4).
Arquivos de seção: `trabalho/rima/NN-nome.md` e `NNx-nome.md` para subdivisão
(ex.: `05a-`, `05b-`, `05c-` no Diagnóstico). Dois dígitos, zero à esquerda. Pré-textuais
escritos pela IA: `00-capa.md` e `00-identificacao.md`.
**Nunca referenciar seção por número solto em código/prompt — citar o inciso e
resolver pelo mapa inciso→seção.**

## Títulos e numeração (decisão 4.8)
- No texto montado, a seção é `## N. Título` (escrita pelo `consolidar.py`); a subseção N.M é
  `###`, a N.M.P é `####`, e assim por diante: **o nível acompanha o número**.
- Dentro das Seções 1 a 10, **todo título de 2º nível para baixo começa com o número**
  (`3.1`, `5.3.2`…). Exceções: Capa, Página de identificação, Sumário e Glossário (a página
  de identificação usa títulos **sem número**).
- Seções sem subseção obrigatória (1, 2, 4, 7, 8, 10): as subseções começam em x.1 e não
  pulam. Seções com obrigatórias (3: 3.1–3.4; 5: 5.1–5.3; 6: 6.1–6.3; 9: 9.1–9.3): as
  obrigatórias mantêm o número; as extras continuam depois da última, sem pular. Em todos os
  níveis, x.y.1, x.y.2… sem pular nem repetir.
- O texto de abertura sem título (antes da primeira subseção) não consome número.
- Na Seção 5 dividida, o redator de cada parte escreve o título numerado da parte
  (`### 5.1 Meio físico`); o `consolidar.py` não insere título próprio e só apaga, no topo de
  cada arquivo, o título que repete a própria seção (número **e** nome).

## Citação de página (formato canônico único)
`[EIA <VOL> p. <N>]` — VOL = rótulo legível (ex.: `Vol I-A`); N = só o número.
Volume único: `[EIA p. N]`. Faixas/listas: `[EIA Vol I-A p. 432-435]`,
`[EIA Vol V-A p. 308; 312]`. Dado lido de figura rasterizada: sufixo ` · fig`
(`[EIA Vol V-A p. 198 · fig]`). Proibido rótulo duplicado/cru.
**Página de anexo do EIA:** `[EIA Anexo <item do sumário> p. <N>]`, ex.: `[EIA Anexo XVIII-E p. 3]`.
O item é o número **no sumário do EIA**, ligado ao arquivo pelo conteúdo na Fase 0 — **nunca o
nome do arquivo**; N é a posição da página no arquivo. Item com mais de um arquivo: o número do
arquivo entre parênteses, na ordem registrada pela Fase 0 (`[EIA Anexo III-A (2) p. 1]`). O
rótulo de cada arquivo está em `trabalho/classificacao-fase0.json`.

## Marcações: elementos identificados por tipo (decisão 7.2)
A IA escreve as marcações como texto entre colchetes; o `consolidar.py` lê cada uma com os
**colchetes balanceados** (`scripts/marcacoes.py`, fonte única) e grava no texto montado a
**forma identificada** — span do pandoc com o estilo do tipo, ex.
`[[PENDÊNCIA: …]]{custom-style="Pendencia"}`. No Word, cada tipo é um **estilo de caractere**
com a aparência do texto ao redor (design 5.1: sem desenho próprio). A limpeza da etapa 2
(`converter_docx_texto.py`) apaga **pelo tipo**, nunca procurando colchete no texto.

| Tipo | A IA escreve | Estilo no Word | Forma no texto de origem | Some / fica |
|---|---|---|---|---|
| citação de página do EIA | `[EIA Vol I-A p. 432]` | `CitacaoEIA` | `[[EIA Vol I-A p. 432]]{custom-style="CitacaoEIA"}` | some |
| pendência | `[PENDÊNCIA: …]` | `Pendencia` | `[[PENDÊNCIA: …]]{custom-style="Pendencia"}` | some |
| sugestão de imagem | `[SUGESTÃO DE IMAGEM: <tipo>]` | `SugestaoImagem` | `[[SUGESTÃO DE IMAGEM: …]]{custom-style="SugestaoImagem"}` | some |
| aviso de mapa obrigatório | `[INSERIR AQUI O MAPA DE LOCALIZAÇÃO]`, `[INSERIR AQUI O MAPA DAS ÁREAS DE INFLUÊNCIA]` | `AvisoMapaObrigatorio` | `[[INSERIR AQUI O MAPA …]]{custom-style="AvisoMapaObrigatorio"}` | some |
| rótulo de impacto irreversível (prosa) | `[IMPACTO IRREVERSÍVEL]` | `RotuloIrreversivel` | `[[IMPACTO IRREVERSÍVEL]]{custom-style="RotuloIrreversivel"}` | fica |
| rótulo de impacto irreversível (célula) | `[IRREVERSÍVEL]` | — (texto puro: `custom-style` em célula vaza como texto cru) | `[IRREVERSÍVEL]` | fica |
| página de instruções | (escrita pelo `exportar_docx.py`) | parágrafo `PaginaInstrucoes`, título `PaginaInstrucoesTitulo` | — (só no `.docx`) | some |

Saíram `MarcadorEIA`, `MarcadorPendencia`, `MarcadorFigura` e o marcador `[FIGURA SUGERIDA]`
(6.1): a IA não insere nem escolhe imagem.

Regras:
- **Nenhuma marcação nova tem colchete dentro** (7.1). A pendência pode conter uma citação
  (vira um elemento com outro dentro), mas a sugestão de imagem e os avisos de mapa, não.
- **Marcação nunca entre crases** (4.3): o redator não escreve; se escrever, o `consolidar.py`
  tira o par de crases colado à marcação, e ela vira elemento normal. Nenhum estilo é aplicado
  dentro de código.
- `[PENDÊNCIA: …]` é ferramenta do intermediário: some na limpeza. Evidência de lacuna que
  precisa chegar ao leitor vive em prosa ou estrutura (célula vazia), nunca só na pendência.
- **`não se aplica`** (célula): prosa real, minúsculas, por extenso, **sem citação** —
  julgamento sobre a estrutura da tabela. Permanece em tudo.
- **Célula vazia = lacuna**: a ausência é o dado. O auditável a deixa vazia. **Célula de
  cabeçalho vazia** fora da primeira (o canto) é coluna sem nome e não deveria existir: o
  redator a nomeia pelo que o EIA diz ou escreve `[PENDÊNCIA]` (7.4).

> **Tabela declarativa `marcador → some | fica`**, verificada por
> `scripts/verificar_marcadores.py`. Marcação nova é obrigada a declarar de que lado está. O
> lado "some" é testado pelo caminho real da limpeza (texto de exemplo → `.docx` → conversor →
> HTML e `.docx` limpo), e o "fica" também (7.1).

## Sugestão de imagem e avisos de mapa (decisões 6.1 e 6.4)
- `[SUGESTÃO DE IMAGEM: <tipo>]` — onde uma imagem ajudaria, só o **tipo** (ex.: "um mapa
  mostrando a cava e as comunidades vizinhas"). Sem citação, sem colchete dentro, sem limite de
  quantidade. **Só fala do que já está no texto ao redor** (regra só do redator; não há
  conferência automática). Não é afirmação de fato.
- Avisos de mapa obrigatório, textos fixos: `[INSERIR AQUI O MAPA DE LOCALIZAÇÃO]` na
  subseção 3.1 e `[INSERIR AQUI O MAPA DAS ÁREAS DE INFLUÊNCIA]` na Seção 4. Somem na limpeza;
  o mapa que faltar é perguntado na etapa 2.
- A imagem entra pelo **engenheiro**, a partir da pasta `imagens-do-EIA/`, onde cada figura
  tem a legenda pronta com o crédito `Fonte: EIA <VOL>, <TIPO> <número>, p. <N>` (6.3, item 11).
  O crédito sai da cartilha, como as citações; a rastreabilidade fica na pasta de imagens.

## Capa e aviso de rascunho (decisões 6.5 e 6.6)
- Campos da capa (empreendimento, empreendedor, empresa elaboradora, município/UF, órgão
  licenciador): **do EIA, com citação, ou `[PENDÊNCIA]`**. Nunca valor provisório. **Mês e ano
  saem sempre como `[PENDÊNCIA]`**. Escritos pelo redator em `trabalho/rima/00-capa.md`.
- O único aviso de rascunho é a frase fixa da capa: "Este documento é um rascunho e exige
  revisão e aprovação de profissional habilitado, com ART, antes de qualquer protocolo." Só o
  engenheiro a apaga. Saíram a nota antiga, o "— RASCUNHO PARA REVISÃO" do subtítulo, o rodapé
  de rascunho do modelo e a linha de data de geração (que foi para as propriedades do `.docx`).

## Destaques (fenced div do pandoc, custom-style)
- `::: {custom-style="ImpactoResidual"}` … `:::` — **obrigatório** (inciso VI). O impacto
  residual **não é box**: é estilo de parágrafo. **Um parágrafo = um impacto** (3.3); vários
  impactos, vários parágrafos, cada um com a etiqueta. Contagem e auditoria por parágrafo.
- `::: {custom-style="DadoChave"}` … `:::` — **um único par** por box: o número sozinho na
  primeira linha (unidade-símbolo junto: `%`, `km²`, `ha`, `t`…), a legenda na segunda (unidade
  por extenso abre a legenda), legenda ≤ 60 caracteres contando espaços e a unidade. O número
  aparece **no parágrafo ou na tabela imediatamente antes do box**, com o mesmo valor, unidade e
  modalizador; o box vem **logo depois** desse bloco (mesmo no fim da subseção), **nunca
  amontoado na abertura da seção**; **dois dados-chave seguidos são proibidos** (4.6). No Word,
  número e legenda ficam no mesmo parágrafo, separados por quebra de linha manual (4.2).
- `::: {custom-style="Conceito"}` … `:::` — o termo explicado vai **em negrito** (4.7); se o
  termo está no glossário, o box **começa com a definição do glossário, palavra por palavra**,
  e depois continua explicando (4.9).
- Box (DadoChave, Conceito) e impacto residual contêm **só parágrafos, nunca lista** (4.1). A
  exportação para o Word confere: parágrafos com cada etiqueta no texto de origem = no `.docx`.

## Regra estrutura-vs-prosa (redator)
Conteúdo enumerável / comparável / com correspondência (impacto→medida,
programa→indicador, alternativa×item) → **tabela ou lista**, com citação **em cada
linha/item**. Explicação/raciocínio → prosa. **Cada célula preserva o modalizador**
(`estima-se`, `previsto`, `provável`, `~`, `cerca de`) — concisão não troca hipótese
por afirmação categórica.

## Princípio: as travas de honestidade valem só para o que a IA produz
O engenheiro que assina a ART pode mudar **tudo** no conteúdo do RIMA; a responsabilidade é
dele. As travas de honestidade e auditabilidade (ancore ou cale-se, modalizador, silêncio é
mentira, trava do aviso de grupo não avaliado, diff-gate, auditoria, conferências por
script) valem **só para o que a IA produz**: servem para saber de onde veio cada coisa que a
IA escreveu e ter certeza de que ela trabalhou certo. **Não vigiam o engenheiro.** A etapa
que recebe o trabalho dele não audita nem julga conteúdo; só confere se a transformação saiu
tecnicamente íntegra.

## Regra de re-auditoria de alteração de conteúdo (conteúdo × forma)
Conteúdo = fatos, números, afirmações, cobertura. Forma = leiaute, estilo e
linguagem de superfície. **Alteração de conteúdo feita pela IA** (Fase 3.5, Fase 3.7,
modo REESCREVER) **volta à auditoria e re-audita; etapa pós-auditoria opera só sobre
forma.** A regra **não vale para as edições do engenheiro** (princípio acima). Revisão de
PT = forma-linguagem (guardada pelo diff-gate).

## Grupos afetados — trava do aviso de grupo não avaliado
- **Grupo que o EIA não menciona** → a skill é cega → o RIMA omite (limitação assumida).
- **Grupo que o EIA cita sem avaliar o impacto** → o RIMA registra, **neutro e ancorado**:
  "O EIA menciona X `[EIA p. N]`, mas não avalia impactos sobre ela" (a âncora prova
  que é este caso; a limpeza a remove, o leitor lê só o aviso neutro).
- **Item do sumário do EIA que a skill não leu** (ausente, que não abre ou sem texto legível)
  e cujo título trata de X — grupo humano ou não (cavernas, fauna…): no lugar do aviso "o EIA
  não avalia o impacto sobre X" vai a pendência (9.2):
  `[PENDÊNCIA: a avaliação do impacto sobre <X> pode estar no <item> (<título do item>), listado no sumário do EIA, mas que a skill não leu: <não está nos arquivos recebidos | não abre | não tem texto legível>.]`
  A lista desses itens está em `trabalho/prestacao-de-contas-fase0.json` (`itens_nao_lidos_92`).
- Falta de dado técnico → só no intermediário (`[PENDÊNCIA]`), fora da cartilha.

## Modalizadores (classe congelada pelo diff-gate)
pode, poderá, poderia, provável, prováveis, possível, potencial, estima-se, prevê-se,
previsto, esperado, tende a, deverá, em tese, ~, cerca de, aproximadamente.

## Ordem que não pode inverter (supressão de coluna × lacuna) — etapa 2
O conversor marca a lacuna (célula de corpo vazia **na origem**: a sentinela `∅LACUNA∅`, nunca
no cabeçalho — 7.4) → o `exportar_cartilha.py` **suprime a coluna inteiramente vazia** → a marca
sobrevive só nas células que restaram e vira "não informado no EIA". Injetar o texto da lacuna
antes de suprimir faria a coluna de lacunas deixar de estar vazia e **não** ser suprimida — o
oposto do decidido. Por isso a sentinela conta como vazio na hora de suprimir.

## Paleta
Fonte canônica única: `assets/paleta-oficial-hex.txt`. **Cada seção tem exatamente duas
cores** (principal + limite); os tons de subseção **não existem como valores fixos** — são
interpolados conforme quantas subseções houver naquele RIMA. Verificada por
`scripts/verificar_paleta.py` (20 cores + a **função geradora**, nunca uma lista de tons).

## Entregáveis da etapa 1 do GERAR
`RIMA-rascunho.docx` (auditável e editável, com a página de instruções e a identificação nas
propriedades) · `imagens-do-EIA/` (pasta de imagens, com `indice.html`) ·
`versao-da-IA/gerar/` (cópia intocada: `RIMA-rascunho-IA.md`, `RIMA-rascunho-IA.docx`,
`SHA256.txt`). A etapa 1 **não gera** cartilha nem `.docx` limpo.

## Entregáveis da etapa 2 do GERAR
`RIMA-acabamento.html` (o HTML de acabamento; `<meta>` com a identificação) com as imagens em
`RIMA-acabamento-imagens/`, ao lado, e `RIMA-rascunho-limpo.docx` (identificação + marca de
limpo, somente leitura recomendado; devolvido à etapa 2, é recusado). Os dois saem do mesmo texto
limpo (`trabalho/acabamento/texto-limpo.md`); o HTML publicado fica também intocado em
`trabalho/acabamento/RIMA-acabamento-etapa2.html` (a guarda de estrutura do editor e da etapa 3).
Etapa 2 de novo: a rodada anterior vai para `rodadas-anteriores/`.

## Acabamento e etapa 3 do GERAR
O editor (`editor_acabamento.py`, programa local) grava no próprio `RIMA-acabamento.html` os ajustes
do menu, como atributos `data-ajuste-tamanho|posicao|lado|quebra|tabela` no elemento, e as correções
de texto; a prévia vai para `trabalho/previa/`. A etapa 3 entrega `RIMA.pdf` e `RIMA.pdf.log` na
raiz. Deck de audiência e `apresentador-rima`/`exportar_pptx`/`roteiro.md`
REMOVIDOS.
