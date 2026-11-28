import { USE_MOCKS } from '../../api/client'
import { Button } from '../ui'

// Демо-пользователи есть только в моках (src/api/mocks/db.ts). На настоящем бэкенде
// блок не показывается — там таких аккаунтов нет.
const DEMO_PASSWORD = 'demodemo'
const DEMO_USERS = [
  { email: 'viewer@demo.local', label: 'Зритель' },
  { email: 'operator@demo.local', label: 'Оператор' },
  { email: 'admin@demo.local', label: 'Админ' },
]

type Props = {
  onPick: (email: string, password: string) => void
}

export function DemoLogins({ onPick }: Props) {
  if (!USE_MOCKS) return null

  return (
    <div className="auth-demo">
      <p className="text-muted">
        Данные из моков: три демо-входа, пароль у всех — <code>{DEMO_PASSWORD}</code>. Нажмите, чтобы подставить.
      </p>
      <div className="auth-demo__buttons">
        {DEMO_USERS.map((user) => (
          <Button key={user.email} onClick={() => onPick(user.email, DEMO_PASSWORD)}>
            {user.label}
          </Button>
        ))}
      </div>
    </div>
  )
}
