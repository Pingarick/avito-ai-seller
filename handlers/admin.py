# ============================================
# АДМИН-ПАНЕЛЬ БОТА
# Управление товарами, диалогами, настройками и статистикой
# ============================================

from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from config import config
from database.db import get_db
from database.models import Dialog, Product, Setting, Message as DialogMessage

router = Router()

# ============================================
# СОСТОЯНИЯ FSM ДЛЯ ДОБАВЛЕНИЯ ТОВАРА
# ============================================
class ProductStates(StatesGroup):
    """Пошаговое добавление товара через FSM"""
    waiting_for_name = State()          # Ждём название
    waiting_for_price = State()         # Ждём цену
    waiting_for_min_price = State()     # Ждём минимальную цену (торг)
    waiting_for_condition = State()     # Ждём состояние (1-5)
    waiting_for_description = State()   # Ждём описание

# ============================================
# ПРОВЕРКА ПРАВ АДМИНИСТРАТОРА
# ============================================
def is_admin(user_id: int) -> bool:
    """
    Проверяет, есть ли пользователь в списке админов.
    ID админов хранятся в .env файле (ADMIN_IDS).
    """
    return str(user_id) in config.ADMIN_IDS

# ============================================
# ГЛАВНОЕ МЕНЮ АДМИНКИ
# ============================================
@router.message(Command("admin"))
async def cmd_admin(message: Message):
    """Показывает главное меню админ-панели"""
    if not is_admin(message.from_user.id):
        await message.answer("❌ У вас нет доступа к админ-панели")
        return
    
    await message.answer(
        "🔧 **АДМИН-ПАНЕЛЬ**\n\n"
        "📊 /stats — статистика бота\n"
        "📝 /dialogs — активные диалоги\n"
        "➕ /add_product — добавить товар\n"
        "📦 /products — все товары\n"
        "🗑 /delete_product — удалить товар\n"
        "⚙️ /settings — настройки продавца\n"
        "🎭 /test_dialog — тест ИИ-продавца\n"
        "🔄 /reset — сбросить настройки\n"
        "❌ /cancel — отменить действие"
    )

# ============================================
# ОТМЕНА ТЕКУЩЕГО ДЕЙСТВИЯ
# ============================================
@router.message(Command("cancel"))
async def cmd_cancel(message: Message, state: FSMContext):
    """Отменяет текущее FSM-состояние (добавление товара и т.д.)"""
    current_state = await state.get_state()
    if current_state:
        await state.clear()
        await message.answer("❌ Действие отменено. Текущие данные не сохранены.")
    else:
        await message.answer("🤷 Нет активных действий для отмены.")

# ============================================
# СТАТИСТИКА БОТА
# ============================================
@router.message(Command("stats"))
async def cmd_stats(message: Message):
    """
    Показывает общую статистику:
    - Количество диалогов (всего / активных / успешных)
    - Количество товаров в наличии
    """
    if not is_admin(message.from_user.id):
        return
    
    with get_db() as db:
        # Считаем все показатели
        total_dialogs = db.query(Dialog).count()
        active_dialogs = db.query(Dialog).filter(Dialog.status == "active").count()
        sold_dialogs = db.query(Dialog).filter(Dialog.status == "sold").count()
        closed_dialogs = db.query(Dialog).filter(Dialog.status == "closed").count()
        available_products = db.query(Product).filter(Product.is_available == 1).count()
        total_messages = db.query(DialogMessage).count()
        
        await message.answer(
            "📊 **СТАТИСТИКА БОТА**\n\n"
            f"💬 Диалоги:\n"
            f"   • Всего: {total_dialogs}\n"
            f"   • Активных: {active_dialogs}\n"
            f"   • Продано: {sold_dialogs}\n"
            f"   • Закрыто: {closed_dialogs}\n\n"
            f"📱 Товаров в наличии: {available_products}\n"
            f"💌 Всего сообщений: {total_messages}"
        )

