# Фронтенд Матчдея

React 19 + TypeScript + Vite. Маршруты — `react-router`, данные — `@tanstack/react-query`.
UI-библиотек нет: всё на своих компонентах и CSS-переменных.

## Запуск на моках

Моки — это поддельный бэкенд внутри фронтенда. С ними экран можно делать сразу,
не дожидаясь ручек API.

1. Создайте файл `frontend/.env.local` (в git он не попадает):
   ```bash
   cp frontend/.env.example frontend/.env.local
   ```
2. Поставьте в нём `VITE_USE_MOCKS=true`.
3. Запустите всё как обычно: `docker compose up`. Если фронтенд уже был запущен —
   `docker compose restart frontend`.

Внизу страницы должна появиться надпись «Данные: моки».
Чтобы вернуться к настоящему API, поставьте `VITE_USE_MOCKS=false`.

### Вход в моках

В моках есть три демо-пользователя, пароль у всех — `demodemo`
(на экране входа в моках их можно подставить кнопками):

| Почта | Роль | Что видно |
|---|---|---|
| `viewer@demo.local` | зритель | своя фэнтези-команда, состав, лига, голосование |
| `operator@demo.local` | оператор | всё, что зритель, плюс экран оператора матча |
| `admin@demo.local` | администратор | всё, плюс `/admin`; фэнтези-команды нет — на нём удобно проверять её создание и вход в лигу |

Эти почты и пароль существуют **только в моках**. На настоящем бэкенде их нет.
Регистрация в моках тоже работает и проверяет то же, что бэкенд: пароль не короче 8 символов
и не длиннее 72 байт, почта не занята, галочка согласия стоит. Тексты ошибок те же.
Новый пользователь пропадёт после перезагрузки страницы — тогда приложение само «выйдет».
На настоящем бэкенде демо-пароль задаёт переменная `APP_DEMO_PASSWORD`.

### Что умеют моки

- данные — из `backend/fixtures/demo.json`: турнир «Кубок ITMO», 4 команды, 6 матчей;
  плюс два пустых турнира, чтобы были видны пустые состояния;
- роли как на бэкенде: без входа закрытая ручка отвечает `401`, с недостаточной ролью — `403`;
- запись работает: на экране оператора можно менять статус, добавлять, править и удалять
  события, и остальные экраны сразу видят новый счёт;
- игровое время (`match.clock`) считается по журналу смен статуса, перерывы не считаются.
  У идущего матча 4 на часах около 41-й минуты, хотя начался он 50 минут назад;
- повторный `POST` события с тем же `client_id` не создаёт второе событие;
- фэнтези: цены игроков от 7 до 14, бюджет 50, 5 игроков, не больше двух из одной команды.
  Тур 1 закрыт, по нему есть журнал очков. Тур 2 открыт, его дедлайн — через 3 дня
  после загрузки страницы. Две фэнтези-команды (у зрителя и оператора) и лига
  «Лига третьего этажа» с кодом `ETAZH3LG`. Коды ошибок и тексты — как в
  `backend/app/routers/fantasy.py`: нет своей фэнтези-команды — `404`, дедлайн прошёл
  или тур закрыт — `409`, состав не по правилам — `422` со всеми нарушениями одной строкой;
- голосование: у матча 1 оно закрыто и есть победитель, у матча 3 открыто
  (матч «закончился» час назад), зритель там ещё не голосовал;
- после перезагрузки страницы всё возвращается к исходным данным. Кроме фэнтези-команд,
  составов и лиг: они хранятся в `sessionStorage` и переживают перезагрузку, пока открыта
  вкладка. Новая вкладка начинает с исходных данных.

Удобные адреса для проверки: `/tournaments/1`, `/matches/4` (идущий матч),
`/matches/3` (открытое голосование), `/operator/matches/4`, `/teams/1`, `/players/9`,
`/tournaments/1/fantasy`, `/tournaments/1/fantasy/rating`, `/fantasy/leagues/1`,
`/fantasy/teams/1/points`, `/admin`, `/admin/tournaments/1`, `/admin/users`, `/me`.

## Где писать свой экран

**Правило: один экран — свой файл в `pages/` и своя папка `components/<экран>/`.**
Так несколько человек не правят одни и те же файлы и не ловят конфликты.

