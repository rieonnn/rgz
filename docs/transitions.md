# Состояния заявки

| Код | Название | Тип | Описание |
|---|---|---|---|
| draft | Черновик | начальное | Заявка создана инициатором и ещё не отправлена на согласование. |
| on_manager_review | На рассмотрении | промежуточное | Заявка ожидает решения руководителя. |
| on_rework | На доработке | промежуточное | Заявка возвращена инициатору для исправления. |
| on_checks | На проверках | промежуточное | Параллельно выполняются проверка бюджета и подбор поставщика. |
| approved | Согласована | промежуточное | Обе проверки пройдены, можно направлять заказ. |
| order_sent | Заказ направлен | промежуточное | Заказ передан поставщику и ожидает подтверждения. |
| order_confirmed | Заказ подтверждён | промежуточное | Поставщик подтвердил заказ, ожидается поставка. |
| completed | Выполнена | конечное | Товар и документы приняты. |
| rejected | Отклонена | конечное | Заявка отклонена руководителем или по итогам проверок. |
| closed_by_timeout | Закрыта по сроку | конечное | Подтверждение заказа не получено в установленный срок. |
| cancelled | Отменена | конечное | Заявка отменена инициатором. |

# Таблица переходов

| Текущее состояние | Действие | Роль | Условие перехода | Новое состояние |
|---|---|---|---|---|
| draft | submit | initiator | amount > 0 и need_by_date ≥ сегодня | on_manager_review |
| on_manager_review | approve | manager | — | on_checks |
| on_manager_review | reject | manager | — | rejected |
| on_manager_review | return_for_rework | manager | — | on_rework |
| on_rework | submit | initiator | amount > 0 и need_by_date ≥ сегодня | on_manager_review |
| on_checks | finance_approve | finance | amount ≤ budget_limit; procurement_result пуст | on_checks |
| on_checks | finance_approve | finance | amount ≤ budget_limit; procurement_result = approved | approved |
| on_checks | finance_approve | finance | amount ≤ budget_limit; procurement_result = rejected | rejected |
| on_checks | finance_reject | finance | procurement_result пуст | on_checks |
| on_checks | finance_reject | finance | procurement_result заполнен | rejected |
| on_checks | procurement_approve | procurement | supplier_price ≤ amount; finance_result пуст | on_checks |
| on_checks | procurement_approve | procurement | supplier_price ≤ amount; finance_result = approved | approved |
| on_checks | procurement_approve | procurement | supplier_price ≤ amount; finance_result = rejected | rejected |
| on_checks | procurement_reject | procurement | finance_result пуст | on_checks |
| on_checks | procurement_reject | procurement | finance_result заполнен | rejected |
| approved | send_order | procurement | — | order_sent |
| order_sent | confirm_order | procurement | — | order_confirmed |
| order_sent | close_by_timeout | system | — | closed_by_timeout |
| order_confirmed | receive_goods | procurement | — | completed |
| любое неконечное | cancel | initiator | — | cancelled |

«Любое неконечное»: draft, on_manager_review, on_rework, on_checks, approved, order_sent, order_confirmed.

## Условия параллельных проверок

- Перед любым из четырёх действий проверки результат своей ветви должен быть пустым.
- Для `finance_approve` требуется указанный `budget_limit`, а для `procurement_approve` — указанные `supplier_name` и `supplier_price`. Затем применяются ограничения суммы из таблицы.
- Первая завершённая проверка записывает свой результат и оставляет заявку в `on_checks`. Вторая записывает свой результат и определяет итоговый статус.
- Запрос списка действий отбирает их только по роли и статусу. Проверка полей и запрет повторной записи результата применяются при вызове действия.

## Соответствие BPMN

- Получение подтверждения поставщика и приёмку фиксирует сотрудник отдела закупок через `confirm_order` и `receive_goods`.
- Граничный таймер в BPMN задаёт 5 календарных дней. Закрытие по этому исходу моделируется вызовом `close_by_timeout` от роли `system` в статусе `order_sent`. Учебный API обрабатывает вызов без расчёта прошедшего времени.
