# Container de REFERENCIA da skill rima (decisoes-arquitetura 10.1): o mesmo HTML de acabamento vira
# o mesmo PDF em qualquer maquina. O RIMA.pdf sai na maquina de quem roda (rapido, com previa); este
# container REPRODUZ e CONFERE (`gerar_pdf.py --pasta-projeto <caso> --container`), e o log registra
# em que ambiente o PDF saiu (complemento de 21/10).
#
# POR QUE CONTAINER: o fixado (ambiente/) vale igual em qualquer maquina — Python, pandoc, Pango e os
# pacotes do requirements.txt com versao EXATA; as fontes vem da propria skill, pelo fonts.conf
# hermetico (montado com o repositorio em /work), e nenhuma fonte do sistema entra no PDF.
#
# PANGO 1.57.1 EXATO, compilado do codigo-fonte oficial do GNOME com o SHA-256 conferido: a 10.1 pede
# versao exata (>= 1.57.1, a da maquina do autor), e a distribuicao nao a traz (Debian 13 "trixie":
# 1.56.x). HarfBuzz, FreeType, FriBidi, GLib e fontconfig vem do Debian 13, e as versoes ficam
# registradas no ambiente.json. A biblioteca do Pango do Debian NAO e instalada (uma so no container).
#
# Tudo que vem de fora tem a impressao digital fixada no ambiente/ambiente.json (fonte unica), que o
# render.sh passa ao build: a imagem base (digest), o codigo-fonte do Pango e o pacote do pandoc
# (SHA-256). Um arquivo diferente faz o build falhar; sem o render.sh, os zeros abaixo tambem.
#
# Build:  .claude/skills/rima/docker/render.sh build      (as versoes vem do ambiente/ambiente.json)
# Uso:    .claude/skills/rima/docker/render.sh <comando>   (o repositorio montado em /work)
ARG PYTHON_VERSION=3.13.15
ARG BASE_DIGEST=sha256:0000000000000000000000000000000000000000000000000000000000000000

# --------------------------------------------------------------------------- Pango, do codigo-fonte
FROM python:${PYTHON_VERSION}-slim-trixie@${BASE_DIGEST} AS pango
ARG PANGO_VERSION=1.57.1
ARG PANGO_SHA256=0000000000000000000000000000000000000000000000000000000000000000
RUN apt-get update && apt-get install -y --no-install-recommends \
      build-essential meson ninja-build pkg-config curl ca-certificates xz-utils \
      libglib2.0-dev libharfbuzz-dev libfribidi-dev libfontconfig-dev libfreetype-dev \
 && rm -rf /var/lib/apt/lists/*
RUN curl -fsSL -o /tmp/pango.tar.xz \
      "https://download.gnome.org/sources/pango/${PANGO_VERSION%.*}/pango-${PANGO_VERSION}.tar.xz" \
 && echo "${PANGO_SHA256}  /tmp/pango.tar.xz" | sha256sum -c - \
 && tar -xJf /tmp/pango.tar.xz -C /tmp \
 && cd "/tmp/pango-${PANGO_VERSION}" \
 && meson setup build --prefix=/opt/pango --libdir=lib --buildtype=release \
      -Dintrospection=disabled -Ddocumentation=false -Dman-pages=false \
      -Dbuild-testsuite=false -Dbuild-examples=false \
      -Dcairo=disabled -Dxft=disabled -Dlibthai=disabled -Dsysprof=disabled \
      -Dfreetype=enabled -Dfontconfig=enabled \
 && meson compile -C build \
 && meson install -C build

# --------------------------------------------------------------------------- imagem final
FROM python:${PYTHON_VERSION}-slim-trixie@${BASE_DIGEST}
ARG PANDOC_VERSION=3.11
# amd64 (Intel/AMD) | arm64 (Apple Silicon) — o render.sh detecta e passa
ARG PANDOC_ARCH=amd64
# SHA-256 do pacote .deb da release do pandoc, por arquitetura (o render.sh passa o da maquina)
ARG PANDOC_SHA256=0000000000000000000000000000000000000000000000000000000000000000
RUN apt-get update && apt-get install -y --no-install-recommends \
      # bibliotecas de que o Pango compilado depende (as do Debian 13; versoes no ambiente.json)
      libglib2.0-0t64 libharfbuzz0b libharfbuzz-subset0 libfribidi0 libfontconfig1 libfreetype6 \
      curl ca-certificates \
 && curl -fsSL -o /tmp/pandoc.deb \
      "https://github.com/jgm/pandoc/releases/download/${PANDOC_VERSION}/pandoc-${PANDOC_VERSION}-1-${PANDOC_ARCH}.deb" \
 && echo "${PANDOC_SHA256}  /tmp/pandoc.deb" | sha256sum -c - \
 && dpkg -i /tmp/pandoc.deb \
 && rm /tmp/pandoc.deb \
 && apt-get purge -y --auto-remove curl \
 && rm -rf /var/lib/apt/lists/*
COPY --from=pango /opt/pango /opt/pango
RUN echo /opt/pango/lib > /etc/ld.so.conf.d/pango.conf && ldconfig

# os pacotes Python com a versao EXATA de ambiente/requirements.txt (fonte unica)
COPY ambiente/requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --disable-pip-version-check -r /tmp/requirements.txt \
 && rm /tmp/requirements.txt

# RIMA_CONTAINER: o gerar_pdf.py registra no log que o PDF saiu no container de referencia (10.1).
# FONTCONFIG_FILE: o fontconfig hermetico da skill (no repositorio montado em /work).
# Caches fora do volume montado.
ENV RIMA_CONTAINER=1 \
    FONTCONFIG_FILE=/work/.claude/skills/rima/assets/fontes/fonts.conf \
    PYTHONUTF8=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    XDG_CACHE_HOME=/tmp \
    HOME=/tmp

WORKDIR /work
CMD ["bash"]
