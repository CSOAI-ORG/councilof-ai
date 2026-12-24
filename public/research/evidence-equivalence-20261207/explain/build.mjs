import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {subjects,derive,verify,explain} from './explain.mjs';
const read=f=>readFile(new URL('./evidence/'+f,import.meta.url));
await mkdir(new URL('./cards/',import.meta.url),{recursive:true});
for(const id of subjects){
 const {bytes}=await derive(id,read);
 await writeFile(new URL('./cards/'+id+'.json',import.meta.url),bytes);
 const v=await verify(id,read,bytes);
 console.log(id,v.bytes,v.sha256,'\n'+explain(v.card));
}
