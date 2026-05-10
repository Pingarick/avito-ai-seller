# ============================================
# НАЧАЛЬНАЯ НАСТРОЙКА ПРОДАВЦА
# Пошаговый FSM: город → место встречи → доставка → телефон → график
# ============================================

from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.db import get_db
from database.models import Setting

router = Router()

# ============================================
# СОСТОЯНИЯ FSM ДЛЯ НАСТРОЙКИ
# ============================================
class SetupStates(StatesGroup):
    """Пошаговая настройка продавца: 6 шагов"""
    waiting_for_city = State()          # Шаг 1: Город
    waiting_for_meeting_point = State() # Шаг 2: Место встречи
    waiting_for_delivery = State()      # Шаг 3: Авито Доставка (да/нет)
    waiting_for_phone = State()         # Шаг 4: Телефон
    waiting_for_work_start = State()    # Шаг 5: Начало работы
    waiting_for_work_end = State()      # Шаг 6: Конец работы

# ============================================
# /start — ПЕРВЫЙ ЗАПУСК ИЛИ ПОВТОРНАЯ НАСТРОЙКА
# ============================================
@router.message(Command("start"))
async def cmd_start(message: Message, state: FSMContext):
    """
    Если настроек нет — запускает пошаговую настройку.
    Если настройки есть — показывает меню команд.
    """
    # Сбрасываем предыдущее состояние если было
    await state.clear()
    
    # Проверяем, есть ли уже настройки в БД
    with get_db() as db:
        settings_count = db.query(Setting).count()
    
    if settings_count == 0:
        # Настроек нет — запускаем FSM
        await message.answer(
            "👋 **Добро пожаловать!**\n\n"
            "Давай настроим твоего ИИ-продавца для Авито.\n"
            "Это займёт 1 минуту.\n\n"
            "🏙 **Шаг 1/6: Укажи город продажи**\n"
            "Пример: Москва"
        )
        await state.set_state(SetupStates.waiting_for_city)
    else:
        # Настройки уже есть — показываем меню
        await message.answer(
            "✅ **Бот настроен и готов к работе!**\n\n"
            "📋 Команды:\n"
            "/admin — панель управления\n"
            "/products — посмотреть товары\n"
            "/stats — статистика\n"
            "/settings — текущие настройки\n\n"
            "🔄 Для перенастройки: /setup"
        )

# ============================================
# /setup — ПЕРЕНАСТРОЙКА (удаляет старые настройки)
# ============================================
@router.message(Command("setup"))
async def cmd_setup(message: Message, state: FSMContext):
    """Сбрасывает все настройки и запускает новую настройку"""
    await state.clear()
    
    # Удаляем все старые настройки
    with get_db() as db:
        db.query(Setting).delete()
    
    await message.answer(
        "🔄 **Перенастройка**\n\n"
        "Старые настройки удалены.\n\n"
        "🏙 **Шаг 1/6: Укажи город продажи**\n"
        "Пример: Москва"
    )
    await state.set_state(SetupStates.waiting_for_city)

# ============================================
# ШАГ 1: ГОРОД
# ============================================
@router.message(SetupStates.waiting_for_city)
async def process_city(message: Message, state: FSMContext):
    """Сохраняет город продажи"""
    city = message.text.strip()
    
    # Проверка: не слишком короткое название
    if len(city) < 2:
        await message.answer("❌ Слишком короткое название. Введи нормально:")
        return
    
    with get_db() as db:
        setting = Setting(key="city", value=city)
        db.add(setting)
    
    await message.answer(
        f"✅ Город: **{city}**\n\n"
        "📍 **Шаг 2/6: Укажи место встречи**\n"
        "Это основное место, где ты встречаешься с покупателями.\n"
        "Можно указать район или несколько мест через запятую.\n\n"
        "Примеры:\n"
        "• м. Пушкинская, выход 3\n"
        "• ТЦ Европа, фудкорт\n"
        "• Центр, любое метро в пределах кольца"
    )
    await state.set_state(SetupStates.waiting_for_meeting_point)

