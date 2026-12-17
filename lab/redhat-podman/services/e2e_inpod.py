"""In-pod end-to-end pass for the kube deployments (podman kube play and OpenShift).

All lab containers share one pod, so every service is on localhost. Run inside the engine container:
  podman exec csoai-lab-pod-engine python e2e_inpod.py [sequence ...]
  oc exec deploy/csoai-lab -c engine -- python e2e_inpod.py [sequence ...]
"""
import json
import sys
import time
import urllib.request

from common import DATA, http_json, now

ENGINE, BOARD, VERIFY = "http://localhost:8090", "http://localhost:8091", "http://localhost:8092"


def say(msg):
    print(f"{now()} | {msg}", flush=True)


def post_raw(url, data: bytes):
    req = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read())


def wait(pred, timeout, step=2):
    end = time.time() + timeout
    while time.time() < end:
        if pred():
            return True
        time.sleep(step)
    return False


def healthy(u):
    try:
        http_json(u + "/health", timeout=5)
        return True
    except Exception:
        return False


def force_capture():
    (DATA / "watch").mkdir(parents=True, exist_ok=True)
    (DATA / "watch" / "OBSERVE_NOW").touch()
    return wait(lambda: not (DATA / "watch" / "OBSERVE_NOW").exists(), 60, 1) and time.sleep(3) is None


def main(seqs):
    ok = True
    say("STEP 1 services healthy")
    for name, u in [("engine+model", ENGINE), ("scoreboard", BOARD), ("verifier", VERIFY)]:
        h = wait(lambda: healthy(u), 600, 5)
        say(f"  {name}: {'OK' if h else 'NOT HEALTHY'}")
        ok &= h
    changes = DATA / "watch" / "changes.jsonl"
    before = len(changes.read_text().splitlines()) if changes.exists() else 0
    say("STEP 2 watcher baseline capture (forced)")
    force_capture()
    for s in seqs:
        say(f"STEP 3 measure sequence={s}")
        r = http_json(ENGINE + "/measure", {"sequence": s, "limit": 20}, timeout=1800)
        print(json.dumps(r), flush=True)
        run = r["run_id"]
        say(f"STEP 4 wait for TEST card + verdict for run {run[:16]}")
        got = wait(lambda: (DATA / "verdicts" / f"{run}.json").exists(), 120)
        v = json.loads((DATA / "verdicts" / f"{run}.json").read_text()) if got else {"state": "MISSING"}
        c = json.loads((DATA / "cards" / f"{run}.card.json").read_text()) if got else {}
        print("card id", c.get("id"), "did", c.get("did"), "test_only", c.get("test_only"), flush=True)
        print("verdict", v["state"], v.get("reason"), flush=True)
        ok &= v["state"] == "VALID"
    say("STEP 5 scoreboard rows")
    board = http_json(BOARD + "/api/scoreboard?only=rows")
    print(board["label"], flush=True)
    for r in board["rows"]:
        print(r["model"], r["bank"], "acc", r["accuracy"], f"{r['hits']}/{r['n_graded']}", "parse", r["parse_rate"], r["verify"], r["card_id"][:16], flush=True)
    say("STEP 6 receiver: genuine accepted, tampered rejected")
    blob = (DATA / "cards" / f"{run}.card.json").read_bytes()
    g = post_raw(VERIFY + "/receive", blob)
    t = json.loads(blob); t["body"]["accuracy"] = 1.0
    x = post_raw(VERIFY + "/receive", json.dumps(t).encode())
    print("genuine", g["state"], "| tampered", x["state"], x["reason"], flush=True)
    ok &= g["state"] == "VALID" and x["state"] == "INVALID"
    say("STEP 7 watcher: forced capture after the board changed -> change record")
    force_capture()
    lines = changes.read_text().splitlines() if changes.exists() else []
    new = [json.loads(line) for line in lines[before:]]
    board_changes = [n for n in new if "only=rows" in n["target"]]
    for n in new:
        print(json.dumps(n, sort_keys=True), flush=True)
    if board_changes:
        print("scoreboard changed since the baseline capture: change record written", flush=True)
    else:
        # A repeat pass can reproduce identical cards, so the scoreboard bytes do not move. Then prove the
        # change path with the forced-change tests (temporary directory, no network).
        print("scoreboard unchanged since the baseline (identical repeat measurement); running forced-change tests", flush=True)
        import subprocess
        for t in ["test_watcher.py", "test_feed.py"]:
            p = subprocess.run([sys.executable, t], capture_output=True, text=True, timeout=120)
            print(t, "exit", p.returncode, (p.stdout.strip().splitlines() or [""])[-1][:160], flush=True)
            ok &= p.returncode == 0
    alerts = DATA / "watch" / "alerts.jsonl"
    print("local alerts so far:", len(alerts.read_text().splitlines()) if alerts.exists() else 0, flush=True)
    say(f"RESULT {'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main([int(a) for a in sys.argv[1:]] or [3]))
