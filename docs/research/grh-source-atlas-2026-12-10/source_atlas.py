"""Lexical import graph of two exact public Lean source editions; not a proof checker."""
import hashlib, json, re, subprocess, tarfile, urllib.request, pathlib, collections
REV="72fead102f663d5c7a407964a13dc0cf9d977207"
REPO="lsernau/grh-lean"
ROOT=pathlib.Path(__file__).resolve().parent
def sha(b):return hashlib.sha256(b).hexdigest()
def blob(b):return hashlib.sha1(("blob "+str(len(b))+"\0").encode()+b).hexdigest()
def require(ok,msg):
    if not ok:raise ValueError(msg)
def deps(raw):
    # Header only; preserve a distinct lexical-not-kernel boundary.
    text=raw.decode("utf-8")
    lines=[];depth=0
    for line in text.splitlines():
        out="";i=0
        while i<len(line):
            if line.startswith("/-",i):depth+=1;i+=2
            elif depth and line.startswith("-/",i):depth-=1;i+=2
            elif depth:i+=1
            elif line.startswith("--",i):break
            else:out+=line[i];i+=1
        out=out.strip()
        if not out:continue
        if out=="prelude":continue
        if out.startswith("import "):lines.extend(out.split()[1:]);continue
        if out.startswith("public import "):lines.extend(out.split()[2:]);continue
        break
    return sorted(set(lines))
def run():
    path=ROOT/"source.tar.gz"
    if not path.exists():
        with urllib.request.urlopen("https://codeload.github.com/"+REPO+"/tar.gz/"+REV,timeout=45) as r:
            b=r.read(32*1024*1024+1)
        require(len(b)<=32*1024*1024,"source archive too large")
        with path.open("xb") as f:f.write(b)
    tree=json.loads(subprocess.check_output(["gh","api","repos/"+REPO+"/git/trees/"+REV+"?recursive=1"]))
    require(not tree.get("truncated"),"truncated Git tree")
    pins={x["path"]:x for x in tree["tree"] if x["type"]=="blob" and re.fullmatch(r"grh(?:-compact)?/src/.+\.lean",x["path"])}
    items={}
    with tarfile.open(path,"r:gz") as t:
        for m in t.getmembers():
            name=m.name.split("/",1)[-1]
            if name not in pins:continue
            require(m.isfile() and name not in items and m.size<=2*1024*1024,"unexpected file")
            raw=t.extractfile(m).read()
            require(blob(raw)==pins[name]["sha"] and len(raw)==pins[name]["size"],"source pin mismatch: "+name)
            items[name]=raw
    require(set(items)==set(pins),"source population mismatch")
    editions={}
    for edition in ("grh","grh-compact"):
        prefix=edition+"/src/"
        modules={p[len(prefix):-5].replace("/","."):{"git_blob":pins[p]["sha"],"sha256":sha(b),"bytes":len(b),"imports":deps(b)} for p,b in items.items() if p.startswith(prefix)}
        require("Main" in modules and "Statements" in modules,"missing core entry")
        def reachable(start):
            seen=set();todo=[start]
            while todo:
                n=todo.pop()
                if n in seen:continue
                seen.add(n);todo.extend(x for x in modules[n]["imports"] if x in modules)
            return seen
        edges=[(n,v) for n,x in modules.items() for v in x["imports"] if v in modules]
        external=sorted({v for x in modules.values() for v in x["imports"] if v not in modules})
        reach=reachable("Main")
        folders=collections.Counter(n.split(".")[0] for n in modules)
        # Compute DAG order, not a statement proof or lemma-level dependency graph.
        pending={n:set(v for v in x["imports"] if v in modules) for n,x in modules.items()}
        reverse=collections.defaultdict(set)
        for n,v in edges:reverse[v].add(n)
        ready=sorted(n for n,s in pending.items() if not s);visited=[]
        while ready:
            n=ready.pop();visited.append(n)
            for u in sorted(reverse[n]):
                pending[u].discard(n)
                if not pending[u]:ready.append(u)
        require(len(visited)==len(modules),"lexical import graph cycle")
        editions[edition]={"modules":modules,"module_count":len(modules),"local_edges":len(edges),"main_reachable":len(reach),"main_not_reachable":sorted(set(modules)-reach),"external_imports":external,"folder_counts":dict(sorted(folders.items())),"largest_import_fan_in":sorted([[n,len(reverse[n])] for n in modules],key=lambda x:(-x[1],x[0]))[:12],"source_bytes":sum(x["bytes"] for x in modules.values()),"acyclic":True}
    a,b=editions["grh"],editions["grh-compact"]
    common=set(a["modules"])&set(b["modules"])
    same=sum(a["modules"][k]["sha256"]==b["modules"][k]["sha256"] for k in common)
    require(a["modules"]["Statements"]["sha256"]==b["modules"]["Statements"]["sha256"],"statement changed")
    out={"scope":"Pinned public source inventory and lexical module imports only; not Lean kernel proof, theorem dependency graph, or independent mathematical acceptance","repository":REPO,"revision":REV,"all_git_blob_pins_verified":len(items),"archive_sha256":sha(path.read_bytes()),"editions":editions,"comparison":{"common_module_names":len(common),"identical_common_files":same,"different_common_files":len(common)-same,"readable_only":len(set(a["modules"])-set(b["modules"])),"compact_only":len(set(b["modules"])-set(a["modules"])),"statement_bytes_match":True},"full_kernel_replay":"NOT_RUN","authority":"NONE"}
    raw=(json.dumps(out,sort_keys=True,separators=(",",":"))+"\n").encode()
    dest=ROOT/"atlas.json"
    if dest.exists():require(dest.read_bytes()==raw,"repeat differs")
    else:dest.write_bytes(raw)
    summary={**{k:v for k,v in out.items() if k!="editions"},"editions":{k:{x:y for x,y in v.items() if x!="modules"} for k,v in editions.items()},"atlas_sha256":sha(raw)}
    s=(json.dumps(summary,sort_keys=True,indent=2)+"\n").encode()
    p=ROOT/"summary.json"
    if p.exists():require(p.read_bytes()==s,"summary differs")
    else:p.write_bytes(s)
    print(s.decode())
if __name__=="__main__":run()
