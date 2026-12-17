#!/usr/bin/env bash
# O container de REFERENCIA da skill rima (decisoes-arquitetura 10.1): constroi a imagem e roda um
# comando dentro dela, com o repositorio montado em /work.
#
#   render.sh build                 # constroi/atualiza a imagem (versoes e impressoes digitais do
#                                   # ambiente/ambiente.json — fonte unica)
#   render.sh <comando>             # ex.: render.sh python .claude/skills/rima/scripts/verificar_ambiente.py
#
# O caso comum nao passa por aqui: `gerar_pdf.py --pasta-projeto <caso> --container` reproduz o
# RIMA.pdf no container e compara com o da maquina (pagina a pagina).
#
# O motor de PDF usa o fontconfig HERMETICO da skill (FONTCONFIG_FILE, posto na imagem): so as fontes
# de assets/fontes/. Roda no Linux, no macOS e no Git Bash do Windows.
set -euo pipefail

RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
IMAGEM="rima-referencia"
SKILLDIR="$RAIZ/.claude/skills/rima"
DOCKERDIR="$SKILLDIR/docker"
AMBIENTE="$SKILLDIR/ambiente/ambiente.json"

# docker: o do PATH; no Windows, o do Docker Desktop se o PATH nao o tiver
DOCKER="$(command -v docker || true)"
if [[ -z "$DOCKER" && -x "/c/Program Files/Docker/Docker/resources/bin/docker.exe" ]]; then
  DOCKER="/c/Program Files/Docker/Docker/resources/bin/docker.exe"
fi
[[ -n "$DOCKER" ]] || { echo "docker nao encontrado (instale o Docker Desktop)" >&2; exit 1; }

# Git Bash (Windows): o caminho do host no formato do Windows, e sem a conversao automatica de
# /work em C:/Program Files/Git/work
RAIZ_HOST="$RAIZ"
USUARIO=(--user "$(id -u):$(id -g)")
if pwd -W >/dev/null 2>&1; then
  RAIZ_HOST="$(cd "$RAIZ" && pwd -W)"
  SKILLDIR="$(cd "$SKILLDIR" && pwd -W)"
  DOCKERDIR="$SKILLDIR/docker"
  export MSYS_NO_PATHCONV=1
  USUARIO=()                     # no Windows, o volume montado nao tem dono de Linux
fi

case "$(uname -m)" in
  arm64|aarch64) ARCH=arm64 ;;
  *)             ARCH=amd64 ;;
esac

# valor fixado no ambiente.json (sem jq: uma chave por linha, nomes unicos)
fixado() { sed -n "s/^ *\"$1\": *\"\([^\"]*\)\".*/\1/p" "$AMBIENTE" | head -n1; }
PANDOC_SHA="$(fixado "pandoc_deb_sha256_$ARCH")"
if [[ -z "$PANDOC_SHA" ]]; then
  echo "o SHA-256 do pacote do pandoc para $ARCH nao esta fixado no ambiente.json" \
       "(container > pandoc_deb_sha256_$ARCH): fixe-o antes de construir" >&2
  exit 1
fi
BUILD_ARGS=(--build-arg PYTHON_VERSION="$(fixado python)"
            --build-arg BASE_DIGEST="$(fixado imagem_base_digest)"
            --build-arg PANGO_VERSION="$(fixado pango)"
            --build-arg PANGO_SHA256="$(fixado pango_fonte_sha256)"
            --build-arg PANDOC_VERSION="$(fixado pandoc)"
            --build-arg PANDOC_ARCH="$ARCH"
            --build-arg PANDOC_SHA256="$PANDOC_SHA")

construir() {
  # contexto = pasta da skill, para o Dockerfile alcancar ambiente/requirements.txt
  "$DOCKER" build "${BUILD_ARGS[@]}" -f "$DOCKERDIR/Dockerfile" -t "$IMAGEM" "$SKILLDIR"
}

if [[ "${1:-}" == "build" ]]; then
  construir
  exit $?
fi
if ! "$DOCKER" image inspect "$IMAGEM" >/dev/null 2>&1; then
  echo "imagem '$IMAGEM' ausente — construindo (uma vez)..." >&2
  construir >&2
fi

# ${A[@]+"${A[@]}"}: expansao segura de array vazio sob `set -u` no bash 3.2 (macOS)
exec "$DOCKER" run --rm \
  ${USUARIO[@]+"${USUARIO[@]}"} \
  -v "$RAIZ_HOST:/work" \
  -w /work \
  "$IMAGEM" "$@"
