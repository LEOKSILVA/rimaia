# Como usar este documento

Este arquivo é o rascunho do RIMA que a skill escreveu a partir do EIA. É nele que você, engenheiro responsável, revisa e edita o conteúdo. Depois, devolva-o à skill para gerar o HTML de acabamento e, por fim, o PDF do RIMA. Esta página explica como o documento funciona; ela não aparece no RIMA.

Ao abrir este arquivo, o Word pode perguntar se deseja atualizar os campos que podem fazer referência a outros arquivos. Responda Sim: o único campo é o sumário, que assim mostra as páginas. Se responder Não, nada se perde; o sumário fica para atualizar depois (F9).

# As marcações da skill

Cada marcação tem um estilo próprio do Word, que a identifica. Para apagar uma, apague o texto dela.

- Citação de página, como [EIA Vol I-A p. 432]: diz de que página do EIA veio cada afirmação, para você conferir. Some no RIMA.
- Pendência, como [PENDÊNCIA: …]: informação que o RIMA deveria ter e que a skill não achou no EIA, ou uma definição que o EIA não dá, com a sugestão da skill. Resolva cada uma: complete, corrija ou apague. Some no RIMA.
- Sugestão de imagem, como [SUGESTÃO DE IMAGEM: um mapa mostrando a cava]: lugar onde uma imagem ajudaria o leitor, com o tipo de imagem. A skill não escolhe imagem: quem decide é você. Some no RIMA.
- Aviso de mapa obrigatório, [INSERIR AQUI O MAPA DE LOCALIZAÇÃO] (subseção 3.1) e [INSERIR AQUI O MAPA DAS ÁREAS DE INFLUÊNCIA] (Seção 4): lugar dos dois mapas que a Resolução CONAMA 01/86, art. 9º, parágrafo único, exige. Insira o mapa e apague o aviso. Some no RIMA.
- Rótulos [IMPACTO IRREVERSÍVEL] (no texto) e [IRREVERSÍVEL] (em tabela): marcam impacto que o EIA declara que não pode ser evitado. Ficam no RIMA.

# O que a limpeza apaga e o que mantém

Quando você devolver o documento, a skill limpa o texto antes de montar o RIMA:
- apaga as citações de página, as pendências, as sugestões de imagem, os avisos de mapa e esta página de instruções;
- mantém todo o resto: o texto, as tabelas, as imagens com as legendas, os boxes e os rótulos de impacto irreversível;
- mantém negrito e itálico; descarta cor, fonte, tamanho e alinhamento aplicados à mão (o visual do RIMA é do sistema de design da skill);
- apaga também o que você digitar no formato das marcações, mesmo sem o estilo: um trecho entre colchetes que comece com "EIA", "PENDÊNCIA", "SUGESTÃO DE IMAGEM" ou "INSERIR AQUI", e uma linha de legenda começando com "Fonte: EIA". Para citar o EIA num texto que deve ficar no RIMA, escreva sem colchetes e sem esse começo, por exemplo: "segundo o EIA (volume II, página 45)".

# Boxes e impacto residual

Os boxes são parágrafos com um estilo do Word:
- DadoChave: um número em destaque. Um só par por box: o número, uma quebra de linha manual (Shift+Enter) e a legenda.
- Conceito: a explicação de um termo, em caixa ao lado do texto. O termo explicado vai em negrito.
- ImpactoResidual não é box: é o estilo de cada parágrafo que descreve um impacto que não pode ser evitado. Um parágrafo para cada impacto.

Para criar um box, aplique o estilo ao parágrafo; para desfazer, volte o parágrafo ao estilo normal. Parágrafos seguidos com o mesmo estilo de box formam um box só; para separar dois boxes, deixe um parágrafo normal entre eles. Dentro de um box, nada de lista: um parágrafo para cada item.

# Tabelas

Use tabelas simples. Célula mesclada, mais de um parágrafo dentro de uma célula ou lista dentro de uma célula fazem a geração do HTML parar, dizendo qual é a tabela. Célula vazia no corpo da tabela é lida como dado que o EIA não informou. Uma tabela larga demais sai em letra menor ou numa página deitada; se nem assim couber, a geração do HTML para, dizendo qual é a tabela, para você reorganizá-la no Word.

# Imagens

As imagens do EIA estão na pasta imagens-do-EIA, ao lado deste arquivo. Abra o indice.html: cada figura tem a miniatura, a legenda original do EIA, o volume e a página, e a legenda pronta para copiar, que já traz o crédito de fonte.

Para pôr uma imagem na capa, cole-a na própria capa, entre o título e o aviso de rascunho; ela ocupa a página inteira, com o título por cima, e não precisa de legenda.

Para inserir uma imagem com legenda, cole a imagem e marque a legenda de um destes jeitos:
1. pela função Inserir legenda do Word; ou
2. num parágrafo logo abaixo da imagem, começando com "Legenda:" ou com "Figura", "Foto", "Mapa", "Gráfico" ou "Quadro" seguido de número ou de dois-pontos (por exemplo, "Foto 3 – Vegetação de canga" ou "Mapa: localização da cava").

O "Legenda:" do começo some no RIMA; a parte "Fonte: EIA…" da legenda pronta também some, como as citações. Imagem com legenda começando com "Mapa" (também depois de "Legenda:" ou de "Figura <número> –") sai na largura toda da página.

Os mapas obrigatórios são reconhecidos pela legenda, nunca pelo desenho: a legenda do mapa de localização precisa conter "mapa" ou "localização"; a do mapa das áreas de influência, "mapa" ou "área de influência". Se ao devolver o documento faltar um desses mapas, a skill vai perguntar, citando a exigência da Resolução.

As outras imagens saem com metade da largura do texto, com o texto em volta; no HTML de acabamento você pode mudar o tamanho e a posição.

# Alterações propostas, comentários e as perguntas antes do HTML

- Aceite ou rejeite todas as alterações propostas (controle de alterações) antes de devolver: com alteração pendente, a skill não gera o HTML.
- Duas seções com o mesmo número fazem a skill recusar gerar o HTML, até você corrigir a numeração.
- Antes de gerar o HTML, a skill pergunta se você quer continuar quando houver: comentários não resolvidos; imagens sem legenda reconhecida; pendências não resolvidas (com a lista de cada uma, pela seção e pelo começo do texto); colunas de tabela sem nome; seções com título diferente do padrão ou sem número de seção válido.

# O aviso de rascunho e a devolução

A capa traz o aviso "Este documento é um rascunho e exige revisão e aprovação de profissional habilitado, com ART, antes de qualquer protocolo." Apagá-lo é o ato de assumir a responsabilidade pelo documento: a skill nunca o remove sozinha; se ele ficar, sai impresso no RIMA.

Para seguir, salve este arquivo com o mesmo nome (RIMA-rascunho.docx), no formato do Word, e devolva-o à skill pedindo o modo GERAR. Para mudar conteúdo, edite sempre o RIMA-rascunho.docx. O RIMA-rascunho-limpo.docx é só para consulta: edições nele não voltam para a cartilha. O sumário é atualizado pelo Word: se os números de página não aparecerem, atualize os campos (tecla F9).
