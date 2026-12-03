# slurm-avail 한국어 사용 안내

게이트웨이에서 기존 Slurm 클러스터의 노드와 작업, 실험 예약을 확인합니다. 현재 브랜치는 원본의 다중 클러스터 조회, SSH 연결, TOML 설정과 스케줄러 추정 기능을 사용합니다. 탭, 주요 화면의 제목과 범례, 설정 화면과 일부 안내를 한국어로 표시할 수 있습니다. Slurm 상태 코드, 원격 명령 오류와 일부 상세 필드는 기존 표기를 사용합니다.

## 설치와 실행

Python 3.11 이상과 `uv`를 사용하는 예입니다. 로컬 모드에서는 게이트웨이에서 Slurm 클라이언트 명령을 실행할 수 있어야 합니다. SSH 모드에서는 지정한 로그인 노드가 Slurm에 연결되어 있어야 합니다.

```sh
git clone -b feat/korean-localization https://github.com/daegyu94/slurm-avail.git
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

`--reservations`는 진행 중이거나 예정된 예약을 출력합니다. 클러스터를 생략하면 설정에서 표시 중인 클러스터를 모두 조회합니다. 예약의 사용자·계정·그룹은 Slurm에 등록된 사용 대상입니다. 이 화면에서 예약 신청자나 승인자는 확인할 수 없습니다. 예약 생성과 작업 제출은 운영자의 기존 Slurm 절차를 사용합니다.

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
