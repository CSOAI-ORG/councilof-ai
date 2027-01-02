#!/usr/bin/env bash
# End-to-end pass: stack up -> model measured on frozen GSPC banks -> TEST card signed -> verified
# -> scoreboard shows it -> tampered card rejected by the receiver -> verifier conformance suite.
# Usage: ./e2e.sh [sequences...]   default: 3 (SmolLM2 x gspc-det). LIMIT=20 items per bank.
# Sequences 3 9 15 21 27 give SmolLM2 across all five frozen banks.
set -euo pipefail
cd "$(dirname "$0")"
SEQS=("$@"); [ "${#SEQS[@]}" -gt 0 ] || SEQS=(3)
LIMIT="${LIMIT:-20}"
mkdir -p e2e-logs
LOG="e2e-logs/e2e-$(date -u +%Y%m%dT%H%M%SZ).log"
exec > >(tee "$LOG") 2>&1
ts(){ date -u +%FT%TZ; }
say(){ echo "$(ts) | $*"; }

say "STEP 0 bring stack up"
[ "${SKIP_UP:-0}" = 1 ] || bash ./up.sh

say "STEP 1 wait for model server through engine /health"
for i in $(seq 1 120); do curl -fs 127.0.0.1:8090/health >/dev/null && break; sleep 5; done
curl -fsS 127.0.0.1:8090/health; echo
say "containers up:"
podman ps --filter name=csoai-lab_ --format '{{.Names}}  {{.Image}}  {{.Status}}'

RUNS=()
for s in "${SEQS[@]}"; do
  say "STEP 2 measure sequence=$s limit=$LIMIT"
  R=$(curl -fsS -X POST 127.0.0.1:8090/measure -H 'Content-Type: application/json' -d "{\"sequence\":$s,\"limit\":$LIMIT}")
  echo "$R"
  RUNS+=("$(python3 -c 'import json,sys;print(json.loads(sys.argv[1])["run_id"])' "$R")")
done

for run in "${RUNS[@]}"; do
  say "STEP 3 wait for TEST card + verdict for run $run"
  for i in $(seq 1 60); do [ -f "lab-data/verdicts/$run.json" ] && break; sleep 2; done
  python3 - "$run" <<'PY'
import json, sys
run = sys.argv[1]
c = json.load(open(f"lab-data/cards/{run}.card.json")); v = json.load(open(f"lab-data/verdicts/{run}.json"))
print("card id", c["id"], "did", c["did"], "test_only", c["test_only"])
print("verdict", v["state"], v["reason"], "verifier_sha256", v["verifier_sha256"])
sys.exit(0 if v["state"] == "VALID" else 1)
PY
done

say "STEP 4 scoreboard shows the cards"
curl -fsS 127.0.0.1:8091/api/scoreboard | python3 -c '
import json,sys
d=json.load(sys.stdin); print(d["label"])
for r in d["rows"]: print(r["model"], r["bank"], "acc", r["accuracy"], str(r["hits"])+"/"+str(r["n_graded"]), "parse", r["parse_rate"], r["verify"], r["card_id"][:16])'
curl -fsS 127.0.0.1:8091/ | grep -o "<b>VALID</b>" | wc -l | sed 's/^/scoreboard HTML rows marked VALID: /'

say "STEP 5 receiver: genuine card accepted, tampered card rejected"
run="${RUNS[0]}"
curl -fsS -X POST 127.0.0.1:8092/receive --data-binary "@lab-data/cards/$run.card.json"; echo
python3 -c 'import json,sys;c=json.load(open(sys.argv[1]));c["body"]["accuracy"]=1.0;print(json.dumps(c))' "lab-data/cards/$run.card.json" \
  | curl -fsS -X POST 127.0.0.1:8092/receive --data-binary @-; echo

say "STEP 6 verifier conformance suite (packages/gspc-card-verifier) in UBI 9 Node"
podman run --rm localhost/csoai-lab-conformance:local 2>&1 | grep -E '^# (tests|pass|fail)' || true

say "STEP 7 watcher: forced-change test of the compare step, then latest observations"
podman exec csoai-lab_watcher_1 python test_watcher.py || true
tail -n 2 lab-data/watch/observations.jsonl || true
say "DONE log=$LOG"
