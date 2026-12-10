"""Independent byte/digest receiver for the published unsigned neural Venturi batch.
No signing, admission, network requests or runtime execution.
Run: uv run --no-project --with rfc8785==0.1.4 python verify_neural_venturi.py
"""
import hashlib, json, pathlib, decimal, copy
import rfc8785
D=pathlib.Path(__file__).resolve().parent
B=D/"neural-venturi-candidates"
def sha(b):return hashlib.sha256(b).hexdigest()
def canon(o):return rfc8785.dumps(o)
def read(n):return json.loads((D/n).read_bytes())
def tree(ids):
    leaves=[bytes.fromhex(x) for x in sorted(ids)]
    def h(xs):
        if len(xs)==1:return hashlib.sha256(b"\x00"+xs[0]).digest()
        k=1
        while k*2<len(xs):k*=2
        return hashlib.sha256(b"\x01"+h(xs[:k])+h(xs[k:])).digest()
    return h(leaves).hex() if leaves else sha(b"")
def fields(m):
    def scale(n):return int(decimal.Decimal(str(n))*10**10)
    return {"n":m["n"],"mae_e10":scale(m["mae"]),"worst_e10":scale(m["worst"]),"rows_over_0_10":m["rows_over_0_10"],"active_n":m["active_n"],"active_mae_e10":scale(m["active_mae"])}
def verify(caps,record):
    assert len(caps)==record["candidate_count"]==8
    assert record["status"]=="LOCAL_UNSIGNED_RESEARCH_CANDIDATES_NOT_INDEXED"
    assert record["no_signing_or_anchoring"] is True and record["no_canonical_admission"] is True
    r=read("neural-ablation-public-result.json")
    assert r==read("neural-hf-job-result.json")==read("neural-cloudflare-result.json")
    results=r["result"];metrics=results["metrics"]
    source_map={"weights_sha256":results["model_pin"],"test_sha256":results["test_pin"]}
    for key,name in (("method_sha256","neural_ablation_public.mjs"),("local_result_sha256","neural-ablation-public-result.json"),("hf_result_sha256","neural-hf-job-result.json"),("edge_result_sha256","neural-cloudflare-result.json")):source_map[key]=sha((D/name).read_bytes())
    names=set()
    for c in caps:
        body={k:v for k,v in c.items() if k!="capsule_id"}
        assert sha(canon(body))==c["capsule_id"]
        assert c["sources"]==source_map
        assert c["schema"]=="csoai.measurement-capsule/0.2" and c["kind"]=="measurement.neural_component_ablation"
        assert c["authority_state"]=="NONE: measurement only; this capsule grants and records no execution authority"
        assert c["effect_reference"] is None and c["correction_pointer"] is None
        name=c["subject_id"].split(":")[-1];assert name not in names;names.add(name)
        if name=="portability":
            assert c["measurement_state"]=="REPRODUCED_AGGREGATE_ONLY"
            assert c["declared"]["comparison_digest"]==c["observed"]["comparison_digest"]==r["comparison_digest"]
            assert c["observed"]["compared_venues"]==3
        else:
            base=fields(metrics["persistence"]);obs=fields(metrics[name])
            assert c["measurement_state"]=="OBSERVED_RESEARCH_ONLY"
            assert c["declared"]==base and c["observed"]==obs
            assert c["differential"]=={"mae_delta_e10":obs["mae_e10"]-base["mae_e10"],"tail_count_delta":obs["rows_over_0_10"]-base["rows_over_0_10"]}
    assert names==(set(metrics)-{"persistence"})|{"portability"}
    assert tree([c["capsule_id"] for c in caps])==record["candidate_batch_merkle_root"]
def main():
    raw=(B/"candidate-capsules.jsonl").read_bytes()
    record=json.loads((B/"candidate-record.json").read_bytes())
    assert sha(raw)==record["capsule_file_sha256"]
    caps=[json.loads(x) for x in raw.splitlines()]
    assert raw==b"".join(canon(c)+b"\n" for c in caps)
    verify(caps,record)
    for mutate in (lambda c:c[0]["observed"].update({"mae_e10":0}),lambda c:c[0]["sources"].update({"method_sha256":"0"*64})):
        changed=copy.deepcopy(caps);mutate(changed)
        try:verify(changed,record)
        except AssertionError:continue
        raise RuntimeError("negative control incorrectly accepted")
    print(json.dumps({"status":"UNSIGNED_CANDIDATE_BYTES_AND_METRICS_REPRODUCED","capsules":len(caps),"root":record["candidate_batch_merkle_root"],"negative_controls":2,"scope":"offline receiver; source model/data retrieval and rerun are separate; no independent institutional attestation"},indent=2))
if __name__=="__main__":main()
