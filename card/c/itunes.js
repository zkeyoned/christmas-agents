/* ============================================================
   iTunes lookup：用 trackId 拿 30 秒试听地址与歌名歌手。
   itunes.apple.com 的响应带 access-control-allow-origin: *，正常用 fetch；
   网络环境挡了 CORS 或 fetch 不可用时退到 JSONP（callback=）。
   任何失败都返回 null，调用方静音处理，不影响贺卡。
   ============================================================ */

export function lookupTrack(id) {
  const url = `https://itunes.apple.com/lookup?id=${id}&country=us`;
  return new Promise((resolve) => {
    let settled = false;
    const done = (v) => {
      if (!settled) {
        settled = true;
        resolve(v);
      }
    };
    if (!window.fetch) {
      jsonpLookup(id).then(done);
      return;
    }
    const ctl = window.AbortController ? new AbortController() : null;
    const timer = setTimeout(() => {
      if (ctl) ctl.abort();
      done(null);
    }, 4000);
    fetch(url, ctl ? { signal: ctl.signal } : undefined)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        clearTimeout(timer);
        const row = data && data.results && data.results[0];
        if (row) done(row);
        else if (!settled) jsonpLookup(id).then(done);
      })
      .catch(() => {
        clearTimeout(timer);
        if (!settled) jsonpLookup(id).then(done);
      });
  });
}

function jsonpLookup(id) {
  return new Promise((resolve) => {
    const name = "__itunes_" + Math.random().toString(36).slice(2);
    const s = document.createElement("script");
    let timer = 0;
    const cleanup = () => {
      clearTimeout(timer);
      delete window[name];
      s.remove();
    };
    window[name] = (data) => {
      cleanup();
      resolve((data && data.results && data.results[0]) || null);
    };
    s.onerror = () => {
      cleanup();
      resolve(null);
    };
    timer = setTimeout(() => {
      cleanup();
      resolve(null);
    }, 6000);
    s.src = `https://itunes.apple.com/lookup?id=${id}&country=us&callback=${name}`;
    document.head.appendChild(s);
  });
}
