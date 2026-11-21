# ECC 2.2.3 분석과 ai-env 적용

2026-11-21에 ECC main의 `4adeee6732a12d1540f49a4d50a38ce8c97f9a53`을 `~/work/megan-study/ECC`에 클론해 소스를 검토했다.

| 구성 | ECC 동작 | megan custom 결정 |
|---|---|---|
| 스킬·에이전트 | 호스트가 스킬 설명으로 작업을 연결하고 필요할 때 본문을 읽는다. 에이전트 정의는 리뷰·조사 같은 역할을 나눈다. | 기존 CDE 팀 스킬과 교차 리뷰를 재사용한다. |
| 설치·업데이트 | Claude와 Codex는 각각 네이티브 플러그인 경로를 제공한다. Codex의 기존 파일 복사·병합 방식은 레거시 경로이며 네이티브 설치와 중복 사용 시 설정이 겹칠 수 있다. | ai-env 배포 경로에 필요한 지침만 반영한다. |
| 훅 | 이벤트에 등록된 스크립트를 실행한다. Claude 훅의 실행 범위는 프로필과 훅별 옵션으로 조절한다. Codex 네이티브 훅은 Codex 신뢰 설정을 따르며 Claude 프로필과 동일하지 않다. | 기존 Stop·SessionEnd 훅과 배포 범위를 유지한다. |
| 학습·메모리 | continuous-learning-v2는 관찰 훅을 통해 사용자 교정·반복 패턴을 모으고 프로젝트별 학습 규칙과 신뢰도를 관리한다. | ai-env 작업 기록과 검증된 근거를 Obsidian에서 관리한다. 관찰 훅과 자동 규칙 승격은 도입을 보류한다. |
| 개발 전 탐색 | search-first는 기존 라이브러리·MCP·스킬·구현 후보를 찾아 재사용·확장·직접 구현을 결정한다. | 먼저 코드·팀 스킬을 찾아보고 외부 조사는 필요한 경우에만 수행하도록 공통 개발 지침에 반영한다. |

근거: [설치·플랫폼 README](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/README.md) · [훅 정책](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/scripts/lib/hook-flags.js) · [학습 스킬](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/continuous-learning-v2/SKILL.md) · [search-first](https://github.com/affaan-m/ECC/blob/4adeee6732a12d1540f49a4d50a38ce8c97f9a53/skills/search-first/SKILL.md)

## 적용과 검증 범위

- SPEC-018/TASK-05. 새 유틸·의존성·연동은 기존 코드 → 팀 도구 → 필요 시 공개 후보 순으로 검토한다. 작은 수정은 관련 코드 확인으로 충분하다. 예를 들어 Jira 상태 조회라면 cde-skills Jira가 요구사항을 충족하는지 먼저 확인하고, 적합하면 그 경로를 쓴다.
- 외부 하네스 검토 시 설치 범위, 훅·MCP 등록, 권한, 데이터 저장 위치를 정본에서 확인하도록 기존 평가 가이드를 보완했다.
- 적용은 ai-env 지침 배포로 한정했다. ECC 설치 프로그램·훅·학습 작업은 실행하지 않았다. 실제 에이전트 행동과 토큰 변화는 미측정이다.
