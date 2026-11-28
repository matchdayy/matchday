// Пользователи и роли (#58). Закрыта RequireRole admin в App.tsx.

import { Link } from 'react-router'
import { useMe, useUsers } from '../api/hooks'
import { UsersTable } from '../components/admin-users/UsersTable'
import { ErrorState } from '../components/ErrorState'
import { PageHeader } from '../components/PageHeader'
import { EmptyState, Loading } from '../components/ui'

export function AdminUsersPage() {
  const users = useUsers()
  const me = useMe()

  return (
    <>
      <PageHeader title="Пользователи и роли" subtitle={<Link to="/admin">← Администрирование</Link>} />
      <p className="text-muted admin-intro">
        Зарегистрироваться можно только зрителем. Оператора матча и администратора турнира назначают здесь.
      </p>
      {users.isPending && <Loading />}
      {users.isError && <ErrorState error={users.error} onRetry={() => users.refetch()} />}
      {users.data?.length === 0 && <EmptyState>Пользователей пока нет.</EmptyState>}
      {users.data && users.data.length > 0 && me.data && <UsersTable users={users.data} meId={me.data.id} />}
    </>
  )
}
