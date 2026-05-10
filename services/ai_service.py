from openai import OpenAI
from config import config
from database.db import get_db
from database.models import Dialog
from prompts.seller_prompt import get_system_prompt

class AIService:
    def __init__(self):
        self.client = OpenAI(
            api_key=config.DEEPSEEK_API_KEY,
            base_url="https://api.deepseek.com"
        )
    
    def get_dialog_context(self, dialog_id: int) -> list:
        """Получает историю диалога для контекста"""
        with get_db() as db:
            dialog = db.query(Dialog).filter(Dialog.id == dialog_id).first()
            if not dialog:
                return []
            
            messages = []
            for msg in dialog.messages[-10:]:
                role = "assistant" if msg.sender == "bot" else "user"
                messages.append({"role": role, "content": msg.text})
            
            return messages
    
    async def generate_response(self, dialog_id: int, buyer_message: str) -> str:
        """Генерирует ответ на сообщение покупателя"""
        system_prompt = get_system_prompt()
        conversation = self.get_dialog_context(dialog_id)
        
        messages = [
            {"role": "system", "content": system_prompt},
            *conversation,
            {"role": "user", "content": buyer_message}
        ]
        
        try:
            response = self.client.chat.completions.create(
                model=config.DEEPSEEK_MODEL,
                messages=messages,
                temperature=0.7,
                max_tokens=500
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            print(f"Ошибка при обращении к DeepSeek: {e}")
            return "Извините, произошла техническая ошибка. Я уточню информацию и отвечу через несколько минут."

ai_service = AIService()