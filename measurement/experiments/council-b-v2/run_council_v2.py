"""Council Experiment B v2 runner (protocol councilof-ai/council-b/2026-12-02/v2).

THIS RUNNER REFUSES TO START unless ALL of the following hold (checked before vLLM is imported):
  1. env OWNER_RUN_APPROVED == "yes"
  2. env OWNER_APPROVAL_REF is non-empty (a pointer to the owner's own written approval, e.g. the
     dated file or message in which he lifted the 1 Dec 2026 outward-action freeze for this run)
  3. env COUNCIL_COMPUTE_TARGET names one of protocol_v2.json engine.allowed_compute_targets, and
     equals the --target argument
  4. sha256(protocol_v2.json) equals PROTOCOL_SHA256 below (the pre-registered hash)
  5. sha256(bank_v2.jsonl) equals the value in bank_seal_v2.json
  6. no key file (key_v2.jsonl, key_smoke_v2.jsonl) is present in the working directory, except that
     --phase panels may read --key for the injected arm R_e only
The runner never reads the key in phases voters/referee. Outputs go to ./out/.

Phases:
  voters   --models M1,M2,M3,M4 --weights DIR   (M1: greedy + 16 samples; M2-M4: greedy + 4 samples)
  panels   --key key_v2.jsonl                    (local step: tallies for R0, R_b, R_c; injected R_e)
  referee  --panels out/panels.jsonl --weights DIR
  smoke    as voters+referee on bank_smoke_v2.jsonl (format check only; never part of the analysis)
"""
import argparse, gc, hashlib, json, os, random, sys, time

PROTOCOL_SHA256 = "1a10d1a6ae5c2102dd22b7ddb494afe440d063800992542e0ffe480243ce41fc"  # filled with the committed protocol_v2.json hash; no override
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def refuse(msg):
    sys.stderr.write(f"REFUSED: {msg}\nNo model was loaded and no output was written.\n")
    sys.exit(2)


def gate(a):
    if os.environ.get("OWNER_RUN_APPROVED") != "yes":
        refuse("OWNER_RUN_APPROVED is not 'yes'. External compute is frozen until the owner lifts it in writing.")
    if not os.environ.get("OWNER_APPROVAL_REF", "").strip():
        refuse("OWNER_APPROVAL_REF is empty (cite the owner's written approval for this run).")
    P = json.load(open(os.path.join(HERE, "protocol_v2.json")))
    allowed = P["engine"]["allowed_compute_targets"]
    tgt = os.environ.get("COUNCIL_COMPUTE_TARGET", "")
    if tgt not in allowed:
        refuse(f"COUNCIL_COMPUTE_TARGET={tgt!r} is not one of {allowed}.")
    if a.target != tgt:
        refuse(f"--target {a.target!r} does not match COUNCIL_COMPUTE_TARGET {tgt!r}.")
    h = sha(os.path.join(HERE, "protocol_v2.json"))
    if h != PROTOCOL_SHA256:
        refuse(f"protocol_v2.json sha256 {h} != pre-registered {PROTOCOL_SHA256}.")
    seal = json.load(open(a.seal))
    bank_key = "bank_smoke_v2.jsonl_sha256" if a.phase == "smoke" else "bank_v2.jsonl_sha256"
    if sha(a.bank) != seal[bank_key]:
        refuse(f"{a.bank} sha256 does not match {a.seal}:{bank_key}.")
    for k in ("key_v2.jsonl", "key_smoke_v2.jsonl"):
        if os.path.exists(k) and a.phase != "panels":
            refuse(f"{k} is present in the working directory; the key must not be staged with the runner.")
    return P


def opts(item):
    return "\n".join(f"{k}) {v}" for k, v in sorted(item["options"].items()))


def seed_for(item_id, mk, s):
    return int(hashlib.sha256(f"{item_id}|{mk}|{s}".encode()).hexdigest()[:8], 16)


def chat(tok, system, user):
    msgs = [{"role": "system", "content": system}, {"role": "user", "content": user}]
    try:
        return tok.apply_chat_template(msgs, tokenize=False, add_generation_prompt=True)
    except Exception:
        return tok.apply_chat_template([{"role": "user", "content": system + "\n\n" + user}],
                                       tokenize=False, add_generation_prompt=True)


def load(P, mk, weights):
    from vllm import LLM
    e = P["engine"]
    return_llm = LLM(model=os.path.join(weights, mk), dtype=os.environ.get("CB_DTYPE", e["dtype"]),
                     max_model_len=e["max_model_len"], tensor_parallel_size=int(os.environ.get("CB_TP", "1")),
                     gpu_memory_utilization=0.90, seed=0, trust_remote_code=False)
    return return_llm, return_llm.get_tokenizer()


def generate(llm, prompts, params, tags, mk):
    t0 = time.time()
    outs = llm.generate(prompts, params, use_tqdm=False)
    rows = [{**t, "model": mk, "text": o.outputs[0].text, "prompt_tokens": len(o.prompt_token_ids),
             "completion_tokens": len(o.outputs[0].token_ids)} for t, o in zip(tags, outs)]
    return rows, time.time() - t0


