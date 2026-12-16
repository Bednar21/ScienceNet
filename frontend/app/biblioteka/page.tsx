import type { Metadata } from "next";
import { Suspense } from "react";

import { LibraryView } from "@/components/LibraryView";

export const metadata: Metadata = { title: "Moja biblioteka" };

export default function LibraryPage() {
  return (
    <Suspense fallback={<p>Ładowanie biblioteki…</p>}>
      <LibraryView />
    </Suspense>
  );
}
