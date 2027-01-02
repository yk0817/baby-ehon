/* baby-ehon Service Worker
 *
 * 本棚を一度開けば、全ブックをオフラインで読めるようにする。
 *
 * - まとめて公開した版（RELEASE に印がある）: 控えをすぐ出し、ネットを待たない。電波が弱いと、待つあいだ画面が変わらないため。
 *   新しい版は、全部のファイルを別の控えにそろえてから入れ替えるので、次に開いたときに出る
 * - 印が無く、つながるとき: 新しい内容を取りに行き、手元の控えも入れ替える
 * - 印が無く、つながらない・NETWORK_TIMEOUT_MS 待っても返事が無いとき: 手元の控えを出す
 *
 * ファイルを足したら PRECACHE に追加する（漏れは e2e/test_pwa.py が検知する）。
 * 中身を直しただけなら、このファイルを触らなくてよい。
 */
const CACHE_PREFIX = 'baby-ehon-';
const RELEASE = ''; // 版の印。まとめて公開するときに asobo の scripts/build.sh が入れる
const CACHE = `${CACHE_PREFIX}v1${RELEASE}`;
const NETWORK_TIMEOUT_MS = 3000;

const BOOKS = [
  'hikouki', 'densha', 'kuruma', 'otenki', 'yorunosora',
  'doubutsu', 'iro', 'dansu', 'irokatachi',
];

const PRECACHE = [
  './',
  'shelf.css',
  'manifest.webmanifest',
  'shared/ehon.css',
  'shared/ehon.js',
  'shared/lock.css',
  'shared/lock.js',
  'shared/pwa.js',
  'icons/apple-touch-icon.png',
  'icons/icon-192.png',
  'icons/icon-512.png',
  ...BOOKS.flatMap((book) => [`${book}/`, `${book}/theme.css`, `${book}/config.js`]),
];

// 個人設定。gitignore 対象で公開先には無いので、取れなくても失敗にしない
const OPTIONAL = ['shared/baby.js'];

// HTTP キャッシュの古い版を控えにしないよう、必ず配信元から取る
const fresh = (path) => new Request(path, { cache: 'reload' });

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(CACHE);
    await cache.addAll(PRECACHE.map(fresh));
    await Promise.all(OPTIONAL.map((path) => cache.add(fresh(path)).catch(() => {})));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    // github.io のように他のアプリと同じドメインに置かれるため、自分の控えだけを消す
    const names = await caches.keys();
    await Promise.all(
      names
        .filter((name) => name.startsWith(CACHE_PREFIX) && name !== CACHE)
        .map((name) => caches.delete(name)),
    );
    await self.clients.claim();
  })());
});

async function save(request, response) {
  if (response.status !== 200 || response.redirected) return;
  const copy = response.clone(); // 本文が読まれる前に、待たずに複製する
  const cache = await caches.open(CACHE);
  await cache.put(request, copy);
}

const isOptional = (url) => OPTIONAL.some((path) => url === `${self.registration.scope}${path}`);

async function respond(event) {
  const { request } = event;
  const cache = await caches.open(CACHE);
  const saved = await cache.match(request, { ignoreSearch: true });
  if (saved && RELEASE) return saved;
  if (RELEASE && isOptional(request.url)) return new Response(null, { status: 404 }); // 公開先に無いと分かっている

  const network = fetch(request);
  event.waitUntil(network.then((response) => save(request, response)).catch(() => {}));
  if (!saved) return network;

  const timeout = new Promise((resolve) => {
    setTimeout(() => resolve(saved), NETWORK_TIMEOUT_MS);
  });
  const latest = network.then(
    (response) => (response.status >= 500 ? saved : response),
    () => saved,
  );
  return Promise.race([latest, timeout]);
}

self.addEventListener('fetch', (event) => {
  const { request } = event;
  if (request.method !== 'GET' || !request.url.startsWith(self.registration.scope)) return;

  event.respondWith(respond(event));
});
