"use client";

import Link from "next/link";

import { formatNasaDate, type ImageOut } from "@/lib/api";
import { rememberSearch } from "@/lib/navigation";

import { useApi } from "./ApiProvider";
import { LazyImage } from "./LazyImage";

/** Karta wyniku: tytuł jest linkiem „rozciągniętym” na całą kartę; przyciski leżą nad nim. */
export function ImageCard({ image }: { image: ImageOut }) {
  const api = useApi();
  const date = formatNasaDate(image.date_created);
  const meta = [date, image.center].filter(Boolean).join(" · ");
  return (
    <article className="card" data-testid="card" data-nasa-id={image.nasa_id} data-image-id={image.id}>
      <LazyImage src={api.url(image.thumb_url)} alt={image.title} testId="thumb" />
      <div className="card-body">
        <h3 className="card-title" title={image.title}>
          <Link
            href={`/zdjecie/${image.id}`}
            className="card-link"
            onClick={() => rememberSearch(window.location.pathname + window.location.search)}
          >
            {image.title}
          </Link>
        </h3>
        {meta && <p className="card-meta">{meta}</p>}
      </div>
      <div className="card-actions">
        <Link href={`/biblioteka/nowy?image=${image.id}`} className="btn btn-small" aria-label={`Zapisz w bibliotece: ${image.title}`}>
          Zapisz w bibliotece
        </Link>
      </div>
    </article>
  );
}
