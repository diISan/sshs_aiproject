#!/usr/bin/env bash
# 커밋 전에 작업 시작 시점의 버전과 원격의 현재 버전을 비교하는 훅.
# .claude/settings.json에서 다음 두 가지로 불린다.
#   SessionStart  : commit-check.sh --record-base   (작업 시작 시점의 HEAD와 원격 위치를 기록)
#   PreToolUse    : commit-check.sh                 (git commit 명령이면 비교 후 판단)
# 확인을 마친 뒤 같은 원격 상태로 커밋하려면 별도 명령으로 --ack를 실행한다.
#   bash .claude/hooks/commit-check.sh --ack
# macOS 기본 bash(3.2)에서도 돌도록 연관 배열과 mapfile은 쓰지 않는다.

mode="${1:-check}"
input="$(cat 2>/dev/null || true)"

root="${CLAUDE_PROJECT_DIR:-$(git rev-parse --show-toplevel 2>/dev/null)}"
[ -n "$root" ] && cd "$root" 2>/dev/null || exit 0
git rev-parse --git-dir >/dev/null 2>&1 || exit 0

state_dir="$(git rev-parse --git-dir)/claude-commit-check"
mkdir -p "$state_dir" 2>/dev/null || exit 0

# 세션 ID를 입력 JSON에서 꺼낸다. 없으면 공용 이름을 쓴다.
sid="$(printf '%s' "$input" | sed -n 's/.*"session_id"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' | head -n 1)"
[ -n "$sid" ] || sid="${CLAUDE_SESSION_ID:-default}"
sid="$(printf '%s' "$sid" | tr -c 'A-Za-z0-9_-' '_')"
base_file="$state_dir/$sid.base"
# 확인 완료 기록은 원격 상태로만 판단하므로 세션과 상관없이 하나를 쓴다.
ack_file="$state_dir/ack"
find "$state_dir" -name '*.base' -mtime +30 -delete 2>/dev/null

branch="$(git rev-parse --abbrev-ref HEAD 2>/dev/null)"

# 비교할 원격 브랜치: 현재 브랜치와 같은 이름의 원격 브랜치, 그리고 기본 브랜치.
default_ref="$(git symbolic-ref --short refs/remotes/origin/HEAD 2>/dev/null)"
[ -n "$default_ref" ] || default_ref="origin/main"
remote_refs() {
  local refs=""
  if git rev-parse --verify -q "origin/$branch" >/dev/null; then refs="origin/$branch"; fi
  if [ "origin/$branch" != "$default_ref" ] && git rev-parse --verify -q "$default_ref" >/dev/null; then
    refs="$refs $default_ref"
  fi
  echo $refs
}
remote_state() {
  local r out=""
  for r in $(remote_refs); do out="$out $r=$(git rev-parse "$r")"; done
  echo $out
}

fetch_ok=1
do_fetch() { git fetch --quiet origin >/dev/null 2>&1 || fetch_ok=0; }

case "$mode" in
  --record-base)
    do_fetch
    if [ ! -f "$base_file" ]; then
      { echo "head=$(git rev-parse HEAD 2>/dev/null)"; echo "time=$(date '+%Y-%m-%d %H:%M')"; echo "remote=$(remote_state)"; } > "$base_file"
    fi
    exit 0
    ;;
  --ack)
    do_fetch
    remote_state > "$ack_file"
    echo "현재 원격 상태를 확인 완료로 기록했다: $(cat "$ack_file")"
    exit 0
    ;;
esac

# 여기부터는 PreToolUse. git commit이 들어간 명령이 아니면 바로 통과시킨다.
printf '%s' "$input" | grep -Eq 'git([[:space:]]+-C[[:space:]]+[^[:space:]]+)?[[:space:]]+commit([[:space:]"\\]|$)' || exit 0

do_fetch

