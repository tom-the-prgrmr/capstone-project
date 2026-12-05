import { NavLink, Outlet } from 'react-router'
import { routes } from '../../routes'
import { ShieldIcon } from '../ui/icons'

export default function AppLayout() {
  return (
    <div className="mx-auto max-w-5xl px-4 pb-16">
      <a className="skip-link" href="#content">
        Bỏ qua điều hướng
      </a>
      <header className="glass sticky top-3 z-10 mt-3 flex flex-wrap items-center justify-between gap-2 px-4 py-2">
        <p className="flex items-center gap-2 font-semibold">
          <span className="text-accent">
            <ShieldIcon />
          </span>
          Kiểm tra deepfake trong cuộc gọi
        </p>
        <nav aria-label="Trang" className="flex gap-1">
          {routes.map((route) => (
            <NavLink key={route.path} to={route.path} end className="nav-pill">
              {route.label}
            </NavLink>
          ))}
        </nav>
      </header>
      <main id="content" className="pt-8">
        <Outlet />
      </main>
    </div>
  )
}
