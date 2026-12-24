# Debian 13 slim, pinned by digest so every build starts from the same bytes.
FROM debian:trixie-slim@sha256:faa19aad47c2bab02ff384beff2e98af8a452d6a089015a639b502e123d48979

# Debian installs cowsay and fortune in /usr/games, which is not on PATH by default.
ENV PATH="/usr/games:${PATH}"

# netcat-openbsd: wisecow.sh uses `nc -N`, which netcat-traditional does not have.
# fortunes-min:   the quotes themselves; fortune-mod is only the program.
# tini:           PID 1, so SIGTERM stops the container at once.
# Package versions are not pinned: Debian removes old versions from its mirrors,
# so an exact pin would break the build at the next security update.
# hadolint ignore=DL3008
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        cowsay \
        fortune-mod \
        fortunes-min \
        netcat-openbsd \
        tini \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 10001 wisecow \
    && useradd --uid 10001 --gid 10001 --no-create-home --shell /usr/sbin/nologin wisecow \
    && install -d -o 10001 -g 10001 /work

COPY --chmod=0755 wisecow-source/wisecow.sh /usr/local/bin/wisecow.sh
COPY --chmod=0644 wisecow-source/LICENSE /usr/share/doc/wisecow/LICENSE

# wisecow.sh creates its FIFO ("response") in the current directory, so this is
# the one directory the runtime user must be able to write to.
WORKDIR /work

# Numeric, so Kubernetes can check runAsNonRoot without reading /etc/passwd.
USER 10001:10001

EXPOSE 4499
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/wisecow.sh"]
