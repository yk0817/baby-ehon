/* オフライン対応（sw.js）の登録。本棚と全ブックから読み込む。
 *
 * sw.js の場所はこのファイルからの相対で決める（サブパス配信でも動くように）。
 * https か localhost 以外では使えないので、そのときは何もしない（絵本は普通に動く）。
 */
(() => {
  if (!('serviceWorker' in navigator)) return;
  const swUrl = new URL('../sw.js', document.currentScript.src);
  navigator.serviceWorker
    .register(swUrl, { updateViaCache: 'none' })
    .catch((err) => console.warn('service worker error', err));
})();
