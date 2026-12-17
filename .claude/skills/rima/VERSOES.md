# Registro de versões da skill rima

Uma linha por versão (decisões-arquitetura 13.4). A versão sobe **uma vez por leva** de mudanças,
no commit que fecha a leva; 5.0 só por decisão do autor. Escreve o Claude Code, no fechamento.

- **Impressão digital da skill:** o SHA-256 da lista por arquivo `versoes/<versão>.sha256` (formato
  do `sha256sum`: o SHA-256 de cada arquivo de `.claude/skills/rima/` e `.claude/agents/`, texto com
  `\r\n` trocado por `\n`, caminho relativo a `.claude/`, em ordem de bytes). Confira com
  `sha256sum versoes/<versão>.sha256` (num checkout em CRLF, troque antes o `\r\n` da lista por
  `\n`: o Git converte também esse arquivo). A conta está em `scripts/pasta_projeto.py`.
- Este arquivo e a pasta `versoes/` ficam **fora** da impressão digital (contêm a impressão digital).
- `scripts/verificar_versao.py` falha se a skill mudou e a versão não subiu; no fechamento:
  subir o número no `SKILL.md` → `verificar_versao.py --registrar` → a linha abaixo → o
  verificador com saída 0 → commit.
- Arquivo gerado por uma skill que não é uma versão registrada sai marcado
  `alterada depois da <última versão>`, nunca com um número.
- **Commits:** os da leva anteriores ao fechamento, e o commit que grava a linha (um commit não
  sabe o próprio hash).

| Versão | Data | Impressão digital da skill | Commits | O que mudou | Entradas de decisão |
|---|---|---|---|---|---|
| 4.0 | 2026-10-22 | `a3b6632dfef1b3df4653a7b3ea5db3b2855e28b91564bffc8d5128801a830b26` | onda de conteúdo `766f581`…`782eb91`; onda de forma `366724a`…`8e6d50d` (o `928e2b9` e o `9f0504a` só mexem fora da skill: a skill deles é a do `8e6d50d`) | as duas ondas: GERAR em três etapas (o Word do engenheiro, o HTML de acabamento com o editor, o `RIMA.pdf`), ANALISAR e REESCREVER. Nota: o `scripts/editor/editor.html` ficou fora do Git até a 4.1 (SHA-256 `c64800874d82eb35ececfb02ab442fe6074057791413a1b5aca9a4bf4b89b71f`); a lista da 4.0 foi feita do `git archive 8e6d50d` mais esse arquivo, 76 arquivos | as dos zeramentos de 20/10 (onda de conteúdo) e de 22/10 (onda de forma), no `acervo-historia.md` |
| 4.1 | 2026-10-22 | `63d7502ae3a1afaa9e8558e6b9f9bb5e1c160cb431c404662315ded7de575d87` | plano `edde309`; `b7c9d5b` (trava e `editor.html` no Git), `1e765f3` (versão e impressão digital em tudo o que a skill grava), `2619a96` (textos da skill), `41fc34d` (`CLAUDE.md`, fora da skill); e o commit que grava esta linha | a trava de versão: impressão digital da skill, este registro, o `verificar_versao.py` (também no gate de ambiente, com a pergunta) e a versão com a impressão digital no `.docx`, no HTML de acabamento e no `.docx` limpo (com a skill da etapa 2), no `RIMA.pdf` (propriedades e log, a skill da etapa 3), na análise, na lista de correções e no REESCREVER da skill; o `scripts/editor/editor.html` no Git; o despacho do GERAR no `SKILL.md` com as três etapas; textos defasados corrigidos. No fechamento: a lista do registro passou a ser lida com `\r\n` → `\n` (num checkout em CRLF o registro passava por adulterado) | 13.4 (com os complementos de 22/10, b), 13.1 (item 4), 2.11, 13.5 (no `CLAUDE.md`) |
| 4.2 | 2026-10-27 | `02bb481a60c96d9e75fc0dd1cc9f904869c9b2a97bb50e88a41c9d39d6f4409d` | plano `ac3eae7`; `3ca4724` (texto em LF e o `verificar_gravacoes.py`), `5b29d80` (o ANALISAR recusa Word com alterações pendentes), `ff81741` (as lentes julgam só o RIMA), `891982f` (o tempo de cada fase: `tempo.py`), `c2ad15d` (`SKILL.md`, `CONVENCOES.md` e `CLAUDE.md`); e o commit que grava esta linha | o tempo de cada fase em todos os modos, separando trabalho e espera (`tempo.py`; tabela no `relatorio-execucao.md` e na análise); o `converter_docx_pdf.py` recusa o Word com alterações propostas pendentes, e a conversão passa a ser o 1º passo do ANALISAR; o `leitor-rima` julga só o RIMA; os 16 pontos de gravação em CRLF passam a LF, com o conferente `verificar_gravacoes.py` | 2.12, 11.9, 11.10, 11.11 |
| 4.3 | 2026-11-08 | `4679f75c09a13bf0165c368083d9f048f0e4a5e076d47dc2734eca1d60319ed1` | `6c80704` (rótulos de irreversibilidade sem hífen), `f5c1b2b` (conferência de pendências contra o que a cartilha imprime, bloco a bloco), `369bb85` (detector de colchetes com o rótulo dividido no espaço); e o commit que grava esta linha | os rótulos `[IMPACTO IRREVERSÍVEL]` e `[IRREVERSÍVEL]` saem como elemento próprio com `hyphens:none`, em qualquer lugar; a conferência de pendências compara com o que a cartilha deve imprimir (o Word fora das marcações mais os textos fixos dela, no lugar e na ordem de leitura; a lista lida do CSS) e monta os pedaços de 4 palavras dentro de cada bloco (no PDF, pelas fronteiras reconstruídas pela posição: caminho fixado em `CAMINHO_PDF` = regras 1 e 2); o detector de colchetes lê o PDF corrido, sem as faixas, aceita o rótulo dividido no espaço (fim de linha ou de página) e acusa o rótulo com hífen dentro | 7.5, 7.6 (decisoes-arquitetura); 8.3 com o complemento (b) (decisoes-design) |
