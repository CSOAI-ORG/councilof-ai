#!/usr/bin/env bash
# rolling-pr.sh - one rolling branch and one open pull request per automation series.
#
# WHY. Several scheduled producers (canary, watchdog intake, npm capture, reg-watch,
# registry census, distribution snapshots, daily evidence) pushed a NEW branch and
# opened a NEW pull request on every run. Runs that were not merged the same day piled
# up: on 2026-12-03 the repository held 9 open canary pull requests, 8 watchdog days,
# 14 npm captures and 5 reg-watch updates. This helper lets a producer keep ONE branch
# and ONE open pull request per series. What a run measures and writes is unchanged.
#
# RULES.
#   * Never force-pushes and never rewrites a branch that carries unmerged work.
#     Every push is a fast-forward: the earlier tip is always a parent of the new one.
#   * The rolling branch is the queue. Work on it leaves only by being merged. A stale
#     branch is removed only when its tip is exactly the head of a MERGED pull request,
#     which means master already holds every byte of it.
#   * To discard queued work on purpose, a human deletes the branch.
#   * Never merges, never closes a pull request, never touches master.
#
# COMMANDS.
#   carry-lines --branch B PATH...
#       Run BEFORE an append-only producer. Appends to each PATH the lines the rolling
#       branch holds that the checked-out tree does not (multiset difference, branch
#       order kept), and records the rolling tip as a parent so the later push is a
#       fast-forward. The producer then appends its own rows on top.
#   land --branch B --mode latest|carry --title T (--body TEXT | --body-file F)
#       Run AFTER the producer committed its change on top of master. Joins the rolling
#       branch, pushes, and opens the pull request or updates the open one. Prints the
#       pull request URL on stdout (everything else goes to stderr).
#         latest  the tree is exactly this run's output; earlier rounds stay reachable
#                 in the branch history only. For series where each run rewrites the
#                 same paths.
#         carry   as latest, plus every file an earlier unmerged round added or changed
#                 that neither master nor this run has touched since is kept. For series
#                 that add a dated file per run beside rolling pointers.
#   with-push-token CMD...
#       Runs CMD with git configured to push with ROLLING_PUSH_TOKEN (when set), for
#       producers that push themselves.
#
# TOKENS. GH_TOKEN is used by gh. ROLLING_PUSH_TOKEN, when set, is used for git pushes.
# A pull request opened, or a branch pushed, with the workflow's own GITHUB_TOKEN gets
# its pull_request runs held at "action_required", so its required checks never report.
# Passing a user or app token (the repository already names one SNAPSHOT_PR_TOKEN) for
# BOTH makes the checks run on every update. No token is created or stored here.
set -euo pipefail

REMOTE=${ROLLING_REMOTE:-origin}
BASE=${ROLLING_BASE:-master}
REPO=${GITHUB_REPOSITORY:-}

note() { echo "rolling-pr: $*" >&2; }
die() { echo "::error::rolling-pr: $*" >&2; exit 1; }

push_token_env() {
  # Replace the checkout's stored credential for this process only; nothing is written
  # to .git/config. An empty value clears inherited extra headers (git-config(1)).
  [ -n "${ROLLING_PUSH_TOKEN:-}" ] || return 0
  local b64
  b64=$(printf 'x-access-token:%s' "$ROLLING_PUSH_TOKEN" | base64 | tr -d '\n')
  echo "::add-mask::$b64" >&2
  export GIT_CONFIG_COUNT=2
  export GIT_CONFIG_KEY_0="http.https://github.com/.extraheader" GIT_CONFIG_VALUE_0=""
  export GIT_CONFIG_KEY_1="http.https://github.com/.extraheader" GIT_CONFIG_VALUE_1="AUTHORIZATION: basic $b64"
}

identity() {
  git config user.name >/dev/null 2>&1 || export GIT_AUTHOR_NAME="github-actions[bot]" GIT_COMMITTER_NAME="github-actions[bot]"
  git config user.email >/dev/null 2>&1 || export GIT_AUTHOR_EMAIL="41898282+github-actions[bot]@users.noreply.github.com" GIT_COMMITTER_EMAIL="41898282+github-actions[bot]@users.noreply.github.com"
}

gh_repo() { if [ -n "$REPO" ]; then gh "$@" --repo "$REPO"; else gh "$@"; fi; }

