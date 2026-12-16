import Link from "next/link";

export default function NotFound() {
  return (
    <div className="notice notice-empty notice-404">
      <p className="kicker">Błąd 404</p>
      <h1>Nie znaleziono strony</h1>
      <p>Ten adres nie istnieje w ScienceNet.</p>
      <Link href="/" className="btn btn-primary">Przejdź do wyszukiwarki</Link>
    </div>
  );
}
