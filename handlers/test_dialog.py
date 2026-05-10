# ============================================
# ТЕСТОВЫЙ ДИАЛОГ С ИИ-ПРОДАВЦОМ
# Симуляция покупателя прямо в Telegram
# Админ пишет вопрос — ИИ отвечает как продавец на Авито
# ============================================

from aiogram import Router, F
from aiogram.types import Message
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from database.db import get_db
from database.models import Dialog, Message as DialogMessage, Product
from services.ai_service import ai_service
from config import config
import time
import logging

router = Router()

# ============================================
# СОСТОЯНИЯ FSM ДЛЯ ТЕСТОВОГО ДИАЛОГА
# ============================================
class TestDialogStates(StatesGroup):
    """Состояния тестового диалога"""
    waiting_for_product = State()  # Выбор товара для диалога
    in_dialog = State()            # Активный диалог (ждём вопросы)

# ============================================
# ПРОВЕРКА ПРАВ АДМИНИСТРАТОРА
# ============================================
def is_admin(user_id: int) -> bool:
    """Проверяет, есть ли пользователь в списке админов"""
    return str(user_id) in config.ADMIN_IDS

# ============================================
# ЗАПУСК ТЕСТОВОГО ДИАЛОГА
# ============================================
@router.message(Command("test_dialog"))
async def cmd_test_dialog(message: Message, state: FSMContext):
    # ... проверки админа и ключа ...
    
    # ============================================
    # ВАЖНО: получаем товары и сразу сохраняем данные в список словарей
    # Нельзя использовать объекты Product вне with get_db()
    # ============================================
    with get_db() as db:
        products = db.query(Product).filter(Product.is_available == 1).all()
        
        # Сохраняем данные в простые словари (не объекты SQLAlchemy!)
        products_data = []
        for p in products:
            products_data.append({
                "id": p.id,
                "name": p.name,
                "price": p.price
            })
    
    if not products_data:
        await message.answer("❌ Нет товаров для теста.\nДобавь через /add_product")
        return
    
    # Формируем список, используя сохранённые данные
    text = "🎭 **ТЕСТОВЫЙ РЕЖИМ ИИ-ПРОДАВЦА**\n\n"
    text += "Выбери товар:\n\n"
    text += "0 — Без товара\n"
    
    for p in products_data:
        text += f"{p['id']} — {p['name']} | {p['price']:,.0f} ₽\n"
    
    text += "\nВведи ID товара:"
    
    await message.answer(text)
    await state.set_state(TestDialogStates.waiting_for_product)

