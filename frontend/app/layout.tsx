import type { Metadata, Viewport } from "next";
import { JetBrains_Mono, Plus_Jakarta_Sans } from "next/font/google";
import { connection } from "next/server";
import { Suspense, type ReactNode } from "react";

import { ApiProvider } from "@/components/ApiProvider";
import { CosmicBackground } from "@/components/CosmicBackground";
import { SiteHeader } from "@/components/SiteHeader";

import "./globals.css";

// Fonty pobierane raz podczas kompilacji i serwowane lokalnie przez Next.js (bez żądań do Google w przeglądarce).
const sans = Plus_Jakarta_Sans({ subsets: ["latin", "latin-ext"], variable: "--font-sans", display: "swap" });
const mono = JetBrains_Mono({ subsets: ["latin", "latin-ext"], variable: "--font-mono", display: "swap" });

export const metadata: Metadata = {
  title: { default: "ScienceNet — portal zdjęć naukowych", template: "%s · ScienceNet" },
  description: "Wyszukiwarka zdjęć NASA Image and Video Library z własną biblioteką badawczą.",
};

export const viewport: Viewport = { themeColor: "#05070d", width: "device-width", initialScale: 1 };

export default async function RootLayout({ children }: { children: ReactNode }) {
  // Adres API czytany w czasie działania (nie podczas kompilacji), dzięki czemu
  // START.cmd może zmienić port API bez ponownego budowania frontendu.
  await connection();
  const apiBase = process.env.SCIENCENET_API_BASE ?? "http://127.0.0.1:8000";
  return (
    <html lang="pl" className={`${sans.variable} ${mono.variable}`}>
      <body>
        {/* Dekoracyjne tło kosmiczne (tryb zależy od adresu: start / wyniki / pozostałe widoki). */}
        <Suspense fallback={null}>
          <CosmicBackground />
        </Suspense>
        <a href="#tresc" className="skip-link">
          Przejdź do treści
        </a>
        <ApiProvider base={apiBase}>
          <SiteHeader />
          <main id="tresc" tabIndex={-1}>
            {children}
          </main>
          <footer className="site-footer">
            <div className="site-footer-inner">
              <p>
                Zdjęcia i metadane:{" "}
                <a href="https://images.nasa.gov" target="_blank" rel="noopener noreferrer">NASA Image and Video Library</a>.
                {" "}ScienceNet to lokalny projekt edukacyjny, niepowiązany z NASA. Prawa i podpisy autorów
                pozostają zgodne z opisem źródłowym każdego zdjęcia.
              </p>
              <p className="footer-stack">FastAPI · SQLite · Next.js</p>
            </div>
          </footer>
        </ApiProvider>
      </body>
    </html>
  );
}
