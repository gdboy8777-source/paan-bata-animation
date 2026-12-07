#!/usr/bin/env bash
# tools/ship.sh — push this repo, watch the Actions render, then verify the release.
#
#   GH_TOKEN=ghp_xxx bash tools/ship.sh
#
# The token is read from the environment and never written to disk, never put in a
# URL that lands in a log, and never committed. It is validated before anything is
# pushed, so a revoked token fails cleanly instead of half-way through.
set -uo pipefail

REPO="gdboy8777-source/paan-bata-animation"
BRANCH="main"
API="https://api.github.com"

die() { printf '\n\033[31m%s\033[0m\n' "$*" >&2; exit 1; }
say() { printf '\033[36m%s\033[0m\n' "$*"; }

# ── 0. token ────────────────────────────────────────────────────────────────
[ -n "${GH_TOKEN:-}" ] || die "GH_TOKEN is not set.  usage: GH_TOKEN=ghp_xxx bash tools/ship.sh"
CODE=$(curl -s -o /tmp/_who.json -w '%{http_code}' -H "Authorization: Bearer $GH_TOKEN" "$API/user")
[ "$CODE" = "200" ] || die "token rejected (HTTP $CODE). Generate a classic PAT with 'repo' + 'workflow', or a fine-grained PAT with Contents:write + Actions:write + Workflows:write on $REPO."
LOGIN=$(python3 -c "import json;print(json.load(open('/tmp/_who.json'))['login'])")
rm -f /tmp/_who.json

# classic PATs report their scopes in a response header. This commit edits
# .github/workflows/*, which GitHub refuses to accept from a token without
# `workflow` scope ("refusing to allow a Personal Access Token to create or
# update workflow"). Catch it here instead of half-way through a push.
SCOPES=$(curl -s -D - -o /dev/null -H "Authorization: Bearer $GH_TOKEN" "$API/user" \
  | tr -d '\r' | awk -F': ' 'tolower($1)=="x-oauth-scopes"{print $2}')
if [ -n "$SCOPES" ]; then
  say "classic PAT scopes: $SCOPES"
  case ",$(echo "$SCOPES" | tr -d ' ')," in
    *",workflow,"*) ;;
    *) die "this classic PAT is missing the 'workflow' scope. The commit changes .github/workflows/, so GitHub will reject the push. Regenerate the token with both 'repo' and 'workflow' ticked." ;;
  esac
fi

# can this token actually push here, and trigger workflows?
PERM=$(curl -s -H "Authorization: Bearer $GH_TOKEN" "$API/repos/$REPO" \
  | python3 -c "import json,sys;d=json.load(sys.stdin);print(d.get('permissions',{}))")
say "token ok: $LOGIN   permissions: $PERM"
case "$PERM" in
  *"'push': True"*) ;;
  *) die "this token cannot push to $REPO (permissions above). Needs Contents: write." ;;
esac

# ── 1. clean local state ────────────────────────────────────────────────────
say "checking the working tree"
python3 fixes/apply.py --check || die "the film source does not contain the audit patches — run: python3 fixes/apply.py"
npx tsc --noEmit || die "TypeScript errors — refusing to push a broken tree"
[ -z "$(git status --porcelain)" ] || die "uncommitted changes — commit first"

HEAD_SHA=$(git rev-parse HEAD)
say "pushing $HEAD_SHA to $BRANCH"

# ── 2. push (token inline in the remote URL for this one command only) ──────
if ! git -c credential.helper= push "https://x-access-token:$GH_TOKEN@github.com/$REPO.git" "HEAD:$BRANCH" 2>&1 | tee /tmp/_push.log; then :; fi
grep -qE 'rejected|fatal|error' /tmp/_push.log && die "push failed — see above"
say "pushed"

# ── 3. wait for the run this push created ──────────────────────────────────
say "waiting for the workflow run to appear"
RUN=""
for _ in $(seq 1 30); do
  RUN=$(curl -s -H "Authorization: Bearer $GH_TOKEN" \
        "$API/repos/$REPO/actions/runs?head_sha=$HEAD_SHA&per_page=5" \
        | python3 -c "
import json,sys
runs=json.load(sys.stdin).get('workflow_runs',[])
print(runs[0]['id'] if runs else '')")
  [ -n "$RUN" ] && break
  sleep 10
done
[ -n "$RUN" ] || die "no workflow run for $HEAD_SHA after 5 min — check Actions is enabled on the repo"
say "run $RUN  ->  https://github.com/$REPO/actions/runs/$RUN"

# ── 4. poll until it finishes ──────────────────────────────────────────────
while :; do
  read -r STATUS CONCLUSION <<<"$(curl -s -H "Authorization: Bearer $GH_TOKEN" "$API/repos/$REPO/actions/runs/$RUN" \
    | python3 -c "import json,sys;d=json.load(sys.stdin);print(d['status'],d.get('conclusion') or '-')")"
  say "  $STATUS / $CONCLUSION"
  [ "$STATUS" = "completed" ] && break
  sleep 30
done
if [ "$CONCLUSION" != "success" ]; then
  say "job log summary:"
  curl -s -H "Authorization: Bearer $GH_TOKEN" "$API/repos/$REPO/actions/runs/$RUN/jobs" \
    | python3 -c "
import json,sys
for j in json.load(sys.stdin).get('jobs',[]):
    print(f\"  {j['conclusion'] or j['status']:>9}  {j['name']}\")"
  die "render failed (see the link above) — nothing was published"
fi

# ── 5. verify the published master, not the log ────────────────────────────
REL=$(curl -s -H "Authorization: Bearer $GH_TOKEN" "$API/repos/$REPO/releases?per_page=1" \
  | python3 -c "import json,sys;r=json.load(sys.stdin);print(r[0]['tag_name'] if r else '')")
say "release: $REL — downloading the master for verification"
mkdir -p /tmp/verify && cd /tmp/verify || die "no /tmp"
curl -sL -o master.mp4 "https://github.com/$REPO/releases/download/$REL/paan-bata.mp4" || die "download failed"
ls -la master.mp4

ffprobe -v error -select_streams v:0 -count_frames \
  -show_entries stream=nb_read_frames,width,height,r_frame_rate -of default=nw=1 master.mp4
ffprobe -v error -select_streams a:0 -show_entries stream=codec_name,sample_rate -of default=nw=1 master.mp4
say "loudness: $(python3 /home/user/repo/tools/measure-loudness.py master.mp4)  (target -14 LUFS / -1.5 dBTP / LRA)"

say "sync:"
node /home/user/repo/tools/check-sync.mjs master.mp4 /home/user/repo/source-assets/narration.wav
SYNC=$?

say "done.  release: https://github.com/$REPO/releases/tag/$REL   (sync exit=$SYNC)"
