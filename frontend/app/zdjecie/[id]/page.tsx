import { notFound } from "next/navigation";

import { ImageDetail } from "@/components/ImageDetail";

export default async function ImagePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  const n = Number(id);
  if (!Number.isInteger(n) || n < 1) notFound();
  return <ImageDetail id={n} />;
}
