/* 画面ロック。小さな鍵を押すと、鍵のほかはどこを触っても何も起きなくなる。動画や音はそのまま続く。
 * 外すときは、鍵を UNLOCK_MS のあいだ押し続ける（子どもがたまたま触っても外れないように）。
 *
 * 全アプリで同じファイルを使う（正は yk0817/asobo の js/lock.js と css/lock.css）。 */
const UNLOCK_MS = 1500; // css/lock.css の輪の動きと同じ長さ
const TOUCHES = ['pointerdown', 'pointerup', 'pointermove', 'touchstart', 'touchmove', 'touchend', 'click', 'dblclick'];

const root = document.createElement('div');
root.className = 'lock';
root.innerHTML = `
  <div class="lock-cover"></div>
  <button class="lock-key" type="button"><svg viewBox="0 0 24 24" aria-hidden="true">
    <path class="lock-open" d="M7 10V7a5 5 0 0 1 9.6-2"/><path class="lock-shut" d="M7 10V7a5 5 0 0 1 10 0v3"/>
    <rect x="4.5" y="10" width="15" height="11" rx="3"/></svg></button>`;
const key = root.querySelector('.lock-key');

let locked = false;
let holding = null;

function setLocked(next) {
  locked = next;
  root.classList.toggle('is-locked', locked);
  key.setAttribute('aria-label', locked ? '画面ロックを外す（長押し）' : '画面ロック');
}

function release() {
  clearTimeout(holding);
  root.classList.remove('is-holding');
}

key.addEventListener('pointerdown', () => {
  if (!locked) return;
  release();
  root.classList.add('is-holding');
  holding = setTimeout(() => { release(); setLocked(false); }, UNLOCK_MS);
});
for (const type of ['pointerup', 'pointercancel', 'pointerleave']) key.addEventListener(type, release);

// 外した指を離したときの click で、また閉まらないよう、押し始めたときに開いていたかを見る
let wasOpen = false;
key.addEventListener('pointerdown', () => { wasOpen = !locked; });
key.addEventListener('click', () => { if (wasOpen) setLocked(true); });

// 画面全体で指の動きを見ているアプリがあるので、鍵と覆いを触ったことは外へ伝えない
for (const type of TOUCHES) root.addEventListener(type, (event) => event.stopPropagation());
root.addEventListener('contextmenu', (event) => event.preventDefault());

setLocked(false);
document.body.append(root);
