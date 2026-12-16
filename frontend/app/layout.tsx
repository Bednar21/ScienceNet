import type { Metadata, Viewport } from "next";
import { connection } from "next/server";
import type { ReactNode } from "react";

import { ApiProvider } from "@/components/ApiProvider";
import { SiteHeader } from "@/components/SiteHeader";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "ScienceNet — portal zdjęć naukowych", template: "%s · ScienceNet" },
  description: "Wyszukiwarka zdjęć NASA Image and Video Library z własną biblioteką badawczą.",
};

export const viewport: Viewport = { themeColor: "#0b1020", width: "device-width", initialScale: 1 };

export default async function RootLayout({ children }: { children: ReactNode }) {
  // Adres API czytany w czasie działania (nie podczas kompilacji), dzięki czemu
  // START.cmd może zmienić port API bez ponownego budowania frontendu.
  await connection();
  const apiBase = process.env.SCIENCENET_API_BASE ?? "http://127.0.0.1:8000";
  return (
    <html lang="pl">
      <body>
        <a href="#tresc" className="skip-link">
          Przejdź do treści
        </a>
        <ApiProvider base={apiBase}>
          <SiteHeader />
          <main id="tresc" tabIndex={-1}>
            {children}
          </main>
          <footer className="site-footer">
            <p>
              Zdjęcia i metadane: <a href="https://images.nasa.gov" target="_blank" rel="noopener noreferrer">NASA Image and Video Library</a>.
              {" "}ScienceNet to lokalny projekt edukacyjny, niepowiązany z NASA. Prawa i podpisy autorów
              pozostają zgodne z opisem źródłowym każdego zdjęcia.
            </p>
          </footer>
        </ApiProvider>
      </body>
    </html>
  );
}
