import { Link, NavLink, Outlet } from "react-router";
import { useLogout } from "../api/auth";
import { ro } from "../i18n/ro";

export function Layout() {
  const logout = useLogout();
  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="topbar__brand">
          <span aria-hidden="true">📖</span> {ro.appName}
        </Link>
        <nav className="topbar__nav" aria-label="Navigare principală">
          <NavLink to="/" end>
            {ro.nav.catalogue}
          </NavLink>
          <NavLink to="/carti/noua">{ro.nav.addBook}</NavLink>
          <button
            type="button"
            className="link-button"
            onClick={() => logout.mutate()}
            disabled={logout.isPending}
          >
            {ro.nav.logout}
          </button>
        </nav>
      </header>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
