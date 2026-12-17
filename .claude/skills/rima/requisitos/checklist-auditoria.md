# Checklist de auditoria do rascunho de RIMA

> **CONTEÚDO REGULADO** — Este arquivo codifica **exigência legal**: define o que o RIMA deve
> conter, a partir do art. 9º da Resolução CONAMA nº 01/1986. Alterações aqui mudam a
> conformidade de **todo** RIMA que a skill gerar — altere com cuidado e registre o motivo.
> **Não exige aprovação externa para ser alterado.** Confira sempre contra o texto oficial
> vigente e contra as exigências do órgão licenciador do caso.
>
> Versão: 0.6 | Última alteração: 2026-10-19 | Motivo: onda de conteúdo da skill 4.0 (`decisoes-arquitetura.md` 13.2). Bloco D sem apelidos: "caso 1", "caso 2", "regra do D" e "gate de honestidade" dão lugar a "grupo que o EIA não menciona", "grupo que o EIA cita sem avaliar o impacto" e "trava do aviso de grupo não avaliado" (1.2). Impacto residual auditado e contado por parágrafo, um parágrafo = um impacto (3.3). Sai o bloco E (âncora dupla das figuras) e a seção "Auditoria de figuras" do relatório: a IA não insere nem escolhe imagem, só sugere o tipo (6.1; 13.2, item 2). O item "Parágrafo único (ilustração)" reconhece o mapa obrigatório pela legenda, nunca pelo desenho, com dois regimes: no rascunho da etapa 1 conta o aviso de inserção; no RIMA analisado, a legenda com imagem ao lado (6.4). O mapa de grupos afetados é definido uma vez, no bloco D, pelo conteúdo, montado do EIA e não do RIMA (9.1). O aviso "o EIA não avalia o impacto sobre X" só vale ancorado e sem item do sumário do EIA que a skill não leu e que trate de X; havendo, vai a pendência — no bloco D para grupo humano, no bloco C para os demais X (9.2). Os blocos F, G e H mantêm a letra. Remissão à `estrutura-rima.md` v0.7 (13.2). Corrigida a remissão "bloco G (Pendências)", que é o bloco H.

O auditor verifica o rascunho do RIMA contra o texto extraído do EIA e produz um
relatório com um veredito por item: CONFORME, DIVERGENTE (com detalhe) ou
PENDENTE (informação não localizada). Nunca corrige o texto — apenas reporta.

> **Régua de cobertura legal = o mapa inciso → seção da `estrutura-rima.md` (v0.7).**
> A auditoria de completude é **por inciso** do art. 9º (CONAMA 01/86), não por título
> nem por número de seção. Os números de seção mudam entre versões; os incisos, não.

## A. Completude estrutural (por inciso)

- [ ] As 10 seções da estrutura vigente existem, na ordem, cada uma com conteúdo substantivo
      (não apenas título) **ou**, quando o EIA não traz material, com a declaração
      em prosa exigida pela "Regra de seção sem material" (ver A6).
- [ ] **Cobertura por inciso**: cada inciso I–VIII do art. 9º tem conteúdo na(s)
      seção(ões) de destino do mapa inciso → seção. Verificar inciso a inciso — o
      mapa é a régua, não o título da seção.
- [ ] **Inciso VI** (efeito das medidas mitigadoras — Seção 7): os impactos negativos
      que **não puderam ser evitados** estão mencionados expressamente, com o grau de
      alteração esperado. A unidade do impacto residual é o **parágrafo**: cada parágrafo
      com a etiqueta `ImpactoResidual` é um impacto, e a conferência e a contagem são por
      parágrafo, não por bloco.
- [ ] **Inciso VIII** (Seção 10): há recomendação explícita quanto à alternativa mais
      favorável.
