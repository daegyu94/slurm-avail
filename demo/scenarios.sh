#!/bin/bash
# cnode/cluster-gate scenarios against the running demo (start it with demo/run.sh first).
# Each t line: user, command run on the gateway, pattern the output must match.
# Leaves no allocations behind; exits non-zero if any scenario fails.
cd "$(dirname "$0")/.."
if docker info >/dev/null 2>&1; then docker=docker; else docker="sudo -n docker"; fi
dc() { $docker compose -f demo/compose.yaml "$@"; }
as() { dc exec -T -u "$1" gateway bash -lc "$2" 2>&1 | grep -v -E '^ *(\.---\.|/ \.-\. \\|\| \| \| \||\[=+\]|\[   o   \])' ; }
pass=0; fail=0
t() {  # user command pattern
    out=$(as "$1" "$2")
    if printf '%s' "$out" | grep -qE -- "$3"; then pass=$((pass+1)); printf 'ok    %-6s %-32s %s\n' "$1" "$2" "$(printf '%s' "$out" | head -1)"
    else fail=$((fail+1)); printf 'FAIL  %-6s %-32s expected /%s/\n%s\n' "$1" "$2" "$3" "$out"; fi
}
dc exec -T gateway sh -c '/opt/cluster-gate/install.sh >/dev/null'
for u in alice bob; do as $u 'cnode release' >/dev/null; done
dc exec -T controller sh -c 'scancel -n hog; squeue -h -o "%u %j %N %C"'

echo '--- batch job holds 1 CPU (alice train-preview on gpu01)'
t bob   'cnode use gpu01 30m'      '\[SUCCESS\] gpu01 공유 사용'
t bob   'squeue -h -u bob -n node-use -o %C' '^1$'
t alice 'cnode use gpu01'          '\[WARN\].*바로 ssh gpu01'
t bob   'cnode use gpu01'          '\[WARN\] gpu01: 이미 공유 사용 중'
t bob   'cnode lock gpu01'         '\[FAIL\] gpu01: 다른 사람이 쓰는 중'
t bob   'ssh gpu01 hostname'       '내 노드, 접속합니다|^gpu01'
echo '--- two users share a free node'
t alice 'cnode use gpu04'          '\[SUCCESS\]'
t bob   'cnode use gpu04'          '\[SUCCESS\]'
t bob   'squeue -h -w gpu04 -o "%u %C" | sort | tr "\n" " "' 'alice 4 bob 4'
t alice 'cnode lock gpu04'         '\[FAIL\] gpu04: 다른 사람이 쓰는 중'
t alice 'cnode use stor05'         '\[SUCCESS\]'
t alice 'cnode lock stor05'        '\[FAIL\] stor05: 공유 사용 중인 노드입니다'
t alice 'cnode release stor05 && cnode lock stor05' '\[SUCCESS\] stor05 잠금'
t bob   'cnode lock gpu04'         '\[FAIL\] gpu04: 다른 사람이 쓰는 중'
echo '--- lock blocks others'
t alice 'cnode lock gpu02 2h40m'   '\[SUCCESS\] gpu02 잠금 시작.*2시간 40분'
t alice 'cnode lock gpu02'         '\[WARN\] gpu02: 이미 잠금 중'
t bob   'cnode use gpu02'          '\[FAIL\] gpu02: 이미 다른 사람이 잠갔습니다'
t bob   'cnode lock gpu02'         '\[FAIL\] gpu02: 이미 다른 사람이 잠갔습니다'
t bob   'CLUSTER_GATE_ACK=1 ssh gpu02 hostname' 'denied|Access|closed|Permission'
t bob   'cnode release --force gpu02' '\[FAIL\].*관리자만'
echo '--- reservation and drain'
t bob   'cnode use gpu03'          '\[FAIL\] gpu03: 사용 불가 노드라'
t alice 'cnode use gpu03'          '\[SUCCESS\] gpu03 공유 사용'
t bob   'cnode lock stor08'        '\[FAIL\] stor08: 사용 불가 노드라'
echo '--- storage partition, own batch job'
t bob   'cnode use stor02'         '\[SUCCESS\] stor02'
t bob   'cnode use stor01'         '\[WARN\] stor01: 이미 내 할당'
t bob   'cnode lock stor03 1d'     '\[SUCCESS\] stor03 잠금.*1일'
echo '--- batch job fills the node'
dc exec -T -u alice controller sbatch -J hog -p storage-bench -w stor04 -n 4 -t 10 --chdir=/tmp --output=/dev/null --wrap 'sleep 600'
for i in 1 2 3 4 5 6 7 8 9 10; do dc exec -T controller squeue -h -n hog -t R -o %i | grep -q . && break; sleep 1; done
dc exec -T controller squeue -n hog -o '%i %T %R %C'
t bob   'cnode use stor04'         '\[FAIL\] stor04: 다른 작업이 CPU를 모두'
echo '--- file copy and remote commands go through the same checks'
t bob   'echo hi > /tmp/f; rsync /tmp/f gpu02:/tmp/f; echo rc=$?' 'rc=255'
t bob   'scp -q /tmp/f gpu02:/tmp/f; echo rc=$?'  'rc=255'
t bob   'sftp -b /dev/null gpu02; echo rc=$?'    'rc=255'
t bob   'ssh gpu02 hostname; echo rc=$?'        'rc=255'
t bob   'ssh -F /dev/null -o StrictHostKeyChecking=no gpu02 true' 'pam_slurm_adopt'
t bob   'cnode use stor06 >/dev/null; rsync /tmp/f stor06:/tmp/f && scp -q stor06:/tmp/f /tmp/g && ssh stor06 cat /tmp/f; cnode release stor06 >/dev/null' '^hi$'
echo '--- input errors'
t bob   'cnode use gpu99'          '\[FAIL\] gpu99: Slurm에 없는 노드'
t bob   'cnode use gpu01 3x'       '시간 형식이 잘못'
t bob   'cnode lock'               '사용법'
echo '--- status reflects allocations'
t bob   'cluster-gate status'      '내 노드 +[0-9]+대 +gpu01\(공유\) gpu04\(공유\) stor01~03'
echo '--- release'
t bob   'cnode release gpu02'      '\[WARN\] 해제할 할당이 없습니다: gpu02'
t bob   'cnode release gpu04'      '\[SUCCESS\] 해제했습니다: gpu04'
t bob   'cnode release'            '\[SUCCESS\] 해제했습니다'
t bob   'cnode release'            '\[WARN\] 해제할 할당이 없습니다'
t alice 'cnode release'            '\[SUCCESS\]'
dc exec -T controller scancel -n hog
echo "pass=$pass fail=$fail"
[ "$fail" -eq 0 ]
