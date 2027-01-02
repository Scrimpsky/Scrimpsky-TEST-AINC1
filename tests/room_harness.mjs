// Run the repository's Room handler with in-memory storage and Playwright sockets.
import {readFileSync} from 'node:fs';
import {createInterface} from 'node:readline';
const src=readFileSync(new URL('../worker/src/index.js',import.meta.url),'utf8')
  .replace("import { DurableObject } from 'cloudflare:workers';","class DurableObject {constructor(ctx){this.ctx=ctx}}");
const {Room}=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'));
const sockets=new Map(),db={};
let messages;
const room=new Room({storage:{get:k=>db[k],put:o=>Object.assign(db,structuredClone(o)),setAlarm(){}},
  getWebSockets:()=>[...sockets.values()],blockConcurrencyWhile:f=>f()},{});
for await(const line of createInterface({input:process.stdin})){
  const [id,msg]=JSON.parse(line),out=[];
  if(!sockets.has(id))sockets.set(id,{serializeAttachment(x){this.a=x},deserializeAttachment(){return this.a},
    send(data){messages.push([id,data])}});
  messages=out;
  if(msg===null){await room.webSocketClose(sockets.get(id));sockets.delete(id)}
  else await room.webSocketMessage(sockets.get(id),msg);
  console.log(JSON.stringify(out));
}