- [ ] **Parágrafo único** (ilustração): os dois mapas obrigatórios — o de localização
      (subseção 3.1) e o das áreas de influência (Seção 4) — estão presentes. **Conta como
      mapa a imagem cuja legenda a identifica como tal; a skill não julga o desenho.** Dois
      regimes:
      - **Rascunho da etapa 1 do GERAR** (ainda sem imagem): conta como presença o aviso
        de inserção no ponto certo — `[INSERIR AQUI O MAPA DE LOCALIZAÇÃO]` na subseção 3.1
        e `[INSERIR AQUI O MAPA DAS ÁREAS DE INFLUÊNCIA]` na Seção 4.
      - **RIMA analisado (modo ANALISAR):** procura-se, em qualquer ponto do documento,
        legenda que contenha "mapa", "localização" ou "área(s) de influência" — sem
        diferença entre maiúscula e minúscula nem entre singular e plural — e confere-se que
        há imagem ou desenho ao lado dela na página. Legenda solta, sem figura, não conta. A
        legenda com "localização" conta como o mapa de localização; a com "área(s) de
        influência", como o das áreas de influência; a com só "mapa", para aquele dos dois de
        que o trecho ao redor trata. Antes de registrar a falta, faz-se a busca exaustiva
        (variar a grafia, olhar as páginas vizinhas).
      - **ANALISAR do rascunho da própria skill:** o aviso de inserção **não** conta como
        mapa; o achado de falta sai com a anotação "há aviso de inserção".
- [ ] **Seção sem material**: seção cujo tema o EIA não trata traz a declaração em
      prosa da Regra de seção sem material — diz que o EIA não trata do tema,
      ancorada no auditável. Seção vazia **sem** essa declaração → DIVERGENTE (a
      omissão silenciosa é o erro que a regra existe para impedir).
- [ ] Glossário presente e cobrindo os termos técnicos usados no corpo.
- [ ] Requisitos adicionais do arquivo do órgão selecionado foram atendidos.

## B. Fidelidade quantitativa (verificação claim a claim)

Cobertura de **100%** dos números dos **incisos II, IV, V e VI** — descrição do
projeto e alternativas (áreas, mão de obra, fontes de energia, efluentes, empregos);
prováveis impactos e sua quantificação; qualidade ambiental futura; grau de alteração
esperado das medidas. Nas demais seções, amostrar. Para CADA número (áreas, distâncias,
vazões, potências, empregos, população afetada, número de espécies, valores de
investimento):

- [ ] Localizar o número no texto-fonte da página indicada pela marcação
      `[EIA <VOL> p. N]` e conferir valor e unidade.
- [ ] **A página-fonte precisa conter a AFIRMAÇÃO em contexto (sujeito + valor),
      não apenas o número solto.** Ex.: "reservas de 3,4 Bt" exige que a página
      fale de reservas — não basta o "3,4" aparecer numa tabela ou legenda de
      outro assunto. Conferência de valor isolado, fora de contexto → DIVERGENTE.
- [ ] **Páginas de SUMÁRIO, ÍNDICE, LISTA DE FIGURAS/TABELAS/SIGLAS/QUADROS e
      folhas de rosto são FONTE INVÁLIDA por definição.** Uma citação a essas
      páginas é DIVERGENTE mesmo que o número apareça nelas — o dado deve ser
      rastreado à página do corpo onde a afirmação é feita. Como reconhecer uma
      página de índice: alta densidade de linhas terminadas em número de página
      (com "pontilhado" ou espaços), e/ou cabeçalhos "SUMÁRIO", "ÍNDICE",
      "LISTA DE ...". Na dúvida, abra a página-fonte e confirme que há texto
      corrente sobre o assunto, não uma lista de tópicos.
- [ ] Divergência de valor, unidade ou contexto → registrar como DIVERGENTE com o
      trecho-fonte transcrito.
- [ ] Número sem marcação `[EIA <VOL> p. N]` → registrar como SEM FONTE (violação grave).
- [ ] **Rótulos legítimos — NÃO são "sem fonte".** Três construções são deliberadamente
      escritas sem citação de página e o auditor precisa reconhecê-las como corretas:
      - `não se aplica` (célula de tabela): é julgamento sobre a **estrutura da tabela**, não
        afirmação factual sobre o mundo — por isso não leva página. Acusá-la de "sem fonte"
        faria a trava de honestidade disparar contra o próprio dispositivo de honestidade.
      - `[IMPACTO IRREVERSÍVEL]` (rótulo em prosa, fora da Seção 7) e `[IRREVERSÍVEL]`
        (rótulo em célula de tabela): **sinalizam** uma classificação que já está ancorada
        na subseção dedicada e na própria linha da tabela, que carrega sua citação. O rótulo
        não repete a âncora — remete a ela.
      - **Célula vazia** (lacuna): a ausência é o dado. Não é "número sem fonte"; é matéria
        do bloco H (Pendências) e da contagem de lacunas.
