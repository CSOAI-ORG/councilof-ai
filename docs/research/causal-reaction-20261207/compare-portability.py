"""Research comparator: exact categorical evidence, explicit numeric tolerance, distinct raw identities."""
import hashlib, json, math, pathlib, sys
TOL=1e-12
def digest(data):return hashlib.sha256(data).hexdigest()
def compare(left,right):
    if len(left)!=len(right) or len({x["case_id"] for x in left})!=len(left) or len({x["case_id"] for x in right})!=len(right):raise ValueError("missing or duplicate rows")
    l={x["case_id"]:x for x in left};r={x["case_id"]:x for x in right}
    if l.keys()!=r.keys():raise ValueError("case bank mismatch")
    maximum=0.0;numeric=0;exact=0
    for key,a in l.items():
        b=r[key]
        if a.keys()!=b.keys():raise ValueError("row field mismatch")
        for f,x in a.items():
            y=b[f]
            if f in {"obs","adj","hold","iv","se","lower"}:
                if type(x) not in (int,float) or type(y) not in (int,float) or not math.isfinite(x) or not math.isfinite(y):raise ValueError("non-finite")
                d=abs(x-y);maximum=max(maximum,d);numeric+=1
                if d>TOL:raise ValueError("numeric tolerance exceeded")
            else:
                if type(x)!=type(y) or x!=y:raise ValueError("categorical divergence")
                exact+=1
    return {"cases":len(l),"numeric_comparisons":numeric,"categorical_comparisons":exact,"max_abs_delta":maximum,"tolerance":TOL,"classification_equal":True}
def main():
    a,b=[pathlib.Path(p).read_bytes() for p in sys.argv[1:3]]
    x,y=json.loads(a),json.loads(b)
    out=compare(x,y)
    negative={}
    for name,mutate in [("changed_value",lambda z:z[0].__setitem__("iv",z[0]["iv"]+.001)),("changed_decision",lambda z:z[0].__setitem__("v",not z[0]["v"])),("duplicate",lambda z:z.append(z[0])),("missing",lambda z:z.pop()),("nonfinite",lambda z:z[0].__setitem__("iv",float("nan")))]:
        altered=json.loads(b);mutate(altered)
        try:compare(x,altered)
        except ValueError:negative[name]=True
        else:raise AssertionError(name+" escaped")
    print(json.dumps({"schema":"csoai.research.portability-comparison/0.1","realm":"SIMULATED","method":"post-hoc numerical tolerance diagnostic; no identity substitution","left_raw_sha256":digest(a),"right_raw_sha256":digest(b),"byte_equal":a==b,"result":out,"negative_controls":negative,"qualification":"no independent human verification; no GSPC admission"},indent=2))
if __name__=="__main__":main()
