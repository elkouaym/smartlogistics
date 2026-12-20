import { useEffect, useRef, useState } from "react";

type Status = "loading" | "playing" | "paused" | "unsupported";

/**
 * Decorative 3D scene for the sign-in page: a delivery van on an avenue.
 * Loaded lazily; pauses when hidden or off screen; honours prefers-reduced-motion;
 * falls back to a text-only block when WebGL is unavailable.
 */
export function LoginScene() {
  const [wide, setWide] = useState(() => window.matchMedia("(min-width: 900px)").matches);
  useEffect(() => {
    const query = window.matchMedia("(min-width: 900px)");
    const onChange = () => setWide(query.matches);
    query.addEventListener("change", onChange);
    return () => query.removeEventListener("change", onChange);
  }, []);
  return wide ? <LoginSceneCanvas /> : null;
}

function LoginSceneCanvas() {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const wrapRef = useRef<HTMLDivElement>(null);
  const control = useRef<{ toggle: () => void } | null>(null);
  const [status, setStatus] = useState<Status>("loading");

  useEffect(() => {
    const canvas = canvasRef.current;
    const wrap = wrapRef.current;
    if (!canvas || !wrap) return;
    let dead = false;
    let raf = 0;
    let api: import("../scene3d/scene.js").SceneApi | null = null;
    let playing = false;
    let onScreen = true;
    let time = 1.2;
    let last = 0;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)");

    const draw = () => api?.render(time, "hero");
    const loop = () => {
      cancelAnimationFrame(raf);
      if (!api || !playing || !onScreen || document.hidden) return;
      raf = requestAnimationFrame((now) => {
        time += Math.min(0.05, (now - last) / 1000);
        last = now;
        draw();
        loop();
      });
    };
    const setPlaying = (value: boolean) => {
      playing = value;
      setStatus(value ? "playing" : "paused");
      last = performance.now();
      if (value) loop(); else draw();
    };
    const resize = () => {
      if (!api) return;
      const { width, height } = wrap.getBoundingClientRect();
      if (width < 2 || height < 2) return;
      api.renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 1.5));
      api.setSize(width, height);
      draw();
    };

    const observer = new IntersectionObserver(([entry]) => { onScreen = entry.isIntersecting; loop(); });
    const onVisibility = () => loop();

    (async () => {
      try {
        if (!document.createElement("canvas").getContext("webgl2")) throw new Error("webgl2");
        const [{ createScene }, van, parcels] = await Promise.all([
          import("../scene3d/scene.js"),
          Promise.resolve("/models/van/van.gltf"),
          Promise.resolve("/models/parcels/parcels.gltf"),
        ]);
        const created = await createScene(canvas, { vanUrl: van, parcelsUrl: parcels, quality: "low", mode: "map" });
        if (dead) { created.renderer.dispose(); return; }
        api = created;
        canvas.addEventListener("webglcontextlost", (e) => { e.preventDefault(); playing = false; setStatus("unsupported"); });
        resize();
        setPlaying(!reduce.matches);
        observer.observe(wrap);
        window.addEventListener("resize", resize);
        document.addEventListener("visibilitychange", onVisibility);
        control.current = { toggle: () => setPlaying(!playing) };
      } catch {
        if (!dead) setStatus("unsupported");
      }
    })();

    return () => {
      dead = true;
      cancelAnimationFrame(raf);
      observer.disconnect();
      window.removeEventListener("resize", resize);
      document.removeEventListener("visibilitychange", onVisibility);
      if (api) { api.renderer.dispose(); api.renderer.forceContextLoss(); }
    };
  }, []);

  if (status === "unsupported") return null;
  return (
    <div className="login-scene" ref={wrapRef} data-status={status}>
      <canvas
        ref={canvasRef}
        role="img"
        aria-label="Illustration animée : une camionnette SmartLogistics roule sur une avenue à palmiers. Scène de démonstration, sans données réelles."
      />
      {status === "loading" ? <span className="login-scene-state" role="status">Chargement de l'illustration…</span> : null}
      {status !== "loading" ? (
        <button type="button" className="login-scene-pause" onClick={() => control.current?.toggle()} aria-pressed={status === "paused"}>
          {status === "paused" ? "Lancer l'animation" : "Mettre l'animation en pause"}
        </button>
      ) : null}
    </div>
  );
}
