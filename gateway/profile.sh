# Daily login confirmation on the gateway. Install as /etc/profile.d/zz-cluster-gate.sh
case $- in *i*) ;; *) return 0 2>/dev/null || exit 0 ;; esac
if [ "$(id -u)" -ne 0 ]; then
    cluster_gate_stamp="${XDG_CACHE_HOME:-$HOME/.cache}/cluster-gate/login-$(date +%F)"
    if [ ! -e "$cluster_gate_stamp" ]; then
        trap 'echo; exit 1' INT
        echo
        cluster-gate status
        echo
        echo '노드 사용 규칙'
        echo '  - !로 표시된 노드는 다른 사람이 실험 중입니다. 접속하면 실험 결과가 달라질 수 있습니다.'
        echo '  - 노드로 ssh, scp, rsync를 할 때 다른 사람이 쓰는 노드면 다시 확인을 받습니다.'
        echo '  - 실험 보호가 필요하면 관리자에게 Slurm 예약을 요청하세요.'
        printf '위 현황과 규칙을 확인했습니까? (y/N) '
        read -r cluster_gate_answer
        trap - INT
        case "$cluster_gate_answer" in
            y|Y|yes|YES)
                mkdir -p "$(dirname "$cluster_gate_stamp")" && touch "$cluster_gate_stamp"
                echo '확인했습니다. 오늘은 다시 묻지 않습니다.'
                ;;
            *)
                echo '확인하지 않아 접속을 종료합니다.'
                exit 1
                ;;
        esac
        unset cluster_gate_answer
    fi
    unset cluster_gate_stamp
fi
