# Gateway login flow. Install as /etc/profile.d/zz-cluster-gate.sh
#   every login: slurm-avail TUI -> per-node verdict box; first login of the day: y/N confirmation
case $- in *i*) ;; *) return 0 2>/dev/null || exit 0 ;; esac
if [ "$(id -u)" -ne 0 ] && [ -t 1 ]; then
    if command -v slurm-avail >/dev/null 2>&1; then
        slurm-avail --view nodes || true
    fi
    cluster-gate status
    cluster_gate_stamp="${XDG_CACHE_HOME:-$HOME/.cache}/cluster-gate/login-$(date +%F)"
    if [ ! -e "$cluster_gate_stamp" ]; then
        trap 'echo; exit 1' INT
        cluster-gate rules
        printf '오늘의 노드 사용 현황과 규칙을 확인했습니까? (y/N) '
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
