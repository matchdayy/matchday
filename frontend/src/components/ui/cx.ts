// Склеивает CSS-классы, пропуская пустые: cx('card', isLive && 'card--live') → 'card card--live'.
export function cx(...classes: (string | false | null | undefined)[]): string {
  return classes.filter(Boolean).join(' ')
}
