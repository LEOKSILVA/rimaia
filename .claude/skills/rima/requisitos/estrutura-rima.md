# Estrutura obrigatória do RIMA

> **CONTEÚDO REGULADO** — Este arquivo codifica **exigência legal**: define o que o RIMA deve
> conter, a partir do art. 9º da Resolução CONAMA nº 01/1986. Alterações aqui mudam a
> conformidade de **todo** RIMA que a skill gerar — altere com cuidado e registre o motivo.
> **Não exige aprovação externa para ser alterado.** Confira sempre contra o texto oficial
> vigente e contra as exigências do órgão licenciador do caso.
>
> Versão: 0.7 | Última alteração: 2026-10-19 | Motivo: onda de conteúdo da skill 4.0 (`decisoes-arquitetura.md` 13.2). As subseções 3.1 e 4 continuam obrigatoriamente ilustradas; muda quem ilustra (o engenheiro, no Word) e como a IA garante que o mapa não seja esquecido: no rascunho ela escreve o aviso de inserção, que substitui a `[PENDÊNCIA]` de mapa não identificado (6.4). O parágrafo do crédito de fonte em "Apresentação visual" é substituído pelo texto da 13.2, item 3: a legenda pronta, com o crédito no formato `Fonte: EIA <VOL>, <TIPO> <número>, p. <N>`, vive na pasta de imagens do EIA, quem insere a imagem é o engenheiro, e o crédito sai da cartilha como as citações de página (6.1; 6.3, item 11; 13.1; 13.2, item 3).
>
> **Escopo deste arquivo**: define **o que** o RIMA deve conter e em que ordem — o
> requisito, que decorre da lei. **Como redigir** — formato de apresentação, uso de
> tabelas e listas, destaques visuais — não é matéria deste arquivo: vive nas
> instruções do redator, e é cobrado pelo `checklist-auditoria.md`. Exceção: exigência
> de ilustração que decorre do próprio parágrafo único (os mapas obrigatórios de 3.1 e
> 4) permanece aqui, por ser requisito legal e não escolha editorial.

O RIMA refletirá as conclusões do EIA e conterá, no mínimo, os elementos pré-textuais e
as **dez seções** abaixo, nesta ordem. Cada seção lista o que deve conter e de quais
capítulos típicos do EIA a informação costuma vir.

**As dez seções e as subseções numeradas abaixo são obrigatórias.** É proibido ocultar,
renumerar, fundir ou excluir qualquer uma delas — mesmo que o EIA não traga material
para ela. Seção sem material no EIA é preenchida com declaração explícita de ausência
e `[PENDÊNCIA]`, nunca omitida (ver "Regra de seção sem material", ao final).

É **permitido** criar subseções e subsubseções além das previstas, e isso é encorajado:
quanto melhor a hierarquia, melhor o documento. Cuidar apenas para (a) não seccionar
em excesso e (b) não criar subseção que atrapalhe a lógica das seções obrigatórias.
Seções extras de primeiro nível só para casos estritamente específicos que as exijam,
e sem quebrar a numeração das obrigatórias.

---

## Mapa inciso → seção (art. 9º, CONAMA 01/86)

Este mapa é a régua de cobertura legal. O auditor verifica **por inciso**, não por título.

| Inciso | Exigência (resumo) | Seção de destino |
|---|---|---|
| I | Objetivos e justificativas; relação e compatibilidade com políticas setoriais, planos e programas governamentais | 2 |
| II | Descrição do projeto e alternativas tecnológicas e locacionais, especificando para cada uma, nas fases de construção e operação: área de influência; matérias-primas e mão de obra; fontes de energia; processos e técnicas operacionais; prováveis efluentes, emissões, resíduos e perdas de energia; empregos diretos e indiretos | 3 e 4 |
| III | Síntese dos resultados do diagnóstico ambiental da área de influência | 5 |
| IV | Prováveis impactos da implantação e operação, considerando o projeto, suas alternativas e os horizontes de tempo de incidência, indicando métodos, técnicas e critérios de identificação, quantificação e interpretação | 6 |
| V | Qualidade ambiental futura da área de influência, comparando as situações decorrentes do projeto e de suas alternativas, e a hipótese de não realização | 9 |
| VI | Efeito esperado das medidas mitigadoras sobre os impactos negativos, **mencionando os que não puderem ser evitados** e o grau de alteração esperado | 7 |
| VII | Programa de acompanhamento e monitoramento dos impactos | 8 |
| VIII | Recomendação quanto à alternativa mais favorável (conclusões e comentários de ordem geral) | 10 |
| Parágrafo único | Objetividade, linguagem acessível, ilustração por mapas, cartas, quadros, gráficos e demais técnicas de comunicação visual | Elementos transversais |

