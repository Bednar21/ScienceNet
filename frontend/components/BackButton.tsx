"use client";

import { useRouter } from "next/navigation";

import { canGoBackInApp, lastSearch } from "@/lib/navigation";

/** Wstecz w historii SPA; przy bezpośrednim otwarciu adresu — przejście do listy. */
export function BackButton({ fallback, label }: { fallback: string; label: string }) {
  const router = useRouter();
  return (
    <button
      type="button"
      className="btn btn-ghost btn-small btn-back"
      onClick={() => {
        if (canGoBackInApp()) router.back();
        else router.push(fallback === "/" ? (lastSearch() ?? "/") : fallback);
      }}
    >
      ← {label}
    </button>
  );
}
