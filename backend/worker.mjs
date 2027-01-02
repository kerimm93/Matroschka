const uuid = /^[a-f0-9]{8}-[a-f0-9]{4}-4[a-f0-9]{3}-[89ab][a-f0-9]{3}-[a-f0-9]{12}$/;
const encoder = new TextEncoder();
const digest = value => crypto.subtle.digest('SHA-256', encoder.encode(value));

export default {
  async fetch(request, env) {
    const {method,headers} = request;
    const url = new URL(request.url);
    const origin = headers.get('Origin');
    if (url.pathname !== '/v1' || !origin || origin === 'null' ||
        !env.ORIGINS?.split(',').map(s=>s.trim()).includes(origin) ||
        (url.protocol !== 'https:' && url.hostname !== '127.0.0.1'))
      return new Response(null,{status:403});
    const reply = (status,body=null,extra={}) => new Response(body,{status,headers:{
      'Access-Control-Allow-Origin':origin, 'Vary':'Origin',
      'Access-Control-Allow-Methods':'GET, PUT',
      'Access-Control-Allow-Headers':'Authorization, Content-Type, X-Base, X-Revision, X-Pending',
      'Access-Control-Expose-Headers':'X-Revision, X-Committed',
      'Cache-Control':'no-store','Content-Type':'application/octet-stream',...extra
    }});
    if (method==='OPTIONS') return reply(204);
    try {
      if (!env.TOKEN || env.TOKEN.length<32 || !crypto.subtle.timingSafeEqual(
        await digest(headers.get('Authorization')||''),await digest('Bearer '+env.TOKEN)))
        return reply(401);
      if (method==='GET') {
        const pending=headers.get('X-Pending')||'';
        if (pending && !uuid.test(pending)) return reply(400);
        const row=await env.DB.prepare(
          'SELECT rev,payload,EXISTS(SELECT 1 FROM receipts WHERE rev=?) AS ack FROM head WHERE slot=1'
        ).bind(pending).first();
        return reply(200,row.payload==null?null:new Uint8Array(row.payload),{'X-Revision':row.rev,'X-Committed':String(row.ack)});
      }
      if (method!=='PUT') return reply(405);
      const base=headers.get('X-Base'), rev=headers.get('X-Revision');
      if (!uuid.test(rev) || !(base==='empty'||uuid.test(base)) || base===rev ||
          headers.get('Content-Type')!=='application/octet-stream' || headers.has('Content-Encoding'))
        return reply(400);
      const size=Number(headers.get('Content-Length'));
      if (size<48 || size>1500000 || !Number.isInteger(size)) return reply(413);
      const bytes=new Uint8Array(await request.arrayBuffer());
      if (bytes.length!==size || bytes[0]!==77 || bytes[1]!==87 || bytes[2]!==1) return reply(400);
      const result=await env.DB.prepare(
        'UPDATE head SET rev=?,payload=? WHERE slot=1 AND rev=? AND NOT EXISTS(SELECT 1 FROM receipts WHERE rev=?)'
      ).bind(rev,bytes.buffer,base,rev).run();
      return reply(result.meta.changes ? 204 : 409);
    } catch { return reply(503); }
  }
};
