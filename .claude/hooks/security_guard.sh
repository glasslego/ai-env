#!/usr/bin/env bash
# security_guard.sh — PreToolUse hook
# 위험한 Bash 커맨드를 사전 차단한다.
# Hook type: PreToolUse (Bash tool만 대상)

INPUT=$(cat)
TOOL_NAME=$(echo "$INPUT" | jq -r '.tool_name // empty')

# 셸 도구만 검사한다. Claude는 Bash, Codex는 hooks.json 매처의 셸 도구 이름을 쓴다.
case "$TOOL_NAME" in
  Bash|shell|shell_command|exec_command|unified_exec|local_shell|user_shell) ;;
  *) exit 0 ;;
esac

# command는 문자열 또는 argv 배열, Codex exec_command는 cmd 필드로 올 수 있다.
COMMAND=$(echo "$INPUT" | jq -r '(.tool_input.command // .tool_input.cmd // empty)
  | if type == "array" then join(" ") else . end')
[[ -z "$COMMAND" ]] && exit 0

# 위험 패턴 목록
DANGEROUS_PATTERNS=(
  # --- 데이터베이스 ---
  "DROP TABLE"
  "DROP DATABASE"
  "TRUNCATE TABLE"
  "DELETE FROM.*WHERE 1"

  # --- 파일시스템 ---
  # rm 재귀 삭제(-r·-R·--recursive, 강제 여부 무관)는 명령 위치에서 모두 막는다.
  # grep -i 로 검사하므로 r 은 R 도 포함한다.
  "(^|[;&|(\`]|-exec|-execdir |xargs( -[^ ]+)* )[[:space:]]*(sudo[[:space:]]+)?rm[[:space:]]([^;&|]*[[:space:]])?(-[a-zA-Z]*r[a-zA-Z]*|--recursive)([[:space:]]|$)"

  # --- 옵션이 앞에 와서 확인 규칙(ask·prompt)을 피하는 삭제 명령 ---
  # `kubectl delete ... -n <ns>`, `hdfs dfs -rm ...` 형태로 쓰면 확인 창을 거쳐 실행된다.
  "(^|[;&|(\`]|[[:space:]])kubectl([[:space:]]+-[^[:space:]]+([[:space:]]+[^-[:space:]][^[:space:]]*)?)+[[:space:]]+delete([[:space:]]|$)"
  "(^|[;&|(\`]|[[:space:]])(hadoop[[:space:]]+fs|hdfs[[:space:]]+dfs)([[:space:]]+-(D|conf|fs)([[:space:]]+[^[:space:]]+)?)+[[:space:]]+-rm"

  # --- Git 파괴적 명령 ---
  "git push --force main"
  "git push --force master"
  "git push -f main"
  "git push -f master"
  "git push --force-with-lease main"
  "git push --force-with-lease master"

  # --- 보호 브랜치(develop·master) 삭제·이름 변경·강제 재설정 ---
  "git( -C [^ ]+)? branch( [^ ]+)* (-D|-d|--delete|-m|-M|-f|--force)( [^ ]+)* (develop|master)( |$)"
  "git( -C [^ ]+)? push( [^ ]+)* (--delete|-d)( [^ ]+)* (develop|master)( |$)"
  "git( -C [^ ]+)? push( [^ ]+)* :(refs/heads/)?(develop|master)( |$)"
  "git( -C [^ ]+)? update-ref -d refs/heads/(develop|master)( |$)"

  # --- 레포지토리 삭제 ---
  "gh repo delete"
  "gh api -X DELETE.*/repos/"
  "curl.*-X DELETE.*/repos/"

  # --- Kafka ---
  "kafka-topics.*--delete"

  # --- HDFS 프로덕션 ---
  "hdfs dfs -rm -r /user/prod"
  "hdfs dfs -rm -r /data/prod"
  "hdfs dfs -rmdir /user/prod"

  # --- Kubernetes 프로덕션 ---
  "kubectl delete namespace prod"
  "kubectl delete ns prod"
  "kubectl delete --all"

  # --- Docker 전체 정리 ---
  "docker system prune -a"
  "docker rm -f \$(docker ps"

  # --- 시크릿 노출 ---
  "echo.*TOKEN"
  "echo.*SECRET"
  "echo.*PASSWORD"
  "cat .env$"
  "cat .env "
)

for pattern in "${DANGEROUS_PATTERNS[@]}"; do
  if echo "$COMMAND" | grep -qiE "$pattern"; then
    jq -n --arg reason "🚨 위험 커맨드 차단: $pattern" \
      '{ hookSpecificOutput: {
           hookEventName: "PreToolUse",
           permissionDecision: "deny",
           permissionDecisionReason: $reason
         }}'
    exit 2
  fi
done

exit 0
