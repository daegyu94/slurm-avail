# slurm-avail (한국어 fork)

여러 Slurm 클러스터의 노드, 작업, 실험 예약을 터미널에서 한눈에 보는 대시보드입니다. 게이트웨이 서버에 접속한 사용자가 SSH로 노드에 들어가기 전에 지금 어떤 노드를 쓸 수 있는지, 누가 실험 예약을 걸어 두었는지 확인하는 용도로 씁니다.

이 저장소는 [LukasBuschmann/slurm-avail](https://github.com/LukasBuschmann/slurm-avail)의 fork입니다. 원본 기능은 그대로 두고 한국어 화면(`--lang ko`), 실험 예약 조회(`--reservations`), Claude Code용 MCP 조회, gateway 접속 확인(`cluster-gate`), 12노드 Docker 데모를 더했습니다. 원본 영어 문서는 [README.en.md](README.en.md)에 있습니다.

Slurm 상태 코드, 원격 명령 오류와 일부 상세 필드는 원래 영어 표기를 사용합니다.

![같은 터미널에서 CLI로 실험 예약을 조회한 뒤 TUI에서 노드 그룹을 펼쳐 gpu03의 예약 대상과 종료 시각, 작업 화면을 확인하는 데모](assets/demo-ko.gif)

## 데모로 먼저 써 보기

Docker가 있는 호스트에서 아래 한 줄이면 GPU 역할 노드 4대와 스토리지 벤치마크 역할 노드 8대로 이루어진 Slurm 클러스터가 뜨고 한국어 TUI가 열립니다. 실행 중인 작업, 대기 작업, `gpu03` 실험 예약, `stor08` 점검 상태를 미리 만들어 둡니다. 노드 역할은 이름과 feature로만 표현하며 실제 GPU나 스토리지 장치는 없습니다.

```sh
demo/run.sh                # 클러스터 준비 후 TUI 열기 (q로 종료)
demo/run.sh gateway        # gateway에 SSH로 접속해 접속 확인 흐름 체험
demo/run.sh reservations   # CLI로 실험 예약 조회
demo/run.sh nodes          # CLI로 노드 현황 한 번 출력
demo/run.sh jobs           # CLI로 작업 현황 한 번 출력
demo/run.sh stop           # 컨테이너와 데모 설정 정리
```

TUI의 **노드** 탭에서 `↓`로 노드 그룹을 고르고 `Enter`로 펼친 뒤 `↓`로 `gpu03`을 고르면 하단에 예약 이름, 종료 시각, 대상 사용자가 나옵니다. `Tab`으로 다른 화면으로 넘어갑니다.

## gateway 접속 확인 (cluster-gate)

gateway에 SSH로 들어오는 사용자는 그날 첫 로그인 때 클러스터 현황과 노드 사용 규칙을 보고 확인(y)해야 셸을 쓸 수 있습니다. N이면 접속이 끊깁니다. 이후 gateway에서 노드로 `ssh`, `scp`, `rsync`를 할 때 그 노드에 다른 사람의 실험 예약, 실행 중인 작업, 점검 상태가 있으면 경고하고 다시 확인을 받습니다. 같은 노드의 같은 경고는 하루에 한 번만 묻습니다.

![gateway 첫 로그인 때 현황을 확인하고, alice가 예약한 gpu03에 접속하려 하자 경고 후 확인을 받고, 비어 있는 gpu02에는 바로 접속하는 데모](assets/gateway-ko.gif)

데모에서는 아래 명령으로 실제 SSH 접속을 해 볼 수 있습니다. 데모 gateway는 `127.0.0.1:2222`에서 열립니다 (`DEMO_SSH_PORT`로 변경).

```sh
demo/run.sh gateway        # bob으로 gateway에 SSH 접속
demo/run.sh gateway alice  # 예약을 가진 alice로 접속하면 gpu03은 "내 예약"으로 표시
```

실제 gateway에는 Slurm 클라이언트와 Python 3가 있는 상태에서 root로 설치합니다.

```sh
sudo gateway/install.sh
```

설치되는 파일은 세 개입니다.

| 파일 | 역할 |
| --- | --- |
| `/usr/local/bin/cluster-gate` | 현황 요약(`status`)과 노드 접속 확인(`check`) |
| `/etc/profile.d/zz-cluster-gate.sh` | 대화형 로그인 때 하루 한 번 현황 확인 |
| `/etc/ssh/ssh_config.d/10-cluster-gate.conf` | gateway의 모든 ssh, scp, rsync 전에 `cluster-gate check` 실행 |

터미널이 없는 접속(cron, 스크립트)은 확인을 받을 수 없어 거부됩니다. 내용을 확인한 뒤 `CLUSTER_GATE_ACK=1`을 붙여 실행하면 통과합니다. Slurm 조회가 실패하면 SSH를 막지 않고 경고만 출력합니다.

이 확인은 gateway의 공용 설정으로 동작하는 안내 장치입니다. 사용자가 자기 `~/.ssh/config`에서 `ProxyCommand`를 지정하는 식으로 우회할 수 있습니다. 실험 노드를 확실히 보호하려면 계산 노드에 Slurm의 `pam_slurm_adopt`를 적용해서, 그 노드에 할당이 있는 사용자만 SSH로 들어오게 하세요.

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
