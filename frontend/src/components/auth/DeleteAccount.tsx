import { useState } from 'react'
import { useNavigate } from 'react-router'
import { useDeleteAccount } from '../../api/hooks'
import { Button } from '../ui'
import { errorText } from './rules'

// Удаление аккаунта — это и есть отзыв согласия на обработку персональных данных.
// Необратимо, поэтому сначала объясняем, что пропадёт, и просим подтвердить второй кнопкой.
export function DeleteAccount() {
  const [confirming, setConfirming] = useState(false)
  const deleteAccount = useDeleteAccount()
  const navigate = useNavigate()

  const remove = () => {
    // mutateAsync, а не mutate с onSuccess: после удаления RequireRole сразу размонтирует страницу,
    // и колбэк mutate уже не вызвался бы. Ошибку показывает deleteAccount.error ниже.
    deleteAccount.mutateAsync().then(
      () => navigate('/', { replace: true }),
      () => undefined,
    )
  }

  if (!confirming) {
    return (
      <Button className="button--danger" block onClick={() => setConfirming(true)}>
        Удалить аккаунт
      </Button>
    )
  }

  return (
    <div className="confirm-box" role="group" aria-labelledby="delete-account-title">
      <p id="delete-account-title" className="state__title">
        Удалить аккаунт?
      </p>
      <p>Вместе с аккаунтом сразу удалятся:</p>
      <ul>
        <li>почта, имя и пароль;</li>
        <li>фэнтези-команды, их составы и место в лигах;</li>
        <li>
          голоса за лучшего игрока матча — и в уже закрытых голосованиях тоже, поэтому их итог может измениться.
        </li>
      </ul>
      <p>Так вы отзываете согласие на обработку персональных данных. Вернуть аккаунт будет нельзя.</p>
      {deleteAccount.isError && (
        <p className="text-danger" role="alert">
          Не удалось удалить аккаунт. {errorText(deleteAccount.error)}
        </p>
      )}
      <Button className="button--danger-fill" block disabled={deleteAccount.isPending} onClick={remove}>
        {deleteAccount.isPending ? 'Удаляем…' : 'Да, удалить навсегда'}
      </Button>
      <Button block disabled={deleteAccount.isPending} onClick={() => setConfirming(false)}>
        Отмена
      </Button>
    </div>
  )
}
