#!/bin/sh
# 12-node Slurm demo for slurm-avail: ./demo/run.sh [tui|start|gateway [user]|nodes|jobs|reservations|stop]
set -eu

demo=$(cd "$(dirname "$0")" && pwd)
repo=$(dirname "$demo")
state="$demo/.state"
action=${1:-tui}

if docker info >/dev/null 2>&1; then
    docker="docker"
elif sudo -n docker info >/dev/null 2>&1; then
    docker="sudo -n docker"
else
    echo 'Docker 접속 권한이 필요합니다. (docker 또는 sudo -n docker)' >&2
    exit 1
fi

compose() {
    $docker compose -f "$demo/compose.yaml" "$@"
}

controller() {
    compose exec -T controller "$@"
}

submit() {  # user job partition node seconds
    if ! controller squeue -h --user="$1" --name="$2" -o '%i' | grep -q '[0-9]'; then
        compose exec -T -u "$1" controller sbatch --parsable --job-name="$2" \
            --partition="$3" --nodelist="$4" --time=00:20:00 --chdir=/jobs \
            --output=/jobs/%j.out --wrap="sleep $5" >/dev/null
    fi
}

# slurm-avail runs Slurm commands in local mode; these shims forward them into the controller as bob.
write_config() {
    mkdir -p "$state/bin"
    for command in sinfo squeue scontrol sprio sshare sacct date id; do
        cat > "$state/bin/$command" <<EOF
#!/bin/sh
exec $docker compose -f "$demo/compose.yaml" exec -T -u bob controller "\${0##*/}" "\$@"
EOF
        chmod +x "$state/bin/$command"
    done
    cat > "$state/demo.toml" <<EOF
version = 1

[[clusters]]
name = "DEMO"
mode = "local"
slurm_bin_path = "$state/bin"
EOF
}

start() {
    compose up -d  # builds only when the image is missing; "stop" removes it
    echo '노드 12대가 Slurm에 등록되기를 기다립니다.'
    attempt=0
    until [ "$(controller sinfo -N -h -o '%N %T' 2>/dev/null |
        awk '$2 !~ /unknown|down|not_responding/ {print $1}' | sort -u | wc -l)" -eq 12 ]; do
        attempt=$((attempt + 1))
        if [ "$attempt" -ge 60 ]; then
            compose ps >&2
            echo 'Slurm 노드가 시간 안에 등록되지 않았습니다.' >&2
            exit 1
        fi
        sleep 1
    done
    if ! controller scontrol show reservation benchmark-window >/dev/null 2>&1; then
        controller scontrol create reservation ReservationName=benchmark-window \
            StartTime=now Duration=7-00:00:00 Nodes=gpu03 Users=alice >/dev/null
    fi
    controller scontrol update NodeName=stor08 State=DRAIN Reason=demo-disk-check
    submit alice train-preview gpu-demo gpu01 1100
    submit bob evaluate gpu-demo gpu01 60
    submit bob io-benchmark storage-bench stor01 1100
    write_config
}

avail() {
    cd "$repo"
    exec uv run slurm-avail --lang "${SLURM_AVAIL_LANG:-ko}" --config "$state/demo.toml" "$@"
}

# Log in to the demo gateway over real SSH, as a user would (default bob).
gateway() {
    user=${1:-bob}
    key="$state/$user.key"
    compose exec -T gateway cat "/home/$user/.ssh/id_ed25519" > "$key"
    chmod 600 "$key"
    exec ssh -F /dev/null -t -i "$key" -p "${DEMO_SSH_PORT:-2222}" \
        -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
        "$user@127.0.0.1"
}

case "$action" in
    tui) start; avail ;;
    start) start; echo "설정 파일: $state/demo.toml" ;;
    gateway) start >/dev/null; gateway "${2:-bob}" ;;
    nodes|jobs) write_config; avail --once --view "$action" ;;
    reservations) write_config; avail --reservations ;;
    stop) compose down -v --rmi all; rm -rf "$state" ;;
    *) echo 'Usage: demo/run.sh [tui|start|gateway [user]|nodes|jobs|reservations|stop]' >&2; exit 2 ;;
esac
