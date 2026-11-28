import type { ReactNode } from 'react'
import { Link, NavLink, Outlet } from 'react-router'
import { USE_MOCKS } from '../api/client'
import { useHealth, useMe } from '../api/hooks'
import { hasRole } from '../api/roles'

export function Layout() {
  return (
    <div className="layout">
      <header className="app-header">
        <Link to="/" className="app-header__logo" aria-label="Матчдей — к списку турниров">
          <span className="app-header__mark" aria-hidden="true">
            МД
          </span>
          Матчдей
        </Link>
        <nav className="app-header__nav" aria-label="Основное меню">
          <NavItems />
        </nav>
      </header>
      <main className="page">
        <Outlet />
      </main>
      <footer className="app-footer">
        <ApiStatus />
      </footer>
      {/* На телефоне меню внизу, под большим пальцем; на широком экране — в шапке */}
      <nav className="bottom-nav" aria-label="Основное меню">
        <NavItems withIcons />
      </nav>
    </div>
  )
}

// Пункты меню: «Турниры», «Войти» для гостя или «Профиль», «Админка» для администратора.
function NavItems({ withIcons = false }: { withIcons?: boolean }) {
  const me = useMe()
  // Пока не знаем, вошёл ли пользователь, пункт входа не показываем — чтобы «Войти» не мигало.
  const known = !me.isPending && !me.isError
  const user = known ? me.data : null

  return (
    <>
      <NavItem to="/" end icon={withIcons && <CupIcon />}>
        Турниры
      </NavItem>
      {user && hasRole(user, 'admin') && (
        <NavItem to="/admin" icon={withIcons && <GearIcon />}>
          Админка
        </NavItem>
      )}
      {known && (
        <NavItem to={user ? '/me' : '/login'} icon={withIcons && <UserIcon />}>
          {user ? 'Профиль' : 'Войти'}
        </NavItem>
      )}
    </>
  )
}

type NavItemProps = { to: string; end?: boolean; icon: ReactNode; children: ReactNode }

function NavItem({ to, end, icon, children }: NavItemProps) {
  return (
    <NavLink to={to} end={end}>
      {icon}
      <span>{children}</span>
    </NavLink>
  )
}

function CupIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <path d="M7 4h10v5a5 5 0 0 1-10 0V4Z" />
      <path d="M7 6H4v1a3 3 0 0 0 3 3M17 6h3v1a3 3 0 0 1-3 3M12 14v4M8 20h8" />
    </svg>
  )
}

function UserIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <circle cx="12" cy="8" r="4" />
      <path d="M4 21a8 8 0 0 1 16 0" />
    </svg>
  )
}

function GearIcon() {
  return (
    <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" aria-hidden="true">
      <circle cx="12" cy="12" r="3" />
      <path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9 7 7M17 17l2.1 2.1M4.9 19.1 7 17M17 7l2.1-2.1" />
    </svg>
  )
}

// Внизу каждой страницы видно, откуда берутся данные и отвечает ли бэкенд.
function ApiStatus() {
  const health = useHealth()

  if (USE_MOCKS) return <span>Данные: моки</span>
  if (health.isPending) return <span>Бэкенд: проверяем…</span>
  if (health.isError) return <span className="text-danger">Бэкенд недоступен</span>
  return <span>Бэкенд отвечает: {health.data.status}</span>
}