remote_tip() { git ls-remote --heads "$REMOTE" "refs/heads/$1" | cut -f1; }

open_pr() { gh_repo pr list --head "$1" --base "$BASE" --state open --json number --jq '.[0].number // empty'; }

fetch_commit() {
  if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
    git fetch -q --no-tags --depth 1 "$REMOTE" "$1"
  else
    git fetch -q --no-tags "$REMOTE" "$1"
  fi
}

fork_point() {
  # The commit the rolling branch forked from master at. A shallow checkout cannot
  # compute it locally, so it is read from the compare API and fetched by id.
  local head=$1 tip=$2 base anchor
  if [ "$(git rev-parse --is-shallow-repository)" = "true" ]; then
    [ -n "$REPO" ] || die "GITHUB_REPOSITORY is needed to find the fork point in a shallow checkout"
    # The run's own commit is not on the remote yet; the master commit it was built on is.
    anchor=$(git rev-parse -q --verify "refs/remotes/$REMOTE/$BASE" || git rev-parse "$head^")
    base=$(gh api "repos/$REPO/compare/$anchor...$tip" --jq '.merge_base_commit.sha')
    [ -n "$base" ] || die "no fork point for $tip"
    git cat-file -e "$base^{commit}" 2>/dev/null || git fetch -q --no-tags --depth 1 "$REMOTE" "$base"
  else
    base=$(git merge-base "$head" "$tip") || die "no fork point for $tip"
  fi
  printf '%s' "$base"
}

drop_if_merged() {
  # A branch whose tip is exactly the head of a merged pull request holds nothing that
  # master lacks. Remove it so the next round starts from master. Anything else stays.
  local branch=$1 tip=$2 merged
  [ -n "$tip" ] || return 0
  [ -z "$(open_pr "$branch")" ] || return 0
  merged=$(gh_repo pr list --head "$branch" --base "$BASE" --state merged --limit 20 --json headRefOid --jq '.[].headRefOid' | grep -cx "$tip" || true)
  if [ "$merged" != "0" ]; then
    note "$branch tip $tip is the head of a merged pull request - removing the stale branch"
    ( push_token_env; git push -q "$REMOTE" --delete "refs/heads/$branch" ) || die "could not remove the merged branch $branch"
    echo dropped
  fi
}

