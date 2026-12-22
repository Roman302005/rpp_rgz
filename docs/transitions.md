# Модель состояний кредитной заявки

## Состояния

| Код | Название | Описание | Тип |
|---|---|---|---|
| draft | Черновик | Клиент заполняет или дорабатывает заявку | начальное |
| on_check | На проверке | Кредитный эксперт и служба безопасности параллельно проверяют заявку | |
| on_decision | На решении | Обе проверки завершены, эксперт принимает решение | |
| offer_sent | Предложение отправлено | Заявка одобрена, банк ждёт ответа клиента | |
| signed | Договор подписан | Клиент принял предложение, бэк-офис готовит выдачу | |
| issued | Кредит выдан | Деньги перечислены клиенту | конечное |
| rejected | Отказано | Эксперт отказал в кредите | конечное |
| cancelled | Отменена клиентом | Клиент отозвал заявку или отказался от предложения | конечное |
| expired | Закрыта по сроку | Клиент не ответил в установленный срок | конечное |

## Переходы

| № | Текущее состояние | Действие | Роль | Условие | Новое состояние |
|---|---|---|---|---|---|
| 1 | draft | submit | client | — | on_check |
| 2 | draft | cancel | client | — | cancelled |
| 3 | draft | expire | system | истекли 10 дней (не проверяется) | expired |
| 4 | on_check | complete_scoring | expert | scoring_result и security_result пусты | on_check |
| 5 | on_check | complete_scoring | expert | scoring_result пуст, security_result заполнен | on_decision |
| 6 | on_check | complete_security | security | security_result и scoring_result пусты | on_check |
| 7 | on_check | complete_security | security | security_result пуст, scoring_result заполнен | on_decision |
| 8 | on_decision | approve | expert | scoring_result и security_result равны passed; amount ≤ 500 000 или income_confirmed | offer_sent |
| 9 | on_decision | reject | expert | — | rejected |
| 10 | on_decision | send_back | expert | — | draft |
| 11 | offer_sent | accept | client | — | signed |
| 12 | offer_sent | cancel | client | — | cancelled |
| 13 | offer_sent | expire | system | истекли 5 дней (не проверяется) | expired |
| 14 | signed | issue | back_office | — | issued |

Действия complete_scoring и complete_security записывают результат своей ветви (passed или failed)
в поля scoring_result и security_result. При повторном submit эти поля очищаются.
