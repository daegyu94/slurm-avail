FROM mirror.gcr.io/library/debian:trixie-slim
RUN apt-get update \
    && DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends \
       munge slurm-client slurmctld slurmd tini \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --uid 2001 --create-home alice \
    && useradd --uid 2002 --create-home bob
COPY slurm.conf cgroup.conf /etc/slurm/
COPY --chmod=0755 entrypoint.sh /usr/local/bin/demo-entrypoint
ENTRYPOINT ["/usr/bin/tini", "--", "/usr/local/bin/demo-entrypoint"]
