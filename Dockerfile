FROM debian:bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive \
    PATH="/usr/games:${PATH}"

RUN apt-get update \
    && apt-get install -y --no-install-recommends bash cowsay fortune-mod fortunes-min netcat-openbsd socat ca-certificates \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 10001 --home-dir /tmp --shell /usr/sbin/nologin wisecow

COPY --chown=root:root --chmod=0755 wisecow-source/wisecow.sh /usr/local/bin/wisecow.sh
COPY --chown=root:root --chmod=0755 app/wisecow-handler.sh /usr/local/bin/wisecow-handler.sh
COPY --chown=root:root --chmod=0644 wisecow-source/LICENSE /usr/share/doc/wisecow/LICENSE

USER 10001:10001
WORKDIR /tmp
EXPOSE 4499
CMD ["socat", "-d", "-d", "TCP-LISTEN:4499,reuseaddr,fork", "EXEC:/usr/local/bin/wisecow-handler.sh"]
