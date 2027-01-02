/* 画面ロック。小さな鍵を押すと、外に出るためのもの（data-lock を付けた、家のボタンや「おうちの人へ」など）が消える。
 * 遊びはそのまま続けられる。外すときは、鍵を UNLOCK_MS のあいだ押し続ける（子どもがたまたま触っても外れないように）。
 *
 * 全アプリで同じファイルを使う（正は yk0817/asobo の js/lock.js と css/lock.css）。 */
const UNLOCK_MS = 1500; // css/lock.css の輪の動きと同じ長さ
const TOUCHES = ['pointerdown', 'pointerup', 'pointermove', 'touchstart', 'touchmove', 'touchend', 'click', 'dblclick'];
const REMEMBER = `lock:${location.pathname}`; // 中の別のページ（絵本の1冊）へ行って戻っても、閉まったままにする

const key = document.createElement('button');
key.type = 'button';
key.className = 'lock-key';
key.innerHTML = `<svg viewBox="0 0 24 24" aria-hidden="true">
  <path class="lock-open" d="M7 10V7a5 5 0 0 1 9.6-2"/><path class="lock-shut" d="M7 10V7a5 5 0 0 1 10 0v3"/>
  <rect x="4.5" y="10" width="15" height="11" rx="3"/></svg>`;

let locked = false;
let holding = null;

function setLocked(next) {
  locked = next;
  sessionStorage.setItem(REMEMBER, locked ? '1' : '');
  key.classList.toggle('is-locked', locked);
  key.setAttribute('aria-label', locked ? '画面ロックを外す（長押し）' : '画面ロック');
  document.querySelectorAll('[data-lock]').forEach((way) => { way.inert = locked; });
}

function release() {
  clearTimeout(holding);
  key.classList.remove('is-holding');
}

key.addEventListener('pointerdown', () => {
  if (!locked) return;
  release();
  key.classList.add('is-holding');
  holding = setTimeout(() => { release(); setLocked(false); }, UNLOCK_MS);
});
for (const type of ['pointerup', 'pointercancel', 'pointerleave']) key.addEventListener(type, release);

// 外した指を離したときの click で、また閉まらないよう、押し始めたときに開いていたかを見る
let wasOpen = false;
key.addEventListener('pointerdown', () => { wasOpen = !locked; });
key.addEventListener('click', () => { if (wasOpen) setLocked(true); });

// 画面全体で指の動きを見ているアプリがあるので、鍵を触ったことは外へ伝えない
for (const type of TOUCHES) key.addEventListener(type, (event) => event.stopPropagation());
key.addEventListener('contextmenu', (event) => event.preventDefault());

setLocked(sessionStorage.getItem(REMEMBER) === '1');
document.body.append(key);
