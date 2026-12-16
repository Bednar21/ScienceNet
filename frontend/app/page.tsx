import { Suspense } from "react";

import { SearchView } from "@/components/SearchView";

export default function HomePage() {
  return (
    <Suspense fallback={<p>Ładowanie wyszukiwarki…</p>}>
      <SearchView />
    </Suspense>
  );
}
