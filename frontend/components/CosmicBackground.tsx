"use client";

import { usePathname, useSearchParams } from "next/navigation";
import { useEffect, useRef } from "react";

import { CosmosScene, NEBULAE, createNebulaTexture, type CosmosMode } from "@/lib/cosmos";

/**
 * Dekoracyjne, animowane tło „Cinematic Deep Space”.
 * Tryb wynika wyłącznie z bieżącego adresu (ten sam parametr `q`, którego używa wyszukiwarka):
 *  - hero    — strona startowa bez zapytania: pełna scena,
 *  - results — wyniki wyszukiwania: przyciemnione tło, mgławice zatrzymane, gwiazdy wolniejsze,
 *  - subtle  — pozostałe widoki (biblioteka, szczegóły): wersja najbardziej stonowana.
 * Komponent nie przechwytuje zdarzeń, jest ukryty przed czytnikami ekranu i nie aktualizuje
 * stanu Reacta w pętli animacji.
 */
export function CosmicBackground() {
  const pathname = usePathname();
  const searchParams = useSearchParams();
  const mode: CosmosMode = pathname === "/" ? ((searchParams.get("q") ?? "").trim() ? "results" : "hero") : "subtle";

  const rootRef = useRef<HTMLDivElement>(null);
  const starsRef = useRef<HTMLCanvasElement>(null);
  const nebulaRef = useRef<HTMLCanvasElement>(null);
  const nebulaLayerRef = useRef<HTMLDivElement>(null);
  const sceneRef = useRef<CosmosScene | null>(null);

  useEffect(() => {
    const root = rootRef.current;
    const stars = starsRef.current;
    const nebula = nebulaRef.current;
    const nebulaLayer = nebulaLayerRef.current;
    if (!root || !stars || !nebula || !nebulaLayer) return;

    const small = window.matchMedia("(max-width: 640px)").matches;
    const coarse = window.matchMedia("(pointer: coarse)").matches;
    const reducedQuery = window.matchMedia("(prefers-reduced-motion: reduce)");

    const scene = new CosmosScene(stars, nebula, { lowPower: small || coarse, parallax: !small && !coarse, small });
    sceneRef.current = scene;
    scene.onParallax = (x, y) => {
      nebulaLayer.style.transform = `translate3d(${x.toFixed(2)}px, ${y.toFixed(2)}px, 0)`;
    };
    scene.onQuality = (level) => {
      root.dataset.quality = String(level);
    };
    scene.setReducedMotion(reducedQuery.matches);
    scene.resize(window.innerWidth, window.innerHeight);
    if (!document.hidden) scene.start();

    // Tekstury mgławic liczone w czasie bezczynności przeglądarki, po jednej warstwie — bez blokowania wpisywania.
    let cancelled = false;
    let idleHandle = 0;
    const hasIdle = typeof window.requestIdleCallback === "function";
    const schedule = (cb: () => void) => {
      idleHandle = hasIdle ? window.requestIdleCallback(cb, { timeout: 1500 }) : window.setTimeout(cb, 60);
    };
    let index = 0;
    const renderNext = () => {
      if (cancelled) return;
      const spec = NEBULAE[index];
      if (!spec) return;
      const texture = createNebulaTexture(spec, small ? 0.6 : 1);
      if (texture) scene.addNebula(spec.id, texture);
      nebula.dataset.ready = "1";
      index += 1;
      schedule(renderNext);
    };
    schedule(renderNext);

    let resizeTimer = 0;
    const onResize = () => {
      window.clearTimeout(resizeTimer);
      resizeTimer = window.setTimeout(() => scene.resize(window.innerWidth, window.innerHeight), 150);
    };
    const onPointer = (e: PointerEvent) => {
      if (e.pointerType !== "mouse") return;
      scene.setPointer((e.clientX / window.innerWidth) * 2 - 1, (e.clientY / window.innerHeight) * 2 - 1);
    };
    const onLeave = () => scene.setPointer(0, 0);
    // Pierwszeństwo dla użytkownika: na czas pisania, przewijania i klikania tło zatrzymuje się na chwilę.
    const HOLD_MS = 700;
    const INTERACTIONS = ["keydown", "wheel", "touchmove", "pointerdown", "scroll"] as const;
    const onInteract = () => scene.hold(HOLD_MS);
    const onVisibility = () => (document.hidden ? scene.stop() : scene.start());
    const onReduced = (e: MediaQueryListEvent) => {
      scene.setReducedMotion(e.matches);
      if (!e.matches && !document.hidden) scene.start();
    };

    window.addEventListener("resize", onResize, { passive: true });
    window.addEventListener("pointermove", onPointer, { passive: true });
    for (const type of INTERACTIONS) window.addEventListener(type, onInteract, { passive: true, capture: true });
    document.documentElement.addEventListener("mouseleave", onLeave);
    document.addEventListener("visibilitychange", onVisibility);
    reducedQuery.addEventListener("change", onReduced);

    return () => {
      cancelled = true;
      if (hasIdle) window.cancelIdleCallback(idleHandle);
      else window.clearTimeout(idleHandle);
      window.clearTimeout(resizeTimer);
      window.removeEventListener("resize", onResize);
      window.removeEventListener("pointermove", onPointer);
      for (const type of INTERACTIONS) window.removeEventListener(type, onInteract, { capture: true });
      document.documentElement.removeEventListener("mouseleave", onLeave);
      document.removeEventListener("visibilitychange", onVisibility);
      reducedQuery.removeEventListener("change", onReduced);
      scene.destroy();
      sceneRef.current = null;
    };
  }, []);

  useEffect(() => {
    sceneRef.current?.setMode(mode);
  }, [mode]);

  return (
    <div className="cosmos" data-mode={mode} aria-hidden="true" ref={rootRef}>
      <div className="cosmos-nebulae" ref={nebulaLayerRef}>
        <canvas className="cosmos-nebula-canvas" ref={nebulaRef} />
      </div>
      <canvas className="cosmos-stars" ref={starsRef} />
      <div className="cosmos-grid" />
      <div className="cosmos-veil" />
    </div>
  );
}
