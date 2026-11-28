// Вход по почте и паролю. После входа возвращаем туда, откуда пришли:
// RequireRole кладёт адрес в ?next=, safeNextPath пропускает только адреса внутри приложения.
// Неверная почта или пароль — сервер отвечает одним текстом и не уточняет, что именно не так:
// иначе по ответу можно было бы узнать, кто зарегистрирован.

import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { useLogin } from '../api/hooks'
import { DemoLogins } from '../components/auth/DemoLogins'
import { Field } from '../components/auth/Field'
import { errorText } from '../components/auth/rules'
import '../components/auth/auth.css'
import { PageHeader } from '../components/PageHeader'
import { safeNextPath } from '../components/nextPath'
import { Button } from '../components/ui'

export function LoginPage() {
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const login = useLogin()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const next = safeNextPath(searchParams.get('next'))

  const submit = (event: FormEvent) => {
    event.preventDefault()
    login.mutate({ email: email.trim(), password }, { onSuccess: () => navigate(next, { replace: true }) })
  }

  const pickDemo = (demoEmail: string, demoPassword: string) => {
    setEmail(demoEmail)
    setPassword(demoPassword)
    login.reset()
  }

  return (
    <div className="auth-page">
      <PageHeader title="Вход" />
      <form className="auth-form" onSubmit={submit} noValidate>
        <Field
          label="Почта"
          type="email"
          inputMode="email"
          autoComplete="username"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
        />
        <Field
          label="Пароль"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
        />
        {login.isError && (
          <p className="state state--error" role="alert">
            {errorText(login.error)}
          </p>
        )}
        <Button type="submit" variant="primary" block disabled={login.isPending || !email.trim() || !password}>
          {login.isPending ? 'Входим…' : 'Войти'}
        </Button>
      </form>
      <p className="auth-alt">
        Нет аккаунта? <Link to={`/register?next=${encodeURIComponent(next)}`}>Зарегистрироваться</Link>
      </p>
      <DemoLogins onPick={pickDemo} />
    </div>
  )
}