---

# Elementos pré-textuais

## Capa

Página própria, exclusiva. Contém título e subtítulo do relatório e as informações
adjacentes essenciais de identificação: nome do empreendimento, empreendedor, empresa
elaboradora do estudo, município/UF, mês e ano. Nenhum outro conteúdo divide a página
com a capa.

Fonte típica no EIA: capa e folha de rosto do próprio EIA.

## Página de identificação

Página própria, imediatamente após a capa. Dois blocos:

- **Identificação do empreendimento e do empreendedor**: razão social, CNPJ, endereço,
  representante legal, contato. Descrição sumária da atividade e do porte.
- **Identificação da empresa responsável pela elaboração do EIA** e dos profissionais
  responsáveis: equipe técnica, formação, registro profissional e ART/registro de cada
  um, quando o EIA os informar.

Fonte típica no EIA: folha de rosto, capítulo de identificação, capítulo de equipe
técnica.

> **Regra dura**: nome, registro profissional, CNPJ e ART **nunca** são inferidos,
> completados ou deduzidos. Ou constam no EIA com página citada, ou entram como
> `[PENDÊNCIA: dado de identificação não localizado no EIA]`. Este é o bloco de maior
> risco de invenção de dado do documento inteiro.

## Sumário

Página própria, após a identificação e antes da Seção 1. Lista todas as seções e
subseções presentes no documento, com a respectiva página. Navegável: cada entrada
remete ao ponto correspondente do texto.

Gerado automaticamente na diagramação a partir da hierarquia de títulos — nunca
redigido à mão.

---

# Seções

## Seção 1 — Apresentação

*(Seção nova — não tem correspondente na estrutura anterior. Não decorre de inciso
específico do art. 9º; decorre do parágrafo único, que exige que o documento seja
compreensível pelo público a que se destina.)*

Abertura do documento, orientada ao leitor leigo. Deve conter:

- o que é este documento e para que serve;
- o que é um EIA, o que é um RIMA e qual a relação entre os dois (o RIMA é a síntese
  do EIA em linguagem acessível; na essência não pode divergir dele);
- em que etapa do licenciamento ambiental o documento se insere;
- como o documento está organizado e como lê-lo;
- como a população pode se manifestar e participar do processo, e por que essa
  participação importa.

Fonte típica no EIA: capítulos introdutórios, capítulo de aspectos legais. Boa parte
desta seção é contextual e não factual sobre o empreendimento — quando a afirmação for
sobre o empreendimento ou sobre o processo específico, exige citação de página como
qualquer outra.

> **Proibido**: tom publicitário, promocional ou de defesa do empreendimento. Esta
> seção apresenta o documento, não vende o projeto. Se a Apresentação elogia o
> empreendimento, ela está errada.

## Seção 2 — Objetivos e justificativas do empreendimento

*(Vem da Seção 1 da estrutura anterior — conteúdo preservado.)*

**Atende o inciso I.**

Objetivos do empreendimento; justificativa da sua necessidade; relação e
compatibilidade com políticas setoriais, planos e programas governamentais (federais,
estaduais e municipais).

Fonte típica no EIA: capítulos introdutórios, caracterização do empreendimento,
aspectos legais.

## Seção 3 — Caracterização do empreendimento

*(Vem da Seção 2 da estrutura anterior, dividida. A antiga Seção 2 continha, num bloco
só, a descrição do projeto + a área de influência + a enumeração do inciso II. A área
de influência migra para a Seção 4; a enumeração fica aqui, em 3.4.)*

**Atende o inciso II (parte).**

Descrição do projeto: o que será feito, de que porte, com que cronograma e em que
fases.

### 3.1 Localização

