# 에이전트 초기 설정과 실행 참고

새 프로젝트 초기 설정·MCP 승인·시크릿 검사·비대화형 실행 시 읽는다.
예시는 현재 설치 버전·프로젝트 설정과 대조하며 권한 확대를 자동 적용하지 않는다.
MCP 고정 목록 대신 현재 제공되는 도구를 확인한다. 웹 실행 경계는 `local-web-verification.md`를 따른다.

## 📁 프로젝트별 CLAUDE.md

각 프로젝트 루트에 CLAUDE.md를 생성하여 프로젝트별 규칙 추가.
`/init` 명령으로 기본 생성 후 커스터마이즈.

---

## 🔄 Commit과 CLAUDE.md 연동

`/commit` 시 자동으로:
1. git commit 메시지 생성
2. 변경사항에 맞춰 CLAUDE.md 업데이트 (필요시)

---

### MCP 승인 팁
특정 MCP의 모든 기능을 영구 승인하려면 settings.json에서 이름만 추가:
```json
"permissions": {
  "allow": ["mcp__server-name"]
}
```

---

## 🔒 시크릿/환경변수

- 하드코딩 절대 금지. 환경변수 또는 `.env` 파일 사용
- `.env`는 `.gitignore`에 반드시 포함 (`*.pem`, `credentials*.json` 포함)
- 시크릿이 필요한 작업은 사용자에게 확인 후 진행
- pre-commit에 `gitleaks` hook 추가 권장 (시크릿 유출 방지)
```yaml
# .pre-commit-config.yaml에 추가
- repo: https://github.com/gitleaks/gitleaks
  rev: v8.18.0
  hooks:
    - id: gitleaks
```

---

## 🛠️ 문제 해결 패턴

### 증상만 해결하려 하지 마라
❌ 메모리 부족 → 메모리 할당 늘림
❌ 에러 발생 → 재시도 횟수 늘림
❌ 경고 발생 → 경고 삭제

✅ 근본 원인을 찾아 해결하라
✅ 우회책은 사용자 확인 후에만

---

## 🤖 Codex 자동 실행 (Full Auto)

- 기본 실행은 Codex 기준으로 한다.
- 대화 턴 마무리 시 "다음을 이어서 진행할까요?" 같은 확인 질문을 하지 않는다.
- 사용자 요청 범위의 작업은 중간 확인 없이 끝까지 진행한다.
- 명령 승인(approval)과 대화형 확인 질문은 구분하고, 승인 이슈가 없으면 계속 진행한다.
- non-interactive 실행이 가능한 작업은 `codex exec -c "approval_policy='never'" -s workspace-write "<task>"`를 우선 사용한다.
- 아래 3가지에서만 멈춘다:
  1) 파괴적/되돌리기 어려운 작업
  2) 자격증명/비밀키가 필요한 작업
  3) 스펙 부재로 결과가 크게 달라지는 치명적 불확실성
- 그 외는 합리적 가정으로 진행하고, 마지막에 `Assumptions/TODO`로만 정리한다.
