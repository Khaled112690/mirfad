// عامل Cloudflare لاستقبال بلاغات المِرفَد وحفظها في المستودع
// المتغيرات المطلوبة في Settings → Variables and Secrets:
//   GH_TOKEN : رمز GitHub بصلاحية Contents: Read and write على المستودع
//   REPO     : khaled112690/mirfad
//   KEY      : (اختياري) كلمة سر تُرسل في الترويسة x-report-key

const CORS = {
  'Access-Control-Allow-Origin': '*',
  'Access-Control-Allow-Methods': 'POST, OPTIONS',
  'Access-Control-Allow-Headers': 'Content-Type, x-report-key',
};

function b64(s) {
  return btoa(unescape(encodeURIComponent(s)));
}

export default {
  async fetch(req, env) {
    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
    if (req.method !== 'POST') return new Response('POST only', { status: 405, headers: CORS });

    if (env.KEY && req.headers.get('x-report-key') !== env.KEY) {
      return new Response(JSON.stringify({ ok: false, error: 'key' }), { status: 401, headers: CORS });
    }

    let body;
    try { body = await req.json(); } catch (e) {
      return new Response(JSON.stringify({ ok: false, error: 'json' }), { status: 400, headers: CORS });
    }

    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    const rand = Math.random().toString(36).slice(2, 8);
    const path = 'reports/' + stamp + '-' + rand + '.json';
    const payload = { received_at: new Date().toISOString(), ...body };

    const r = await fetch('https://api.github.com/repos/' + env.REPO + '/contents/' + path, {
      method: 'PUT',
      headers: {
        'Authorization': 'Bearer ' + env.GH_TOKEN,
        'User-Agent': 'mirfad-reports',
        'Accept': 'application/vnd.github+json',
        'Content-Type': 'application/json',
      },
      body: JSON.stringify({
        message: 'بلاغ: ' + (body.kind || 'report') + ' — ' + (body.title || ''),
        content: b64(JSON.stringify(payload, null, 2)),
      }),
    });

    const ok = r.ok;
    return new Response(JSON.stringify({ ok: ok, status: r.status }), {
      status: ok ? 200 : 502,
      headers: { ...CORS, 'Content-Type': 'application/json' },
    });
  },
};
