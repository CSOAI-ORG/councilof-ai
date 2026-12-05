// Council reference only. Run alongside unzipped response fixtures with Node 22+.
import fs from 'node:fs';
import assert from 'node:assert/strict';
const board=JSON.parse(fs.readFileSync('board.json'));
function project(payload,id){
 const rows=Array.isArray(payload.axes)?payload.axes:[payload.axis];
 const hits=rows.filter(r=>r?.axis===id);
 if(hits.length!==1 || !hits[0].status)return {state:'insufficient_evidence'};
 const {axis,status,dataset_url=null,limit=null}=hits[0];
 return {state:'present',axis,status,dataset_url,limit};
}
for(const row of board.axes){
 const payload=JSON.parse(fs.readFileSync('axis-'+row.axis+'.json'));
 const actual=project(payload,row.axis);
 const source=payload.axes.find(r=>r.axis===row.axis);
 assert.deepEqual(actual,{state:'present',axis:source.axis,status:source.status,dataset_url:source.dataset_url??null,limit:source.limit??null});
 for(const bad of [{schema:payload.schema},{axes:[source,source]},{axes:[{...source,status:null}]},{axis:{...source,axis:'another-axis'}}]){
  assert.equal(project(bad,row.axis).state,'insufficient_evidence');
 }
}
console.log(JSON.stringify({matched:board.axes.length,blocked_controls:board.axes.length*4}));