# ============================================
# ШАГ 2: МЕСТО ВСТРЕЧИ
# ============================================
@router.message(SetupStates.waiting_for_meeting_point)
async def process_meeting_point(message: Message, state: FSMContext):
    """Сохраняет место встречи"""
    meeting_point = message.text.strip()
    
    if len(meeting_point) < 3:
        await message.answer("❌ Слишком коротко. Напиши подробнее:")
        return
    
    with get_db() as db:
        setting = Setting(key="meeting_point", value=meeting_point)
        db.add(setting)
    
    await message.answer(
        f"✅ Место встречи: **{meeting_point}**\n\n"
        "🛵 **Шаг 3/6: Авито Доставка**\n\n"
        "Подключить Авито Доставку?\n"
        "• Если **да** — покупатели из других городов смогут заказать через Авито.\n"
        "• Если **нет** — только личные встречи в твоём городе.\n\n"
        "Напиши: **да** или **нет**"
    )
    await state.set_state(SetupStates.waiting_for_delivery)

# ============================================
# ШАГ 3: АВИТО ДОСТАВКА
# ============================================
@router.message(SetupStates.waiting_for_delivery)
async def process_delivery(message: Message, state: FSMContext):
    """Сохраняет настройку Авито Доставки"""
    answer = message.text.lower().strip()
    
    if answer in ["да", "yes", "1", "+", "ок", "подключить", "включить"]:
        delivery = "yes"
        delivery_text = "✅ ВКЛЮЧЕНА"
    elif answer in ["нет", "no", "0", "-", "не надо", "отключить"]:
        delivery = "no"
        delivery_text = "❌ ВЫКЛЮЧЕНА"
    else:
        await message.answer("❌ Не понял. Напиши **да** или **нет**:")
        return
    
    with get_db() as db:
        setting = Setting(key="avito_delivery", value=delivery)
        db.add(setting)
    
    await message.answer(
        f"🛵 Авито Доставка: **{delivery_text}**\n\n"
        "📞 **Шаг 4/6: Укажи номер телефона**\n"
        "Бот будет давать этот номер, если покупатель хочет позвонить.\n\n"
        "Пример: +79991234567"
    )
    await state.set_state(SetupStates.waiting_for_phone)

# ============================================
# ШАГ 4: ТЕЛЕФОН
# ============================================
@router.message(SetupStates.waiting_for_phone)
async def process_phone(message: Message, state: FSMContext):
    """Сохраняет номер телефона"""
    phone = message.text.strip()
    
    # Минимальная проверка: есть ли цифры
    if not any(c.isdigit() for c in phone):
        await message.answer("❌ Введи нормальный номер телефона:")
        return
    
    with get_db() as db:
        setting = Setting(key="phone", value=phone)
        db.add(setting)
    
    await message.answer(
        f"✅ Телефон: **{phone}**\n\n"
        "🕐 **Шаг 5/6: Во сколько начинаешь работать?**\n"
        "В это время бот будет отвечать как обычно.\n"
        "До этого времени — писать «не у телефона».\n\n"
        "Введи число от 0 до 23:\n"
        "Пример: 10 (значит в 10:00)"
    )
    await state.set_state(SetupStates.waiting_for_work_start)

# ============================================
# ШАГ 5: НАЧАЛО РАБОТЫ
# ============================================
@router.message(SetupStates.waiting_for_work_start)
async def process_work_start(message: Message, state: FSMContext):
    """Сохраняет время начала работы"""
    text = message.text.strip()
    
    # Проверка: это число?
    if not text.isdigit():
        await message.answer("❌ Введи число! Например: 10")
        return
    
    hour = int(text)
    
    # Проверка: часы от 0 до 23
    if hour < 0 or hour > 23:
        await message.answer("❌ Введи число от 0 до 23!")
        return
    
    with get_db() as db:
        setting = Setting(key="work_hours_start", value=text)
        db.add(setting)
    
    await message.answer(
        f"✅ Начало работы: **{hour}:00**\n\n"
        "🕘 **Шаг 6/6: Во сколько заканчиваешь?**\n"
        "После этого времени бот будет писать «отвечу завтра».\n\n"
        "Введи число от 0 до 23:\n"
        "Пример: 20 (значит в 20:00)"
    )
    await state.set_state(SetupStates.waiting_for_work_end)