Onde o empreendimento será implantado: município(s), UF, coordenadas, acessos,
confrontações, e a relação com o que existe ao redor (áreas urbanas, unidades de
conservação, terras indígenas, territórios quilombolas, corpos d'água, infraestrutura).

Esta subseção é **obrigatoriamente ilustrada** por mapa de localização. Quem insere o mapa é o
engenheiro; no rascunho, a IA deixa aqui o aviso de inserção `[INSERIR AQUI O MAPA DE LOCALIZAÇÃO]`.

Fonte típica no EIA: caracterização do empreendimento, mapas e plantas, capítulo de
localização.

> **Uso a jusante**: os dados desta subseção (tipo de empreendimento + município)
> alimentam a conferência de grupos afetados e a verificação de interfaces do
> licenciamento. Extrair sempre, com página citada, ainda que o texto final seja curto.

### 3.2 Alternativas tecnológicas

As alternativas de tecnologia estudadas, o que distingue uma da outra, e o critério
pelo qual a escolhida foi escolhida. Incluir a alternativa adotada como uma das
alternativas comparadas.

Fonte típica no EIA: estudo de alternativas.

### 3.3 Alternativas locacionais

As alternativas de local estudadas, o que distingue uma da outra, e o critério de
escolha. Incluir a alternativa adotada.

Fonte típica no EIA: estudo de alternativas.

### 3.4 Descrição operacional — por alternativa e por fase

*(Subseção obrigatória. Sem ela, a enumeração do inciso II fica sem endereço: 3.1 a 3.3
não a comportam.)*

Para **cada alternativa** e para **cada fase (construção e operação)**, o inciso II
exige explicitamente:

- matérias-primas e mão de obra;
- fontes de energia;
- processos e técnicas operacionais;
- prováveis efluentes, emissões, resíduos e perdas de energia;
- empregos diretos e indiretos a serem gerados.

Quando o EIA só detalhar a alternativa adotada — o que é frequente —, dizer isso
explicitamente e registrar `[PENDÊNCIA]` para as demais. Não preencher por analogia.

Fonte típica no EIA: caracterização do empreendimento, processos produtivos, balanço
de massa e energia, capítulo de efluentes e resíduos.

## Seção 4 — Áreas de influência

*(Vem da Seção 2 da estrutura anterior, onde a área de influência estava dentro da
descrição do projeto. Agora tem seção própria.)*

**Atende o inciso II (parte).**

Delimitação e justificativa das áreas de influência: ADA (área diretamente afetada),
AID (área de influência direta) e AII (área de influência indireta). Para cada uma: o
que a define, qual o critério de delimitação, e que extensão tem. Quando o EIA delimitar
áreas distintas por meio (físico, biótico, socioeconômico), apresentar essa distinção.

O inciso II pede a área de influência **por alternativa**; quando o EIA só a delimita
para a alternativa adotada, declarar.

Esta seção é **obrigatoriamente ilustrada** por mapa das áreas de influência. Quem insere o
mapa é o engenheiro; no rascunho, a IA deixa aqui o aviso de inserção
`[INSERIR AQUI O MAPA DAS ÁREAS DE INFLUÊNCIA]`.

Fonte típica no EIA: capítulo de definição de áreas de influência, mapas.

> **Uso a jusante**: a lista de comunidades, localidades e grupos contidos em cada área
> é o insumo da conferência de populações afetadas. Extrair com página citada.

## Seção 5 — Diagnóstico ambiental

*(Vem da Seção 3 da estrutura anterior — conteúdo preservado, agora explicitamente
subdividido pelos três meios.)*

**Atende o inciso III.**

Síntese dos resultados dos estudos de diagnóstico ambiental da área de influência.
É a fotografia do "como está hoje", antes do empreendimento. Síntese: o EIA aqui tem
centenas de páginas; o RIMA traz o resultado, não o método de campo.

### 5.1 Meio físico

Clima, geologia, geomorfologia, solos, recursos hídricos (superficiais e subterrâneos),
qualidade do ar, ruído.

### 5.2 Meio biótico

Flora, fauna, ecossistemas, áreas de preservação permanente, unidades de conservação,
espécies ameaçadas, endêmicas ou de interesse.

### 5.3 Meio socioeconômico

População, dinâmica demográfica, economia, uso e ocupação do solo, infraestrutura e
serviços, saúde, patrimônio histórico, arqueológico e cultural, e comunidades
tradicionais (indígenas, quilombolas, ribeirinhas, extrativistas, pesqueiras) quando
presentes.

> **Regra de cobertura**: o EIA é a fonte, mas o silêncio do EIA sobre um grupo não é
> prova de sua ausência. Quando a localização (3.1) ou as áreas de influência (4)
> indicarem a possibilidade de um grupo que o diagnóstico não trata, isso é registrado
> como `[PENDÊNCIA: diagnóstico socioeconômico não aborda X]` — não como ausência do
> grupo. O RIMA não afirma inexistência que o EIA não demonstrou.

Fonte típica no EIA: capítulos de diagnóstico, geralmente os mais extensos do estudo.

## Seção 6 — Avaliação dos impactos ambientais

*(Vem da Seção 4 da estrutura anterior. A antiga tratava as fases numa lista só —
planejamento, implantação, operação e desativação; agora são subseções.)*

**Atende o inciso IV.**

Os prováveis impactos ambientais, considerando o projeto, **suas alternativas** e os
**horizontes de tempo de incidência**. Deve indicar os **métodos, técnicas e critérios**
adotados para identificação, quantificação e interpretação dos impactos — em linguagem
acessível, mas presentes: o inciso IV os exige, e o leitor tem direito de saber como se
chegou àquelas conclusões.

Para cada impacto, distinguir: natureza (positivo/negativo), meio afetado, magnitude,
reversibilidade e horizonte de tempo.

### 6.1 Fase de implantação

Impactos da construção/instalação. Inclui também os impactos que ocorrem **antes da
obra começar**, quando o EIA os identificar: expectativa da população, especulação
fundiária, movimentação de terras e desmobilização de moradores. A estrutura anterior
deste arquivo listava "planejamento" como fase própria; aqui esses impactos são
descritos em 6.1, por serem contínuos com a implantação e por o inciso IV não os
destacar.

### 6.2 Fase de operação

Impactos do funcionamento.

### 6.3 Fase de desativação

**Obrigatória quando o empreendimento tem desativação, encerramento ou fechamento
previsível** — mineração, aterro sanitário, barragem, termelétrica, entre outros. O
gatilho é o **tipo de empreendimento**, identificado em 3.1, e não o fato de o EIA
trazer ou não um capítulo sobre o tema: se o empreendimento tem fim previsível e o EIA
silencia, isso é uma `[PENDÊNCIA]` a ser declarada nesta subseção, não uma subseção
inexistente.

Impactos do encerramento das atividades e do período posterior a ele: passivos
remanescentes, recuperação de áreas degradadas, estabilidade de estruturas deixadas no
local, destino da mão de obra e efeitos econômicos sobre o município, e uso futuro da
área.

Motivo de existir: em empreendimentos com fim previsível, a desativação concentra os
impactos de prazo mais longo e menor reversibilidade de todo o projeto. Sem esta
subseção, esses impactos não teriam onde ser descritos — 6.1 e 6.2 tratam de um
empreendimento em funcionamento.

Empreendimento sem desativação previsível (ex.: rodovia, adutora): declarar a não
aplicabilidade em uma linha, com justificativa. Não omitir a subseção sem dizer nada.

Fonte típica no EIA: capítulo de avaliação de impactos, frequentemente com matriz de
impactos.

> **Cobertura obrigatória**: todo impacto relevante identificado no EIA aparece aqui.
> Impacto que existe no EIA e não existe no RIMA é omissão, não síntese.

## Seção 7 — Medidas mitigadoras e compensatórias

*(Vem da Seção 6 da estrutura anterior — conteúdo preservado integralmente. Sobe da
posição 6 para a 7 e passa a vir antes do prognóstico, o que é mais lógico: o
prognóstico já pressupõe as medidas aplicadas.)*

**Atende o inciso VI.**

Descrição do efeito esperado das medidas mitigadoras previstas em relação aos impactos
negativos, **mencionando expressamente aqueles que não puderam ser evitados** e o grau
de alteração esperado. Incluir as medidas compensatórias previstas.

> **Exigência legal literal e não negociável**: o inciso VI obriga o RIMA a dizer quais
> impactos negativos **não puderam ser evitados**. Um RIMA que só lista medidas e omite
> os impactos residuais descumpre a lei — e é exatamente o tipo de omissão que faz o
> documento parecer melhor do que é. O título da seção não carrega essa obrigação; ela
> vive aqui.

Cada impacto negativo da Seção 6 deve ter destino explícito nesta seção: medida
associada, ou declaração de que é residual e em que grau.

Fonte típica no EIA: capítulo de medidas mitigadoras e compensatórias.

## Seção 8 — Programas de monitoramento ambiental

*(Vem da Seção 7 da estrutura anterior — conteúdo preservado.)*

**Atende o inciso VII.**

O programa de acompanhamento e monitoramento dos impactos: quais programas existem, o
que cada um acompanha, indicadores, periodicidade em termos gerais e, quando o EIA
informar, os responsáveis pela execução.

Fonte típica no EIA: capítulo de programas ambientais.

## Seção 9 — Prognóstico ambiental

*(Vem da Seção 5 da estrutura anterior, que exigia a comparação entre o projeto, suas
alternativas e a não realização. A subdivisão em 9.1/9.2/9.3 preserva as três.)*

**Atende o inciso V.**

Caracterização da qualidade ambiental futura da área de influência: como a região
tende a ficar em cada situação. Não é repetição da Seção 6 — a Seção 6 lista impactos;
esta descreve o estado resultante, já considerando as medidas da Seção 7.

### 9.1 Cenário com o empreendimento

A qualidade ambiental futura caso o empreendimento seja implantado na alternativa
adotada, com as medidas mitigadoras e compensatórias aplicadas.

### 9.2 Cenário sem o empreendimento

A qualidade ambiental futura na hipótese de não realização do projeto. Exigência
literal do inciso V ("bem como a hipótese de sua não realização") e a mais
frequentemente tratada de forma superficial nos RIMAs reais. Não é um cenário
congelado: é o que tende a acontecer na área sem o empreendimento, considerando as
dinâmicas já em curso.

### 9.3 Cenários com as alternativas

*(Subseção obrigatória.)*

A qualidade ambiental futura sob as alternativas tecnológicas e locacionais não
adotadas. O inciso V exige a comparação entre as situações decorrentes "da adoção do
projeto **e de suas alternativas**"; sem esta subseção, a comparação por alternativa
não tem onde existir — e ela é o que dá base à recomendação da Seção 10.

Quando o EIA não prognosticar as alternativas, declarar e registrar `[PENDÊNCIA]`.

Fonte típica no EIA: capítulo de prognóstico.

## Seção 10 — Conclusões e recomendação

*(Vem da Seção 8 da estrutura anterior — conteúdo preservado.)*

**Atende o inciso VIII.**

Recomendação quanto à alternativa mais favorável, com conclusões e comentários de ordem
geral. Deve permitir ao leitor entender as **vantagens e desvantagens** do projeto e
**todas as consequências ambientais** de sua implementação.

> **Regra dura**: a recomendação decorre da comparação da Seção 9. Recomendação que não
> se sustenta no que foi comparado é opinião, não conclusão. E "vantagens e desvantagens"
> é literal: uma conclusão só com vantagens descumpre o parágrafo único do art. 9º.

Fonte típica no EIA: conclusões do EIA.

---

# Elementos transversais obrigatórios

*(Preservados integralmente da estrutura anterior.)*

**Atendem o parágrafo único do art. 9º.**

- **Glossário**: todo termo técnico usado no RIMA deve constar de um glossário ao
  final, em linguagem simples.

- **Apresentação visual**: o RIMA deve ser ilustrado por mapas, cartas, quadros,
  gráficos e demais técnicas de comunicação visual. Figuras obrigatórias mínimas: mapa
  de localização (3.1) e mapa das áreas de influência (4).

  Toda figura da pasta de imagens do EIA tem uma legenda pronta, com a descrição do EIA e o
  crédito de fonte (Fonte: EIA <VOL>, <TIPO> <número>, p. <N>). Quem insere a imagem no RIMA é o
  engenheiro. O crédito de fonte sai da cartilha, pela mesma regra que remove dela as citações de
  página; a rastreabilidade fica na pasta de imagens.

  **Mapa obrigatório nunca é suprimido por regra editorial.** Quem insere os dois mapas
  mínimos é o engenheiro; no rascunho, a IA deixa no ponto certo o aviso de inserção —
  `[INSERIR AQUI O MAPA DE LOCALIZAÇÃO]` na subseção 3.1 e
  `[INSERIR AQUI O MAPA DAS ÁREAS DE INFLUÊNCIA]` na Seção 4. A exigência é legal, não
  escolha de edição.

- **Rastreabilidade**: no rascunho, toda afirmação factual carrega uma citação de
  página. **Formato canônico único**: `[EIA <VOL> p. <N>]` — onde `<VOL>` é o rótulo
  legível do volume (ex.: `Vol I-A`) e `<N>` é **só o número da página** (sem prefixo
  `V1:` nem repetição do rótulo). Ex.: `[EIA Vol I-A p. 432]`. Documento de volume único:
  `[EIA p. N]`. Faixas/listas: `[EIA Vol I-A p. 432-435]`, `[EIA Vol V-A p. 308; 312]`.
  Proibido: `[EIA Vol I-A p. Vol I-A:432]` (rótulo duplicado) e `[EIA p. V1:432]` (rótulo cru).
  Dado lido de figura/quadro rasterizado na Fase 1.5 recebe o sufixo de proveniência
  ` · fig` (ex.: `[EIA Vol V-A p. 198 · fig]`). Essas marcações só são removidas na
  diagramação final, após a revisão.

---

# Regra de seção sem material

Seção obrigatória cujo EIA não fornece material **não é omitida nem fundida**. Ela é
redigida com:

1. declaração explícita do que a seção deveria conter;
2. registro de que o EIA não apresenta o conteúdo, com indicação de onde foi procurado;
3. `[PENDÊNCIA: <o que falta> — não localizado no EIA]`.

Motivo: a ausência de uma seção é um achado sobre o EIA, e some se o documento
simplesmente não a tiver. A estrutura fixa transforma silêncio em evidência.