# ============================================
# ПРОСМОТР АКТИВНЫХ ДИАЛОГОВ
# ============================================
@router.message(Command("dialogs"))
async def cmd_dialogs(message: Message):
    """
    Показывает список активных диалогов.
    Админ может выбрать диалог для ручного вмешательства.
    """
    if not is_admin(message.from_user.id):
        return
    
    with get_db() as db:
        active = db.query(Dialog).filter(Dialog.status == "active").all()
    
    if not active:
        await message.answer("📝 Нет активных диалогов. Ждём покупателей!")
        return
    
    text = "📝 **АКТИВНЫЕ ДИАЛОГИ**\n\n"
    for dialog in active:
        # Получаем название товара или "не выбран"
        product_name = dialog.product.name if dialog.product else "Без товара"
        # Считаем количество сообщений в диалоге
        msg_count = len(dialog.messages)
        
        text += (
            f"🔹 ID: {dialog.id}\n"
            f"   Покупатель: {dialog.buyer_name}\n"
            f"   Товар: {product_name}\n"
            f"   Сообщений: {msg_count}\n"
            f"   Создан: {dialog.created_at.strftime('%d.%m.%Y %H:%M')}\n\n"
        )
    
    text += "Для вмешательства в диалог: /reply ID текст"
    await message.answer(text)

# ============================================
# РУЧНОЕ ВМЕШАТЕЛЬСТВО В ДИАЛОГ
# ============================================
@router.message(Command("reply"))
async def cmd_reply(message: Message):
    """
    Позволяет админу ответить вручную от лица продавца.
    Формат: /reply ID_диалога Текст ответа
    
    Пример: /reply 1 Добрый день! Да, товар в наличии. Когда вам удобно встретиться?
    """
    if not is_admin(message.from_user.id):
        return
    
    try:
        # Разбираем команду: /reply ID текст
        parts = message.text.split(maxsplit=2)
        if len(parts) < 3:
            await message.answer("❌ Формат: /reply ID_диалога Текст сообщения\nПример: /reply 1 Да, в наличии")
            return
        
        dialog_id = int(parts[1])
        reply_text = parts[2]
        
        with get_db() as db:
            dialog = db.query(Dialog).filter(Dialog.id == dialog_id).first()
            
            if not dialog:
                await message.answer(f"❌ Диалог с ID {dialog_id} не найден")
                return
            
            # Сохраняем сообщение от человека (админа)
            msg = DialogMessage(
                dialog_id=dialog_id,
                sender="human",  # human — значит ответил человек, не бот
                text=reply_text
            )
            db.add(msg)
            
            await message.answer(
                f"✅ Ответ отправлен в диалог #{dialog_id}\n"
                f"Покупатель: {dialog.buyer_name}\n"
                f"Сообщение: {reply_text}\n\n"
                f"⚠️ Это сообщение отправлено вручную, минуя ИИ."
            )
            
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат. Используйте: /reply ID текст")

# ============================================
# ИЗМЕНЕНИЕ СТАТУСА ДИАЛОГА
# ============================================
@router.message(Command("status"))
async def cmd_status(message: Message):
    """
    Меняет статус диалога: active / sold / closed.
    Формат: /status ID_диалога статус
    
    Примеры:
    /status 1 sold — отметить как проданный
    /status 1 closed — закрыть диалог
    """
    if not is_admin(message.from_user.id):
        return
    
    try:
        parts = message.text.split()
        if len(parts) != 3:
            await message.answer(
                "❌ Формат: /status ID_диалога статус\n"
                "Статусы: active (активный), sold (продан), closed (закрыт)\n"
                "Пример: /status 1 sold"
            )
            return
        
        dialog_id = int(parts[1])
        new_status = parts[2].lower()
        
        # Проверяем допустимые статусы
        if new_status not in ["active", "sold", "closed"]:
            await message.answer("❌ Допустимые статусы: active, sold, closed")
            return
        
        with get_db() as db:
            dialog = db.query(Dialog).filter(Dialog.id == dialog_id).first()
            
            if not dialog:
                await message.answer(f"❌ Диалог с ID {dialog_id} не найден")
                return
            
            old_status = dialog.status
            dialog.status = new_status
            
            # Если статус "продан" — помечаем товар как недоступный
            if new_status == "sold" and dialog.product:
                dialog.product.is_available = 0
                await message.answer(f"📱 Товар «{dialog.product.name}» автоматически снят с продажи")
            
            await message.answer(
                f"✅ Статус диалога #{dialog_id} изменён:\n"
                f"{old_status} ➜ {new_status}"
            )
            
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат. Используйте: /status ID статус")

