import { useChangeRole } from '../../api/hooks'
import type { Role, User } from '../../api/types'
import { Card } from '../ui'
import { FormError, formatDate } from '../admin'

// Подписи ролей в выпадающем списке — полные, как в ТЗ.
const ROLE_OPTIONS: { role: Role; label: string }[] = [
  { role: 'viewer', label: 'Зритель' },
  { role: 'operator', label: 'Оператор матча' },
  { role: 'admin', label: 'Администратор турнира' },
]

type Props = { users: User[]; meId: number }

// Таблица пользователей: имя, почта, роль, дата согласия на обработку ПД.
// На телефоне строки превращаются в карточки (см. .admin-table в admin.css).
export function UsersTable({ users, meId }: Props) {
  return (
    <Card flush>
      <table className="admin-table">
        <thead>
          <tr>
            <th scope="col">Имя</th>
            <th scope="col">Почта</th>
            <th scope="col">Роль</th>
            <th scope="col">Согласие на обработку ПД</th>
          </tr>
        </thead>
        <tbody>
          {users.map((user) => (
            <UserRow key={user.id} user={user} isMe={user.id === meId} />
          ))}
        </tbody>
      </table>
    </Card>
  )
}

function UserRow({ user, isMe }: { user: User; isMe: boolean }) {
  const changeRole = useChangeRole()

  return (
    <tr>
      <td>
        <strong>{user.display_name}</strong>
        {isMe && <span className="text-muted"> (это вы)</span>}
      </td>
      <td data-label="Почта">{user.email}</td>
      <td data-label="Роль">
        <select
          className="input"
          value={user.role}
          aria-label={`Роль: ${user.display_name}`}
          // Свою роль не меняем, чтобы администратор случайно не остался без доступа к админке.
          disabled={isMe || changeRole.isPending}
          onChange={(e) => changeRole.mutate({ userId: user.id, role: e.target.value as Role })}
        >
          {ROLE_OPTIONS.map((option) => (
            <option key={option.role} value={option.role}>
              {option.label}
            </option>
          ))}
        </select>
        {isMe && <p className="text-muted text-small">Свою роль поменять нельзя</p>}
        {changeRole.isPending && <p className="text-muted text-small">Сохраняем…</p>}
        <FormError error={changeRole.error} />
      </td>
      <td data-label="Согласие на обработку ПД">{formatDate(user.pd_consent_at)}</td>
    </tr>
  )
}
