# Modo ANALISAR — critica um RIMA pronto contra o EIA

Recebe o EIA e um RIMA **já pronto** (de terceiros ou da própria skill) e produz uma análise: o
que o RIMA omite, distorce, suaviza ou deixa inacessível a quem ele deveria servir. **Não
reescreve nem aprova** — aponta, com prova conferida por script. A análise alimenta o modo
REESCREVER e a revisão do responsável técnico.

Todo estado vive na **pasta do projeto** `projetos/<caso>/` (decisão 2.9): todo comando recebe
`--pasta-projeto projetos/<caso>`; os PDFs ficam onde estão e são só lidos. Caminhos de script:
`.claude/skills/rima/scripts/`.

## Entrada (decisões 11.1, 11.2 e 2.2)

- **O EIA é obrigatório.** Sem ele, **pare** e diga por quê: sem o EIA não se monta o mapa de
  grupos, a trava do aviso de grupo não avaliado não roda e nenhum achado consegue citar página.
- **O RIMA entra em PDF** — um arquivo ou vários (capa e partes). **Exceção:** o RIMA **da skill**
  pode vir em `.docx` (gerado ou editado pelo engenheiro); confirme com
  `ler_identificacao.py <arquivo.docx>` (saída 2 = não tem a identificação: **não é da skill** —
  RIMA de terceiros em `.docx` não é aceito: peça o PDF). Word com alterações propostas pendentes:
  o ANALISAR recusa (11.11).
- **Arquivo do órgão** (`orgaos/`), quando o usuário informar o órgão: vale aqui como no GERAR.
- O ANALISAR **não gera as fichas da Fase 1** (11.8): o mapa de grupos sai do texto dos capítulos.

## Abertura — pasta, carimbo, nome do RIMA, rótulos das partes

1. **Pasta do projeto:** a que o usuário der; se não der, pergunte. RIMA da skill em `.docx`:
   proponha a pasta que a identificação indica e peça só confirmação. Crie-a, se não existir,
   com `preparar_pasta_projeto.py --pasta-projeto projetos/<caso>`.
2. **Relógio e carimbo da rodada** (decisões 2.12 e 11.6), logo depois da pasta: o `tempo.py` abre
   o registro de tempo e imprime, na primeira linha, o carimbo (`AAAA-MM-DD-HHhMM`), usado em todos
   os passos:
   ```bash
   python .claude/skills/rima/scripts/tempo.py abrir --modo analisar --pasta-projeto projetos/<caso>
   ```
   A pasta da rodada é `trabalho/analisar/<nome>-<carimbo>/`. Analisar o mesmo RIMA de novo é
   outra rodada: nada da anterior é apagado. **Tempo de cada fase:** você nunca escreve uma hora.
   Abaixo, `tempo.py <comando>` abrevia `python .claude/skills/rima/scripts/tempo.py <comando>
   --pasta-projeto projetos/<caso>`. Toda pergunta ao usuário: `tempo.py espera "<a pergunta>"`
   logo antes (o script que para com saída 3 já anota); depois da resposta, antes de tudo,
   `tempo.py retoma`. Quem fecha o relógio é o `conferir_achados.py`, ao gravar a análise.
3. **Nome do RIMA e rótulo de cada parte** (11.6, complemento de 19/10): **proponha a partir dos
   nomes dos arquivos** e peça ao usuário que confirme **uma vez** (com `tempo.py espera` e
   `tempo.py retoma`). O nome vai no arquivo da
   análise (`analise-<nome>-…`): sem espaço nem acento (ex.: `RIMA-oficial-S11D`). Os rótulos vão
   nas citações `[RIMA <parte> p. <N>]`, **na ordem das partes**, que você confere pelos nomes —
   **não** pela ordem do `ls`/glob, que põe "RIMA_parte 2" antes de "RIMA_parte1". Ex. do S11D:
   `CAPA.pdf` → `Capa`; `RIMA_parte1.pdf` → `Parte 1`; `RIMA_parte 2.pdf` → `Parte 2`; … RIMA num
   arquivo só: sem rótulo (`[RIMA p. <N>]`).
