#!/bin/sh
# 12-node Slurm demo, one flow: start the cluster and SSH into the gateway as a user.
#   demo/run.sh [bob|alice]   start (if needed) and log in to the gateway
#   demo/run.sh stop          remove containers, volumes and the demo image
set -eu

demo=$(cd "$(dirname "$0")" && pwd)
state="$demo/.state"
action=${1:-bob}
port=${DEMO_SSH_PORT:-2222}

if docker info >/dev/null 2>&1; then
    docker="docker"
elif sudo -n docker info >/dev/null 2>&1; then
    docker="sudo -n env DEMO_SSH_PORT=$port docker"  # sudo drops the caller environment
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

say() {
    printf '\033[1;36m==>\033[0m %s\n' "$*" >&2
}

start() {
    if [ -z "$(compose ps -q --status running gateway 2>/dev/null)" ]; then
        say '데모 클러스터를 시작합니다 (처음에는 이미지 빌드로 몇 분 걸립니다)'
    fi
    compose --progress quiet up -d  # builds only when the image is missing
    say 'Slurm 노드 12대가 등록되기를 기다립니다'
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
    say '예제 상태를 준비합니다: alice 예약(gpu03), 점검(stor08), 예제 작업(gpu01, stor01)'
    if ! controller scontrol show reservation benchmark-window >/dev/null 2>&1; then
        controller scontrol create reservation ReservationName=benchmark-window \
            StartTime=now Duration=7-00:00:00 Nodes=gpu03 Users=alice >/dev/null
    fi
    controller scontrol update NodeName=stor08 State=DRAIN Reason=demo-disk-check
    submit alice train-preview gpu-demo gpu01 1100
    submit bob io-benchmark storage-bench stor01 1100
    for _ in 1 2 3 4 5 6 7 8 9 10; do  # let the sample jobs start before the first login
        [ "$(controller squeue -h -t R -o %i | wc -l)" -ge 2 ] && break
        sleep 1
    done
}

case "$action" in
    stop)
        say '데모 클러스터를 정리합니다 (컨테이너, 볼륨, 이미지)'
        compose down -v --rmi all
        rm -rf "$state"
        ;;
    alice|bob)
        start
        mkdir -p "$state"
        key="$state/$action.key"
        compose exec -T gateway cat "/home/$action/.ssh/id_ed25519" > "$key"
        chmod 600 "$key"
        say "$action 사용자로 gateway에 접속합니다 (ssh $action@127.0.0.1 -p $port)"
        exec ssh -F /dev/null -t -i "$key" -p "$port" \
            -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o LogLevel=ERROR \
            "$action@127.0.0.1"
        ;;
    *)
        echo 'Usage: demo/run.sh [bob|alice|stop]' >&2
        exit 2
        ;;
esac