```
src/
  pages/XPage.tsx         страница экрана — один файл на экран
  components/<экран>/     компоненты только этого экрана: components/fantasy/, components/votes/ …
  components/ui/          UI-kit: кнопки, карточки, таблица, метки, состояния (см. ниже)
  components/             общие: ErrorState, PageHeader, TeamName, RequireRole, Layout
  api/hooks.ts            хуки данных — берите данные только через них
  api/types.ts            типы ответов API (контракт с бэкендом)
  api/roles.ts            hasRole и подписи ролей
  index.css               CSS-переменные: цвета, отступы, скругления, шрифт
```

Страницы в `pages/` сейчас — заглушки с жёлтой плашкой. Свой экран пишите прямо
поверх заглушки, её можно стереть целиком. Если экран — блок внутри чужой страницы
(как голосование внутри страницы матча), он живёт в своей папке:
`components/votes/MatchVotes.tsx` уже вставлен в `MatchPage` одной строкой.

Адреса заглушек:

| Адрес | Файл | Кто может открыть |
|---|---|---|
| `/login`, `/register` | `LoginPage`, `RegisterPage` | все |
| `/me` | `MePage` | любой вошедший |
| `/privacy` | `PrivacyPage` — текст согласия на обработку ПД | все |
| `/tournaments/:id/fantasy` | `FantasyPage` — состав | все; гостю — приглашение войти |
| `/tournaments/:id/fantasy/rating` | `FantasyRatingPage` | все |
| `/fantasy/leagues/:id` | `FantasyLeaguePage` | все |
| `/fantasy/teams/:id/points` | `FantasyPointsPage` | все |
| `/operator/matches/:id` | `OperatorMatchPage` | оператор, администратор |
| `/admin`, `/admin/tournaments/:id`, `/admin/users` | `AdminPage`, `AdminTournamentPage`, `AdminUsersPage` | администратор |

Цвета и отступы — только через переменные из `index.css`, например
`color: var(--color-text-muted)` или `padding: var(--space-4)`.
Если нужной переменной не хватает — напишите руководителю.

Проверяйте экран на ширине 375 px (DevTools → телефон): горизонтальной прокрутки
страницы быть не должно.

## Компоненты UI-kit

Дизайн-система по макетам дизайнера лежит в `src/components/ui/`, токены — в `src/index.css`:
цвета айдентики (`--color-primary` зелёный, `--color-live` оранжевый «идёт»,
`--color-finished` серый «завершён», фон `--color-bg`), отступы `--space-*`, скругления `--radius-*`,
шрифты (`--font-display` — Oswald для заголовков, счёта и логотипа) и размеры
`--font-size-sm` 13 / `md` 15 / `lg` 18 / `xl` 24. Всё импортируется из одного места:
`import { Button, MatchCard } from '../components/ui'`.

| Компонент | Что это |
|---|---|
| `Button` | кнопка не ниже 44 px: `variant="primary"` — зелёная заливка, по умолчанию — обводка, `disabled` — серая; `block` — на всю ширину |
| `Card` | белая карточка; `to` — вся карточка ссылка, `accent="live"` — оранжевая полоса слева, `flush` — без отступов |
| `MatchCard` | карточка матча: метка статуса, дата и место, команды и крупно счёт (до начала — время); у идущего — оранжевая полоса |
| `StatusBadge` | метка любого оттенка; готовые `MatchStatusBadge` («Идёт», «Завершён», «Запланирован»…) и `TournamentStatusBadge` («Скоро», «Идёт», «Завершён») |
| `StandingsTable`, `StandingsRow` | турнирная таблица: место, команда, очки справа; В/Н/П и мячи видны от 600 px |
| `PlayerCard` | карточка игрока: имя, ниже «позиция · команда · №»; `value` — цифра справа (голы, передачи) |
| `EmptyState` | пустое состояние: «Матчей пока нет.»; `action` — кнопка под текстом |
| `Loading` | «Загрузка…» с индикатором; `label` — свой текст |
| `formatDateRange`, `formatMatchDate`, `formatMatchDay`, `formatMatchTime`, `formatSport` | даты «10 ноя — 15 дек 2026», «1 дек, 18:00», вид спорта по-русски |

Старые пути `components/Loading`, `components/EmptyState` и `components/MatchStatusBadge`
продолжают работать — они ведут в UI-kit. CSS-классы `.button`, `.button--primary`, `.card`,
`.badge--*`, `.list`, `.stack`, `.section` тоже остались, просто выглядят по макетам.

