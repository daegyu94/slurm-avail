#!/bin/sh
set -eu

if [ "$1" = controller ] && [ ! -s /etc/munge/munge.key ]; then
    key=$(mktemp /etc/munge/.munge-key.XXXXXX)
    dd if=/dev/urandom of="$key" bs=1024 count=1 status=none
    chown munge:munge "$key"
    chmod 0400 "$key"
    mv "$key" /etc/munge/munge.key
fi
if [ "$1" != controller ]; then
    timeout 30 sh -c 'until test -s /etc/munge/munge.key; do sleep 1; done'
fi
install -d -o munge -g munge /run/munge
runuser -u munge -- munged
install -d /run/sshd

case "$1" in
    controller)
        install -d -o slurm -g slurm /var/spool/slurmctld
        install -d -m 1777 /jobs
        exec slurmctld -D
        ;;
    compute)
        install -d /var/spool/slurmd
        # Only users with a Slurm allocation on this node may SSH in.
        if ! grep -q pam_slurm_adopt /etc/pam.d/sshd; then
            sed -i '/^@include common-account/a account    required     pam_slurm_adopt.so' /etc/pam.d/sshd
        fi
        /usr/sbin/sshd
        exec slurmd -D
        ;;
    gateway)
        /opt/cluster-gate/install.sh
        exec /usr/sbin/sshd -D -e
        ;;
    *) exit 2 ;;
esac
