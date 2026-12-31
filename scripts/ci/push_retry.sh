#!/usr/bin/env bash
# GitHub Actions에서 생성 결과를 push한다. 원격 브랜치가 앞서 있으면 rebase 후 재시도한다.
# 사용법: bash scripts/ci/push_retry.sh <branch> [--product-shells]

in_rebase() {
  [ -d "$(git rev-parse --git-path rebase-merge)" ] || [ -d "$(git rev-parse --git-path rebase-apply)" ]
}

has_stage() {
  git ls-files -u -z -- "$1" | tr '\0' '\n' | awk -v stage="$2" '$3 == stage {found=1} END {exit !found}'
}

abort_rebase() {
  if in_rebase; then
    git rebase --abort || true
  fi
  return 1
}

sync_remote() {
  local branch="$1" shells="$2"
  local before_tpl="" after_tpl="" conflicts="" f="" side=""
  if [ "$shells" = 1 ]; then
    before_tpl=$(git rev-parse -q --verify HEAD:product.html || true)
  fi

  if ! git -c rebase.autoStash=true pull --rebase --autostash --no-tags origin "$branch"; then
    if ! in_rebase; then
      echo "::warning::원격 $branch 동기화에 실패했습니다."
      return 1
    fi

    while in_rebase; do
      conflicts=$(git diff --name-only --diff-filter=U -z)
      if [ -n "$conflicts" ]; then
        while IFS= read -r -d '' f; do
          # rebase 중 ours는 원격, theirs는 이번에 적용하는 워크플로의 커밋이다.
          case "$f" in
            product/*.html)
              if [ "$shells" != 1 ]; then
                echo "::error::자동 해결할 수 없는 충돌: $f"
                abort_rebase; return 2
              fi
              side=ours
              REGENERATE_SHELLS=1
              ;;
            data/*|search-index.json)
              side=theirs
              ;;
            *)
              echo "::error::생성 파일이 아닌 파일의 충돌로 중단합니다: $f"
              abort_rebase; return 2
              ;;
          esac

          if { [ "$side" = ours ] && has_stage "$f" 2 || [ "$side" = theirs ] && has_stage "$f" 3; }; then
            git checkout "--$side" -- "$f" && git add -- "$f" || { abort_rebase; return 1; }
          else
            # 삭제/수정 충돌은 파일을 임의로 지우지 않고 남아 있는 쪽을 보존한다.
            if has_stage "$f" 2; then
              git checkout --ours -- "$f" && git add -- "$f" || { abort_rebase; return 1; }
            elif has_stage "$f" 3; then
              git checkout --theirs -- "$f" && git add -- "$f" || { abort_rebase; return 1; }
            else
              abort_rebase; return 1
            fi
          fi
        done < <(git diff --name-only --diff-filter=U -z)
      fi

      if git diff --cached --quiet && git diff --quiet; then
        GIT_EDITOR=true git rebase --skip >/dev/null 2>&1 || true
      else
        GIT_EDITOR=true git rebase --continue || true
      fi

      local state
      state="$(git rev-parse HEAD)-$(cat "$(git rev-parse --git-path rebase-merge/msgnum)" 2>/dev/null || true)-$(git diff --name-only --diff-filter=U | wc -l)"
      if in_rebase; then
        if [ -z "$(git diff --name-only --diff-filter=U)" ] && ! git diff --cached --quiet; then
          echo "::warning::rebase를 계속할 수 없습니다."
          abort_rebase; return 1
        fi
        if [ -n "${previous_state:-}" ] && [ "$previous_state" = "$state" ]; then
          abort_rebase; return 1
        fi
        previous_state="$state"
      fi
    done
    previous_state=""
  fi

  if [ -n "$(git diff --name-only --diff-filter=U)" ]; then
    echo "::error::해결되지 않은 충돌이 있어 push하지 않습니다."
    return 2
  fi

  if [ "$shells" = 1 ]; then
    after_tpl=$(git rev-parse -q --verify HEAD:product.html || true)
    [ "$before_tpl" = "$after_tpl" ] || REGENERATE_SHELLS=1
    if [ "$REGENERATE_SHELLS" = 1 ]; then
      echo "최신 product.html 기준으로 상품 셸을 다시 생성합니다."
      python3 scripts/insu/build_product_pages.py || return 1
      if [ -n "$(git status --porcelain -- product/ | awk 'substr($0,1,1)=="D" || substr($0,2,1)=="D"')" ]; then
        echo "::error::상품 셸 재생성 중 삭제가 발생해 push하지 않습니다."
        return 2
      fi
      git add product/ || return 1
      if ! git diff --cached --quiet -- product/; then
        git commit -m "chore(insu): rebase 후 상품 셸 재생성" -- product/ || return 1
      fi
      REGENERATE_SHELLS=0
    fi
  fi
  return 0
}

main() {
  set -uo pipefail
  local branch="${1:?branch required}" shells=0
  if [ "${2:-}" = "--product-shells" ]; then shells=1; fi
  local attempt max=5 delay rc
  local base_delay="${PUSH_RETRY_DELAY:-5}"
  previous_state=""
  REGENERATE_SHELLS=0

  for attempt in $(seq 1 "$max"); do
    if [ "$REGENERATE_SHELLS" = 1 ]; then
      sync_remote "$branch" "$shells"
      rc=$?
      if [ "$rc" -eq 2 ]; then return 1; fi
    fi
    if [ "$REGENERATE_SHELLS" = 0 ]; then
      if git push origin "HEAD:refs/heads/$branch"; then
        return 0
      fi
    fi
    if [ "$attempt" -eq "$max" ]; then
      break
    fi
    delay=$((base_delay * (1 << (attempt - 1))))
    echo "::warning::push 실패 ($attempt/$max) — ${delay}초 후 $branch 에 rebase하고 재시도합니다."
    sleep "$delay"
    sync_remote "$branch" "$shells"
    rc=$?
    if [ "$rc" -eq 2 ]; then
      return 1
    fi
  done
  echo "::error::push가 ${max}회 모두 실패했습니다. 생성 결과를 $branch 에 반영하지 못했습니다."
  return 1
}

main "$@"
