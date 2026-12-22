// Pure maths for the scrolling showroom film (no browser APIs, so it can be tested in Node).
export const clamp = (v, a, b) => Math.min(b, Math.max(a, v));

/** Scroll position -> film progress 0..1. `top` is where the stage starts on the page, `total` how far it scrolls. */
export const progressFromScroll = (scrollY, top, total) => (total > 0 ? clamp((scrollY - top) / total, 0, 1) : 0);

/** Which two neighbouring frames to mix, and how much of the second (so slow scrolling glides between frames). */
export function blendFrames(p, count) {
  const f = clamp(p, 0, 1) * (count - 1);
  const a = Math.min(Math.floor(f), count - 1);
  const b = Math.min(a + 1, count - 1);
  return { a, b, t: a === b ? 0 : f - a };
}

/** Frame-rate independent easing toward the target: 60 Hz, 120 Hz and slow phones all feel the same. */
export function smoothTo(cur, target, dt, rate = 8) {
  const next = cur + (target - cur) * (1 - Math.exp(-rate * dt));
  return Math.abs(target - next) < 0.00025 ? target : next;
}

/** The frames worth keeping decoded: more in the direction of travel than behind it. */
export function windowFor(index, direction, count, behind = 4, ahead = 14) {
  const back = direction >= 0 ? behind : ahead, fore = direction >= 0 ? ahead : behind;
  return [Math.max(0, index - back), Math.min(count - 1, index + fore)];
}

/** Index of the chapter shown at progress p, or -1. */
export function activeChapter(p, chapters) {
  return chapters.findIndex((c) => p >= c.from && p <= c.to);
}

/** Scroll position that lands inside a chapter (used by the chapter dots). */
export const chapterScrollTop = (chapter, top, total) => Math.round(top + clamp(chapter.from + 0.012, 0, 1) * total);
