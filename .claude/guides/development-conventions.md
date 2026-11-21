# 구현·검증 공통 상세 규칙

코드 구현·수정 시작 전에 읽는다. 저장소의 구체적인 규칙을 우선한다.

## 새 유틸·의존성·외부 연동을 추가하기 전

1. 요구 기능과 지켜야 할 계약을 정하고, `rg`로 저장소의 기존 구현·호출부·테스트를 찾는다. 작은 수정은 관련 코드 확인으로 충분하다.
2. 맞는 구현이 없으면 관련 팀 스킬·공유 유틸·이미 활성인 도구를 확인한다. 그래도 부족하면 공식 문서나 패키지·원본 저장소에서 필요한 후보만 찾는다. 외부 검색에는 공개 용어를 쓰고 내부 코드·데이터·시크릿을 넣지 않는다.
3. 후보의 기능·호환성·유지보수·라이선스·추가 권한을 비교해 재사용, 얇은 확장, 직접 구현 중 하나를 고른다. Spec/Task에 영향을 주는 선택과 근거만 짧게 남긴다. 외부 설치·버전·권한 변경은 기존 범위를 따른다.

## 📐 Spec-Task-Test-Commit (공용 필수 워크플로우)

모든 AI 코딩 에이전트(Claude, Codex)는 아래 순서를 반드시 따른다.

1) **Spec 기준으로 Task를 식별**
- 구현 시작 전에 어떤 Spec/Task를 수행하는지 명확히 기록한다.
- Spec이 없거나 Task 경계가 모호하면 구현 전에 사용자에게 확인한다.

2) **Task 단위로만 구현**
- 한 번에 하나의 Task만 구현한다.
- 요청 범위를 넘는 구조 변경/리팩터링은 금지한다.

3) **테스트 통과 후 커밋**
- Task 구현 후 관련 테스트를 먼저 실행한다.
- 테스트 실패 상태에서는 커밋하지 않는다.
- 테스트 수정은 "실패 원인 해결" 목적일 때만 허용하며, 통과를 위한 완화는 금지한다.

4) **커밋 단위 = Spec의 Task 구현 단위**
- 하나의 커밋에는 하나의 Task 완료분만 포함한다.
- 커밋 메시지에는 Spec/Task 식별자를 포함한다.
- 저장소에 `.claude/rules/commit-message.md` 같은 프로젝트별 규칙이 있으면
  **그 제목/본문 형식을 우선**한다. Spec/Task 식별자는 본문에도 기록할 수 있다.
- 프로젝트별 규칙이 없을 때의 기본 형식:
  - `<type>(spec-<id>/task-<id>): <summary>`
  - 예: `feat(spec-003/task-02): add team skills include filter`
- CDE 랭킹 저장소에서는 프로젝트 규칙에 맞춰 `[CDETEAM-XXXX] 한 줄 요약`을 제목으로,
  변경·입출력·검증 내용을 `-` 목록으로 본문에 작성한다. AI 공동 작성자 표기는
  실제 사용한 에이전트를 기준으로 한다.

5) **보고 형식**
- 작업 보고 시 아래 4가지를 항상 포함한다.
  - 수행한 Spec/Task
  - 구현 내용
  - 실행한 테스트와 결과
  - 남은 TODO/Assumption

---

## 🚫 절대 금지 사항 (Never Do)

### 패키지/버전 관리
- 문제 해결을 위해 라이브러리 버전을 임의로 변경하지 마라
- pip 대신 **uv**를 사용하라 (pip install → uv add)
- 작업 전 항상 가상환경 활성화: `source .venv/bin/activate`

### 테스트 코드 관련
- 테스트를 통과시키기 위해 테스트 코드 자체를 삭제/수정하지 마라
- 점수/기준점을 낮추어 테스트를 통과시키지 마라
- 테스트 코드와 구현 코드는 분리하여 접근하라

### 데이터/API 관련
- API 이름과 파라미터를 자의적으로 바꾸지 마라
- 자의적으로 데이터를 마이그레이션하지 마라
- LLM 모델 버전을 임의로 변경하지 마라

### 코드 변경 범위
- 시킨 것만 고쳐라 (Only fix what I asked)
- 지금 내가 지시한 것과 상관 없는 것은 바꾸지 마라
- 구조 자체를 바꾸지 마라 (unless explicitly asked)
- 가능한 간단한 솔루션을 따르라 (KISS principle)

---

## ✅ 항상 해야 할 것 (Always Do)

### 코드 작성 전
- 중복된 함수가 있는지 철저히 확인하라
- 기존 유틸리티 함수를 먼저 찾아보라
- 없다고 판단하면 정말 없는지 다시 확인하라

### Python 개발
- uv 패키지 매니저 사용
- pytest 사용. 테스트 추가는 변경된 동작·회귀 위험을 기존 테스트가 검증하지 못할 때만 한다.
- Type hints 필수
- Google style docstrings
- pre-commit 검증 (프로젝트 루트에 `.pre-commit-config.yaml` 필수)
  - ruff 자동 수정 hook 포함: `ruff check --fix` + `ruff format`
  - 새 프로젝트 시작 시 `pre-commit install` 반드시 실행

### 파일/네이밍
- 파일 이름은 설명적으로 길게 (예: user_identity_check.py)
- 주석과 docstring은 현재 동작·입출력·제약·선택 이유를 간결하게 설명한다. 코드와 같은 말을 반복하거나 변경 이력을 남기지 않는다.

### 환경 구분
- dev, staging, prod 환경을 명확히 구분하라
- 환경별 설정을 혼동하지 마라

---

## 🔧 기술 스택 기본 설정

### Python
```
- Version: 3.11+
- Package manager: uv (NOT pip)
- Test framework: pytest
- Linting: ruff, black, isort
- Type checking: mypy
```

### 📊 PySpark 컨벤션
```python
from pyspark.sql import functions as F  # 항상 F로 alias
```
- UDF 사용 전 네이티브 함수로 가능한지 반드시 확인
- DataFrame API 우선, SparkSQL은 복잡한 윈도우 함수에서만
- `.cache()` 사용 시 반드시 `.unpersist()` 쌍으로
- 셔플 파티션 수는 데이터 규모에 맞게 조정

---
