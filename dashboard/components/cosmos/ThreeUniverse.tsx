"use client";

import { useEffect, useRef } from "react";
import { universeFragment } from "./universeShader";

type UniverseProps = {
  theme: "dark" | "light";
  active: boolean;
  enabled: boolean;
  paused?: boolean;
  focused?: string;
};

const screenVertex = `varying vec2 vUv; void main(){vUv=position.xy*.5+.5;gl_Position=vec4(position.xy,0.,1.);}`;

/** Atmospheric only: the five accessible HTML agents remain the interaction layer. */
export default function ThreeUniverse({ theme, active, enabled, paused = false, focused }: UniverseProps) {
  const host = useRef<HTMLDivElement>(null);
  const redraw = useRef<() => void>(() => {});
  const resume = useRef<() => void>(() => {});
  const state = useRef({ active, enabled, paused, focused });
  useEffect(() => {
    state.current = { active, enabled, paused, focused };
    redraw.current();
    resume.current();
    // Sibling pointer effects may reset portrait transforms after this effect.
    // One final static draw follows those effects without starting an animation loop.
    queueMicrotask(() => redraw.current());
  }, [active, enabled, paused, focused]);

  useEffect(() => {
    if (!host.current) return;
    const element = host.current;
    const light = theme === "light";
    let cancelled = false;
    let dispose = () => {};
    import("three").then(THREE => {
      if (cancelled) return;
      let renderer: InstanceType<typeof THREE.WebGLRenderer>;
      try {
        renderer = new THREE.WebGLRenderer({ alpha: true, antialias: false, powerPreference: "low-power" });
      } catch { element.dataset.renderer = "fallback"; return; }
      let disposed = false, frame = 0;
      const releases: (() => void)[] = [];
      function own<T extends { dispose(): void }>(resource: T): T {
        releases.push(() => resource.dispose());
        return resource;
      }
      function listen(target: EventTarget | null | undefined, name: string, handler: EventListener, options?: AddEventListenerOptions) {
        if (!target) return;
        releases.push(() => target.removeEventListener(name, handler, options?.capture ?? false));
        target.addEventListener(name, handler, options);
      }
      // Register teardown before any setup call can fail, including partial observer setup.
      dispose = () => {
        if (disposed) return;
        disposed = true;
        redraw.current = () => {}; resume.current = () => {};
        cancelAnimationFrame(frame); frame = 0;
        for (const release of [...releases.reverse(), () => renderer.dispose(), () => renderer.forceContextLoss()]) {
          try { release(); } catch { /* Continue releasing the remaining GPU and DOM resources. */ }
        }
        renderer.domElement.remove();
        delete element.dataset.renderer; delete element.dataset.celestialEvent; delete element.dataset.sky;
      };
      const mobile = matchMedia("(max-width: 600px)");
      const reduced = matchMedia("(prefers-reduced-motion: reduce)");
      const coarse = matchMedia("(pointer: coarse)");
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, mobile.matches ? 1.15 : 1.5));
      renderer.setClearColor(0x000000, 0);
      renderer.domElement.setAttribute("aria-hidden", "true");
      element.appendChild(renderer.domElement);
      const app = element.closest(".cosmos-app");
      const scene = new THREE.Scene();
      const camera = new THREE.OrthographicCamera(-1, 1, 1, -1, .1, 10);
      camera.position.z = 1;
      const uniforms = {
        time: { value: 0 }, resolution: { value: new THREE.Vector2(1, 1) },
        center: { value: new THREE.Vector2(-1000, -1000) }, radius: { value: 70 },
        presence: { value: 0 }, attention: { value: 0 }, pointer: { value: new THREE.Vector2() },
        skyMap: { value: null as InstanceType<typeof THREE.Texture> | null },
        skyReady: { value: 0 }, skyAspect: { value: 1.5 }, lightTheme: { value: light ? 1 : 0 },
        pixelRatio: { value: renderer.getPixelRatio() }, focus: { value: 0 },
      };
      const skyGeometry = own(new THREE.PlaneGeometry(2, 2));
      const skyMaterial = own(new THREE.ShaderMaterial({
        depthTest: false, depthWrite: false, uniforms,
        vertexShader: screenVertex, fragmentShader: universeFragment,
      }));
      const sky = new THREE.Mesh(skyGeometry, skyMaterial);
      sky.frustumCulled = false; sky.renderOrder = -10; scene.add(sky);

      let seed = 1987;
      const random = () => { seed = (seed * 1664525 + 1013904223) >>> 0; return seed / 4294967296; };
      const starData: number[] = [];
      for (let i = 0; i < (mobile.matches ? 380 : 1050); i++) {
        starData.push(random(), random(), .35 + random() * .65, random() * Math.PI * 2);
      }
      const starGeometry = own(new THREE.BufferGeometry());
      starGeometry.setAttribute("star", new THREE.Float32BufferAttribute(starData, 4));
      // A position attribute provides the draw count; positions are projected in the shader.
      starGeometry.setAttribute("position", new THREE.Float32BufferAttribute(new Float32Array(starData.length / 4 * 3), 3));
      const starMaterial = own(new THREE.ShaderMaterial({
        transparent: true, depthTest: false, depthWrite: false,
        blending: light ? THREE.NormalBlending : THREE.AdditiveBlending, uniforms,
        vertexShader: `attribute vec4 star; uniform float time; uniform float pixelRatio;
          uniform vec2 pointer; varying float intensity; varying vec2 screenUv;
          void main(){vec2 p=star.xy+pointer*star.z*.024;
            p+=vec2(sin(time*.025+star.w),cos(time*.018+star.w))*.0015*star.z;
            screenUv=p;gl_Position=vec4(p*2.-1.,0.,1.);
            gl_PointSize=(.8+star.z*2.5)*pixelRatio;
            intensity=.4+.35*pow(.5+.5*sin(time*.36+star.w),3.);}`,
        fragmentShader: `varying float intensity; varying vec2 screenUv;
          uniform vec2 center; uniform vec2 resolution; uniform float radius;
          uniform float presence; uniform float lightTheme;
          void main(){float d=length(gl_PointCoord-.5);
            float core=exp(-d*d*28.);float glow=exp(-d*d*8.)*.16;
            float shadow=smoothstep(radius*.9,radius*.96,length(screenUv*resolution-center));
            gl_FragColor=vec4(mix(vec3(.66,.78,1.),vec3(.29,.24,.51),lightTheme),
              (core+glow)*intensity*mix(.68,.28,lightTheme)*mix(1.,shadow,presence));}`,
      }));
      const stars = new THREE.Points(starGeometry, starMaterial);
      stars.frustumCulled = false; stars.renderOrder = 1; scene.add(stars);

      const orbitData: number[] = [];
      for (let i = 0; i < (mobile.matches ? 250 : 680); i++) {
        orbitData.push(random() * Math.PI * 2, 2.5 + random() * 5.3, random(), .65 + random() * 1.9);
      }
      const dustGeometry = own(new THREE.BufferGeometry());
      dustGeometry.setAttribute("orbit", new THREE.Float32BufferAttribute(orbitData, 4));
      dustGeometry.setAttribute("position", new THREE.Float32BufferAttribute(new Float32Array(orbitData.length / 4 * 3), 3));
      const dustMaterial = own(new THREE.ShaderMaterial({
        transparent: true, depthTest: false, depthWrite: false,
        blending: light ? THREE.NormalBlending : THREE.AdditiveBlending, uniforms,
        vertexShader: `attribute vec4 orbit; uniform float time; uniform vec2 center;
          uniform vec2 resolution; uniform vec2 pointer; uniform float radius;
          uniform float pixelRatio; uniform float focus; varying float intensity;
          void main(){float angle=orbit.x+time*(.025+.065/orbit.y);
            float r=orbit.y+sin(angle*3.+orbit.z*6.28)*.15;
            vec2 p=vec2(cos(angle)*r,sin(angle)*r*(.27+orbit.z*.12));
            p=mat2(.978,.208,-.208,.978)*p;
            vec2 screen=center+p*radius+pointer*orbit.z*7.;
            gl_Position=vec4(screen/resolution*2.-1.,0.,1.);
            gl_PointSize=orbit.w*pixelRatio;
            intensity=(.035+orbit.z*.105)*(1.+focus*.65)*(.65+.35*sin(angle+orbit.z*6.28));}`,
        fragmentShader: `varying float intensity; uniform float presence; uniform float lightTheme;
          void main(){float d=length(gl_PointCoord-.5);float soft=exp(-d*d*17.);
            gl_FragColor=vec4(mix(vec3(.60,.56,1.),vec3(.39,.29,.58),lightTheme),
              soft*intensity*presence*mix(1.,.55,lightTheme));}`,
      }));
      const dust = new THREE.Points(dustGeometry, dustMaterial);
      dust.frustumCulled = false; dust.renderOrder = 2; scene.add(dust);

      // A distant comet has a soft coma and fading dust tail, rather than a solid toy mesh.
      const cometGeometry = own(new THREE.PlaneGeometry(2, 2));
      const cometMaterial = own(new THREE.ShaderMaterial({
        transparent: true, depthTest: false, depthWrite: false,
        blending: light ? THREE.NormalBlending : THREE.AdditiveBlending,
        uniforms: { resolution: uniforms.resolution, lightTheme: uniforms.lightTheme,
          head: { value: new THREE.Vector2() }, opacity: { value: 0 } },
        vertexShader: screenVertex,
        fragmentShader: `varying vec2 vUv; uniform vec2 resolution; uniform vec2 head;
          uniform float opacity; uniform float lightTheme;
          void main(){vec2 p=(vUv-head)*resolution;
            vec2 direction=normalize(vec2(1.,-.29));
            float along=dot(p,direction),across=dot(p,vec2(-direction.y,direction.x));
            float tailLength=min(resolution.x*.16,210.);
            float trail=exp(-pow(across/(1.4+max(0.,-along)*.012),2.))
              *exp(min(along,0.)/max(tailLength*.38,1.))
              *(1.-smoothstep(-2.,5.,along))*smoothstep(-tailLength,-tailLength*.82,along);
            float coma=exp(-dot(p,p)/21.)+exp(-dot(p,p)/3.)*.8;
            gl_FragColor=vec4(mix(vec3(.71,.88,1.),vec3(.35,.32,.60),lightTheme),
              clamp(trail*.42+coma*.7,0.,1.)*opacity*mix(1.,.55,lightTheme));}`,
      }));
      const comet = new THREE.Mesh(cometGeometry, cometMaterial);
      comet.frustumCulled = false; comet.renderOrder = 3; comet.visible = false; scene.add(comet);

      let last = 0, lastRender = 0, time = 0, visible = true, lost = false;
      let targetX = 0, targetY = 0;
      let cometStart = 28 + random() * 16;
      let stageResize: ResizeObserver | null = null;
      let observedStage: Element | null = null;
      const render = () => {
        if (cancelled || disposed || lost) return;
        const viewport = element.getBoundingClientRect();
        const stage = app?.querySelector('.universe-stage') ?? null;
        if (stage !== observedStage) {
          if (observedStage) stageResize?.unobserve(observedStage);
          observedStage = stage;
          if (stage) stageResize?.observe(stage);
        }
        const anchor = stage?.querySelector('.agent-gekko .black-hole');
        const rect = anchor?.getBoundingClientRect();
        uniforms.presence.value = state.current.active && rect && rect.bottom > viewport.top && rect.top < viewport.bottom ? 1 : 0;
        if (rect) {
          uniforms.center.value.set(rect.left - viewport.left + rect.width / 2, viewport.bottom - rect.top - rect.height / 2);
          uniforms.radius.value = rect.width * .25;
        }
        const attention = app?.querySelector('.agent-gekko:is(:hover,:focus-visible)') || state.current.focused === "gekko" ? 1 : 0;
        const focusedAgent = state.current.focused || app?.querySelector('.celestial-agent:is(:hover,:focus-visible)');
        const still = !state.current.enabled || reduced.matches || state.current.paused;
        uniforms.attention.value += (attention - uniforms.attention.value) * (still ? 1 : .09);
        uniforms.focus.value += ((focusedAgent ? 1 : 0) - uniforms.focus.value) * (still ? 1 : .08);
        uniforms.pointer.value.x += (targetX - uniforms.pointer.value.x) * (still ? 1 : .06);
        uniforms.pointer.value.y += (targetY - uniforms.pointer.value.y) * (still ? 1 : .06);
        try {
          renderer.render(scene, camera);
          if (lost) { dispose(); element.dataset.renderer = "fallback"; }
          else element.dataset.renderer = "three";
        } catch {
          lost = true; dispose(); element.dataset.renderer = "fallback";
        }
      };
      redraw.current = render;
      renderer.debug.onShaderError = () => {
        lost = true; cancelAnimationFrame(frame); frame = 0;
        element.dataset.renderer = "fallback"; renderer.domElement.style.opacity = "0";
      };
      own(new THREE.TextureLoader().load(light ? '/art/orbital-sky-light.webp' : '/art/orbital-sky-dark.webp', texture => {
        if (cancelled || disposed) { texture.dispose(); return; }
        uniforms.skyMap.value = texture;
        uniforms.skyAspect.value = texture.image.width / texture.image.height;
        uniforms.skyReady.value = 1; element.dataset.sky = "ready";
        render();
      }, undefined, () => { /* The HTML photograph and procedural atmosphere remain available. */ }));

      const animate = (now: number) => {
        frame = 0;
        if (cancelled || disposed || lost || !visible || document.hidden || reduced.matches || !state.current.enabled || state.current.paused) return;
        frame = requestAnimationFrame(animate);
        if (lastRender && now - lastRender < (mobile.matches ? 1000 / 24 : 1000 / 36)) return;
        const delta = last ? Math.min((now - last) / 1000, .08) : 0;
        last = now; lastRender = now; time += delta;
        uniforms.time.value = time;
        comet.visible = state.current.active && time >= cometStart && time < cometStart + 3.4;
        if (comet.visible) {
          const p = (time - cometStart) / 3.4;
          cometMaterial.uniforms.head.value.set(-.15 + p * 1.3, .91 - p * .26);
          cometMaterial.uniforms.opacity.value = Math.sin(p * Math.PI) * .52;
          element.dataset.celestialEvent = "comet";
        } else {
          delete element.dataset.celestialEvent;
          if (time >= cometStart + 3.4) cometStart = time + 48 + random() * 35;
        }
        render();
      };
      const restart = () => {
        cancelAnimationFrame(frame); frame = 0; last = 0; lastRender = 0;
        if (cancelled || disposed || lost || document.hidden || !visible) return;
        if (reduced.matches || !state.current.enabled) {
          targetX = 0; targetY = 0; uniforms.pointer.value.set(0, 0);
          comet.visible = false; delete element.dataset.celestialEvent;
        }
        render();
        if (!disposed && !lost && !reduced.matches && state.current.enabled && !state.current.paused) frame = requestAnimationFrame(animate);
      };
      resume.current = restart;
      const resize = new ResizeObserver(() => {
        const { width, height } = element.getBoundingClientRect();
        if (!width || !height || lost || cancelled || disposed) return;
        const ratio = Math.min(window.devicePixelRatio || 1, mobile.matches ? 1.15 : 1.5);
        renderer.setPixelRatio(ratio); uniforms.pixelRatio.value = ratio;
        uniforms.resolution.value.set(width, height);
        renderer.setSize(width, height); render();
      });
      releases.push(() => resize.disconnect());
      resize.observe(element);
      stageResize = resize;
      const observer = new IntersectionObserver(([entry]) => { visible = entry.isIntersecting; restart(); });
      releases.push(() => observer.disconnect());
      observer.observe(element);
      const move = (event: Event) => {
        if (!state.current.enabled || reduced.matches || coarse.matches || state.current.paused) return;
        const e = event as PointerEvent, rect = element.getBoundingClientRect();
        if (e.pointerType === "touch" || !rect.width || !rect.height) return;
        targetX = ((e.clientX - rect.left) / rect.width - .5) * .8;
        targetY = -((e.clientY - rect.top) / rect.height - .5) * .8;
      };
      const leave = () => { targetX = 0; targetY = 0; };
      // Anchor alignment must follow navigation, viewport changes and scrolling in still mode.
      const scroll = () => { if ((!state.current.enabled || reduced.matches || state.current.paused) && !document.hidden) render(); };
      const contextLost = (event: Event) => {
        event.preventDefault(); lost = true; cancelAnimationFrame(frame); frame = 0;
        element.dataset.renderer = "fallback"; renderer.domElement.style.opacity = "0";
      };
      const contextRestored = () => {
        lost = false; renderer.domElement.style.opacity = "1"; restart();
      };
      listen(app, "pointermove", move, { passive: true });
      listen(app, "pointerleave", leave);
      listen(document, "visibilitychange", restart);
      listen(window, "scroll", scroll, { passive: true, capture: true });
      listen(reduced, "change", restart);
      listen(renderer.domElement, "webglcontextlost", contextLost);
      listen(renderer.domElement, "webglcontextrestored", contextRestored);
      restart();
    }).catch(() => { dispose(); if (!cancelled) element.dataset.renderer = "fallback"; });
    return () => { cancelled = true; dispose(); };
  }, [theme]);
  return <div ref={host} className="three-universe cosmic-weather" aria-hidden="true" />;
}
