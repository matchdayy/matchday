// Мой профиль. Страница закрыта RequireRole в App.tsx, поэтому пользователь здесь точно есть.

import { Link, useNavigate } from 'react-router'
import { useLogout, useMe } from '../api/hooks'
import { ROLE_LABELS } from '../api/roles'
import { DeleteAccount } from '../components/auth/DeleteAccount'
import '../components/auth/auth.css'
import { PageHeader } from '../components/PageHeader'
import { Button, Card } from '../components/ui'

// «1 ноября 2026 г. в 13:00» — в часовом поясе зрителя
const consentFormat = new Intl.DateTimeFormat('ru-RU', {
  day: 'numeric',
  month: 'long',
  year: 'numeric',
  hour: '2-digit',
  minute: '2-digit',
})

export function MePage() {
  const me = useMe()
  const logout = useLogout()
  const navigate = useNavigate()

  if (!me.data) return null
  const user = me.data

  const exit = () => {
    logout()
    navigate('/')
  }

  return (
    <div className="auth-page">
      <PageHeader title="Мой профиль" />
      <Card>
        <dl className="profile-list">
          <div>
            <dt>Имя</dt>
            <dd>{user.display_name}</dd>
          </div>
          <div>
            <dt>Почта</dt>
            <dd>{user.email}</dd>
          </div>
          <div>
            <dt>Роль</dt>
            <dd>{ROLE_LABELS[user.role]}</dd>
          </div>
          <div>
            <dt>Согласие на обработку персональных данных</dt>
            <dd>
              дано {consentFormat.format(new Date(user.pd_consent_at))} · <Link to="/privacy">что это значит</Link>
            </dd>
          </div>
        </dl>
      </Card>

      <section className="section profile-actions">
        <Button block onClick={exit}>
          Выйти
        </Button>
        <DeleteAccount />
      </section>
    </div>
  )
}
