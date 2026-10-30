#!/usr/bin/env bash
# 양 도구 공용 응답 기록. JSON stdin을 CLI에 전달하고 제어/추론 로그는 읽지 않는다.
set -euo pipefail
AI_ENV_DIR="${AI_ENV_DIR:-${HOME}/work/glasslego/ai-env}"
AGENT="${1:?agent must be codex or claude}"
# `ai-env review request`가 띄운 읽기 전용 리뷰어 세션은 기록하지 않는다. 결과는 요청 측이 review로 저장한다.
if [[ "${AI_ENV_REVIEW_RUN:-}" == "1" ]]; then
    printf '%s\n' '{}'
    exit 0
fi
# CLI 전체 대신 hook 모듈만 실행해 매 턴 지연을 줄인다.
if [[ ! -x "${AI_ENV_DIR}/.venv/bin/python" ]]; then
    printf '%s\n' '{"systemMessage":"공용 세션 기록 실패: ai-env 가상환경 실행 파일이 없습니다."}'
    exit 0
fi
exec "${AI_ENV_DIR}/.venv/bin/python" -m ai_env.core.session_hooks --agent "$AGENT"