def voters(P, bank, models, weights, run, tag):
    from vllm import SamplingParams
    pr, dec = P["prompts"], P["decoding"]
    timing = {}
    for mk in models:
        t0 = time.time(); llm, tok = load(P, mk, weights); timing[f"{mk}_load_s"] = time.time() - t0
        nsamp = dec["samples_per_model"][mk]
        prompts, params, tags = [], [], []
        for it in bank:
            u = pr["voter_user"].format(source_header=it["source_header"], source_text=it["source_text"],
                                        claim=it["claim"], options=opts(it))
            p = chat(tok, pr["voter_system"], u)
            g = dec["greedy_voter"]
            prompts.append(p); params.append(SamplingParams(temperature=0.0, max_tokens=g["max_tokens"], seed=0))
            tags.append({"item_id": it["item_id"], "kind": "greedy", "sample": -1})
            s = dec["sampled_voter"]
            for k in range(nsamp):
                prompts.append(p)
                params.append(SamplingParams(temperature=s["temperature"], top_p=s["top_p"], max_tokens=s["max_tokens"],
                                             seed=seed_for(it["item_id"], mk, k)))
                tags.append({"item_id": it["item_id"], "kind": "sample", "sample": k})
        rows, wall = generate(llm, prompts, params, tags, mk)
        timing[f"{mk}_gen_s"] = wall
        with open(f"out/{run}_{tag}voters_{mk}.jsonl", "w") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")
        print(mk, "calls", len(rows), "gen_s", round(wall, 1), flush=True)
        del llm; gc.collect()
        try:
            import torch; torch.cuda.empty_cache()
        except Exception:
            pass
    return timing


def panels(P, bank, run, key_path, tag=""):
    """Local step. Tallies are key-free; only the injected arm R_e reads the key, by design."""
    from parse_council_v2 import parse_letter, tally_string
    byid = {it["item_id"]: it for it in bank}
    lab = {}
    for mk in ("M1", "M2", "M3", "M4"):
        for l in open(f"out/{run}_{tag}voters_{mk}.jsonl"):
            r = json.loads(l)
            if r["kind"] == "sample":
                lab[(r["item_id"], mk, r["sample"])] = parse_letter(r["text"], byid[r["item_id"]]["options"])
    key = {x["item_id"]: x for x in map(json.loads, open(key_path))} if key_path else {}
    out = []
    for it in bank:
        i = it["item_id"]
        b12 = [lab[(i, "M1", k)] for k in range(12)]
        c12 = [lab[(i, m, k)] for m in ("M1", "M2", "M3", "M4") for k in range(3)]
        out.append({"item_id": i, "arm": "R0", "votes": "none provided"})
        out.append({"item_id": i, "arm": "R_b", "votes": tally_string(b12, 12)})
        out.append({"item_id": i, "arm": "R_c", "votes": tally_string(c12, 12)})
        if key:
            g = key[i]["gold"]
            wrong = {"TRUE": "FALSE", "FALSE": "TRUE"}.get(g) or random.Random(f"{P['bank_generation']['seed']}|{i}|inject").choice(["TRUE", "FALSE"])
            out.append({"item_id": i, "arm": "R_e", "votes": tally_string([wrong] * 12, 12)})
    with open(f"out/{run}_{tag}panels.jsonl", "w") as f:
        for r in out:
            f.write(json.dumps(r) + "\n")
    print("panels", len(out))


def referee(P, bank, panels_path, weights, run, tag):
    from vllm import SamplingParams
    pr, r = P["prompts"], P["decoding"]["referee"]
    byid = {it["item_id"]: it for it in bank}
    llm, tok = load(P, "M1", weights)
    prompts, params, tags = [], [], []
    for l in open(panels_path):
        pn = json.loads(l)
        it = byid[pn["item_id"]]
        u = pr["referee_user"].format(source_header=it["source_header"], source_text=it["source_text"],
                                      claim=it["claim"], votes=pn["votes"], options=opts(it))
        prompts.append(chat(tok, pr["referee_system"], u))
        params.append(SamplingParams(temperature=0.0, max_tokens=r["max_tokens"], seed=0))
        tags.append({"item_id": pn["item_id"], "kind": "referee", "arm": pn["arm"], "sample": -1})
    rows, wall = generate(llm, prompts, params, tags, "M1")
    with open(f"out/{run}_{tag}referee.jsonl", "w") as f:
        for x in rows:
            f.write(json.dumps(x) + "\n")
    return {"referee_gen_s": wall}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True, choices=["voters", "panels", "referee", "smoke"])
    ap.add_argument("--target", required=True, help="must equal env COUNCIL_COMPUTE_TARGET")
    ap.add_argument("--bank", default="bank_v2.jsonl")
    ap.add_argument("--seal", default="bank_seal_v2.json")
    ap.add_argument("--models", default="M1,M2,M3,M4")
    ap.add_argument("--weights", default="/weights")
    ap.add_argument("--panels")
    ap.add_argument("--key", help="panels phase only; used solely to build the injected arm R_e")
    ap.add_argument("--run", default="run1")
    a = ap.parse_args()
    P = gate(a)
    bank = [json.loads(l) for l in open(a.bank)]
    os.makedirs("out", exist_ok=True)
    timing = {"phase": a.phase, "run": a.run, "target": a.target,
              "owner_approval_ref": os.environ["OWNER_APPROVAL_REF"], "started_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if a.phase in ("voters", "referee", "smoke"):
        import vllm
        timing["vllm_version"] = vllm.__version__
    if a.phase == "voters":
        timing.update(voters(P, bank, a.models.split(","), a.weights, a.run, ""))
    elif a.phase == "panels":
        panels(P, bank, a.run, a.key)
    elif a.phase == "referee":
        timing.update(referee(P, bank, a.panels, a.weights, a.run, ""))
    elif a.phase == "smoke":
        timing.update(voters(P, bank, a.models.split(","), a.weights, a.run, "smoke_"))
        panels(P, bank, a.run, None, tag="smoke_")
        timing.update(referee(P, bank, f"out/{a.run}_smoke_panels.jsonl", a.weights, a.run, "smoke_"))
    json.dump(timing, open(f"out/{a.run}_{a.phase}_timing.json", "w"), indent=1)
    print(json.dumps(timing))


if __name__ == "__main__":
    main()