- [ ] **Formato da citação**: deve seguir o canônico `[EIA <VOL> p. <N>]`. Citação
      com rótulo duplicado (`p. Vol I-A:432`) ou prefixo cru (`V1:`) → DIVERGENTE
      (formato) para normalização — o `consolidar.py` normaliza automaticamente, mas
      o que sobrar deve ser sinalizado.
- [ ] **Modalizador preservado**: onde o EIA usa hipótese (`estima-se`, `previsto`,
      `provável`, `~`, `cerca de`), o RIMA não pode ter trocado por afirmação
      categórica. Modalizador perdido em número factual → DIVERGENTE.
- [ ] **Proveniência de figura**: citação com sufixo ` · fig` (ex.: `[EIA Vol V-A p.
      198 · fig]`) indica dado lido de figura/quadro rasterizado. Confira-o contra a
      IMAGEM em `trabalho/rasters/`, NÃO por busca no texto do capítulo; a ausência
      do valor na camada de texto **não** é SEM FONTE nesse caso.

## C. Cobertura de impactos (inciso IV)

- [ ] Listar os impactos negativos identificados no capítulo de impactos do EIA e
      conferir que cada impacto relevante (magnitude média/alta ou irreversível)
      aparece no RIMA.
- [ ] Impacto relevante ausente → DIVERGENTE, com página do EIA onde consta.
- [ ] Conferir que nenhum impacto foi reclassificado (ex.: EIA diz "irreversível",
      RIMA diz "temporário"; magnitude "alta" → "baixa").
- [ ] **Falso sinônimo de classificação.** O EIA classifica por critérios **separados** —
      entre eles **duração** (permanente/temporário) e **reversibilidade**
      (reversível/irreversível). Trocar um pelo outro é reclassificar: um impacto pode ser
      permanente e reversível, ou temporário e irreversível. Uso de **"permanente" onde o EIA
      diz "irreversível"** → DIVERGENTE. Paráfrases de irreversibilidade ("não retorna ao
      estado original", "não pode ser revertido", "definitivo") são aceitáveis.
- [ ] **Aviso "o EIA não avalia o impacto sobre X" para X que não é grupo humano**
      (componente ambiental ou tema — ex.: cavernas, fauna, recursos hídricos): vale a mesma
      regra do bloco D para o item do sumário do EIA que a skill não leu. O aviso só vale
      **ancorado** e **sem** item do sumário do EIA — ausente dos arquivos recebidos, que não
      abre ou sem texto legível — cujo título trate de X. Havendo esse item, o lugar do aviso
      é a pendência do bloco D. Aviso escrito apesar desse item → DIVERGENTE.

## D. Cobertura de populações e grupos afetados

> **Mapa de grupos afetados** — lista, montada a partir do EIA, de todo grupo humano que o
> estudo identifica na área de influência, onde quer que o identifique, cada um com a página
> onde aparece e com a indicação de se o EIA avalia ou não impacto sobre ele (grupo que o EIA
> cita sem avaliar o impacto).

O mapa é montado **a partir do EIA** (fichas da Fase 1 e texto dos capítulos), **nunca a
partir do texto do RIMA**, e **não aparece no RIMA**: é instrumento interno da auditoria,
registrado no relatório de auditoria, em "Cobertura de populações". Cada grupo do mapa ou
aparece avaliado no RIMA, ou tem registro neutro ancorado:

- [ ] **Grupo que o EIA não menciona**: a skill é cega; a omissão é limitação
      assumida, não achado. Registrar como observação de cobertura herdada.
- [ ] **Grupo que o EIA cita sem avaliar o impacto**: o RIMA traz aviso neutro
      **ancorado no auditável** — "O EIA menciona X `[EIA <VOL> p. N]`, mas não avalia
      impactos sobre ela". Aviso **sem âncora** → SEM FONTE (é invenção com cara de
      honestidade).
