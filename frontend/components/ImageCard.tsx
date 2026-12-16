"use client";

import Link from "next/link";

import { formatNasaDate, type ImageOut } from "@/lib/api";
import { rememberSearch } from "@/lib/navigation";

import { useApi } from "./ApiProvider";
import { Icon } from "./Icons";
import { LazyImage } from "./LazyImage";

/** Karta wyniku: tytuł jest linkiem „rozciągniętym” na całą kartę; przyciski leżą nad nim. */
export function ImageCard({ image }: { image: ImageOut }) {
  const api = useApi();
  const date = formatNasaDate(image.date_created);
  return (
    <article className="card" data-testid="card" data-nasa-id={image.nasa_id} data-image-id={image.id}>
      <div className="card-media">
        <LazyImage src={api.url(image.thumb_url)} alt={image.title} testId="thumb" />
        {image.center && <span className="card-center">{image.center}</span>}
      </div>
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
        <p className="card-meta">
          {date && <span>{date}</span>}
          <span className="card-id">{image.nasa_id}</span>
        </p>
      </div>
      <div className="card-actions">
        <Link href={`/biblioteka/nowy?image=${image.id}`} className="btn btn-glass btn-small btn-block" aria-label={`Zapisz w bibliotece: ${image.title}`}>
          <Icon name="bookmark" size={16} />
          Zapisz w bibliotece
        </Link>
      </div>
    </article>
  );
}
