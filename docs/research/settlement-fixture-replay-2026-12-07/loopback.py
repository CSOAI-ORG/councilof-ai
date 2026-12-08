"""Receive a fixed synthetic correction sequence twice across a loopback HTTP connection."""
import base64
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from pathlib import Path
import sqlite3
import tempfile
from threading import Thread
from urllib.request import Request, ProxyHandler, build_opener
from statements import instant, read_event

def verify_loopback(rows, keys, binding, at):
    source = next(r for r in rows if r["case"]=="L")["events"]
    with tempfile.TemporaryDirectory() as temp:
        db = Path(temp)/"events.sqlite"
        with sqlite3.connect(db) as con:
            con.execute("CREATE TABLE event (id TEXT PRIMARY KEY, issuer TEXT, kind TEXT, predecessor TEXT, digest TEXT, body BLOB)")
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass
            def reply(self, status, result):
                data = json.dumps(result).encode()
                self.send_response(status)
                self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            def do_POST(self):
                if self.path!="/lab/record":
                    return self.reply(404,{})
                length = int(self.headers.get("Content-Length",0))
                if not 0<length<=16384:
                    return self.reply(400,{})
                envelope=json.loads(self.rfile.read(length))
                event,error=read_event(envelope,keys,binding,instant(at))
                if error:
                    return self.reply(422,{"reason":error})
                raw=base64.b64decode(envelope["bytes_b64"],validate=True)
                with sqlite3.connect(db) as con:
                    existing=con.execute("SELECT body FROM event WHERE id=?",(event["id"],)).fetchone()
                    if existing:
                        same=existing[0]==raw
                        return self.reply(200 if same else 409,{"status":"duplicate" if same else "conflict"})
                    pred=event.get("predecessor")
                    if event["kind"]=="correction":
                        prior=con.execute("SELECT issuer,kind FROM event WHERE id=?",(pred,)).fetchone()
                        if prior!=(event["issuer"],"sent"):
                            return self.reply(422,{"reason":"relation-mismatch"})
                    con.execute("INSERT INTO event VALUES(?,?,?,?,?,?)",(event["id"],event["issuer"],event["kind"],pred,envelope["sha256"],raw))
                self.reply(201,{"status":"stored"})
            def do_GET(self):
                if self.path!="/lab/records":
                    return self.reply(404,{})
                with sqlite3.connect(db) as con:
                    result=con.execute("SELECT id,issuer,kind,predecessor,digest,body FROM event ORDER BY rowid").fetchall()
                self.reply(200,[[*row[:5],hashlib.sha256(row[5]).hexdigest()] for row in result])
        with HTTPServer(("127.0.0.1",0),Handler) as server:
            worker=Thread(target=server.serve_forever)
            worker.start()
            try:
                url="http://127.0.0.1:"+str(server.server_port)
                client=build_opener(ProxyHandler({}))
                replies=[]
                for envelope in source+source:
                    request=Request(url+"/lab/record",data=json.dumps(envelope).encode(),headers={"Content-Type":"application/json"})
                    with client.open(request,timeout=5) as response:
                        replies.append([response.status,json.load(response)["status"]])
                with client.open(url+"/lab/records",timeout=5) as response:
                    actual=json.load(response)
            finally:
                server.shutdown()
                worker.join()
    expected=[]
    for e in source:
        v=json.loads(base64.b64decode(e["bytes_b64"]))
        expected.append([v["id"],v["issuer"],v["kind"],v.get("predecessor"),e["sha256"],e["sha256"]])
    if actual!=expected or replies!=[[201,"stored"]]*len(source)+[[200,"duplicate"]]*len(source):
        raise ValueError("loopback readback mismatch")
    return {"transport":"HTTP loopback with temporary SQLite","received":len(actual),"retry_duplicates":len(source),"readback":actual}
