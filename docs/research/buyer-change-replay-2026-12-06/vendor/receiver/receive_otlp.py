#!/usr/bin/env python3
"""Send the saved OTLP JSON to an ephemeral loopback receiver backed by upstream protobuf types."""
import argparse
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from importlib.metadata import version
import json
from pathlib import Path
from threading import Thread
from urllib.request import Request, urlopen

from google.protobuf import json_format
from opentelemetry.proto.collector.logs.v1.logs_service_pb2 import ExportLogsServiceRequest, ExportLogsServiceResponse

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def receive(otlp_path, events_path):
    raw = otlp_path.read_bytes()
    events = [json.loads(line) for line in events_path.read_text(encoding="utf-8").splitlines()]
    expected = [(v["event_id"], v["state"], v["subject"]["locator"]) for v in events]
    observation = {}
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def do_POST(self):
            if self.path != "/v1/logs" or self.headers.get_content_type() != "application/json":
                self.send_error(415)
                return
            received = self.rfile.read(int(self.headers["Content-Length"]))
            message = ExportLogsServiceRequest()
            json_format.Parse(received.decode("utf-8"), message, ignore_unknown_fields=False)
            wire = message.SerializeToString(deterministic=True)
            decoded = ExportLogsServiceRequest.FromString(wire)
            rows = []
            for resource in decoded.resource_logs:
                for scope in resource.scope_logs:
                    for log in scope.log_records:
                        attrs = {a.key: a.value.string_value for a in log.attributes}
                        rows.append((attrs["csoai.event_id"], attrs["gen_ai.evaluation.score.label"],
                                     attrs["csoai.subject.locator"]))
            observation.update({"http_request_sha256": sha(received), "protobuf_sha256": sha(wire),
                                "protobuf_bytes": len(wire), "events_received": len(rows),
                                "received_ids": [x[0] for x in rows], "ids_states_subjects_match": rows == expected})
            if not observation["ids_states_subjects_match"]:
                self.send_error(400)
                return
            response = json_format.MessageToJson(ExportLogsServiceResponse()).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(response)))
            self.end_headers()
            self.wfile.write(response)
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        server.timeout = 8
        worker = Thread(target=server.handle_request, daemon=True)
        worker.start()
        req = Request(f"http://127.0.0.1:{server.server_port}/v1/logs", data=raw,
                      headers={"Content-Type": "application/json"}, method="POST")
        with urlopen(req, timeout=8) as response:
            acknowledgment = ExportLogsServiceResponse()
            json_format.Parse(response.read().decode("utf-8"), acknowledgment)
            observation["http_status"] = response.status
        worker.join(timeout=8)
    if observation["http_request_sha256"] != sha(raw) or not expected or not observation["ids_states_subjects_match"]:
        raise ValueError("Receiver readback differed from source")
    return {"scope": "Loopback OTLP/HTTP JSON receiver using upstream protobuf classes, operated by Council. No external collector or customer.",
            "opentelemetry_proto": version("opentelemetry-proto"), "protobuf": version("protobuf"), **observation}

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("otlp", type=Path)
    parser.add_argument("events", type=Path)
    args = parser.parse_args()
    print(json.dumps(receive(args.otlp, args.events), indent=2))
