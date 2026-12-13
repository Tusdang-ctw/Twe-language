// Independent evaluator: input is compiled IR plus private test specification on stdin.
import fs from 'node:fs';
import {Game} from '../runtime/engine_nested.mjs';
const {ir,task}=JSON.parse(fs.readFileSync(0,'utf8'));
function check(root,c){
  let v=c.path.split('.').reduce((o,k)=>o!=null&&Object.hasOwn(o,k)?o[k]:undefined,root);
  if(v===undefined&&c.path.startsWith('counts.')&&Object.hasOwn(ir.actors,c.path.slice(7)))v=0;
  let pass=false;
  if(c.op==='eq')pass=v!==undefined&&JSON.stringify(v)===JSON.stringify(c.value);
  if(c.op==='near')pass=typeof v==='number'&&Math.abs(v-c.value)<=0.16;
  if(c.op==='gte')pass=typeof v==='number'&&v>=c.value;
  if(c.op==='lte')pass=typeof v==='number'&&v<=c.value;
  if(c.op==='contains')pass=Array.isArray(v)&&v.some(x=>typeof x==='string'&&x.includes(c.value));
  return {...c,actual:v===undefined?null:v,pass};
}
const contract=task.contract.map(c=>check({ir},c));
const scenarios=task.scenarios.map(s=>{
 let checks=[],error=null,ms=0,ticks=0;
 try{
  const g=new Game(ir);const t=performance.now();
  for(const seg of s.steps){if(seg.reset)g.reset();for(let i=0;i<seg.ticks;i++){g.step(seg.keys);ticks++;if(performance.now()-t>3500)throw Error('Scenario simulation exceeded time budget');}const snap=g.snapshot();checks.push(...seg.checks.map(c=>({...check(snap,c),checkpoint:ticks})));}
  ms=performance.now()-t;
 }catch(e){error=String(e);}
 return {name:s.name,pass:!error&&checks.length>0&&checks.every(c=>c.pass),checks,error,simulation_ms:ms,ticks};
});
console.log(JSON.stringify({contract,scenarios}));