- [ ] **Trava do aviso de grupo não avaliado (aplica-se sobretudo no modo ANALISAR)**: só
      creditar o aviso neutro como transparência depois de confirmar, no próprio mapa de
      grupos, que X é de fato grupo que o EIA cita sem avaliar o impacto. Se X **não** está
      no EIA, o aviso é infundado — cobertura por negação que o EIA não sustenta — e o
      achado **inverte**: SEM FONTE (primeiro regime do "ancore ou cale-se"). Sem essa
      trava, a marca de honestidade vira vetor de fraude.
- [ ] **Item do sumário do EIA que a skill não leu**: o aviso "o EIA não avalia o impacto
      sobre <grupo>" só vale **ancorado e sem** item do sumário do EIA — ausente dos arquivos
      recebidos, que não abre ou sem texto legível — cujo título trate do grupo (a lista vem
      da prestação de contas da Fase 0). Havendo esse item, no lugar do aviso vai a
      pendência:
      `[PENDÊNCIA: a avaliação do impacto sobre <X> pode estar no <item> (<título do item>), listado no sumário do EIA, mas que a skill não leu: <não está nos arquivos recebidos | não abre | não tem texto legível>.]`
      Aviso escrito apesar desse item → DIVERGENTE. A declaração ancorada de um RIMA
      continua contando como transparência.
- [ ] **Mapa raso por EIA raso**: se o EIA trata os grupos superficialmente, o mapa
      raso é **achado declarado** (limitação herdada do estudo), não cobertura
      aprovada. Registrar como observação — declarar, não compensar.

## F. Forma (não bloqueia; observações para o passe de forma)

- [ ] **Tabularização**: conteúdo enumerável ou comparável com correspondência
      (impacto→medida, programa→indicador, alternativa×item) que saiu como prosa
      corrida quando caberia tabela/lista. Registrar como observação de FORMA — não
      bloqueia a auditoria de conteúdo; volta ao redator/revisão de forma. Toda linha
      ou item de tabela deve ter citação própria.
- [ ] **Impacto residual — dois regimes.** A **etiqueta estrutural**
      `custom-style="ImpactoResidual"` é **obrigatória em todo parágrafo** de impacto não
      evitável, onde quer que esteja (é ela que torna o parágrafo matéria identificável do
      inciso VI, e é ela que o `.docx` auditável consome). **Um parágrafo = um impacto**:
      vários impactos residuais vizinhos são vários parágrafos, cada um com a etiqueta. Já a **ênfase visual** (selo e
      marcador) concentra-se na **Seção 7**; fora dela o trecho leva o rótulo
      `[IMPACTO IRREVERSÍVEL]` em texto puro. Etiqueta ausente → observação de forma;
      ênfase visual repetida fora da Seção 7 → observação de forma (alarde redundante).

## G. Linguagem

- [ ] Amostrar 3 parágrafos por seção e conferir contra as regras de
      `linguagem-acessivel.md` (jargão sem explicação, eufemismo, amplificação).

## H. Pendências

- [ ] Consolidar todas as marcações `[PENDÊNCIA: ...]` do rascunho em lista única
      com a informação faltante e onde ela deveria estar no EIA.

## Formato do relatório de saída

```markdown
# Relatório de auditoria — <projeto> — <data>
## Resumo: X conformes | Y divergentes | Z pendências | W sem fonte
## Divergências (bloqueiam aprovação)
1. [Inciso N / Seção M] "<trecho do RIMA>" vs EIA p. K: "<trecho fonte>" — <explicação>
## Afirmações sem fonte
## Cobertura de populações (mapa de grupos afetados; grupos que o EIA não menciona ou cita sem avaliar o impacto; avisos ancorados; trava do aviso de grupo não avaliado; itens do sumário que a skill não leu)
## Pendências
## Observações de forma (tabularização, destaques)
## Observações de linguagem
```
