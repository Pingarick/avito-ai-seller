# Avito AI Seller — ИИ-продавец для Avito

Telegram-бот, который помогает продавцу вести переписку с покупателями на Avito: знает базу товаров, минимальные цены и условия сделки, генерирует ответы через DeepSeek и хранит историю диалогов.

> **Статус: прототип.** Ядро (база товаров, админка, ИИ-ответы, тестовый диалог) готово; реальная интеграция с Avito API — в планах.

## Что уже работает

- **Админка в Telegram** (`/admin`, `/add_product`) — добавление товаров: название, цена, минимальная цена торга, состояние, причина продажи, описание.
- **ИИ-ответы (DeepSeek)** — системный промпт продавца + контекст последних сообщений диалога + карточка товара.
- **Тестовый диалог** (`/test_dialog`) — проверка качества ответов без подключения к Avito.
- **Хранилище диалогов** — SQLAlchemy + SQLite: товары, диалоги (active / sold / closed), сообщения.
- **Настройки продавца** — город, пункт встречи, телефон, рабочие часы — через `.env`.

## Что в планах

- Подключение Avito Messenger API: webhook, приём и отправка сообщений (`services/avito_api.py` — заготовка).
- Уведомления о новых сообщениях и «горячих» лидах.
- Статистика по диалогам и конверсии.

## Стек

Python 3 · aiogram 3 (FSM, роутеры) · SQLAlchemy + SQLite · DeepSeek API (OpenAI SDK) · python-dotenv

## Структура

```
bot.py                    # точка входа: FSM, роутеры, polling
config.py                 # конфиг из .env
database/                 # SQLAlchemy-модели (Product, Dialog, Message) и сессии
handlers/                 # setup, admin, avito_webhook, test_dialog
prompts/seller_prompt.py   # системный промпт продавца
services/                 # ai_service, avito_api, knowledge_base
```

## Запуск

```bash
python -m venv .venv
.venv\Scripts\activate         # Windows
# source .venv/bin/activate    # macOS / Linux

pip install -r requirements.txt
cp .env.example .env           # заполнить ключи
python bot.py
```
