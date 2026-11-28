// Общие детали раздела администратора: поле формы, ошибка сервера, подтверждение, даты.
// Стили — в admin.css; подключаются здесь, один раз для всех экранов администратора.
import './admin.css'

export { ConfirmAction } from './ConfirmAction'
export { formatDate, formatDateTime, fromLocalInput, toLocalInput } from './datetime'
export { Field } from './Field'
export { FormError } from './FormError'
