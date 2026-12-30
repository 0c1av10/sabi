"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useState } from "react";
import { api } from "../lib/api";

const links = [
  ["/pedidos", "Pedidos"],
  ["/menu", "Menú"],
  ["/tienda", "Tienda"],
  ["/registro", "Registro"],
  ["/config", "Configuración"],
] as const;

export default function Nav() {
  const path = usePathname();
  const [loggingOut, setLoggingOut] = useState(false);

  async function logout() {
    setLoggingOut(true);
    try {
      await api("/auth/logout", { method: "POST" });
      localStorage.removeItem("sabi_token");
      window.location.replace("/login");
    } catch {
      setLoggingOut(false);
      window.alert("No se pudo cerrar la sesión. Inténtalo de nuevo.");
    }
  }
  const [restaurant, setRestaurant] = useState<{ name: string; logo_url: string; brand_color: string } | null>(null);
  useEffect(() => {
    if (path === "/" || path === "/login" || path.startsWith("/eventos")) return;
    fetch("/api/me", { headers: { "X-Sabi-Token": localStorage.getItem("sabi_token") || "" } })
      .then((r) => r.ok ? r.json() : null)
      .then((data) => data && setRestaurant(data))
      .catch(() => {});
  }, [path]);
  if (path.startsWith("/tienda/") || path.startsWith("/eventos")) return null;
  if (path === "/") return null;

  return (
    <nav className="panel-safe border-b bg-white max-md:sticky max-md:top-0 max-md:z-20 max-md:pt-[env(safe-area-inset-top)]">
      <div className="mx-auto flex max-w-6xl items-center gap-6 p-4">
        <Link href="/" className="flex min-w-0 items-center gap-2 text-lg font-bold text-emerald-700">
          {restaurant?.logo_url && <img src={restaurant.logo_url} alt="" className="h-7 w-7 rounded-lg object-contain" />}
          <span className="truncate">{restaurant?.name || "Sabi"}</span>
        </Link>
        {path !== "/login" && (
          <button className="ml-auto min-h-11 px-3 text-sm text-stone-600 md:hidden"
            disabled={loggingOut} onClick={logout}>
            Salir
          </button>
        )}
        <div className={`ml-auto items-center md:flex md:gap-5 ${path === "/login" ? "hidden" :
          "panel-safe fixed inset-x-0 bottom-0 grid grid-cols-5 border-t bg-white pb-[env(safe-area-inset-bottom)] md:static md:border-0 md:pb-0"}`}>
          {links.map(([href, label]) => (
            <Link key={href} href={href} aria-current={path === href ? "page" : undefined}
              className={`flex min-h-14 items-center justify-center text-xs hover:text-stone-900 md:min-h-0 md:text-sm ${path === href ? "font-medium text-stone-900 max-md:bg-emerald-50 max-md:text-emerald-800" : "text-stone-600"}`}>
              {href === "/config" ? (
                <><span className="md:hidden">Ajustes</span><span className="hidden md:inline">{label}</span></>
              ) : label}
            </Link>
          ))}
        </div>
      </div>
    </nav>
  );
}
