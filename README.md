# RIMAia

Skill para o Claude Code que gera, analisa e reescreve o **RIMA** (Relatório de Impacto
Ambiental) a partir do **EIA** (Estudo de Impacto Ambiental) em PDF. Cada afirmação do RIMA
gerado leva a página do EIA de onde veio.

A RIMAia nasceu do trabalho de conclusão de curso de Leonardo Korndorfer Silva, em Engenharia
Ambiental na UFRGS. É um projeto independente: não é feita nem endossada pela Anthropic.

## Instalação

No Claude Code, rode:

```
/plugin install rimaia --marketplace LEOKSILVA/rimaia
```

Em versões do Claude Code anteriores à 2.1.275, use os dois comandos:

```
/plugin marketplace add LEOKSILVA/rimaia
/plugin install rimaia@rimaia
```

Depois, abra o Claude Code na pasta onde quer trabalhar e peça, por exemplo: "Gere o RIMA a partir
do EIA que está em `insumos/meu-caso/`." A skill aparece como `rimaia:rima`. Na primeira vez, ela
confere se o computador tem o que precisa (veja "O que é preciso", abaixo).

## Versões

- **4.4 (esta):** a mesma skill da 4.3, empacotada para instalar pelo marketplace. O que ela faz
  e o RIMA que ela gera não mudam.
