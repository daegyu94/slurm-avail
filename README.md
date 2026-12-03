# slurm-avail (한국어 fork)

연구실이나 팀이 함께 쓰는 Slurm 클러스터를 위한 gateway 도구입니다. gateway에 SSH로 들어오면 바로 노드 현황 화면이 열리고, 노드마다 **지금 내가 쓸 수 있는지**를 알려줍니다. 혼자 써야 하는 실험은 노드를 잠그고, 개발처럼 같이 써도 되는 작업은 공유로 씁니다. 할당받지 않은 노드에는 SSH로 들어갈 수 없습니다.

이 저장소는 [LukasBuschmann/slurm-avail](https://github.com/LukasBuschmann/slurm-avail)의 fork입니다. 원본 대시보드에 한국어 화면(`--lang ko`), 실험 예약 조회(`--reservations`), Claude Code용 MCP 조회, gateway 로그인 흐름(`cluster-gate`, `cnode`), 12노드 Docker 데모를 더했습니다. 원본 영어 문서는 [README.en.md](README.en.md)에 있습니다.

![gateway에 SSH로 접속하면 화면 맨 위에 접힌 현황 상자가 고정된 채 slurm-avail이 열리고, 하루 첫 접속에는 규칙을 확인받습니다. alice가 잠근 gpu04는 잠금도 접속도 거부되고, cnode -v x 로 사용 불가 섹션을 펼쳐 봅니다. bob이 gpu02를 잠그고 접속한 뒤 alice가 잠금을 풀면 위쪽 상자가 저절로 바뀝니다](assets/gateway-flow-ko.gif)

## 사용 흐름

1. **gateway 접속:** `ssh gateway`를 하면 화면 맨 위 5줄에 **접힌 현황 상자**가 고정됩니다. 상자는 셸을 쓰는 동안 계속 보이고 15초마다 갱신됩니다. `clear`를 하거나 vim, TUI를 써도 사라지지 않습니다. 노드, 작업, 예약을 자세히 보려면 `slurm-avail`을 실행합니다.
2. **하루 첫 접속:** 사용 규칙을 보고 y를 눌러야 셸을 쓸 수 있습니다. N이면 접속이 끊깁니다.
3. **노드 할당:** `cnode use <노드>`(공유) 또는 `cnode lock <노드>`(잠금)로 할당받습니다.
4. **노드 접속:** 할당받은 노드에 `ssh`, `scp`, `rsync`로 접속합니다. 다른 사람이 잠갔거나 공유 중인 노드에 접속하려 하면 경고 상자를 보여주고 다시 확인합니다.
5. **사용 종료:** `cnode release`로 할당을 해제합니다. 시간이 지나도 자동으로 풀립니다.

```
+-- 클러스터 사용 현황   bob  07:04 ------ 펼치기: cnode -v   노드 하나: cnode <노드> --+
| [X] 사용 불가  2대   gpu03 stor08
| [~] 공유 중    1대   gpu01
| [*] 내 노드    2대   gpu02 stor01
| [ ] 사용 가능  7대   gpu04 stor02~07
```

노드 판정은 네 가지입니다.

| 표시 | 뜻 | 할 수 있는 것 |
| --- | --- | --- |
| `[X]` 사용 불가 | 다른 사람이 잠금, 관리자 예약, 점검 중, 또는 자원이 꽉 참 | 할당도 SSH도 되지 않음 |
| `[~]` 공유 중 | 다른 사람이 일부 자원으로 개발 중 | `cnode use`로 남은 자원을 같이 사용 |
| `[*]` 내 노드 | 내가 잠갔거나 공유로 할당받음, 또는 내 예약 | `ssh <노드>`로 접속 |
| `[ ]` 사용 가능 | 아무도 쓰지 않음 | `cnode use` 또는 `cnode lock` |

## cnode 명령

```sh
cnode                     # 접힌 상자 (섹션마다 한 줄)
cnode -v                  # 모두 펼치기: 노드마다 누가 언제까지 쓰는지
cnode -v x                # 한 섹션만 펼치기: x 사용 불가, s 공유 중, m 내 노드, f 사용 가능
cnode gpu04               # 노드 하나만 펼치기
cnode use  gpu02 2h       # 공유로 2시간 사용 (다른 사람도 같이 사용)
cnode lock gpu02 4h       # 실험용 잠금 (다른 사용자는 할당, SSH 불가)
cnode mine                # 내 할당 목록
cnode release [gpu02]     # 해제 (노드를 생략하면 전부)
```

시간은 `90m`, `2h`, `2.5h`, `2h40m`, `1d2h`처럼 쓰고(단위가 없으면 분), 기본값은 1시간입니다. 시간이 지나면 할당이 자동으로 풀리고, 그 노드에 남아 있던 내 세션과 프로세스도 종료됩니다. `cnode release`도 같은 일을 바로 합니다. 할당하거나 해제하면 위쪽 상자가 바로 바뀝니다.

다른 사람의 잠금이 오래 남아 있으면 관리자가 `sudo cnode release --force <노드>`로 풀 수 있습니다. 그 노드의 cnode 할당(누가, 언제까지)을 보여주고 y/N로 확인한 뒤 해제합니다. 일반 사용자는 실행할 수 없습니다.

`ssh <노드>`를 하면 결과가 색으로 표시됩니다. 내 노드는 초록색 한 줄을 보여주고 바로 접속합니다. 사용 불가 노드는 빨간색, 공유 중인 노드는 노란색 경고 상자를 보여줍니다. `cnode use`는 비어 있거나 다른 `cnode use`만 있는 노드에서는 노드 CPU 전체를 공유 모드(`--oversubscribe`)로 잡아서, 여러 사람이 각자 노드 전체를 씁니다. 파티션에 `OverSubscribe=YES`가 필요합니다. 일반 batch 작업이 돌고 있는 노드에서는 Slurm이 공유 모드 작업을 같이 놓지 않으므로 CPU 1개로 등록하고 나머지는 다른 사용자에게 남깁니다. 이때도 Slurm의 cgroup 제한을 켜지 않았다면 사용량은 제한되지 않습니다. `cnode lock`은 `salloc --exclusive=user`로 할당합니다. 결과는 `[SUCCESS]`(초록), `[FAIL]`(빨강), `[WARN]`(노랑)으로 시작합니다. 이미 잠겼거나 예약, 점검 중인 노드는 Slurm에 요청하기 전에 `[FAIL]`로 바로 거절하고 누가 언제까지 쓰는지 알려줍니다. 이미 내가 잠근 노드를 다시 잠그거나 해제할 할당이 없으면 `[WARN]`입니다.

위쪽 고정 상자는 tmux의 여러 줄 상태 표시줄로 만듭니다. 원하지 않으면 `mkdir -p ~/.config/cluster-gate && touch ~/.config/cluster-gate/no-pin`으로 끌 수 있고, 그때는 프롬프트 앞에 `[X2 ~1 *2 free7]` 같은 한 줄 요약이 붙습니다. 접속이 끊기면 tmux 세션도 함께 끝납니다.

## 데모로 먼저 써 보기

Docker가 있는 호스트에서 한 줄이면 됩니다. 12노드 Slurm 클러스터(GPU 역할 4대, 스토리지 벤치마크 역할 8대, 노드당 CPU 4개)와 gateway가 뜨고, bob으로 gateway에 SSH 접속합니다. 노드 역할은 이름으로만 표현하며 실제 GPU나 스토리지 장치는 없습니다.

```sh
demo/run.sh          # bob으로 접속 (exit로 종료, 다시 실행하면 재접속)
demo/run.sh alice    # alice로 접속: gpu03 예약이 "내 노드"로 보임
demo/run.sh stop     # 컨테이너, 볼륨, 데모 이미지 정리
demo/scenarios.sh    # 데모에서 시나리오 42개 확인 (잠금, 공유, 예약, 점검, 해제, rsync, scp, sftp)
```

데모에는 alice의 `gpu03` 실험 예약, alice가 `gpu01`에서 공유로 돌리는 작업, bob의 `stor01` 작업, 점검 중인 `stor08`이 미리 들어 있습니다. 다른 사용자의 잠금을 보려면 alice로 접속해서 `cnode lock gpu04`를 실행한 뒤 bob으로 다시 접속해 보세요. gateway는 `127.0.0.1:2222`에서 열립니다 (`DEMO_SSH_PORT`로 변경).

## 실제 gateway와 노드에 설치

**gateway:** Slurm 클라이언트, Python 3, tmux 3.2 이상, `slurm-avail`이 있는 상태에서 root로 설치합니다.

```sh
sudo gateway/install.sh
```

| 설치 파일 | 역할 |
| --- | --- |
| `/usr/local/bin/cluster-gate` | 판정 상자(`status`), 고정 상자 줄(`pin`), 접속 전 확인(`check`), 노드 설명(`show`, `why`) |
| `/usr/local/bin/cnode` | `use`, `lock`, `release`, `mine`, 접기와 펼치기 |
| `/etc/profile.d/zz-cluster-gate.sh` | 로그인마다 상자를 고정한 tmux, 하루 한 번 규칙 확인 |
| `/etc/cluster-gate/tmux.conf` | 위쪽 5줄에 접힌 상자를 고정하는 tmux 설정 |
| `/etc/ssh/ssh_config.d/10-cluster-gate.conf` | gateway의 모든 ssh, scp, rsync 전에 `cluster-gate check` 실행 |

**계산 노드:** 할당 없는 SSH를 막는 것은 Slurm의 `pam_slurm_adopt`입니다. 데모의 `demo/slurm.conf`와 `demo/entrypoint.sh`가 예시입니다.

1. `slurm.conf`에 `PrologFlags=Contain`을 추가합니다.
2. 노드에 `libpam-slurm-adopt`를 설치합니다.
3. `/etc/pam.d/sshd`의 `@include common-account` 아래에 `account required pam_slurm_adopt.so`를 넣습니다.

관리자 계정이 노드에 들어갈 수 있도록 `pam_access` 예외를 먼저 두세요. 적용 전에 사용자에게 "할당 후 SSH"로 바뀐다는 공지가 필요합니다.

**알아 둘 점**
- 터미널이 없는 접속(cron, 스크립트)은 확인을 받을 수 없어 경고 대상 노드에서는 거부됩니다. 확인한 뒤 `CLUSTER_GATE_ACK=1`을 붙이면 통과합니다.
- Slurm 조회가 실패하면 SSH를 막지 않고 경고만 출력합니다.
- gateway의 확인 상자는 안내 장치라 사용자 설정으로 우회할 수 있습니다. 실제 차단은 노드의 `pam_slurm_adopt`가 담당합니다.

## 설치와 실행

Python 3.11 이상과 `uv`를 사용하는 예입니다. 로컬 모드에서는 게이트웨이에서 Slurm 클라이언트 명령을 실행할 수 있어야 합니다. SSH 모드에서는 지정한 로그인 노드가 Slurm에 연결되어 있어야 합니다.

```sh
git clone https://github.com/daegyu94/slurm-avail.git
cd slurm-avail
uv sync
uv run slurm-avail --lang ko
```

영어는 기본 언어이며, `--lang en`으로 명시할 수 있습니다. 한글이 정상적으로 표시되는 UTF-8 터미널에서 사용하세요.

## 클러스터 등록

- **화면에서 등록** — `uv run slurm-avail --lang ko --init`를 실행합니다. `a`로 클러스터를 추가하고 이름, 연결 방식, SSH 주소를 입력한 뒤 `s`로 저장합니다. 클러스터가 로컬에서 연결된다면 `local`을 사용합니다.
- **파일로 등록** — [TOML 예시](config.example.toml)를 바탕으로 각 클러스터를 `[[clusters]]` 항목으로 기록한 뒤 `--config clusters.toml`로 엽니다. 여러 클러스터를 한 파일로 배포할 수 있습니다.

```toml
version = 1

[[clusters]]
name = "gpu-a"
mode = "ssh"
addresses = ["gpu-a-login"]
```

SSH 주소에는 게이트웨이에서 이미 접속할 수 있는 로그인 노드 주소나 SSH 별칭을 넣습니다. 실제 예약과 작업 정보는 실행 계정으로 Slurm에서 볼 수 있는 범위를 따릅니다.

## 클러스터와 실험 예약 확인

**노드** 탭에서 클러스터별 여유 자원을 비교하고, 노드 그룹을 고른 뒤 `Enter`로 노드 목록을 펼칩니다. 노드를 선택하면 할당량과 관련 예약 이름, 종료 시각, 지정된 사용자를 하단에서 확인할 수 있습니다. 좁은 화면이거나 예약이 여러 개라면 전체 목록을 CLI로 조회할 수 있습니다.

```sh
uv run slurm-avail --lang ko --once --view nodes --config clusters.toml
uv run slurm-avail --lang ko --once --view jobs --cluster gpu-a --config clusters.toml
uv run slurm-avail --lang ko --reservations --cluster gpu-a --config clusters.toml
```

`--reservations`는 진행 중이거나 예정된 예약을 출력합니다. 클러스터를 생략하면 설정에서 표시 중인 클러스터를 모두 조회합니다. 예약의 사용자, 계정, 그룹은 Slurm에 등록된 사용 대상입니다. 이 화면에서 예약 신청자나 승인자는 확인할 수 없습니다. 예약 생성과 작업 제출은 운영자의 기존 Slurm 절차를 사용합니다.

## Claude Code에서 조회

`uv sync`로 로컬 실행 파일을 준비한 뒤 아래를 실행합니다. 예시에서는 현재 디렉터리의 `clusters.toml`을 사용합니다. [Claude Code MCP 문서](https://code.claude.com/docs/en/mcp)

```sh
claude mcp add --scope local \
  --env "SLURM_AVAIL_BIN=$PWD/.venv/bin/slurm-avail" \
  --env "SLURM_AVAIL_CONFIG=$PWD/clusters.toml" \
  --transport stdio slurm-avail -- \
  uv run --script "$PWD/tools/mcp_server.py"
```

`cluster_status`는 노드, 작업, 예약을 조회하는 읽기 전용 도구입니다. 예를 들어 “gpu-a의 실험 예약 대상과 종료 시각을 알려줘”라고 요청할 수 있습니다.
