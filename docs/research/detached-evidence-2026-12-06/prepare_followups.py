"""Fetch only exact public pinned inputs needed for detached-evidence followups."""
from pathlib import Path
import hashlib,subprocess
P=Path('.')
def fetch(url,dest,expected=None):
 dest=Path(dest);dest.parent.mkdir(parents=True,exist_ok=True)
 subprocess.run(['curl','-fsS','--max-time','20','--max-filesize','2000000',url,'-o',str(dest)],check=True)
 if expected:assert hashlib.sha256(dest.read_bytes()).hexdigest()==expected
C='https://raw.githubusercontent.com/CSOAI-ORG/councilof-ai/'
M='3a014eb303fc02d9c11f80750d73e14942f6350c'
for path,name,digest in [
 ('docs/standards/osaia-safe-reverification/safe-review-outcome-v0.1.schema.json','safe-review-outcome.schema.json','4f20de405fc4e37dd29d3e75987a3aa4698ad28a0773c7418f6b2cc423a6e0c4'),
 ('packages/venturi-capsule/charter_profiles/2026-11-29.json','charter-profile.json','35476d9a771abb3f4ddf4fa6dd63b10afe5153f119557c2ec9e97c86106b0daf'),
 ('public/interop/hx-plugin-sovx-convergence.json','harness-convergence.json','f4c9cccef47bac4fae7d5fd179464bbe111bb98233852da6718ccfac70e6b843')]:
 fetch(C+M+'/'+path,P/'policy'/name,digest)
for n in ['index.json','index.signed.json']:
 fetch(C+'6d83f5dbd573f0518a48087d152b3f98f975414a/public/measurement-capsules/v0.2/'+n,P/'hardening'/('prior-'+n),'6e70e0d1157f77ac6b1ef300e73dbcf3a3886481810024aa8deae51c543afa7e' if n=='index.json' else None)
H='https://raw.githubusercontent.com/Council-of-AI-CSOAI-org/gspc-harness/aae93b06362099b619135073b0b4f907d830c532/deployment/gspc-continuous/'
for f in ['reconcile','receiver-core','manifest','reports','specialists','memory','review','work-packets']:
 fetch(H+'edge/'+f+'.mjs',P/'harness/edge'/(f+'.mjs'))
fetch(H+'evidence/review-20261204/cloudflare-0545.json',P/'harness/evidence/current.json')
fetch(H+'evidence/memory-20261204/cloudflare-0530.json',P/'harness/evidence/prior.json')
