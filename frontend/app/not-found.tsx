import Link from "next/link";

export default function NotFound() {
  return (
    <div className="notice notice-empty">
      <h1>Nie znaleziono strony</h1>
      <p>Ten adres nie istnieje w ScienceNet.</p>
      <Link href="/" className="btn">Przejdź do wyszukiwarki</Link>
    </div>
  );
}
