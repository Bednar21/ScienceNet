"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect } from "react";

import { markNavigation } from "@/lib/navigation";

import { Icon } from "./Icons";
import { LogoMark } from "./Logo";

export function SiteHeader() {
  const path = usePathname();
  const isLibrary = path.startsWith("/biblioteka");
  useEffect(() => {
    markNavigation();
  }, [path]);
  return (
    <header className="site-header">
      <div className="site-header-inner">
        <Link href="/" className="brand" aria-label="ScienceNet — strona główna">
          <LogoMark />
          <span className="brand-name">
            Science<span>Net</span>
          </span>
        </Link>
        <nav aria-label="Główna nawigacja">
          <ul className="nav-list">
            <li>
              <Link href="/" className="nav-link" aria-current={!isLibrary ? "page" : undefined}>
                <Icon name="search" size={16} />
                Wyszukiwarka
              </Link>
            </li>
            <li>
              <Link href="/biblioteka" className="nav-link" aria-current={isLibrary ? "page" : undefined}>
                <Icon name="library" size={16} />
                Moja biblioteka
              </Link>
            </li>
          </ul>
        </nav>
      </div>
    </header>
  );
}
