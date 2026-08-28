/* P 系列模板逐帧驱动（--compose 视频模式用）：window.PA 提供与各模板 CSS 动画等效的 JS 计算。
   - 预览模式仍用模板内 CSS 动画（animation-delay 一次性播放）；
   - 视频模式 render_frames 逐帧调用模板的 window.__setTime(rt)，JS 按 dt=rt-S.at 与各元素 rel delay
     计算 opacity/transform（dt 与 CSS animation-delay 共用同一套 rel 时刻，两模式视觉一致）。
   - 用法：PA.pop(el, dt, delay, dur, opt) 等；dt=相对屏开始的时间，delay=相对屏的 rel 时刻。 */
(function () {
  var clamp = function (x, a, b) { return Math.max(a, Math.min(b, x)); };
  var ease = function (t) { return t < .5 ? 4 * t * t * t : 1 - Math.pow(-2 * t + 2, 3) / 2; };

  /* E202 上移淡入弹出：from translateY(fromY) scale(fromScale) → 原位。 */
  function pop(el, dt, delay, dur, opt) {
    if (!el) return;
    opt = opt || {};
    var fromY = opt.fromY === undefined ? 40 : opt.fromY;
    var fromS = opt.fromScale === undefined ? .96 : opt.fromScale;
    var rot = opt.rot || 0;
    var p = clamp((dt - delay) / dur, 0, 1), e = ease(p);
    if (p <= 0) {
      el.style.opacity = 0;
      el.style.transform = 'translateY(' + fromY + 'px) scale(' + fromS + ') rotate(' + rot + 'deg)';
      return;
    }
    el.style.opacity = e;
    el.style.transform = 'translateY(' + (fromY * (1 - e)).toFixed(2) + 'px) scale(' +
      (fromS + (1 - fromS) * e).toFixed(3) + ') rotate(' + rot + 'deg)';
  }

  /* E205 弹跳落地：from translateY(-70px) scale(.92) → 原位，带回弹。 */
  function drop(el, dt, delay, dur) {
    if (!el) return;
    var p = clamp((dt - delay) / dur, 0, 1);
    if (p <= 0) {
      el.style.opacity = 0;
      el.style.transform = 'translateY(-70px) scale(.92)';
      return;
    }
    var o = 1, y = 0, s = 1;
    if (p < .55) { o = p / .55; y = -70 + 80 * (p / .55); s = .92 + .11 * (p / .55); }
    else if (p < .78) { y = 10 - 15 * (p - .55) / .23; s = 1.03 - .03 * (p - .55) / .23; }
    else { y = -5 + 5 * (p - .78) / .22; }
    el.style.opacity = o;
    el.style.transform = 'translateY(' + y.toFixed(2) + 'px) scale(' + s.toFixed(3) + ')';
  }

  /* E104 椭圆描边 draw：stroke-dashoffset total → 0。 */
  function draw(el, dt, delay, dur, total) {
    if (!el) return;
    var p = clamp((dt - delay) / dur, 0, 1), e = ease(p);
    el.style.strokeDashoffset = total * (1 - e);
  }

  /* E307 印章：scale 弹跳 + 旋转，前 60% 淡入。 */
  function stamp(el, dt, delay, dur) {
    if (!el) return;
    var p = clamp((dt - delay) / dur, 0, 1);
    if (p <= 0) {
      el.style.opacity = 0;
      el.style.transform = 'scale(1.7) rotate(3deg)';
      return;
    }
    var o, s, r;
    if (p < .6) { o = ease(p / .6); s = 1.7 - .78 * (p / .6); r = 3 - 12 * (p / .6); }
    else { o = 1; s = .92 + .08 * (p - .6) / .4; r = -9 + (p - .6) / .4; }
    el.style.opacity = o;
    el.style.transform = 'scale(' + s.toFixed(3) + ') rotate(' + r.toFixed(1) + 'deg)';
  }

  /* E207 放大进入：scale fromS(.4) → 1 弹出，淡入（V2 钩子/头像/品牌句用）。 */
  function zoom(el, dt, delay, dur, opt) {
    if (!el) return;
    opt = opt || {};
    var fromS = opt.fromScale === undefined ? .4 : opt.fromScale;
    var rot = opt.rot || 0;
    var p = clamp((dt - delay) / dur, 0, 1), e = ease(p);
    if (p <= 0) {
      el.style.opacity = 0;
      el.style.transform = 'scale(' + fromS + ') rotate(' + rot + 'deg)';
      return;
    }
    el.style.opacity = e;
    el.style.transform = 'scale(' + (fromS + (1 - fromS) * e).toFixed(3) + ') rotate(' + rot + 'deg)';
  }

  /* E208 滑入：translateX fromX → 0 水平滑入（V2 人物屏整体从右滑入）。 */
  function slide(el, dt, delay, dur, opt) {
    if (!el) return;
    opt = opt || {};
    var fromX = opt.fromX === undefined ? 140 : opt.fromX;
    var p = clamp((dt - delay) / dur, 0, 1), e = ease(p);
    if (p <= 0) {
      el.style.opacity = 0;
      el.style.transform = 'translateX(' + fromX + 'px)';
      return;
    }
    el.style.opacity = e;
    el.style.transform = 'translateX(' + (fromX * (1 - e)).toFixed(2) + 'px)';
  }

  window.PA = { clamp: clamp, ease: ease, pop: pop, drop: drop, draw: draw, stamp: stamp, zoom: zoom, slide: slide };
})();