cmd_carry_lines() {
  local branch=""
  [ "${1:-}" = "--branch" ] || die "usage: carry-lines --branch B PATH..."
  branch=$2; shift 2
  [ "$#" -ge 1 ] || die "carry-lines needs at least one path"
  identity
  local tip; tip=$(remote_tip "$branch")
  if [ -n "$tip" ] && [ "$(drop_if_merged "$branch" "$tip")" = "dropped" ]; then tip=""; fi
  if [ -z "$tip" ]; then note "no rolling branch $branch - this round starts from $BASE"; return 0; fi
  git diff --cached --quiet || die "carry-lines needs an empty index"
  git diff --quiet -- "$@" || die "carry-lines needs its paths unmodified"
  fetch_commit "$tip"
  if git merge-base --is-ancestor "$tip" HEAD 2>/dev/null; then note "$branch is already contained in the checkout"; return 0; fi
  git merge -q -s ours --no-commit --allow-unrelated-histories "$tip"
  local path total=0 added
  for path in "$@"; do
    git cat-file -e "$tip:$path" 2>/dev/null || continue
    [ -e "$path" ] || : > "$path"
    added=$(git show "$tip:$path" | python3 -c '
import collections, sys
path = sys.argv[1]
with open(path, "rb") as stream:
    have = collections.Counter(stream.read().splitlines())
with open(path, "rb") as stream:
    data = stream.read()
extra = []
for line in sys.stdin.buffer.read().splitlines():
    if have[line] > 0:
        have[line] -= 1
    else:
        extra.append(line)
if extra:
    with open(path, "ab") as stream:
        if data and not data.endswith(b"\n"):
            stream.write(b"\n")
        stream.write(b"\n".join(extra) + b"\n")
print(len(extra))
' "$path")
    git add -- "$path"
    total=$((total + added))
  done
  git commit -q --allow-empty -m "rolling: carry $total unmerged line(s) forward from $branch"
  note "carried $total line(s) from $branch ($tip)"
}

cmd_land() {
  local branch="" mode="" title="" body="" body_file=""
  while [ "$#" -gt 0 ]; do
    case "$1" in
      --branch) branch=$2; shift 2 ;;
      --mode) mode=$2; shift 2 ;;
      --title) title=$2; shift 2 ;;
      --body) body=$2; shift 2 ;;
      --body-file) body_file=$2; shift 2 ;;
      *) die "land: unknown argument $1" ;;
    esac
  done
  [ -n "$branch" ] && [ -n "$title" ] || die "usage: land --branch B --mode latest|carry --title T (--body TEXT | --body-file F)"
  case "$mode" in latest|carry) ;; *) die "land: --mode must be latest or carry" ;; esac
  [ "$branch" != "$BASE" ] || die "the rolling branch may not be $BASE"
  # Only the index must be clean: producers leave regenerated files they chose not to stage.
  git diff --cached --quiet || die "land needs the run's change committed first"
  identity
  local run tip carried=0 history=""
  run=$(git rev-parse HEAD)
  tip=$(remote_tip "$branch")
  if [ -n "$tip" ] && [ "$(drop_if_merged "$branch" "$tip")" = "dropped" ]; then tip=""; fi
  if [ -n "$tip" ]; then
    fetch_commit "$tip"
    if ! git merge-base --is-ancestor "$tip" "$run" 2>/dev/null; then
      history=$tip
      if [ "$mode" = "latest" ]; then
        git merge -q -s ours --no-edit --allow-unrelated-histories -m "rolling: this run's tree; earlier rounds of $branch stay in history" "$tip"
      else
        local fork status path
        fork=$(fork_point "$run" "$tip")
        git merge -q -s ours --no-commit --allow-unrelated-histories "$tip"
        while IFS= read -r -d '' status && IFS= read -r -d '' path; do
          # An earlier round never deletes; a deletion is not carried.
          [ "$status" != "D" ] || continue
          # Carry only a file that neither master nor this run touched since the fork.
          if git diff --quiet "$fork" "$run" -- "$path"; then
            git checkout -q "$tip" -- "$path"
            carried=$((carried + 1))
          fi
        done < <(git diff --name-status -z --no-renames "$fork" "$tip")
        git commit -q -m "rolling: this run on top of $carried file(s) carried from earlier unmerged rounds of $branch"
      fi
    fi
  fi
  ( push_token_env; git push -q "$REMOTE" "HEAD:refs/heads/$branch" ) || die "push to $branch was refused (it is never forced)"
  note "pushed $(git rev-parse HEAD) to $branch (mode=$mode carried=$carried)"

  local file; file=$(mktemp)
  if [ -n "$body_file" ]; then cat "$body_file" > "$file"; else printf '%s\n' "$body" > "$file"; fi
  {
    printf '\n\n---\nRolling pull request for this series: one branch (`%s`), updated by each run, never force-pushed.' "$branch"
    if [ "$mode" = "carry" ]; then
      printf ' Files added or changed by earlier unmerged rounds are kept unless master or this run has touched them since (%s carried in this update).' "$carried"
    else
      printf ' The tree is the latest run only.'
    fi
    if [ -n "$history" ]; then printf ' Earlier rounds stay in the branch history (previous tip `%s`).' "$history"; fi
    printf '\n'
  } >> "$file"
  local number url
  number=$(open_pr "$branch")
  if [ -z "$number" ]; then
    url=$(gh_repo pr create --base "$BASE" --head "$branch" --title "$title" --body-file "$file")
    number=$(printf '%s' "$url" | sed -n 's#.*/pull/\([0-9][0-9]*\).*#\1#p')
    [ -n "$number" ] || die "branch $branch is pushed but no pull request number could be read"
    note "opened pull request #$number"
  else
    gh_repo pr edit "$number" --title "$title" --body-file "$file" >/dev/null
    url=$(gh_repo pr view "$number" --json url --jq .url)
    note "updated open pull request #$number"
  fi
  rm -f "$file"
  printf '%s\n' "$url"
}

case "${1:-}" in
  carry-lines) shift; cmd_carry_lines "$@" ;;
  land) shift; cmd_land "$@" ;;
  with-push-token) shift; [ "$#" -ge 1 ] || die "with-push-token needs a command"; push_token_env; exec "$@" ;;
  *) die "usage: rolling-pr.sh carry-lines|land|with-push-token ..." ;;
esac