4. **Anuncie a leitura** (ex.: "Recebi o EIA e o RIMA oficial em 8 PDFs. Vou rodar o ANALISAR na
   pasta projetos/S11D/, rodada 2026-11-03-14h30.").

## Preparação

Cada passo abaixo começa com `tempo.py fase "Preparação — <passo>"` (ex.: "Preparação — conversão
do Word", "Preparação — Fase 0 do EIA", "Preparação — texto do RIMA", "Preparação — mapas
obrigatórios", "Preparação — mapa de grupos").

1. **RIMA da skill em `.docx`** — primeiro passo, antes da Fase 0 (11.11): converta em PDF **sem
   design**, só para fixar as páginas; ele fica ao lado da análise, com o nome correspondente:
   ```bash
   python .claude/skills/rima/scripts/converter_docx_pdf.py <rima.docx> --pasta-projeto projetos/<caso> --saida analise-<nome>-<carimbo>.pdf
   ```
   Saída 2 (`RECUSA —`): repasse a mensagem como está; nada é analisado.
   Daqui em diante, "o RIMA" é esse PDF (um arquivo só, sem rótulo).
2. **EIA — Fase 0** (decisões 2.6 e 2.7, as mesmas do GERAR): se a pasta do projeto ainda não tem
   `trabalho/prestacao-de-contas-fase0.json` com a soma fechada, rode a Fase 0 de
   `modos/gerar.md` **inteira** (provas → `classificador-eia` → plano → `preprocessar.py
   --plano-fase0` → `prestar_contas_fase0.py conferir`), com as mesmas paradas: saída 1, a análise
   para; saída 3, faça ao usuário a pergunta impressa, palavra por palavra (o script já anotou o
   começo da espera; depois da resposta, `tempo.py retoma`), e só siga com "continuar". Se já existe (ex.: o GERAR rodou nesta pasta), reaproveite. Não rode a Fase 0.5
   nem a Fase 1.
3. **Texto do RIMA com as páginas marcadas**, pelo mesmo pré-processamento do EIA, **na ordem das
   partes**:
   ```bash
   python .claude/skills/rima/scripts/preprocessar.py "<parte 1>.pdf" "<parte 2>.pdf" … --pasta-projeto projetos/<caso> --destino trabalho/analisar/<nome>-<carimbo> --rotulos "Capa,Parte 1,Parte 2,…"
   ```
   (RIMA num arquivo só: sem `--rotulos`.) Confira que cada página do RIMA tem o seu marcador
   `[[p. <parte>:N]]`, N = posição da página no arquivo.
4. **Mapas obrigatórios pela legenda** (decisão 6.4):
   ```bash
   python .claude/skills/rima/scripts/achar_mapas_rima.py --pasta-projeto projetos/<caso> --nome <nome> --carimbo <carimbo> --rima "<parte 1>.pdf" … --partes "Capa,Parte 1,…"
   ```
5. **Mapa de grupos afetados, com o tipo de cada grupo** (decisões 9.1 e 11.7): invoque o
   `conferente-rima` com a tarefa `mapa de grupos` (pasta do projeto, pasta da rodada). Ele grava
   `mapa-de-grupos.md` a partir do **EIA**, nunca do RIMA, com a página de cada grupo, se o EIA
   avalia impacto sobre ele, o tipo e a página que sustenta o tipo. O mapa vem antes de tudo:
   decide **quais lentes de tipo** rodam.

## Leitura — especialistas independentes, em paralelo (decisões 11.3, 11.4 e 11.7)

`tempo.py fase "Leitura — conferências e lentes" --subagentes <4 + nº de lentes> --simultaneos <o mesmo número>`

Invoque **ao mesmo tempo**, cada um com **uma pergunta só**, todos com a pasta do projeto, a
pasta da rodada, os rótulos das partes e se o RIMA é da skill ou de terceiros (e o arquivo do
órgão, para a cobertura legal). Nenhum vê os achados dos outros.

- **As quatro conferências** (`conferente-rima`, sempre): `cobertura legal` (bloco A),
  `fidelidade ao EIA` (blocos B e C), `populações` (bloco D, todos os grupos do mapa),
  `comunicação` (bloco G e o parágrafo único: os dois mapas obrigatórios, por `mapas.json`). A
  régua é a do auditor do GERAR (`requisitos/checklist-auditoria.md`); a fidelidade **não exige**
  que o RIMA cite página: vai ao EIA conferir cada afirmação.
- **As lentes de leitor** (`leitor-rima`, terceira pessoa): as duas **fixas** — `morador da área
  diretamente afetada` e `liderança / associação local` — e **uma por tipo de grupo** presente no
  mapa (`indígena`, `quilombola`, `outras comunidades tradicionais`, `população urbana
  vulnerável`, `ribeirinho / pescador / extrativista`, ou o tipo novo que o mapa trouxer), sem
  limite de quantidade. Pergunta de toda lente: **"para uma pessoa desse grupo, o RIMA serve?"**.
  A lente julga **só o RIMA** (11.9): consulta o EIA apenas para dar a fonte de um achado que já
  identificou no RIMA; comparar o RIMA com o EIA é das quatro conferências.

Cada um grava `achados-<…>.json` na pasta da rodada. Confira, antes de seguir, que há um arquivo
por conferência e por lente; reinvoque só o que faltar.

## Conferência, consolidação e saída (decisões 11.5, 11.6, 9.2 e 6.4)

`tempo.py fase "Conferência e consolidação"`

```bash
python .claude/skills/rima/scripts/conferir_achados.py --pasta-projeto projetos/<caso> --nome <nome> --carimbo <carimbo> --rima "<parte 1>.pdf" … --partes "Capa,Parte 1,…" [--docx <rima.docx>]
```

(RIMA da skill: `--rima analise-<nome>-<carimbo>.pdf --docx <rima.docx>` — o cabeçalho grava a
impressão digital do `.docx` recebido, que é a que o REESCREVER confere.)

O script:
- confere **todo trecho**: a página existe e o trecho está nela, por **igualdade exata** depois de
  normalizar só o que o PDF estraga (espaços e quebras de linha, hífen de fim de linha,
  ligaduras, aspas e travessões, forma Unicode) — nada de comparação aproximada;
- confere a **prova** pelo que o achado compara: `EIA` (trecho do RIMA ou a busca no RIMA, e o
  trecho do EIA), `lei` (o inciso e o trecho ou a busca), `RIMA` (o trecho); **todo achado que
  menciona o EIA traz o trecho do EIA**;
- **achado cuja prova é a ausência no EIA** (`compara com: EIA, ausência` — aviso sem base, dado
  sem fonte; 11.6, complemento de 20/10): no lugar do trecho do EIA, a busca documentada no EIA;
  o script **refaz a busca de cada termo no texto inteiro do EIA** (sem diferença de maiúscula e
  de acento) e, se achar qualquer um, descarta com o motivo **"a busca documentada acha o termo
  no EIA"**. O achado mostra também as partes do EIA sem texto para buscar (Fase 0);
- o que falha **não some**: vai para **"Descartados pela conferência"**, com o motivo, fora das
  contagens e do REESCREVER;
- junta os achados sobre o **mesmo trecho** (trechos do RIMA que se sobrepõem na mesma página)
  num só, com as etiquetas de todos e a **severidade mais alta**; ordena por severidade;
- grava **`analise-<nome>-<carimbo>.md`** na raiz da pasta do projeto — nunca por cima de outra —
  e `achados-consolidados.json` na pasta da rodada;
- fecha o relógio da rodada (a última fase acaba quando a análise é gravada) e põe a tabela na
  própria análise, seção **"Tempo de cada fase"** (2.12).

**A análise traz:** o cabeçalho (RIMA, arquivos e SHA-256 de cada um — ou do `.docx` recebido —,
data e hora, versão da skill, rótulos confirmados); o resumo **"N achados; M descartados pela
conferência"**, por severidade, com **separados** dos graves comprovados por trecho: os da
**lacuna declarada pelo próprio RIMA** (9.2: falta da avaliação no EIA recebido, não falha do
RIMA) e os **por ausência no EIA** ("N achados por ausência no EIA, conferidos pela busca, não por
trecho"); os descartados por motivo; o tempo de cada fase; o mapa de grupos com o tipo; o que a Fase 0 leu do EIA; o
registro de cada conferência (ex.: inciso → página do RIMA); os achados; os descartados.

**Formato de cada achado:**
`[ACHADO <conferência ou lente> | <severidade> | compara com: <EIA | EIA, ausência | lei | RIMA>]`
o que está errado — "trecho do RIMA" `[RIMA <parte> p. <N>]` × "trecho do EIA"
`[EIA <VOL> p. <N>]` (ou a busca documentada), e, quando houver, a marca "lacuna declarada pelo
próprio RIMA", a linha de onde se resolve e a anotação "há aviso de inserção".

**Severidade** (11.5), pela escala, qualquer que seja a origem: **grave** — descumpre o art. 9º
ou contradiz o EIA (inciso ausente; impacto não evitável omitido; impacto suavizado ou
reclassificado; modalizador removido; aviso "o EIA não avalia X" sem base; dado sem fonte);
**moderado** — está, mas incompleto ou difícil de achar; **leve** — forma e linguagem, sem perda
de conteúdo.

**O RIMA diz "o EIA não avalia X"** (9.2 e 11.6, complementos de 20/10), três caminhos, nesta
ordem: (1) X aparece no EIA sem avaliação → grave, **lacuna declarada pelo próprio RIMA**, "não se
resolve no RIMA: depende de o EIA ser complementado"; (2) X não aparece no que foi lido, mas um
item do sumário que a skill não leu trataria dele → grave, também lacuna declarada, "não se
resolve no RIMA: depende de obter e ler o <item>"; (3) X não aparece no EIA e nenhum item não lido
trata dele → **aviso sem base**, grave, sem crédito, contado com os achados por ausência no EIA.

**Limite declarado** (vai à monografia): o script confere os termos que a IA listou na busca no
EIA, não as palavras que ela não procurou; por isso esses achados são contados à parte.

Apresente ao usuário o caminho da análise, a linha do resumo e os graves. **Não reescreve, não
aprova.** A correção é do modo REESCREVER, com o responsável técnico no comando. Revisão de
português não se aplica à análise (não é documento público).
