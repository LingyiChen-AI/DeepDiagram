/**
 * 页面引用的 JS chunk 加载失败（ChunkLoadError / 404）时自动恢复。
 *
 * 背景：网关缓存了旧版本的 HTML，而旧版本的 /_next/static 文件在重新部署后已删除，
 * 浏览器拿到旧 HTML 就会白屏报 "Application error: a client-side exception has occurred"。
 * 处理：带一个随机参数重新加载一次，绕过按 URL 缓存的旧 HTML；60 秒内最多尝试一次，避免死循环。
 * 恢复成功后把随机参数从地址栏去掉。
 *
 * 作为内联脚本放在 <head> 最前面，要早于 Next 的 chunk 执行，所以写成纯 ES5 字符串。
 */
export const CHUNK_RECOVERY_SCRIPT = `(function () {
  var KEY = '__dd_chunk_reload_at';
  var PARAM = '_r';
  function recover() {
    try {
      var last = Number(sessionStorage.getItem(KEY) || 0);
      if (Date.now() - last < 60000) return;
      sessionStorage.setItem(KEY, String(Date.now()));
    } catch (e) { return; }
    var u = new URL(window.location.href);
    u.searchParams.set(PARAM, Date.now().toString(36));
    window.location.replace(u.toString());
  }
  function isChunkError(err) {
    if (!err) return false;
    return err.name === 'ChunkLoadError' || /Loading (CSS )?chunk [^ ]+ failed/i.test(String(err.message || ''));
  }
  window.addEventListener('error', function (ev) {
    var t = ev.target;
    if (t && t.tagName === 'SCRIPT' && /\\/_next\\/static\\//.test(t.src || '')) { recover(); return; }
    if (isChunkError(ev.error)) recover();
  }, true);
  window.addEventListener('unhandledrejection', function (ev) {
    if (isChunkError(ev.reason)) recover();
  });
  window.addEventListener('load', function () {
    try {
      var u = new URL(window.location.href);
      if (u.searchParams.has(PARAM)) {
        u.searchParams.delete(PARAM);
        window.history.replaceState(window.history.state, '', u.pathname + u.search + u.hash);
      }
    } catch (e) {}
  });
})();`;
