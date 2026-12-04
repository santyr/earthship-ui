import {sha256Fallback} from './stateSha256.js';
/** Preserve original Python canonical number/string encoding when checking IDs.
 * Offsets refer to original wire text. JSON.parse/duplicate-key validation runs
 * separately; this scanner only locates bounded object/array values.
 */
export function wireTree(raw){
 let index=0;
 const whitespace=()=>{while(/\s/.test(raw[index]??'')&&index<raw.length)index++;};
 function string(){const start=index++;while(index<raw.length){const c=raw[index++];if(c==='\\')index++;else if(c==='"')return [start,index];}throw Error('unterminated string');}
 function value(depth){
  if(depth>64)throw Error('state nesting too deep');whitespace();const start=index;
  if(raw[index]==='{'){
   index++;const fields=new Map();whitespace();
   while(raw[index]!=='}'){
    const [keyStart,keyEnd]=string();const key=JSON.parse(raw.slice(keyStart,keyEnd));whitespace();if(raw[index++]!==':')throw Error('colon');
    const child=value(depth+1);fields.set(key,{keyStart,...child});whitespace();
    if(raw[index]===','){index++;whitespace();}else if(raw[index]!=='}')throw Error('comma');
   }
   index++;return {start,end:index,fields};
  }
  if(raw[index]==='['){
   index++;whitespace();const children=[];
   while(raw[index]!==']'){children.push(value(depth+1));whitespace();if(raw[index]===','){index++;whitespace();}else if(raw[index]!==']')throw Error('comma');}
   index++;return {start,end:index,children};
  }
  if(raw[index]==='"')string();else{while(index<raw.length&&!/[\s,}\]]/.test(raw[index]))index++;}
  if(index===start)throw Error('value');return {start,end:index};
 }
 const tree=value(0);whitespace();if(index!==raw.length)throw Error('trailing content');return tree;
}
export async function verifyWireIdentity(raw,node,key,expected){
 const entry=node.fields?.get(key);if(!entry)return false;
 let left=entry.keyStart,right=entry.end;
 if(raw[right]===',')right++;else if(raw[left-1]===',')left--;else return false;
 const body=raw.slice(node.start,left)+raw.slice(right,node.end);
 const encoded=new TextEncoder().encode(body);
 if(!globalThis.crypto?.subtle)return sha256Fallback(encoded)===expected;
 const bytes=await globalThis.crypto.subtle.digest('SHA-256',encoded);
 return [...new Uint8Array(bytes)].map(b=>b.toString(16).padStart(2,'0')).join('')===expected;
}