base_head=""
[ -f "$base_file" ] && base_head="$(sed -n 's/^head=//p' "$base_file")"
base_time=""
[ -f "$base_file" ] && base_time="$(sed -n 's/^time=//p' "$base_file")"
git cat-file -e "${base_head:-x}^{commit}" 2>/dev/null || base_head=""

# 이번 커밋에 들어갈 파일: 스테이징된 파일과 작업 시작 이후 HEAD에 쌓인 변경.
# 'git commit -a'처럼 아직 스테이징하지 않은 변경도 들어갈 수 있으므로 작업 트리 변경도 함께 본다.
mine="$( { git diff --cached --name-only; git diff --name-only; [ -n "$base_head" ] && git diff --name-only "$base_head" HEAD; } 2>/dev/null | sort -u)"

report=""
block=0
for r in $(remote_refs); do
  behind="$(git rev-list --count "HEAD..$r" 2>/dev/null || echo 0)"
  [ "$behind" -gt 0 ] 2>/dev/null || continue
  mb="$(git merge-base HEAD "$r" 2>/dev/null)"
  theirs="$(git diff --name-only "$mb" "$r" 2>/dev/null | sort -u)"
  overlap="$(comm -12 <(printf '%s\n' "$mine") <(printf '%s\n' "$theirs") | sed '/^$/d')"
  report="$report
- $r 에 지금 HEAD에 없는 커밋 ${behind}개가 있다:
$(git log --format='    %h %ad %an: %s' --date=format:'%m-%d %H:%M' "HEAD..$r" | head -n 15)"
  if [ "$r" = "origin/$branch" ]; then
    block=1
    report="$report
  같은 브랜치의 원격이 앞서 있으므로 먼저 합쳐야 한다 (git fetch origin $branch && git merge --no-edit FETCH_HEAD)."
  fi
  if [ -n "$overlap" ]; then
    block=1
    report="$report
  이번 작업과 겹치는 파일:
$(printf '%s\n' "$overlap" | sed 's/^/    /')"
  fi
done

if [ "$fetch_ok" -eq 0 ]; then
  report="$report
- git fetch에 실패해 원격의 최신 상태를 확인하지 못했다. 마지막으로 받아 둔 원격 정보로만 비교했다."
fi

header="커밋 전 버전 확인 (브랜치 $branch, 작업 시작 ${base_time:-기록 없음} / HEAD ${base_head:0:7}, 현재 HEAD $(git rev-parse --short HEAD))"

if [ "$block" -eq 1 ]; then
  if [ -f "$ack_file" ] && [ "$(cat "$ack_file")" = "$(remote_state)" ]; then
    block=0
    report="$report
- 같은 원격 상태에 대해 확인 완료(--ack)가 기록되어 있어 커밋을 진행한다."
  fi
fi

if [ "$block" -eq 1 ]; then
  cat >&2 <<EOF
$header
$report

작업하는 동안 원격이 바뀌었다. 커밋하기 전에 다음을 한다.
1. 위 커밋들의 변경 내용(git diff HEAD...<원격 브랜치>)을 읽고, 이번 작업과 충돌하거나 전제를 깨는 부분이 있는지 본다.
2. 필요하면 원격을 먼저 합치고(git merge) 충돌을 해결한 뒤 다시 확인한다.
3. 문제가 없다고 판단하면 별도 명령으로 'bash .claude/hooks/commit-check.sh --ack'를 실행한 뒤 다시 커밋한다.
판단이 서지 않거나 사용자의 작업과 겹치면 커밋하지 말고 사용자에게 알린다.
EOF
  exit 2
fi

[ -n "$report" ] || report="
- 작업 시작 이후 원격에 새 커밋이 없다."
msg="$header$report"
if command -v python3 >/dev/null 2>&1; then
  MSG="$msg" python3 -c 'import json,os; print(json.dumps({"hookSpecificOutput":{"hookEventName":"PreToolUse","additionalContext":os.environ["MSG"]}}, ensure_ascii=False))'
fi
exit 0