# ============================================
# ОБРАБОТКА ВЫБОРА ТОВАРА
# ============================================
@router.message(TestDialogStates.waiting_for_product)
async def process_product_choice(message: Message, state: FSMContext):
    """
    Принимает ID товара, создаёт тестовый диалог в БД,
    и переводит в режим общения.
    """
    # Проверяем, не команда ли это
    if message.text.startswith("/"):
        await message.answer("❌ Сначала выбери товар или нажми /cancel для отмены")
        return
    
    # Пробуем распарсить ID товара
    try:
        product_id = int(message.text.strip())
    except ValueError:
        await message.answer(
            "❌ Введи число — ID товара из списка!\n"
            "Или 0 для диалога без товара.\n"
            "Для отмены: /cancel"
        )
        return
    
    # ============================================
    # ВАЖНО: Все данные товара сохраняем в переменные СРАЗУ
    # Нельзя использовать объект product вне сессии БД
    # ============================================
    with get_db() as db:
        if product_id != 0:
            # Ищем товар в БД
            product = db.query(Product).filter(
                Product.id == product_id,
                Product.is_available == 1
            ).first()
            
            if not product:
                await message.answer(
                    f"❌ Товар с ID {product_id} не найден.\n"
                    "Введи другой ID или 0 для диалога без товара:"
                )
                return
            
            # === СОХРАНЯЕМ ДАННЫЕ В ПЕРЕМЕННЫЕ (пока сессия открыта) ===
            product_name = product.name
            product_price = product.price
            product_min_price = product.min_price
            product_condition = product.condition
            product_description = product.description
        else:
            # Диалог без товара
            product_name = "без товара"
            product_price = 0
            product_min_price = 0
            product_condition = ""
            product_description = ""
        
        # ============================================
        # Создаём тестовый диалог в БД
        # ============================================
        dialog = Dialog(
            # Уникальный ID чата: test_ + Telegram ID + ID товара + timestamp
            avito_chat_id=f"test_{message.from_user.id}_{product_id}_{int(time.time())}",
            buyer_name="🧑 Тестовый покупатель",
            product_id=product_id if product_id != 0 else None,
            status="active"
        )
        db.add(dialog)
        db.flush()  # Получаем ID диалога сразу
        
        # ============================================
        # Сохраняем ВСЁ в FSM (не объекты БД, а простые типы!)
        # ============================================
        await state.update_data(
            dialog_id=dialog.id,
            product_id=product_id,
            product_name=product_name,
            product_price=product_price,
            product_min_price=product_min_price,
            product_condition=product_condition,
            product_description=product_description
        )
    
    # ============================================
    # Показываем информацию о начале диалога
    # Используем сохранённые переменные, не объект product
    # ============================================
    price_text = f"{product_price:,.0f} ₽".replace(",", " ") if product_price > 0 else "—"
    min_price_text = f"{product_min_price:,.0f} ₽".replace(",", " ") if product_min_price > 0 else "—"
    
    await message.answer(
        "✅ **ТЕСТОВЫЙ ДИАЛОГ ЗАПУЩЕН**\n\n"
        f"📱 Товар: {product_name}\n"
        f"💰 Цена: {price_text}\n"
        f"🔻 Минимальная: {min_price_text}\n"
        f"📋 Состояние: {product_condition}\n"
        f"📝 Описание: {product_description}\n\n"
        "🎯 **Ты — покупатель.** Пиши вопросы как в чате Авито.\n"
        "🤖 **Бот — ИИ-продавец.** Отвечает по правилам из настроек.\n\n"
        "📝 **Примеры вопросов:**\n"
        "• Здравствуйте, товар ещё в наличии?\n"
        "• А можно дешевле?\n"
        "• Какое состояние? Есть дефекты?\n"
        "• Где можно встретиться?\n"
        "• А доставка есть?\n"
        "• Почему продаёте?\n"
        "• Можно позвонить?\n\n"
        "🚪 Для выхода: /end_test\n"
        "❌ Для отмены: /cancel"
    )
    
    # Переходим в состояние активного диалога
    await state.set_state(TestDialogStates.in_dialog)

# ============================================
# ОБРАБОТКА СООБЩЕНИЙ В ТЕСТОВОМ ДИАЛОГЕ
# Это главный обработчик — здесь происходит магия ИИ
# ============================================
@router.message(TestDialogStates.in_dialog)
async def process_test_message(message: Message, state: FSMContext):
    """
    Получает вопрос от админа (как будто от покупателя),
    отправляет его в DeepSeek API с промптом продавца,
    и возвращает ответ ИИ.
    """
    
    # ============================================
    # Проверка команд выхода
    # ============================================
    if message.text == "/end_test":
        await end_test_dialog(message, state)
        return
    
    if message.text == "/cancel":
        await state.clear()
        await message.answer("❌ Тестовый диалог завершён (отмена)")
        return
    
    # Если это другая команда — предупреждаем
    if message.text.startswith("/"):
        await message.answer(
            "⚠️ В тестовом режиме команды не работают.\n"
            "Пиши вопросы как покупатель или /end_test для выхода."
        )
        return
    
    # ============================================
    # Получаем данные диалога из FSM
    # ============================================
    data = await state.get_data()
    dialog_id = data.get('dialog_id')
    product_name = data.get('product_name', 'не выбран')
    
    if not dialog_id:
        await message.answer("❌ Ошибка: диалог не найден. Начни заново: /test_dialog")
        await state.clear()
        return
    
    # ============================================
    # Шаг 1: Сохраняем сообщение "покупателя" в БД
    # ============================================
    with get_db() as db:
        buyer_msg = DialogMessage(
            dialog_id=dialog_id,
            sender="buyer",  # Сообщение от покупателя
            text=message.text
        )
        db.add(buyer_msg)
    
    # ============================================
    # Шаг 2: Отправляем индикатор "печатает..."
    # ============================================
    await message.bot.send_chat_action(message.chat.id, "typing")
    
    # ============================================
    # Шаг 3: Получаем ответ от ИИ (DeepSeek)
    # ============================================
    start_time = time.time()
    
    try:
        # Главный вызов — обращение к DeepSeek API
        # ai_service.generate_response():
        # 1. Формирует системный промпт продавца
        # 2. Добавляет историю диалога (последние 10 сообщений)
        # 3. Отправляет в DeepSeek и получает ответ
        ai_response = await ai_service.generate_response(dialog_id, message.text)
        elapsed = time.time() - start_time
        
    except Exception as e:
        # Если что-то пошло не так с API
        ai_response = "Извините, произошла техническая ошибка. Пожалуйста, попробуйте позже."
        elapsed = 0
        logging.error(f"Ошибка DeepSeek API: {e}")
    
    # ============================================
    # Шаг 4: Сохраняем ответ ИИ в БД
    # ============================================
    with get_db() as db:
        bot_msg = DialogMessage(
            dialog_id=dialog_id,
            sender="bot",  # Сообщение от бота (ИИ)
            text=ai_response
        )
        db.add(bot_msg)
    
    # ============================================
    # Шаг 5: Отправляем ответ админу
    # ============================================
    response_text = (
        f"🤖 **ИИ-ПРОДАВЕЦ** (ответил за {elapsed:.1f}с)\n"
        f"{'─' * 35}\n"
        f"{ai_response}\n"
        f"{'─' * 35}\n"
        f"📱 Товар: {product_name}\n"
        f"💬 Продолжай задавать вопросы или /end_test для выхода"
    )
    
    await message.answer(response_text)