# ============================================
# ШАГ 6: КОНЕЦ РАБОТЫ (ФИНАЛ)
# ============================================
@router.message(SetupStates.waiting_for_work_end)
async def process_work_end(message: Message, state: FSMContext):
    """Сохраняет время конца работы и завершает настройку"""
    text = message.text.strip()
    
    # Проверка: это число?
    if not text.isdigit():
        await message.answer("❌ Введи число! Например: 20")
        return
    
    hour = int(text)
    
    # Проверка: часы от 0 до 23
    if hour < 0 or hour > 23:
        await message.answer("❌ Введи число от 0 до 23!")
        return
    
    with get_db() as db:
        setting = Setting(key="work_hours_end", value=text)
        db.add(setting)
    
    # Получаем все настройки для финального отчёта
    all_settings = {}
    with get_db() as db:
        for s in db.query(Setting).all():
            all_settings[s.key] = s.value
    
    # Очищаем состояние FSM — настройка завершена
    await state.clear()
    
    # Формируем красивый итог
    delivery_status = "Включена ✅" if all_settings.get("avito_delivery") == "yes" else "Выключена ❌"
    
    await message.answer(
        "🎉 **НАСТРОЙКА ЗАВЕРШЕНА!**\n\n"
        "📋 **Твои настройки:**\n\n"
        f"🏙 Город: **{all_settings.get('city', '—')}**\n"
        f"📍 Встреча: **{all_settings.get('meeting_point', '—')}**\n"
        f"🛵 Доставка: **{delivery_status}**\n"
        f"📞 Телефон: **{all_settings.get('phone', '—')}**\n"
        f"🕐 Работа: **с {all_settings.get('work_hours_start', '—')}:00 до {all_settings.get('work_hours_end', '—')}:00**\n\n"
        "✅ Бот готов отвечать покупателям!\n\n"
        "📋 Что дальше:\n"
        "/add_product — добавить товары\n"
        "/test_dialog — проверить ИИ-продавца\n"
        "/admin — админ-панель\n"
        "/settings — посмотреть настройки\n"
        "/setup — перенастроить"
    )

# ============================================
# /settings — ПОКАЗАТЬ ТЕКУЩИЕ НАСТРОЙКИ
# ============================================
@router.message(Command("settings"))
async def cmd_show_settings(message: Message):
    """Показывает все текущие настройки продавца"""
    with get_db() as db:
        settings = db.query(Setting).all()
    
    if not settings:
        await message.answer(
            "⚙️ **Настройки не заданы**\n\n"
            "Используй /start для первичной настройки."
        )
        return
    
    text = "⚙️ **НАСТРОЙКИ ПРОДАВЦА**\n\n"
    
    # Красивые названия для ключей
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
        value = setting.value
        
        # Доставку показываем красиво
        if setting.key == "avito_delivery":
            value = "Включена ✅" if value == "yes" else "Выключена ❌"
        
        text += f"{label}: **{value}**\n"
    
    text += "\n🔄 Изменить: /set параметр значение"
    text += "\n🔄 Перенастроить всё: /setup"
    
    await message.answer(text)

# ============================================
# /products — ПОКАЗАТЬ ТОВАРЫ
# ============================================
@router.message(Command("products"))
async def cmd_products(message: Message):
    """Показывает список всех доступных товаров"""
    from database.models import Product
    
    with get_db() as db:
        products = db.query(Product).filter(Product.is_available == 1).all()
    
    if not products:
        await message.answer(
            "📦 **Товаров пока нет**\n\n"
            "Добавь через /add_product"
        )
        return
    
    text = f"📱 **ТОВАРЫ В НАЛИЧИИ** ({len(products)} шт.)\n\n"
    
    for p in products:
        text += (
            f"🔹 ID: {p.id} | **{p.name}**\n"
            f"   💰 {p.price:,.0f} ₽ (мин: {p.min_price:,.0f} ₽)\n"
            f"   📋 {p.condition}\n"
            f"   📝 {p.description}\n\n"
        )
    
    await message.answer(text)