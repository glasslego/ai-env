# 비공개 Rabbit Trino 계정 — megan custom

Spec/Task: `spec-private-trino/task-01` · 사용자 지정: 2026-11-19.

## 계정 선택

- `tb_user_birth_info_secure` 등 비공개 데이터셋은 전용 서비스 계정 `g-cdpdev__trino_private`을 사용한다. 지속적인 권한도 이 계정으로 요청한다. 등록된 자격증명이 권한 부여나 조회 성공을 보장하지는 않는다.
- 일반 `g-cdpdev__trino`는 Redash의 공유 조회 경로에 사용되므로 비공개 데이터셋 권한을 부여하지 않는다. private 인증·권한 오류를 일반 계정·cdp·Redash 우회로 해결하지 않는다.
- 일반 데이터 조회의 기존 계정·기본 설정은 유지한다. 비공개 여부가 불명확하면 데이터 분류와 요청 범위를 먼저 확인한다.

## 로컬 자격증명

- 정본: ai-env의 Git 제외 `.env`. 변수는 `RABBIT_TRINO_PRIVATE_USER`, `RABBIT_TRINO_PRIVATE_PASSWORD`. 값은 문서·명령 인자·로그·코드·커밋·위키에 넣지 않는다.
- 이 이름은 ai-env의 **로컬 보관 계약**이다. 기존 `RABBIT_TRINO_USER/PASSWORD`를 덮어쓰거나 전역 export하지 않는다. 팀 클라이언트가 이 새 이름을 자동 인식한다고 가정하지 않는다.
- private 조회 전 공통 loader를 실행한 뒤 필요한 전용 변수의 존재만 확인한다. 직접 실행을 요청받았을 때만 전용 프로세스에 private 값을 기존 Rabbit 사용자/비밀번호 입력으로 매핑한다. 일반 계정으로 fallback하지 않는다.
- 공통 loader가 전용 변수를 제공하지 않으면 ai-env 정본 `.env`에서 이 두 key만 읽어 해당 프로세스에 전달한다. `.env` 전체를 출력하거나 셸에 통째로 source하지 않는다.
- 현재 cde-skills CLI의 `--cluster`에는 `rabbit-private`이 없다. 이 값을 임의로 전달하지 않는다. 기존 클라이언트를 사용한다면 `cluster="rabbit", auto_route=False` 또는 CLI의 `--cluster rabbit --no-route`로 cdp 자동 전환을 끄고 실제 Rabbit catalog 이름을 사용한다. 실행 전 private 값이 선택되었는지 값 노출 없이 확인한다.
- `trino_md.sh --save`로 비공개 조회 원문을 Obsidian Vault에 자동 저장하지 않는다. 결과 공유·저장은 사용자 요청 범위와 데이터 공개 범위를 확인한 뒤 수행한다.
- 이번 변경은 ai-env 보관·선택 지침이다. 팀 `.env`, Redash, Vault, Airflow 배포 설정에는 자격증명을 추가 배포하지 않는다.

## Airflow

- [cdp-data-common PR #65](https://github.daumkakao.com/cdpdev/cdp-data-common/pull/65): `trino_helper`에 `--trino_group=rabbit-private` 추가. 2026-11-19 조회 시 open·미머지.
- 해당 그룹은 Vault `secret/cdpdev/cdp-infra/prod/trino-rabbit-private`을 선택한다. Airflow 인증 원본은 이 Vault 경로이며 로컬 `.env`를 DAG에 복사하지 않는다.
- PR 머지·이미지 빌드/배포·`cde-airflow-dags`의 `PYTHON_MODULE_REPO` 버전 반영을 각각 확인한 후 옵션을 사용한다. PR 존재만으로 운영 사용 가능으로 보고하지 않는다.
- 개인 지침의 계정 선택 규칙과 권한·릴리스 상태를 구분한다. 이번에 PR 머지·권한 부여·로그인·실제 비공개 데이터 조회는 수행하지 않는다.
