#!/bin/sh
# Install the login confirmation and node access check on a gateway (run as root).
set -eu
cd "$(dirname "$0")"
install -m 0755 cluster-gate /usr/local/bin/cluster-gate
install -m 0755 cnode /usr/local/bin/cnode
install -m 0644 profile.sh /etc/profile.d/zz-cluster-gate.sh
install -D -m 0644 tmux.conf /etc/cluster-gate/tmux.conf
install -m 0644 ssh_config /etc/ssh/ssh_config.d/10-cluster-gate.conf
echo 'cluster-gate를 설치했습니다. 새 SSH 로그인부터 적용됩니다.'
