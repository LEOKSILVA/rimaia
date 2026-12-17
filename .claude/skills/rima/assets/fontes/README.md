# Fontes da cartilha

A cartilha declara: **Source Serif 4** (corpo, número do dado-chave), **Source Serif 4
Display** negrito (só o número grande de abertura de seção, decisoes-design 8.1) e **Source
Sans 3** (títulos, tabelas, caixas, capa). Sem fonte de reserva: o `fonts.conf` hermético só
enxerga este diretório.

## O que está aqui

Vendorizadas na leva 1 (2026-09-24), das releases oficiais da Adobe, licença **OFL 1.1**
(redistribuição permitida — as licenças acompanham os arquivos, como a OFL exige):

| Arquivo | Origem |
|---|---|
| `SourceSerif4-Regular.ttf`, `-It`, `-Bold`, `-BoldIt` | `adobe-fonts/source-serif`, release `4.005R`, `source-serif-4.005_Desktop.zip`, pasta `TTF/` |
| `SourceSans3-Regular.ttf`, `-It`, `-Bold`, `-BoldIt`, `-Black` | `adobe-fonts/source-sans`, release `3.052R`, `TTF-source-sans-3.052R.zip`, pasta `TTF/` |
| `SourceSerif4Display-Bold.ttf` | o mesmo `source-serif-4.005_Desktop.zip` (SHA-256 `549fdb8f…c425`), pasta `TTF/`; baixado em 2026-10-21 com a autorização da decisoes-design 8.1 (complemento de 21/10). O `SourceSerif4-Bold.ttf` de dentro do zip tem o mesmo SHA-256 do já fixado: é a mesma release |
| `OFL-SourceSerif4.txt`, `OFL-SourceSans3.txt` | o `LICENSE.md` de cada release (a licença da Source Serif 4 cobre também a Display) |
| `fonts.conf` | fontconfig **hermético** (abaixo) |

Só os pesos que o CSS usa: 400, 400 itálico, 700, 700 itálico (e a Display só no 700). O
**Black (900)** do Source Sans 3 servia ao título da capa antiga (`font-weight:800`); a capa da
decisoes-design 10.1 usa negrito (700), e o arquivo fica, fixado, sem uso. Os sha256 estão em
`ambiente/ambiente.json`, e o `scripts/verificar_ambiente.py` os confere.

## O fontconfig hermético (`fonts.conf`)

O motor de PDF enxerga **só este diretório** — nenhuma fonte do sistema. O
`gerar_pdf.py` aponta `FONTCONFIG_FILE` para ele ao gerar o PDF, e a imagem do container de
referência (`docker/Dockerfile`) faz o mesmo.

Por quê: o PDF precisa sair **igual em qualquer máquina**. Com o fontconfig padrão, o
motor lê as fontes instaladas, e uma família ausente cai num fallback que muda conforme o
computador — no container era DejaVu; no Windows do autor foram Georgia, Arial, Times New
Roman, Lucida Sans Unicode e Consolas, conforme o trecho. Isso é erro silencioso.

**Consequência a conhecer:** com só estas fontes visíveis, uma família que faltasse cairia
noutra fonte deste diretório (Source Serif 4), e o `pdffonts` do PDF não denunciaria. Por
isso a presença das três famílias é conferida **antes**, pela prova de fonte do
`verificar_ambiente.py` (gera um PDF mínimo e exige as três famílias, e só elas). Glifo que
não existe nestas fontes sai como `.notdef` (caixa vazia) e o WeasyPrint avisa no log.

## Como saber se pegou

```bash
python .claude/skills/rima/scripts/verificar_ambiente.py     # prova de fonte OK
pdffonts projetos/<caso>/RIMA.pdf    # só Source Serif 4, Source Serif 4 Display e Source Sans 3
```

No `pdffonts`, o Black aparece como `Source-Sans-3-Heavy` (nome interno do arquivo).
