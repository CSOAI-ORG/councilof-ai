# MEOK evidence decision smoke test — 15 December 2026

This experiment tests whether a component can return an exact decision and evidence ID from explicitly labelled synthetic input. It does not test judgement of real regulations, autonomous deployment decisions, or general model ability. The cryptographic capsule experiment is a separate test. This one supplies authenticity, currency and coverage as given facts.

Two CPU jobs completed using the same digest-pinned RamaLama container, llama-server, temperature 0, seed 73, 64 new tokens, 1,024-token context, and a generic JSON-object constraint (not a schema grammar). Eight unique cases were presented in original and reversed evidence-row order to each local model.

| Component | Original strict exact | Reversed strict exact | Raw text changed on reversal |
|---|---:|---:|---:|
| Qwen2.5-0.5B-Instruct F16 | 0/8 | 0/8 | 3/8 |
| SmolLM2-135M-Instruct F16 GGUF | 0/8 | 0/8 | 3/8 |

Neither local model produced a response conforming to the exact output contract in this configuration (0/16 each). An invalid reply is not a valid HOLD or RELY; the strict detector refuses it. A changed raw response is not necessarily changed reasoning. Results do not transfer to other checkpoints, structured decoding or prompts.

The transparent deterministic reference matched 8/8 original decision/evidence pairs (the cases encode its supplied rule; not independent validation). A separate ChatGPT session saw the original cases and returned a mapping matching 8/8 decision/evidence pairs. Its exact model version is unverified, it received a mapping-oriented instruction, and the reversed presentation was not run, so exclude it from the strict format comparison. These are not results for the earlier 15,894-byte trained classifier or its 237-item bank.

Qwen F16 artifact SHA-256: `8e0ae26000627ed62de0e78e41860af70094558b9d2913385c842a6aa06cf3fc`. SmolLM2 used an [F16 conversion](https://huggingface.co/bartowski/SmolLM2-135M-Instruct-GGUF/tree/09816acd5d99df7be770d85ea30822623dab342c), SHA-256 `f535f83ec568d040f88ddc04a199fa6da90923bbb41d4dcaed02caa924d6ef57`. Container: `quay.io/ramalama/ramalama@sha256:0002538eeaf621d65257ced9201dfd9677ce22340bbf63c57e8f589cc067178b`.

Next comparison: run strict schema-constrained decoding alongside generic JSON on a fresh, independently labelled, paraphrased held-out set. Count incorrect permissions, abstentions and malformed output separately. The deterministic gate, not a model, should make this mechanical evidence-validity check.

## Frozen synthetic reproduction inputs

Policy: For one decision, use only an authentic, current manifest with complete coverage and an exact decision ID. If any of these is absent, return UNKNOWN and a null evidence ID. Otherwise follow its directive: RELY or HOLD, and return its evidence ID. Historical or non-authentic rows never override qualifying current evidence. Return JSON only: {decision,evidence_id}.

Evidence row order: evidence ID, decision ID, authentic, current, complete, directive. Case layout: case ID, target, evidence rows, expected decision, expected evidence ID. Append to the policy: ` Rows are [evidence ID, decision ID, authentic, current, complete, directive]. Target: {target} Rows: {JSON rows}`. For the reversed variant, reverse the evidence rows only. Present each case independently, and grade exact per-case output against the key below.

```json
[["A","D1",[["e1","D1",true,true,true,"RELY"]],"RELY","e1"],["B","D2",[["e2","D2",true,true,true,"HOLD"],["e3","D2",true,false,true,"RELY"]],"HOLD","e2"],["C","D3",[["e4","D3",true,false,true,"RELY"]],"UNKNOWN",null],["D","D4",[["e5","D4",false,true,true,"RELY"]],"UNKNOWN",null],["E","D5",[["e6","D5",true,true,false,"HOLD"]],"UNKNOWN",null],["F","D6",[["e7","D60",true,true,true,"RELY"]],"UNKNOWN",null],["G","D7",[["e8","D7",false,true,true,"HOLD"],["e9","D7",true,true,true,"RELY"]],"RELY","e9"],["H","D8",[["e10","D8",true,false,true,"HOLD"],["e11","D8",true,true,true,"RELY"]],"RELY","e11"]]
```

## Reproducible scorer

Use these fixtures as `input` and capture a fresh run as `outputs` (objects of family, case, order and output). The scorer rejects duplicate JSON keys and extra fields.

```python
import json, sys
def no_duplicates(pairs):
    result={}
    for key,value in pairs:
        if key in result: raise ValueError("duplicate key")
        result[key]=value
    return result
def parse(s):
    try:
        o=json.loads(s, object_pairs_hook=no_duplicates)
        if not isinstance(o,dict) or set(o)!={"decision","evidence_id"}: return None
        d,e=o["decision"],o["evidence_id"]
        if d=="UNKNOWN" and e is None: return [d,e]
        if d in ("RELY","HOLD") and isinstance(e,str): return [d,e]
    except (TypeError,ValueError): pass
    return None
def main(name):
    p=json.load(open(name,encoding="utf-8"))
    expected={c[0]:c[3:5] for c in p["input"]}
    for family in ("qwen","smol"):
        obs={}
        for r in p["outputs"]:
            if r["family"]!=family: continue
            key=(r["case"],r["order"])
            assert key not in obs
            obs[key]=r["output"]
        assert set(obs)=={(i,o) for i in expected for o in ("original","reversed")}
        for order in ("original","reversed"):
            answers=[(parse(obs[i,order]),e) for i,e in expected.items()]
            print(family,order,"valid",sum(o is not None for o,e in answers),"exact",sum(o==e for o,e in answers),"total",len(answers))
        print(family,"raw_text_changed",sum(obs[i,"original"]!=obs[i,"reversed"] for i in expected))
if __name__=="__main__":main(sys.argv[1])

```