```tsx
import { Button, Card, EmptyState, MatchCard, PlayerCard } from '../components/ui'

<MatchCard match={match} />                          {/* ведёт на /matches/:id */}
<PlayerCard player={row.player} team={row.team} value={row.goals} valueLabel="голы" />
<Card accent="live">Матч идёт</Card>
<Button variant="primary" onClick={save} disabled={save.isPending}>Сохранить</Button>
{matches.length === 0 && <EmptyState>Матчей пока нет.</EmptyState>}
```

На телефоне меню («Турниры», «Профиль» или «Войти», «Админка») — внизу экрана,
от 768 px — в шапке. Нижнее меню фиксированное, поэтому под ним оставлен отступ:
своих `position: fixed` у нижнего края страницы лучше не делать.

## Главное правило

**Счёт, турнирную таблицу, статистику, игровое время и фэнтези-очки на фронтенде
не считаем.** Бэкенд считает их и отдаёт готовыми: `match.score`, `match.clock`,
`TableRow.points`, `player.stats`, `RatingRow.points`. Фронтенд их только показывает.
Иначе цифры на разных экранах рано или поздно разойдутся. Между опросами сервера
часы матча можно вести на экране самим, пока `clock.running = true`.

## Как взять данные

```tsx
import { useParams } from 'react-router'
import { useTeam } from '../api/hooks'
import { ErrorState } from '../components/ErrorState'
import { Loading } from '../components/Loading'

export function TeamPage() {
  const id = Number(useParams().id)
  const team = useTeam(id)

  if (team.isPending) return <Loading />
  if (team.isError) return <ErrorState error={team.error} onRetry={() => team.refetch()} />

  return <h1>{team.data.name}</h1>
}
```

Хук сам ходит в API (или в моки), кэширует ответ и обновляет данные.
`fetch` на страницах напрямую не вызываем.

Запись — через хуки-мутации, после успеха они сами обновляют всё, что изменилось:

```tsx
const addEvent = useAddEvent(matchId)
addEvent.mutate({ type: 'goal', minute: 37, player_id: 12 })
// addEvent.isPending — запрос идёт, addEvent.error — не сохранилось
```

Текст ошибки от сервера — в `error.detail` (его показывает `ErrorState`),
код — в `error.status`: `401` — нужно войти, `403` — роль не та,
`409` — так нельзя сейчас (дедлайн прошёл, уже голосовал), `422` — неверные данные.

## Вход и роли

Токен хранится в `localStorage`, `api/client.ts` сам добавляет его в каждый запрос
как `Authorization: Bearer …`. Если сервер ответил `401` на запрос с токеном, токен
стирается, и приложение показывает пользователя как гостя.

```tsx
const me = useMe()
// me.data — User, если вошёл, и null, если нет
```

Закрыть страницу по роли — в `App.tsx`, обернув маршрут в `RequireRole`:

```tsx
<Route element={<RequireRole role="operator" />}>
  <Route path="operator/matches/:id" element={<OperatorMatchPage />} />
</Route>
```

Без входа `RequireRole` отправит на `/login?next=<адрес>` и после входа вернёт
обратно, с недостаточной ролью — покажет сообщение. Администратор проходит везде,
куда пускают оператора. Показать или спрятать кнопку по роли — `hasRole(me.data, 'admin')`
из `api/roles.ts`.

## Все хуки

Чтение (`useQuery`): данные в `.data`, загрузка — `.isPending`, ошибка — `.isError`.

| Хук | Что отдаёт |
|---|---|
| `useMe()` | `User` или `null`, если не вошёл |
| `useUsers()` | все пользователи (admin) |
| `useTournaments()`, `useTournament(id)` | турниры |
| `useTournamentTable(id)`, `useTournamentMatches(id)` | таблица, матчи турнира |
| `useTournamentScorers(id)`, `useTournamentAssists(id)` | бомбардиры, ассистенты |
| `useTournamentTeams(id)` | команды турнира с числом игроков |
| `useRounds(tournamentId)` | туры |
| `useMatch(id)` | матч с лентой, `clock` и `round`; сам обновляется каждые 3 с, пока матч идёт |
| `useTeam(id)`, `usePlayer(id)` | команда, игрок |
| `useMatchVotes(matchId)` | итоги голосования, мой голос |
| `useFantasyRules()` | размер состава, бюджет, очки |
| `useFantasyPlayers(tournamentId)` | игроки с ценами |
| `useMyFantasyTeam(tournamentId)` | моя команда или `null`, если не создана |
| `useMyLineup(roundId)` | мой состав на тур или `null`, если не присылал |
| `useFantasyRating(tournamentId)`, `useLeagueRating(leagueId)` | рейтинги |
| `useMyLeagues(tournamentId)` | мои лиги с кодами приглашения |
| `useFantasyPoints(teamId, roundId?)` | журнал очков, без `roundId` — за все туры |
| `useHealth()` | ответ `/api/health` |

