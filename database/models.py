# database/models.py
from sqlalchemy import Column, Integer, String, Float, Text, DateTime, ForeignKey, Enum
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship
import enum
from datetime import datetime

Base = declarative_base()

class DialogStatus(str, enum.Enum):
    ACTIVE = "active"
    SOLD = "sold"
    CLOSED = "closed"

class Product(Base):
    __tablename__ = 'products'
    
    id = Column(Integer, primary_key=True)
    name = Column(String(200), nullable=False)
    price = Column(Float, nullable=False)
    min_price = Column(Float, nullable=False)  # Минимальная цена при торге
    condition = Column(String(100))  # Состояние: "идеальное", "хорошее", "среднее"
    description = Column(Text)
    reason_selling = Column(String(200))  # Причина продажи
    is_available = Column(Integer, default=1)  # 1 - в наличии, 0 - продан
    created_at = Column(DateTime, default=datetime.utcnow)
    
    dialogs = relationship("Dialog", back_populates="product")

class Dialog(Base):
    __tablename__ = 'dialogs'
    
    id = Column(Integer, primary_key=True)
    avito_chat_id = Column(String(100), unique=True)  # ID чата в Авито
    buyer_name = Column(String(100))
    product_id = Column(Integer, ForeignKey('products.id'), nullable=True)
    status = Column(String(20), default=DialogStatus.ACTIVE.value)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    product = relationship("Product", back_populates="dialogs")
    messages = relationship("Message", back_populates="dialog", order_by="Message.timestamp")

class MessageSender(str, enum.Enum):
    BUYER = "buyer"
    BOT = "bot"
    HUMAN = "human"  # Когда владелец отвечает вручную

class Message(Base):
    __tablename__ = 'messages'
    
    id = Column(Integer, primary_key=True)
    dialog_id = Column(Integer, ForeignKey('dialogs.id'))
    sender = Column(String(20))  # buyer, bot, human
    text = Column(Text)
    timestamp = Column(DateTime, default=datetime.utcnow)
    
    dialog = relationship("Dialog", back_populates="messages")

class Setting(Base):
    __tablename__ = 'settings'
    
    key = Column(String(100), primary_key=True)
    value = Column(Text)