# ============================================
# ДОБАВЛЕНИЕ ТОВАРА (ПОШАГОВЫЙ FSM)
# ============================================

@router.message(Command("add_product"))
async def cmd_add_product(message: Message, state: FSMContext):
    """
    Запускает процесс добавления товара.
    Бот будет по шагам запрашивать: название, цену, мин.цену, состояние, описание.
    """
    if not is_admin(message.from_user.id):
        return
    
    await message.answer(
        "📱 **ДОБАВЛЕНИЕ ТОВАРА**\n\n"
        "Шаг 1/5: Введи название товара\n"
        "Пример: iPhone 15 Pro 256GB\n\n"
        "Для отмены: /cancel"
    )
    await state.set_state(ProductStates.waiting_for_name)

@router.message(ProductStates.waiting_for_name)
async def process_name(message: Message, state: FSMContext):
    """Шаг 1: Сохраняем название товара"""
    # Сохраняем название во временное хранилище FSM
    await state.update_data(name=message.text)
    
    await message.answer(
        f"✅ Название: {message.text}\n\n"
        "Шаг 2/5: Введи цену в рублях (только число)\n"
        "Пример: 89990"
    )
    await state.set_state(ProductStates.waiting_for_price)

@router.message(ProductStates.waiting_for_price)
async def process_price(message: Message, state: FSMContext):
    """Шаг 2: Сохраняем цену (с проверкой что это число)"""
    try:
        price = float(message.text)
        
        # Проверка на адекватность цены
        if price <= 0:
            await message.answer("❌ Цена должна быть больше нуля! Введи ещё раз:")
            return
        if price > 10000000:
            await message.answer("❌ Слишком большая цена. Введи ещё раз:")
            return
        
        await state.update_data(price=price)
        
        await message.answer(
            f"✅ Цена: {price:,.0f} ₽\n\n"
            "Шаг 3/5: Введи минимальную цену при торге (только число)\n"
            "Это цена, ниже которой не опускаемся при торге.\n"
            "Пример: 80000"
        )
        await state.set_state(ProductStates.waiting_for_min_price)
        
    except ValueError:
        await message.answer("❌ Нужно ввести число! Попробуй ещё раз.\nПример: 89990")

@router.message(ProductStates.waiting_for_min_price)
async def process_min_price(message: Message, state: FSMContext):
    """Шаг 3: Сохраняем минимальную цену (проверяем что не выше обычной)"""
    try:
        min_price = float(message.text)
        data = await state.get_data()  # Получаем ранее сохранённые данные
        
        # Минимальная цена не может быть выше обычной
        if min_price > data['price']:
            await message.answer(
                f"❌ Минимальная цена ({min_price}) не может быть выше обычной ({data['price']})!\n"
                "Введи другое число:"
            )
            return
        
        if min_price < 0:
            await message.answer("❌ Цена не может быть отрицательной! Введи ещё раз:")
            return
        
        await state.update_data(min_price=min_price)
        
        await message.answer(
            f"✅ Мин. цена при торге: {min_price:,.0f} ₽\n\n"
            "Шаг 4/5: Выбери состояние товара:\n"
            "1 — Идеальное (новый, запечатан)\n"
            "2 — Отличное (как новый, без следов)\n"
            "3 — Хорошее (есть мелкие следы)\n"
            "4 — Среднее (заметные следы использования)\n"
            "5 — Есть дефекты (требует ремонта)\n\n"
            "Введи цифру от 1 до 5:"
        )
        await state.set_state(ProductStates.waiting_for_condition)
        
    except ValueError:
        await message.answer("❌ Нужно ввести число! Попробуй ещё раз.")

