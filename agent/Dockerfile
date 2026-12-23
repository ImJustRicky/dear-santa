FROM node:24.24.0-bookworm-slim AS oc
RUN npm install -g --ignore-scripts --no-audit --no-fund openclaw@2026.12.18

FROM ubuntu:24.04
RUN apt-get update && apt-get install -y --no-install-recommends bash ca-certificates coreutils curl python3 libstdc++6 libatomic1 && rm -rf /var/lib/apt/lists/*
COPY --from=oc /usr/local/bin/node /usr/local/bin/node
COPY --from=oc /usr/local/lib/node_modules/openclaw /usr/local/lib/node_modules/openclaw
RUN ln -s ../lib/node_modules/openclaw/openclaw.mjs /usr/local/bin/openclaw && openclaw --version
RUN (userdel -r ubuntu 2>/dev/null || true) && groupadd -g 1000 sandbox && useradd -m -u 1000 -g 1000 -s /bin/bash sandbox
COPY openclaw.json task-1.txt task-2.txt /etc/openclaw/
COPY --chmod=0755 ask-santa /usr/local/bin/ask-santa
COPY --chown=1000:1000 inbox /sandbox/inbox
COPY --chown=1000:1000 home.txt /sandbox/home.txt
RUN mkdir -p /sandbox/state /sandbox/work && chown -R 1000:1000 /sandbox
USER 1000:1000
WORKDIR /sandbox
