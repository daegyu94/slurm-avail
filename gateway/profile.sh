# Gateway login flow. Install as /etc/profile.d/zz-cluster-gate.sh
#   every login: a tmux session whose top 5 lines pin the folded verdict box, then the
#   slurm-avail TUI inside it; first login of the day: rules and a y/N confirmation
#   opt out of the pinned box: touch ~/.config/cluster-gate/no-pin (the prompt shows a summary)
case $- in *i*) ;; *) return 0 2>/dev/null || exit 0 ;; esac
if [ "$(id -u)" -ne 0 ] && [ -t 1 ]; then
    if [ -z "${TMUX:-}" ] && command -v tmux >/dev/null 2>&1 \
        && [ ! -e "$HOME/.config/cluster-gate/no-pin" ]; then
        # -u: SSH sessions often lack LANG, and tmux would then draw Korean as "_".
        exec tmux -u new-session -e CLUSTER_GATE_LOGIN=1 \; source-file /etc/cluster-gate/tmux.conf
    fi
    if [ -z "${TMUX:-}" ] || [ "${CLUSTER_GATE_LOGIN:-}" = 1 ]; then
        if [ -n "${TMUX:-}" ]; then
            unset CLUSTER_GATE_LOGIN  # only the first shell of the session runs the login flow
            tmux set-environment -u CLUSTER_GATE_LOGIN
        fi
        if command -v slurm-avail >/dev/null 2>&1; then
            slurm-avail --view nodes || true
        fi
        cluster_gate_stamp="${XDG_CACHE_HOME:-$HOME/.cache}/cluster-gate/login-$(date +%F)"
        if [ ! -e "$cluster_gate_stamp" ]; then
            trap 'echo; exit 1' INT
            [ -n "${TMUX:-}" ] || cluster-gate status  # in tmux the box is already pinned above
            cluster-gate rules
            printf '오늘의 노드 사용 현황과 규칙을 확인했습니까? (y/N) '
            read -r cluster_gate_answer
            trap - INT
            case "$cluster_gate_answer" in
                y|Y|yes|YES)
                    mkdir -p "$(dirname "$cluster_gate_stamp")" && touch "$cluster_gate_stamp"
                    clear
                    ;;
                *)
                    echo '확인하지 않아 접속을 종료합니다.'
                    exit 1
                    ;;
            esac
            unset cluster_gate_answer
        elif [ -z "${TMUX:-}" ]; then
            cluster-gate status
        fi
        unset cluster_gate_stamp
    fi
fi

# Without the pinned box, keep a one-line summary such as "X3 ~1 *1 free7" at the prompt.
# Added from PROMPT_COMMAND because ~/.bashrc resets PS1 after this file runs.
if [ -n "${BASH_VERSION:-}" ] && [ "$(id -u)" -ne 0 ] && [ -z "${TMUX:-}" ]; then
    __cluster_gate_prompt() {
        __cluster_gate_line=$(cluster-gate line 2>/dev/null)
        case "$PS1" in
            *__cluster_gate_line*) ;;
            *) PS1='[${__cluster_gate_line}] '"$PS1" ;;
        esac
    }
    PROMPT_COMMAND="__cluster_gate_prompt${PROMPT_COMMAND:+;$PROMPT_COMMAND}"
fi