@router.message(ProductStates.waiting_for_condition)
async def process_condition(message: Message, state: FSMContext):
    """Шаг 4: Сохраняем состояние товара (выбор из списка)"""
    # Словарь соответствия цифр и описаний состояния
    conditions = {
        "1": "Идеальное (новый, запечатан)",
        "2": "Отличное (как новый)",
        "3": "Хорошее (мелкие следы)",
        "4": "Среднее (заметные следы)",
        "5": "Есть дефекты"
    }
    
    user_choice = message.text.strip()
    condition = conditions.get(user_choice)
    
    if not condition:
        await message.answer("❌ Введи число от 1 до 5!")
        return
    
    await state.update_data(condition=condition)
    
    await message.answer(
        f"✅ Состояние: {condition}\n\n"
        "Шаг 5/5: Введи описание товара\n"
        "Что включено в комплект, особенности, характеристики.\n"
        "Пример: Полный комплект, коробка, чек, гарантия до декабря 2025"
    )
    await state.set_state(ProductStates.waiting_for_description)

@router.message(ProductStates.waiting_for_description)
async def process_description(message: Message, state: FSMContext):
    """Шаг 5 (финальный): Сохраняем описание и добавляем товар в БД"""
    # Получаем все собранные данные
    data = await state.get_data()
    
    # Сохраняем товар в базу данных
    with get_db() as db:
        product = Product(
            name=data['name'],
            price=data['price'],
            min_price=data['min_price'],
            condition=data['condition'],
            description=message.text,
            reason_selling="Новый товар",  # По умолчанию для дропшиппинга
            is_available=1  # Товар доступен для продажи
        )
        db.add(product)
        db.flush()  # Получаем ID товара сразу после добавления
    
    # Очищаем состояние FSM — добавление завершено
    await state.clear()
    
    # Показываем итоговую карточку товара
    await message.answer(
        "🎉 **ТОВАР ДОБАВЛЕН!**\n\n"
        f"📱 {data['name']}\n"
        f"💰 Цена: {data['price']:,.0f} ₽\n"
        f"🔻 Мин. цена: {data['min_price']:,.0f} ₽\n"
        f"📋 Состояние: {data['condition']}\n"
        f"📝 Описание: {message.text}\n\n"
        "Что дальше?\n"
        "/add_product — добавить ещё товар\n"
        "/products — посмотреть все товары\n"
        "/test_dialog — протестировать ИИ-продавца\n"
        "/admin — в админ-панель"
    )

# ============================================
# ПРОСМОТР ВСЕХ ТОВАРОВ
# ============================================
@router.message(Command("products"))
async def cmd_products(message: Message):
    """
    Показывает список всех доступных товаров.
    Доступно всем пользователям, не только админам.
    """
    with get_db() as db:
        # Получаем только доступные товары (is_available = 1)
        products = db.query(Product).filter(Product.is_available == 1).all()
    
    if not products:
        await message.answer(
            "📦 Товаров пока нет.\n\n"
            "Добавь первый товар через /add_product"
        )
        return
    
    text = f"📱 **ТОВАРЫ В НАЛИЧИИ** ({len(products)} шт.)\n\n"
    
    for p in products:
        text += (
            f"🔹 ID: {p.id} | {p.name}\n"
            f"   💰 {p.price:,.0f} ₽ (мин: {p.min_price:,.0f} ₽)\n"
            f"   📋 {p.condition}\n"
            f"   📝 {p.description}\n\n"
        )
    
    text += "Для удаления: /delete_product"
    
    # Разбиваем длинное сообщение, если товаров много
    if len(text) > 4000:
        # Отправляем по частям
        for i in range(0, len(text), 4000):
            await message.answer(text[i:i+4000])
    else:
        await message.answer(text)

# ============================================
# УДАЛЕНИЕ ТОВАРА
# ============================================
@router.message(Command("delete_product"))
async def cmd_delete_product(message: Message):
    """Показывает инструкцию по удалению товара"""
    if not is_admin(message.from_user.id):
        return
    
    await message.answer(
        "🗑 **УДАЛЕНИЕ ТОВАРА**\n\n"
        "Используй команду: /del ID_товара\n\n"
        "Пример: /del 1\n\n"
        "ID товара можно узнать в /products\n"
        "Товар будет снят с продажи (не удалён физически)."
    )

