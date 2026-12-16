import type { Metadata } from "next";
import { Suspense } from "react";

import { NewEntryView } from "@/components/NewEntryView";

export const metadata: Metadata = { title: "Nowy wpis" };

export default function NewEntryPage() {
  return (
    <Suspense fallback={<p>Ładowanie formularza…</p>}>
      <NewEntryView />
    </Suspense>
  );
}
