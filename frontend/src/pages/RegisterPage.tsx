// Регистрация зрителя. Персональные данные обрабатываются только с согласием, поэтому
// без галочки кнопка «Зарегистрироваться» неактивна, а сервер без pd_consent: true ответит 422.
// Проверки на фронтенде — только подсказки до отправки, окончательно проверяет сервер:
// его ошибку показываем у того поля, к которому она относится.

import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useRegister } from '../api/hooks'
import { Field } from '../components/auth/Field'
import {
  MAX_DISPLAY_NAME_LENGTH,
  MIN_PASSWORD_LENGTH,
  errorText,
  fieldOfError,
  passwordProblem,
  type RegisterField,
} from '../components/auth/rules'
import '../components/auth/auth.css'
import { PageHeader } from '../components/PageHeader'
import { safeNextPath } from '../components/nextPath'
import { Button, cx } from '../components/ui'

type Form = { email: string; displayName: string; password: string; repeat: string }
type Problems = Partial<Record<keyof Form, string>>

function findProblems(form: Form): Problems {
  const problems: Problems = {}
  if (!/^[^@\s]+@[^@\s]+$/.test(form.email.trim())) problems.email = 'Укажите почту в виде name@example.com'
  const name = form.displayName.trim()
  if (!name || name.length > MAX_DISPLAY_NAME_LENGTH) {
    problems.displayName = `Имя — от 1 до ${MAX_DISPLAY_NAME_LENGTH} символов`
  }
  const password = passwordProblem(form.password)
  if (password) problems.password = password
  if (form.repeat !== form.password) problems.repeat = 'Пароли не совпадают'
  return problems
}

export function RegisterPage() {
  const [form, setForm] = useState<Form>({ email: '', displayName: '', password: '', repeat: '' })
  const [touched, setTouched] = useState<Partial<Record<keyof Form, boolean>>>({})
  const [submitted, setSubmitted] = useState(false)
  const [consent, setConsent] = useState(false)
  const register = useRegister()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const next = safeNextPath(searchParams.get('next'))

  const problems = findProblems(form)
  const serverField: RegisterField | null = register.isError ? fieldOfError(register.error) : null
  const serverText = register.isError ? errorText(register.error) : null

  const errorOf = (field: keyof Form): string | null => {
    if (serverField === field) return serverText
    return submitted || touched[field] ? (problems[field] ?? null) : null
  }

  const fieldProps = (field: keyof Form) => ({
    value: form[field],
    error: errorOf(field),
    onChange: (event: { target: { value: string } }) => {
      setForm((current) => ({ ...current, [field]: event.target.value }))
      if (serverField === field) register.reset()
    },
    onBlur: () => setTouched((current) => ({ ...current, [field]: true })),
  })

  const submit = (event: FormEvent) => {
    event.preventDefault()
    setSubmitted(true)
    if (!consent || Object.keys(problems).length > 0) return
    register.mutate(
      { email: form.email.trim(), password: form.password, display_name: form.displayName.trim(), pd_consent: consent },
      { onSuccess: () => navigate(next, { replace: true }) },
    )
  }

  return (
    <div className="auth-page">
      <PageHeader title="Регистрация" subtitle="Нужна, чтобы собрать фэнтези-состав и голосовать за лучшего игрока." />
      <form className="auth-form" onSubmit={submit} noValidate>
        <Field label="Почта" type="email" inputMode="email" autoComplete="email" {...fieldProps('email')} />
        <Field
          label="Имя для показа"
          hint="Его увидят другие участники в рейтинге фэнтези"
          autoComplete="nickname"
          maxLength={MAX_DISPLAY_NAME_LENGTH}
          {...fieldProps('displayName')}
        />
        <Field
          label="Пароль"
          type="password"
          autoComplete="new-password"
          hint={`Не короче ${MIN_PASSWORD_LENGTH} символов`}
          {...fieldProps('password')}
        />
        <Field label="Повтор пароля" type="password" autoComplete="new-password" {...fieldProps('repeat')} />

        <label className={cx('auth-consent', serverField === 'consent' && 'auth-consent--invalid')}>
          <input
            type="checkbox"
            checked={consent}
            onChange={(event) => {
              setConsent(event.target.checked)
              if (serverField === 'consent') register.reset()
            }}
          />
          <span>
            Я согласен на обработку персональных данных.{' '}
            {/* В новой вкладке — чтобы не потерять уже заполненную форму */}
            <Link to="/privacy" target="_blank" rel="noopener">
              Что это значит
            </Link>
          </span>
        </label>

        {serverField === 'consent' || serverField === 'form' ? (
          <p className="state state--error" role="alert">
            {serverText}
          </p>
        ) : null}

        <Button type="submit" variant="primary" block disabled={!consent || register.isPending}>
          {register.isPending ? 'Регистрируем…' : 'Зарегистрироваться'}
        </Button>
        {!consent && <p className="text-muted text-small">Кнопка станет активной, когда вы отметите согласие.</p>}
      </form>
      <p className="auth-alt">
        Уже есть аккаунт? <Link to={`/login?next=${encodeURIComponent(next)}`}>Войти</Link>
      </p>
    </div>
  )
}