@router.message(Command("del"))
async def cmd_del(message: Message):
    """
    Мягкое удаление товара — помечает is_available = 0.
    Товар остаётся в БД для истории, но не показывается покупателям.
    Формат: /del ID_товара
    """
    if not is_admin(message.from_user.id):
        return
    
    try:
        # Извлекаем ID товара из команды
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("❌ Укажи ID товара. Пример: /del 1")
            return
        
        product_id = int(parts[1])
        
        with get_db() as db:
            product = db.query(Product).filter(Product.id == product_id).first()
            
            if not product:
                await message.answer(f"❌ Товар с ID {product_id} не найден")
                return
            
            if product.is_available == 0:
                await message.answer(f"⚠️ Товар «{product.name}» уже снят с продажи")
                return
            
            # Мягкое удаление — просто скрываем товар
            product.is_available = 0
            await message.answer(
                f"✅ Товар «{product.name}» снят с продажи.\n"
                f"Он остался в базе для истории."
            )
            
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат. Используй: /del ID")

# ============================================
# ВОССТАНОВЛЕНИЕ ТОВАРА
# ============================================
@router.message(Command("restore"))
async def cmd_restore(message: Message):
    """
    Возвращает скрытый товар обратно в продажу.
    Формат: /restore ID_товара
    """
    if not is_admin(message.from_user.id):
        return
    
    try:
        parts = message.text.split()
        if len(parts) < 2:
            await message.answer("❌ Укажи ID товара. Пример: /restore 1")
            return
        
        product_id = int(parts[1])
        
        with get_db() as db:
            product = db.query(Product).filter(Product.id == product_id).first()
            
            if not product:
                await message.answer(f"❌ Товар с ID {product_id} не найден")
                return
            
            if product.is_available == 1:
                await message.answer(f"⚠️ Товар «{product.name}» уже в продаже")
                return
            
            product.is_available = 1
            await message.answer(f"✅ Товар «{product.name}» возвращён в продажу")
            
    except (ValueError, IndexError):
        await message.answer("❌ Неверный формат. Используй: /restore ID")

# ============================================
# ПРОСМОТР СКРЫТЫХ ТОВАРОВ
# ============================================
@router.message(Command("hidden"))
async def cmd_hidden(message: Message):
    """Показывает список скрытых (удалённых) товаров"""
    if not is_admin(message.from_user.id):
        return
    
    with get_db() as db:
        products = db.query(Product).filter(Product.is_available == 0).all()
    
    if not products:
        await message.answer("📦 Нет скрытых товаров")
        return
    
    text = "📦 **СКРЫТЫЕ ТОВАРЫ**\n\n"
    for p in products:
        text += f"🔹 ID: {p.id} | {p.name} — {p.price:,.0f} ₽\n"
    
    text += "\nДля восстановления: /restore ID"
    await message.answer(text)

# ============================================
# ПРОСМОТР НАСТРОЕК
# ============================================
@router.message(Command("settings"))
async def cmd_settings(message: Message):
    """
    Показывает текущие настройки продавца:
    город, место встречи, телефон, график работы.
    """
    with get_db() as db:
        settings = db.query(Setting).all()
    
    if not settings:
        await message.answer(
            "⚙️ Настройки не заданы.\n"
            "Используй /start для первичной настройки."
        )
        return
    
    text = "⚙️ **НАСТРОЙКИ ПРОДАВЦА**\n\n"
    
    # Красивые названия для ключей настроек
    labels = {
        "city": "🏙 Город",
        "meeting_point": "📍 Место встречи",
         "avito_delivery": "🛵 Авито Доставка", 
        "phone": "📞 Телефон",
        "work_hours_start": "🕐 Начало работы",
        "work_hours_end": "🕘 Конец работы"
    }
    
    for setting in settings:
        label = labels.get(setting.key, setting.key)
        text += f"{label}: {setting.value}\n"
    
    text += "\nДля изменения: /set параметр значение"
    await message.answer(text)

