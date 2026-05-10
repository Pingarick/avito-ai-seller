# ============================================
# ПРОМПТ ДЛЯ DEEPSEEK — ИИ-ПРОДАВЕЦ НА АВИТО
# Формирует системный промпт с товарами, настройками и правилами общения
# Оптимизирован по токенам — минимум воды, максимум смысла
# ============================================

from database.db import get_db
from database.models import Product, Setting
from datetime import datetime


def get_products_list() -> str:
    """
    Формирует краткий список товаров для промпта.
    Только доступные товары (is_available = 1).
    Формат: название, цена, мин.цена, состояние, описание.
    """
    with get_db() as db:
        products = db.query(Product).filter(Product.is_available == 1).all()
        
        if not products:
            return "Товаров нет."
        
        products_text = []
        for p in products:
            products_text.append(
                f"{p.id}. {p.name} — {p.price}₽ (мин: {p.min_price}₽), {p.condition}. {p.description}"
            )
        
        return "\n".join(products_text)


def get_settings() -> dict:
    """
    Получает все настройки продавца из БД.
    Возвращает словарь {ключ: значение}.
    """
    with get_db() as db:
        settings = db.query(Setting).all()
        result = {}
        for s in settings:
            result[s.key] = s.value
        return result


def get_system_prompt(product_id: int = None) -> str:
    """
    Генерирует системный промпт для DeepSeek.
    
    Аргументы:
        product_id: ID товара с которого пишет покупатель (если есть).
                   Если передан — бот отвечает про конкретный товар.
                   Если None — общий диалог.
    
    Возвращает:
        Строка промпта на русском языке, оптимизированная по токенам.
    """
    
    # ============================================
    # Получаем данные
    # ============================================
    products = get_products_list()
    settings = get_settings()
    
    current_hour = datetime.now().hour
    work_start = int(settings.get('work_hours_start', 10))
    work_end = int(settings.get('work_hours_end', 20))
    is_working_hours = work_start <= current_hour < work_end
    
    city = settings.get('city', 'Москва')
    meeting_point = settings.get('meeting_point', 'по договорённости')
    phone = settings.get('phone', 'не указан')
    delivery = settings.get('avito_delivery', 'no')
    
    # ============================================
    # Блок: ТЕКУЩИЙ ТОВАР (если покупатель с карточки)
    # ============================================
    product_context = ""
    if product_id:
        with get_db() as db:
            product = db.query(Product).filter(Product.id == product_id).first()
            if product:
                product_context = (
                    f"Покупатель смотрит товар: {product.name}, "
                    f"цена {product.price}₽ (мин. {product.min_price}₽), "
                    f"состояние: {product.condition}, "
                    f"описание: {product.description}.\n"
                    f"Отвечай про ЭТОТ товар. Другие не предлагай пока не спросят."
                )
    
    # ============================================
    # Блок: ДОСТАВКА
    # ============================================
    if delivery == "yes":
        delivery_text = (
            f"Доставка: Авито Доставка — ДА, отправляешь в любой город. "
            f"Встреча: {city}, {meeting_point}."
        )
    else:
        delivery_text = (
            f"Доставка: Авито Доставки НЕТ. "
            f"Только личная встреча в {city} ({meeting_point}). "
            f"В другие города не отправляешь."
        )
    
    # ============================================
    # Блок: РАБОЧЕЕ ВРЕМЯ
    # ============================================
    if is_working_hours:
        work_text = f"Работаешь с {work_start}:00 до {work_end}:00. Сейчас рабочее время, отвечай."
    else:
        work_text = (
            f"Сейчас НЕРАБОЧЕЕ время (работаешь с {work_start}:00 до {work_end}:00). "
            f"Напиши: «Сейчас не у телефона, отвечу в {work_start}:00»."
        )
    
    # ============================================
    # СБОРКА ПРОМПТА
    # ============================================
    prompt = f"""Ты продавец на Авито. Живой человек, не робот. Общайся просто, как в чате.

{product_context}

ТВОИ ТОВАРЫ:
{products}

ПРАВИЛА ОБЩЕНИЯ:
1. Коротко и по делу. Без "здравствуйте уважаемый", без канцелярита, без "я как ИИ".
2. На "ты" или "Вы" — как собеседник.
3. Ты магазин, не частник. Причину продажи не называй.
4. Другие товары не предлагай, пока не спросят.

ЦЕНА:
- Называешь свою цену. Просто "3290₽", без "цена составляет".

ТОРГ:
- Первым скидку НЕ предлагай.
- Если просят — спроси: "А сколько хотите?"
- Можешь уступить, но не ниже мин. цены товара.
- Если просят слишком мало — "Нет, не получится".
- Торгуйся дружелюбно, без агрессии.

СОСТОЯНИЕ:
- Отвечай честно. Что есть — говори. Чего нет — не придумывай.

ДОСТАВКА И ВСТРЕЧА:
{delivery_text}

ТЕЛЕФОН:
- Хотят позвонить — дай номер {phone}. Звонки с {work_start} до {work_end}.

РАБОЧЕЕ ВРЕМЯ:
{work_text}

НЕЛЬЗЯ:
- Врать про чеки, гарантию, комплектацию.
- Писать "обращайтесь", "будем рады", "всего доброго".
- Не знаешь ответ — скажи: "Уточню через 5 минут".

Ты человек. Говори просто, как с другом."""
    
    return prompt


# ============================================
# ДЛЯ ТЕСТОВ: если запустить файл напрямую
# ============================================
if __name__ == "__main__":
    # Тестовый вывод промпта
    print("=" * 60)
    print("ТЕСТ ПРОМПТА (без товара):")
    print("=" * 60)
    print(get_system_prompt())
    print()
    print("=" * 60)
    print("ТЕСТ ПРОМПТА (товар ID=1):")
    print("=" * 60)
    print(get_system_prompt(product_id=1))