# ============================================
# КОМАНДА /end_test — ЗАВЕРШЕНИЕ ДИАЛОГА
# ============================================
@router.message(Command("end_test"))
async def cmd_end_test(message: Message, state: FSMContext):
    """Завершает тестовый диалог по команде"""
    current_state = await state.get_state()
    if current_state == TestDialogStates.in_dialog:
        await end_test_dialog(message, state)
    else:
        await message.answer("🤷 Нет активного тестового диалога")


# ============================================
# ФУНКЦИЯ ЗАВЕРШЕНИЯ ТЕСТОВОГО ДИАЛОГА
# ============================================
async def end_test_dialog(message: Message, state: FSMContext):
    """
    Корректно завершает тестовый диалог.
    Показывает краткую статистику диалога.
    """
    data = await state.get_data()
    dialog_id = data.get('dialog_id')
    product_name = data.get('product_name', 'не выбран')
    
    # Собираем статистику диалога
    if dialog_id:
        with get_db() as db:
            dialog = db.query(Dialog).filter(Dialog.id == dialog_id).first()
            
            if dialog:
                # Считаем сообщения по типам
                all_messages = dialog.messages
                buyer_msgs = len([m for m in all_messages if m.sender == "buyer"])
                bot_msgs = len([m for m in all_messages if m.sender == "bot"])
                total_msgs = buyer_msgs + bot_msgs
                
                # Меняем статус диалога на closed (завершён)
                dialog.status = "closed"
                
                await message.answer(
                    "✅ **ТЕСТОВЫЙ ДИАЛОГ ЗАВЕРШЁН**\n\n"
                    f"📱 Товар: {product_name}\n\n"
                    f"📊 Статистика диалога:\n"
                    f"• Вопросов: {buyer_msgs}\n"
                    f"• Ответов ИИ: {bot_msgs}\n"
                    f"• Всего сообщений: {total_msgs}\n\n"
                    "🎭 Новый тест: /test_dialog\n"
                    "📊 Общая статистика: /stats\n"
                    "🔧 Админ-панель: /admin"
                )
            else:
                await message.answer("⚠️ Диалог не найден в базе данных")
    else:
        await message.answer("⚠️ Нет данных о диалоге")
    
    # Очищаем состояние FSM
    await state.clear()


# ============================================
# КОМАНДА /takeover — РУЧНОЕ ВМЕШАТЕЛЬСТВО (заглушка)
# ============================================
@router.message(Command("takeover"))
async def cmd_takeover(message: Message, state: FSMContext):
    """
    Позволяет админу перехватить управление диалогом.
    Следующее сообщение админа отправится напрямую покупателю, минуя ИИ.
    Пока не реализовано в тестовом режиме.
    """
    if not is_admin(message.from_user.id):
        return
    
    current_state = await state.get_state()
    if current_state != TestDialogStates.in_dialog:
        await message.answer("🤷 Нет активного тестового диалога")
        return
    
    await message.answer(
        "🔄 **Режим ручного управления**\n\n"
        "Пока не реализован в тестовом режиме.\n"
        "Для реальных диалогов используй /reply\n\n"
        "Продолжай тест или /end_test для выхода"
    )