# ============================================
# ИЗМЕНЕНИЕ НАСТРОЕК
# ============================================
@router.message(Command("set"))
async def cmd_set(message: Message):
    """
    Изменяет конкретную настройку.
    Формат: /set ключ значение
    
    Примеры:
    /set city Москва
    /set meeting_point м. Пушкинская, ТЦ Европа
    /set phone +79991234567
    /set work_hours_start 10
    /set work_hours_end 20
    """
    if not is_admin(message.from_user.id):
        return
    
    try:
        parts = message.text.split(maxsplit=2)
        if len(parts) < 3:
            await message.answer(
                "❌ Формат: /set параметр значение\n\n"
                "Примеры:\n"
                "/set city Москва\n"
                "/set phone +79991234567\n"
                "/set work_hours_start 10"
            )
            return
        
        key = parts[1].lower()
        value = parts[2]
        
        # Список допустимых настроек
        allowed_keys = ["city", "meeting_point", "phone", "work_hours_start", "work_hours_end"]
        
        if key not in allowed_keys:
            await message.answer(
                f"❌ Неизвестный параметр: {key}\n"
                f"Допустимые: {', '.join(allowed_keys)}"
            )
            return
        
        # Проверка для числовых значений
        if key in ["work_hours_start", "work_hours_end"]:
            if not value.isdigit() or int(value) < 0 or int(value) > 23:
                await message.answer("❌ Часы работы должны быть числом от 0 до 23")
                return
        
        # Сохраняем настройку
        with get_db() as db:
            setting = db.query(Setting).filter(Setting.key == key).first()
            if setting:
                old_value = setting.value
                setting.value = value
                await message.answer(f"✅ {key}: {old_value} ➜ {value}")
            else:
                setting = Setting(key=key, value=value)
                db.add(setting)
                await message.answer(f"✅ {key} установлено: {value}")
                
    except (ValueError, IndexError):
        await message.answer("❌ Ошибка формата. Используйте: /set ключ значение")

# ============================================
# СБРОС НАСТРОЕК
# ============================================
@router.message(Command("reset"))
async def cmd_reset(message: Message):
    """
    Полный сброс всех настроек.
    Требует подтверждения — нужно написать "да" после команды.
    Формат: /reset да
    """
    if not is_admin(message.from_user.id):
        return
    
    parts = message.text.split()
    
    if len(parts) < 2 or parts[1].lower() != "да":
        await message.answer(
            "⚠️ **СБРОС НАСТРОЕК**\n\n"
            "Это удалит ВСЕ настройки продавца.\n"
            "Товары и диалоги сохранятся.\n\n"
            "Для подтверждения напиши: /reset да"
        )
        return
    
    with get_db() as db:
        db.query(Setting).delete()
        await message.answer("✅ Все настройки сброшены. Используй /start для новой настройки.")

# ============================================
# ОЧИСТКА ТЕСТОВЫХ ДИАЛОГОВ
# ============================================
@router.message(Command("clear_tests"))
async def cmd_clear_tests(message: Message):
    """
    Удаляет все тестовые диалоги (с test_ в avito_chat_id).
    Полезно для очистки после тестирования.
    """
    if not is_admin(message.from_user.id):
        return
    
    with get_db() as db:
        test_dialogs = db.query(Dialog).filter(Dialog.avito_chat_id.like("test_%")).all()
        count = len(test_dialogs)
        
        for dialog in test_dialogs:
            db.delete(dialog)
        
        await message.answer(f"✅ Удалено тестовых диалогов: {count}")

# ============================================
# ПОМОЩЬ ПО АДМИН-КОМАНДАМ
# ============================================
@router.message(Command("help"))
async def cmd_help(message: Message):
    """Показывает справку по всем доступным командам"""
    await message.answer(
        "📚 **КОМАНДЫ БОТА**\n\n"
        "🛒 **Товары:**\n"
        "/add_product — добавить товар\n"
        "/products — список товаров\n"
        "/delete_product — удалить товар\n"
        "/del ID — удалить товар по ID\n"
        "/restore ID — восстановить товар\n"
        "/hidden — скрытые товары\n\n"
        "💬 **Диалоги:**\n"
        "/dialogs — активные диалоги\n"
        "/reply ID текст — ответить вручную\n"
        "/status ID статус — сменить статус\n"
        "/test_dialog — тест ИИ-продавца\n\n"
        "⚙️ **Настройки:**\n"
        "/settings — посмотреть настройки\n"
        "/set ключ значение — изменить\n"
        "/reset да — сбросить настройки\n\n"
        "📊 **Аналитика:**\n"
        "/stats — статистика бота\n\n"
        "🔧 **Система:**\n"
        "/admin — админ-панель\n"
        "/cancel — отменить действие\n"
        "/clear_tests — удалить тестовые диалоги\n"
        "/help — эта справка"
    )