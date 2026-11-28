// Подсказки по составу до отправки на сервер. Окончательно состав проверяет сервер,
// здесь только объясняем, почему кнопка «Добавить» неактивна и чего не хватает.
// Числа — только из правил (useFantasyRules), в коде их нет.

import type { FantasyPlayer, FantasyRules } from '../../api/types'

export type SquadState = {
  totalPrice: number
  count: number
  // Сколько уже взято из каждой реальной команды: id команды → число игроков
  perTeam: Map<number, number>
}

export function squadState(selected: FantasyPlayer[]): SquadState {
  const perTeam = new Map<number, number>()
  selected.forEach((player) => perTeam.set(player.team.id, (perTeam.get(player.team.id) ?? 0) + 1))
  return {
    totalPrice: selected.reduce((sum, player) => sum + player.price, 0),
    count: selected.length,
    perTeam,
  }
}

// Почему игрока нельзя добавить. null — можно.
export function blockReason(player: FantasyPlayer, state: SquadState, rules: FantasyRules): string | null {
  if (state.count >= rules.squad_size) return 'Состав уже полный — сначала уберите кого-нибудь'
  const fromTeam = state.perTeam.get(player.team.id) ?? 0
  if (fromTeam >= rules.max_per_team) {
    return `Из «${player.team.name}» уже ${fromTeam} — больше ${rules.max_per_team} из одной команды нельзя`
  }
  const left = rules.budget - state.totalPrice
  if (player.price > left) return `Не влезает по стоимости: осталось ${left}, а игрок стоит ${player.price}`
  return null
}

// Что мешает сохранить. Пустой список — можно отправлять.
export function squadProblems(state: SquadState, rules: FantasyRules): string[] {
  const problems: string[] = []
  const missing = rules.squad_size - state.count
  if (missing > 0) {
    const left = rules.budget - state.totalPrice
    problems.push(`Выберите ещё ${playersWord(missing)}, по стоимости осталось ${Math.max(left, 0)}`)
  }
  if (missing < 0) problems.push(`Уберите ${playersWord(-missing)}: в составе должно быть ${rules.squad_size}`)
  if (state.totalPrice > rules.budget) problems.push(`Стоимость ${state.totalPrice} больше лимита ${rules.budget}`)
  return problems
}

// «1 игрока», «2 игроков» — в винительном падеже после «выберите ещё»
function playersWord(count: number): string {
  return `${count} ${count % 10 === 1 && count % 100 !== 11 ? 'игрока' : 'игроков'}`
}
