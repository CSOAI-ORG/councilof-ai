"""Optional fresh experiments only. Use a new disposable research key, never a wallet."""
import json
from pathlib import Path
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives.serialization import Encoding,PublicFormat
def compact(v):return json.dumps(v,sort_keys=True,separators=(',',':')).encode()
key=Ed25519PrivateKey.generate()
def signed(msg):
 return dict(msg=msg,key=key.public_key().public_bytes(Encoding.Raw,PublicFormat.Raw).hex(),signature=key.sign(compact(msg)).hex())
