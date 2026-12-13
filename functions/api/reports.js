// Return identifiers only. The frontend resolves them against its own published catalog.
const reply = (body,status=200) => Response.json(body,{status,headers:{'Cache-Control':'no-store'}});
const active = new Set();
export async function onRequest({request,env}) {
  if (request.method !== 'POST') return reply({},405);
  const origin = new URL(request.url).origin;
  if (request.headers.get('origin') !== origin) return reply({},403);
  if (!env.SEARCH || !env.AI || env.SEMANTIC !== 'on' || env.OPTIONAL_AI === 'off') return reply({},503);
  if (!request.headers.get('content-type')?.startsWith('application/json')) return reply({},415);
  if (!request.body || Number(request.headers.get('content-length')) > 1600) return reply({},413);
  let query;
  try {
    const reader=request.body.getReader();
    const decoder=new TextDecoder();
    let raw='', bytes=0;
    while (true) {
      const {value,done}=await reader.read();
      if (done) break;
      bytes+=value.length;
      if (bytes>1600) { await reader.cancel(); return reply({},413); }
      raw+=decoder.decode(value,{stream:true});
    }
    query=JSON.parse(raw+decoder.decode()).query.trim();
    if (query.length<3 || query.length>300) return reply({},400);
  } catch { return reply({},400); }
  const minute=Math.floor(Date.now()/60000);
  const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(minute+':'+request.headers.get('cf-connecting-ip')));
  const key=origin+'/__semantic/'+Array.from(new Uint8Array(bytes)).join('-');
  if (active.size>=8 || active.has(key)) return reply({},429);
  active.add(key);
  try {
    const cache=caches.default;
    const used=await (await cache.match(key))?.json()||0;
    if (used>=6) return reply({},429);
    await cache.put(key,Response.json(used+1,{headers:{'Cache-Control':'public,max-age=65'}}));
    const {data}=await env.AI.run('@cf/baai/bge-small-en-v1.5',{text:[query]});
    const {matches}=await env.SEARCH.query(data[0],{topK:8,returnMetadata:'all'});
    const keys=matches.filter(m=>m.score>=0.65 && typeof m.metadata?.key==='string')
      .map(m=>m.metadata.key);
    return reply({keys});
  } catch { return reply({},503); }
  finally { active.delete(key); }
}