- **4.3:** a versão descrita e testada no trabalho de conclusão de curso, guardada na etiqueta
  [`v4.3`](https://github.com/LEOKSILVA/rimaia/tree/v4.3). Ela não instala pelo marketplace: para
  usá-la, baixe a pasta dessa etiqueta e abra o Claude Code nela.

As duas têm a impressão digital registrada em `.claude/skills/rima/VERSOES.md`.

> **O RIMA gerado é um rascunho.** Ele só vale como documento depois de revisado e aprovado
> por profissional habilitado, com ART. O engenheiro responsável pode mudar qualquer conteúdo, e
> a responsabilidade pelo documento é dele.

---

## O que é

O EIA é o estudo técnico completo do licenciamento, feito para o órgão ambiental, e pode ter
milhares de páginas. O RIMA é o documento público que a Resolução CONAMA nº 1/1986 (art. 9º)
exige: o mesmo conteúdo, em linguagem que qualquer pessoa entenda.

A skill não serve só para poupar trabalho. Ela usa a automação para impor quatro regras que um
RIMA escrito à mão costuma não seguir:

- **Toda afirmação traz a página do EIA.** O leitor e o órgão conseguem conferir de onde veio cada
  dado.
- **O que o EIA não traz é dito.** Uma informação exigida que não está no estudo vira uma
  pendência visível, nunca é completada com conhecimento de fora.
- **"Cerca de" e "estima-se" não somem.** A incerteza do estudo passa para o RIMA como está.
- **O impacto não é suavizado nem aumentado.** A classificação é a do EIA.

## Os três modos

O modo é dito por quem usa. Se o pedido não disser, a skill pergunta.

| Modo | Entra | Sai |
|---|---|---|
| **GERAR** | os PDFs do EIA | o rascunho do RIMA e, depois da revisão do engenheiro, o PDF final |
| **ANALISAR** | o EIA e um RIMA pronto (de qualquer autor) | uma análise com os problemas encontrados, cada um com a página do EIA |
| **REESCREVER** | o EIA, o RIMA e a análise feita pelo ANALISAR | as correções propostas |

### GERAR, em três etapas

1. **Etapa 1 — do EIA ao rascunho.** A skill lê o EIA, extrai cada capítulo, escreve as dez seções
   do RIMA, confere cada afirmação contra o EIA, corrige o que diverge e revisa o português.
   Entrega `RIMA-rascunho.docx`, um Word com as marcações de rastreabilidade (página do EIA,
   pendências, avisos), e a pasta `imagens-do-EIA/`, com as figuras do estudo para o engenheiro
   escolher.
2. **O engenheiro revisa o Word.** Ele corrige, completa as pendências e insere as imagens.
3. **Etapa 2 — do Word ao HTML de acabamento.** A skill limpa as marcações e gera
   `RIMA-acabamento.html` e `RIMA-rascunho-limpo.docx`. Nesta etapa ela não julga o conteúdo; só
   confere se a conversão saiu íntegra.
4. **Acabamento (opcional).** Um editor local permite ajustar a página antes do PDF.
5. **Etapa 3 — do HTML ao PDF.** A skill gera o `RIMA.pdf`, o documento final, diagramado para
   impressão em A4.

### ANALISAR

Quatro conferências leem o RIMA, cada uma com a sua pergunta: se ele cobre o que a lei exige, se
é fiel ao EIA, se fala de todos os grupos afetados e se comunica bem. Ao lado delas, "lentes de
leitor" leem o RIMA do ponto de vista de quem é afetado: o morador da área diretamente afetada,
uma liderança local e uma lente para cada tipo de grupo identificado no EIA (povos indígenas,
ribeirinhos, população urbana vulnerável e outros). Um programa confere cada achado contra o
texto do EIA antes de gravar a análise.

Sai `analise-<nome>-<data>.md`, na pasta do projeto.

### REESCREVER

Corrige os problemas apontados pelo ANALISAR e confere de novo cada trecho corrigido.

- **RIMA de terceiros (PDF):** sai `correcoes-do-rima.docx`, a lista de correções para quem
  redigiu o RIMA aplicar no arquivo dele.
- **RIMA da skill (Word):** as correções entram como alterações propostas no próprio
  `RIMA-rascunho.docx`, para o engenheiro aceitar ou recusar uma a uma.

---

## O que é preciso

- **Claude Code.**
- **Python 3.13** e os pacotes com versão fixada em
  `.claude/skills/rima/ambiente/requirements.txt` (PyMuPDF, Pillow, python-docx, WeasyPrint e as
  dependências do WeasyPrint que mudam o PDF).
- **pandoc 3.11.**
- **Pango 1.57.1**, a biblioteca de texto que o WeasyPrint usa para gerar o PDF. No Windows, ela
  vem do MSYS2 (UCRT64).
- As fontes já vêm na skill (Source Serif 4 e Source Sans 3, licença OFL).
- **Docker (opcional):** um container de referência que refaz o PDF para conferir se ele se
  reproduz em outra máquina.

As versões exatas estão em `.claude/skills/rima/ambiente/`. Elas são as da máquina que produziu
os resultados da monografia: outra versão pode mudar o resultado, como a quebra de linha do PDF.

A skill foi usada e testada no **Windows 11**.

## O que a skill confere sozinha

Ao ser acionada, a skill confere a máquina contra o ambiente fixado. Se faltar algo ou houver uma
versão diferente, ela mostra a lista, com a versão exigida de cada item, e **pergunta antes de
instalar**. Nada é instalado sem o seu "sim".

Ela também confere a própria versão: se algum arquivo da skill tiver sido alterado, os documentos
que ela gerar saem marcados como "alterada depois da 4.4", nunca com o número da versão.

## Como usar

Cada caso tem a sua pasta, em `projetos/<caso>/`, dentro da pasta onde o Claude Code foi aberto.
Tudo o que a skill grava sobre ele fica lá.

Exemplos de pedido:

- "Gere o RIMA a partir do EIA que está em `insumos/meu-caso/`. Pasta do projeto: meu-caso."
- "Analise o RIMA oficial que está em `insumos/meu-caso/RIMA/`, contra o EIA da mesma pasta."
- "Reescreva o RIMA a partir da análise."
- Para as etapas 2 e 3, basta entregar o Word revisado, ou o HTML de acabamento, e pedir para
  seguir o GERAR.

O EIA precisa ter texto selecionável. Página escaneada sem texto não é lida, e a skill registra
cada página que não leu.

**Na etapa 1 do caso testado** (o EIA do Projeto Ferro Carajás S11D, com 2.985 páginas), a skill
trabalhou 4 h 51 min e consumiu cerca de 461 milhões de tokens do modelo `claude-opus-5-5`, 93%
deles em releitura de contexto já guardado. Um EIA menor deve custar menos, mas isso não foi
medido.

## Antes de alterar

- **Conteúdo regulado.** Os arquivos de `.claude/skills/rima/requisitos/` traduzem exigências
  legais: a estrutura do RIMA pelo art. 9º da CONAMA nº 1/1986, as regras de linguagem acessível e
  a lista de conferência da auditoria. Alterar um deles muda a conformidade de todo RIMA gerado.
  Registre o motivo no cabeçalho do arquivo.
- **Órgão licenciador.** Exigências próprias de um órgão vão em `.claude/skills/rima/orgaos/`,
  com o modelo `_template.md`.
- **Versão.** A versão sobe uma vez por conjunto de mudanças, registrada em
  `.claude/skills/rima/VERSOES.md` com a impressão digital da skill.

## Estrutura

```
.claude-plugin/           plugin.json e marketplace.json: o que faz a instalação pelo marketplace
.claude/
├── skills/rima/
│   ├── SKILL.md          como a skill escolhe o modo e confere o ambiente
│   ├── CONVENCOES.md     regras comuns: citação, marcações, destaques, títulos
│   ├── VERSOES.md        registro das versões, com a impressão digital de cada uma
│   ├── modos/            gerar.md, analisar.md, reescrever.md
│   ├── requisitos/       conteúdo regulado (estrutura do RIMA, linguagem, auditoria)
│   ├── orgaos/           exigências por órgão licenciador
│   ├── templates/        formato das fichas de extração e da página de instruções do Word
│   ├── ambiente/         versões fixadas
│   ├── assets/           modelo do Word, paleta de cores e fontes
│   ├── docker/           container de referência (opcional)
│   └── scripts/          programas em Python chamados pela skill
└── agents/               os subagentes: 6 do GERAR e 2 do ANALISAR
```

Os subagentes são instruções para o Claude Code dividir o trabalho:

- **GERAR:** classificador do EIA, extrator de capítulo, redator, unificador do glossário,
  auditor e revisor de português.
- **ANALISAR:** conferente e leitor.

## Licença

GNU General Public License, versão 3 (GPL-3.0): o texto está em `LICENSE`. Qualquer pessoa pode
usar, estudar, modificar e redistribuir a skill. Quem distribuir uma versão modificada deve
publicá-la sob a mesma licença, com o código.

As fontes em `.claude/skills/rima/assets/fontes/` (Source Serif 4 e Source Sans 3) têm licença
própria, a SIL Open Font License, cujo texto vai junto delas.

## Como citar

A referência do trabalho de conclusão de curso será acrescentada aqui quando ele for publicado.
