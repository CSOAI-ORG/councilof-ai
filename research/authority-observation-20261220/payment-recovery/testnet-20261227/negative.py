"""Isolated changes to retained public evidence. Never speaks to the network."""
import contextlib,io,json,os,tempfile,shutil
from pathlib import Path
from cryptography.exceptions import InvalidSignature
from verify import verify
base=Path.cwd()
def check():
 with contextlib.redirect_stdout(io.StringIO()):verify()
check()
with tempfile.TemporaryDirectory() as folder:
 os.chdir(folder)
 for f in base.iterdir():
  if f.suffix in ('.json','.ndjson'):shutil.copy(f,'.')
 for name in ['models.ndjson','report26.json','voters.ndjson','inbox.json','observations.ndjson','orders.json','route.json']:
  f=Path(name);old=f.read_bytes();lines=old.splitlines();obj=json.loads(lines[0])
  if name=='orders.json':obj['sale26']['resource']+='-other'
  elif name=='report26.json':obj['authority']=True
  else:obj['signature']='0'*128
  lines[0]=json.dumps(obj).encode();f.write_bytes(b'\n'.join(lines))
  try:check()
  except (InvalidSignature,AssertionError):print('rejected',name)
  else:raise RuntimeError('accepted change '+name)
  finally:f.write_bytes(old)
 os.chdir(base)
