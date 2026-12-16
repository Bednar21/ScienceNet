import { notFound } from "next/navigation";

import { EntryView } from "@/components/EntryView";

export default async function EntryPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const n = Number(id);
  if (!Number.isInteger(n) || n < 1) notFound();
  return <EntryView id={n} />;
}
