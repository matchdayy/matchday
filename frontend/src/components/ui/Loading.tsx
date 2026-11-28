type Props = {
  // По UI-kit — «Загрузка…»; можно уточнить: «Загружаем таблицу…»
  label?: string
}

export function Loading({ label = 'Загрузка…' }: Props) {
  return (
    <p className="state state--loading" role="status">
      <span className="state__spinner" aria-hidden="true" />
      {label}
    </p>
  )
}
