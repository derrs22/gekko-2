"use client";

import { useEffect, useRef } from "react";

/** Pointer movement updates CSS only; the control hit targets stay stationary. */
export function useSceneMotion(enabled: boolean) {
  const ref = useRef<HTMLElement>(null);
  useEffect(() => {
    const scene = ref.current;
    if (!scene) return;
    const media = matchMedia("(prefers-reduced-motion: reduce), (pointer: coarse)");
    let frame = 0;
    let x = 0;
    let y = 0;
    const reset = () => {
      cancelAnimationFrame(frame);
      frame = 0;
      scene.style.setProperty("--scene-x", "0px");
      scene.style.setProperty("--scene-y", "0px");
      scene.style.setProperty("--pointer-light", "0");
    };
    const paint = () => {
      frame = 0;
      scene.style.setProperty("--scene-x", `${(x - .5) * -10}px`);
      scene.style.setProperty("--scene-y", `${(y - .5) * -8}px`);
      scene.style.setProperty("--pointer-x", `${x * 100}%`);
      scene.style.setProperty("--pointer-y", `${y * 100}%`);
      scene.style.setProperty("--pointer-light", "1");
    };
    const move = (event: PointerEvent) => {
      if (!enabled || media.matches || event.pointerType === "touch") return;
      const rect = scene.getBoundingClientRect();
      x = Math.max(0, Math.min(1, (event.clientX - rect.left) / rect.width));
      y = Math.max(0, Math.min(1, (event.clientY - rect.top) / rect.height));
      if (!frame) frame = requestAnimationFrame(paint);
    };
    reset();
    scene.addEventListener("pointermove", move, { passive: true });
    scene.addEventListener("pointerleave", reset);
    media.addEventListener("change", reset);
    return () => {
      reset();
      scene.removeEventListener("pointermove", move);
      scene.removeEventListener("pointerleave", reset);
      media.removeEventListener("change", reset);
    };
  }, [enabled]);
  return ref;
}

export function SceneMotion({ orbital = false }: { orbital?: boolean }) {
  const paths = orbital
    ? ["M456 156C550 285 642 115 768 260", "M1032 140C890 90 870 285 768 260", "M432 402C550 470 600 330 768 260", "M1032 402C860 300 915 415 768 260"]
    : ["M270 142C420 295 447 95 600 223", "M930 142C800 80 770 280 600 223", "M266 361C445 421 455 270 600 223", "M931 361C788 283 771 380 600 223"];
  const mobilePaths = ["M276 99C375 165 405 188 600 260", "M924 99C785 160 740 190 600 260", "M276 420C405 345 480 365 600 260", "M924 420C780 325 735 325 600 260"];
  return <div className="scene-motion" aria-hidden="true">
    <div className="scene-nebula" />
    <div className="scene-pointer-light" />
    <svg className="scene-flows" viewBox="0 0 1200 520" preserveAspectRatio="none" fill="none">
      <defs>
        <linearGradient id="infall-color"><stop stopColor="#8fafff" stopOpacity="0"/><stop offset=".25" stopColor="#90a8ff"/><stop offset=".7" stopColor="#b6a1fa"/><stop offset="1" stopColor="#ffe2ba"/></linearGradient>
        <mask id="infall-shadow"><rect width="1200" height="520" fill="white"/><ellipse className="flow-core-shadow" cx="600" cy="223" rx="69" ry="82" fill="black"/></mask>
      </defs>
      {[paths, ...(orbital ? [mobilePaths] : [])].map((set, index) => <g key={index} className={orbital ? index === 0 ? "flows-desktop" : "flows-mobile" : undefined}>{set.map((d,i)=><g key={i} mask="url(#infall-shadow)" className={`infall infall-${["hawk","owl","beaver","octopus"][i]}`}>
        {Array.from({length:5},(_,j)=><path key={j} className="flow-filament" d={d} transform={`translate(0 ${j*3-6})`} opacity={.2+(j%3)*.15}/>)}
        <path className="flow-filament filament-wide" d={d}/>
        <path className="flow-signal" d={d}/>
      </g>)}</g>)}
    </svg>
  </div>;
}