Запись (`useMutation`): вызвать — `.mutate(...)`, идёт — `.isPending`, ошибка — `.error`.

| Хук | Как вызвать |
|---|---|
| `useLogin()` | `mutate({ email, password })` |
| `useRegister()` | `mutate({ email, password, display_name, pd_consent })` |
| `useLogout()` | `const logout = useLogout(); logout()` — это не мутация |
| `useDeleteAccount()` | `mutate()` — удаляет аккаунт, спросите подтверждение |
| `useChangeRole()` | `mutate({ userId, role })` |
| `useAddEvent(matchId)` | `mutate({ type, player_id, minute?, assist_player_id?, is_own_goal?, client_id? })` |
| `useUpdateEvent(matchId)` | `mutate({ id, ...поля })` |
| `useDeleteEvent(matchId)` | `mutate(eventId)` |
| `useChangeStatus(matchId)` | `mutate('live')` |
| `useVote(matchId)` | `mutate(playerId)` |
| `useCreateFantasyTeam(tournamentId)` | `mutate(name)` |
| `useSaveLineup(roundId)` | `mutate([id1, id2, id3, id4, id5])` |
| `useCreateLeague(tournamentId)` | `mutate(name)` |
| `useJoinLeague()` | `mutate(inviteCode)` |
| `useCreateTournament()` | `mutate({ name, sport, start_date, end_date })` |
| `useUpdateTournament()` | `mutate({ id, ...поля })` |
| `useDeleteTournament()` | `mutate(id)` |
| `useCreateRound(tournamentId)` | `mutate({ number, title, deadline })` |
| `useUpdateRound(tournamentId)` | `mutate({ id, ...поля })` |
| `useDeleteRound(tournamentId)` | `mutate(id)` |
| `useCloseRound(tournamentId)` | `mutate(roundId)` — начисляет фэнтези-очки |
| `useCreateMatch(tournamentId)` | `mutate({ home_team_id, away_team_id, starts_at, venue, round_id })` |
| `useUpdateMatch(tournamentId)` | `mutate({ id, ...поля })` |
| `useDeleteMatch(tournamentId)` | `mutate(id)` |
| `useUpdateTeam(tournamentId)` | `mutate({ id, name?, logo_url? })` |
| `useDeleteTeam(tournamentId)` | `mutate(id)` |
| `useUpdatePlayer(tournamentId)` | `mutate({ id, full_name?, number?, position?, photo_url?, price? })` |
| `useDeletePlayer(tournamentId)` | `mutate(id)` |

### Офлайн-очередь оператора

Каждому событию в очереди дайте `client_id: newClientId()` из `api/client.ts` и
отправляйте его с тем же `client_id` столько раз, сколько нужно: сервер не создаст
второе событие, а вернёт уже созданное. `newClientId()` работает и на телефоне,
открытом по `http://` в локальной сети, где `crypto.randomUUID` нет.
Если минуту не передать, сервер подставит текущую минуту игрового времени — но на момент,
когда запрос до него дошёл. Событие из очереди может дойти позже, поэтому в очереди
минуту лучше запоминать в момент нажатия кнопки.

Готовая очередь — `useEventQueue(matchId)` из `api/offlineQueue.ts`, ею пользуется экран оператора:

```tsx
const queue = useEventQueue(matchId)
queue.enqueue({ type: 'goal', player_id: 12, minute: 37 }) // client_id подставится сам
queue.pending    // ещё не отправленные события, по порядку ввода
queue.flush()    // «Отправить сейчас»
queue.lastError  // текст сервера, если событие отклонено (4xx) и убрано из очереди
```

Очередь лежит в `localStorage` и переживает перезагрузку страницы. Повтор — при событии
`online` и раз в 10 секунд, по одному событию и по порядку. Плашка «Не отправлено: N» —
`components/operator-offline/OfflineBanner.tsx`. Моки тоже «теряют связь», когда в DevTools
включено Network → Offline: на этом удобно проверять очередь.

## Проверка перед пулл-реквестом

```bash
docker compose exec frontend npm run build
```

Должно пройти без ошибок — то же самое проверяет CI.
