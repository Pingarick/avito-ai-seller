from database.db import get_db
from database.models import Product, Setting

class KnowledgeBase:
    """Управление базой знаний продавца"""
    
    def add_product(self, name: str, price: float, min_price: float,
                    condition: str, description: str, reason: str):
        with get_db() as db:
            product = Product(
                name=name,
                price=price,
                min_price=min_price,
                condition=condition,
                description=description,
                reason_selling=reason
            )
            db.add(product)
    
    def set_setting(self, key: str, value: str):
        with get_db() as db:
            setting = db.query(Setting).filter(Setting.key == key).first()
            if setting:
                setting.value = value
            else:
                setting = Setting(key=key, value=value)
                db.add(setting)
    
    def get_setting(self, key: str) -> str:
        with get_db() as db:
            setting = db.query(Setting).filter(Setting.key == key).first()
            return setting.value if setting else ""

knowledge_base = KnowledgeBase()