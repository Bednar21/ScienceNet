import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // TEST.cmd buduje do osobnego katalogu, aby nie nadpisać kompilacji działającej aplikacji.
  distDir: process.env.SCIENCENET_DIST_DIR ?? ".next",
  poweredByHeader: false,
  // Obrazy pobieramy wprost z FastAPI zwykłym <img>: brak optymalizatora Next.js,
  // więc nie ma podwójnego pobierania tego samego pliku.
  images: { unoptimized: true },
  // Przy kilku plikach blokad wyżej w drzewie katalogów Next mógłby źle zgadnąć korzeń projektu.
  turbopack: { root: __dirname },
};

export default nextConfig;
