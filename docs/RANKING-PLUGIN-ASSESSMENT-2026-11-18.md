# cde-ranking-skills 플러그인 전환 검토

- Spec/Task: `spec-ranking-plugin/task-01`. 확인일: 2026-11-18.
- 결론: 플러그인으로 배포할 수 있다. 현재 manifest의 위치와 실행 환경을 정리한 뒤 전환하는 것이 적절하다. 이번에는 팀 저장소·활성 설치를 변경하지 않고 임시 구조 검증을 수행했다.

## 현재 근거

| 항목 | 확인한 내용 |
|---|---|
| 기존 manifest | 정본 `.claude/.claude-plugin/plugin.json`, 이름 `cde-ranking-skills`, 버전 `1.2.0` |
| Marketplace | 현재 저장소에 `.claude-plugin/marketplace.json` 없음 |
| 스킬 | `.claude/skills/<name>/SKILL.md` 활성 폴더 29개. manifest 설명의 개수보다 실제 파일 기준으로 확인 |
| 공유 코드 | `_shared/` 외에도 저장소 루트 `lib/`, `pyproject.toml`, Python 환경 필요 |
| Python 경로 예 | ranking-lookup helper는 `Path(__file__).resolve().parents[4]`를 저장소 루트로 사용 |
| 실행 지침 | `_shared/references/common_runtime.md`는 저장소 cwd·`.venv/bin/python` 기준 |
| 현재 배포 | ai-env가 준비한 develop 기반 overlay를 각 agent skills 경로에 링크. 현재 별도 랭킹 플러그인 설치는 없음 |

기존 manifest를 놓치고 저장소 루트에 manifest가 없다는 것만으로 미지원이라고 판단해서는 안 된다. `.claude`를 플러그인 root로 설치하면 그 바깥의 `lib/`·의존성 명세가 빠질 수 있으므로 설치 가능과 실행 가능은 별개다.

## 제안하는 패키지 경계

저장소 루트를 플러그인 root로 하고 기존 `.claude/skills/` 배치를 유지한다. 루트 `.claude-plugin/plugin.json`에서 활성 스킬 경로를 명시하면 helper의 상대 폴더 깊이를 바꾸지 않아도 된다. `_shared/`, `lib/`, 의존성 명세를 같은 패키지에 포함하고 `.env`, 인증 파일, `.venv`, 캐시, archive는 배포에서 제외한다.

```text
plugin-root/
  .claude-plugin/plugin.json
  .claude/skills/<active-skill>/SKILL.md
  .claude/skills/_shared/
  lib/
  pyproject.toml
  uv.lock
```

- `skills`에 `./.claude/skills/<name>`을 명시한다. 전체 `.claude`를 복사해 archive까지 로드하지 않는다.
- 명령 실행은 호출 프로젝트 cwd가 아니라 플러그인 root를 기준으로 한다. 현재 Python 경로 계산은 이 폴더 구조를 보존하면 재사용할 수 있지만, SKILL의 상대 셸 명령·고정 checkout 경로는 별도 확인이 필요하다.
- 설치 버전에서 사용하는 Python 환경의 초기화·업데이트 절차를 정해야 한다. venv와 토큰을 패키지에 복사하지 않는다. cde-skills 공통 loader·기존 인증 배포는 재사용한다.
- 플러그인 root의 CLAUDE.md가 자동 로드된다고 가정하지 않는다. 필요한 실행 규칙은 각 SKILL에서 공통 문서로 연결한다.
- Claude 플러그인 활성화와 같은 스킬의 개인 링크 제거는 함께 전환한다. Codex는 별도 지원을 확인할 때까지 기존 링크를 유지한다. 플러그인 설치 자체를 토큰 절감으로 계산하지 않는다.
- develop/작업 overlay를 쓰는 개발 모드와 고정 release를 쓰는 플러그인 모드의 정본·업데이트 정책을 구분해야 한다.

공식 근거: [Claude manifest의 custom skills 경로와 경로 제한](https://code.claude.com/docs/en/plugins-reference). Codex는 `codex plugin` 명령이 있지만 이번 Claude manifest 검증으로 Codex 설치·helper 실행까지 검증한 것은 아니다.

## 임시 검증 결과

- 팀 정본을 읽어 활성 스킬의 SKILL.md만 임시 디렉터리에 복사했다. 토큰·환경 파일·런타임은 복사하지 않았다.
- 임시 root manifest에 29개 활성 스킬 경로·작성자·라이선스를 지정하고 README를 복사했다.
- `claude plugin validate <임시경로> --strict --json`: 성공, manifest 오류·경고 0, `cde-ranking-skills:<skill>` 29개 검색됨.
- 이는 manifest·스킬 검색 검증이다. 공개 디렉터리 제출 profile 검사, 실제 설치, Python 의존성 초기화, 네트워크 조회·운영 쓰기는 미실행이다.
- 임시 검증 경로와 결과는 작업 기록에 남긴다. 검증용 패키지는 runtime을 포함하지 않으므로 운영 설치용으로 사용하지 않는다.

## 함께 적용한 ai-env 최적화

- `_sync_skills_merged`가 이미 같은 정본을 가리키는 링크를 보존하도록 수정했다. 잘못된 링크 교체·stale 정리는 유지한다.
- 관련 테스트 58건 통과. 동일 링크 재동기화 시 inode/mtime 유지와 잘못된 대상 복구를 회귀 검증했다.
- 실환경 skills-only 배포에서 같은 대상을 유지한 링크 113개의 inode/mtime이 모두 유지됐다. 이는 불필요한 파일 변경 감소의 근거이며 토큰·비용·캐시 적중률 개선은 미측정이다.

## 전환 전 확인할 것

1. 팀 저장소의 패키지 root·marketplace 또는 release 배포 방식 확정.
2. 새 설치 위치에서 읽기 전용 helper 실행과 venv·cde-skills 탐색 확인.
3. source 모드와 plugin 모드의 동일 질문 결과·경로·phase·승인 경계 비교.
4. Claude에서만 기존 링크와 플러그인 중 하나를 활성화하고 rollback 방법 확인.
5. 이후 Codex 플러그인 패키징·등록을 별도 검증.

현재 사용에는 기존 링크를 유지한다. 팀 저장소 변경·플러그인 실제 전환은 이번 가능성 점검의 완료 범위에 포함하지 않는다.
