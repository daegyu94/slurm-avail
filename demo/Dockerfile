FROM mirror.gcr.io/library/debian:trixie-slim
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       munge slurm-client slurmctld slurmd tini \
       openssh-server openssh-client rsync python3-minimal \
    && rm -rf /var/lib/apt/lists/* \
    && ssh-keygen -A \
    && echo 'StrictHostKeyChecking accept-new' > /etc/ssh/ssh_config.d/90-demo.conf \
    && for user in alice bob; do \
         useradd --create-home --shell /bin/bash "$user"; \
         su "$user" -c 'ssh-keygen -q -t ed25519 -N "" -f ~/.ssh/id_ed25519 && cp ~/.ssh/id_ed25519.pub ~/.ssh/authorized_keys'; \
       done
# Demo only: every container shares these host and user keys because they come from one image.
ENV LANG=C.UTF-8
COPY slurm.conf cgroup.conf /etc/slurm/
COPY --chmod=0755 entrypoint.sh /usr/local/bin/demo-entrypoint
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/demo-entrypoint"]
