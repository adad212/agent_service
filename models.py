import uuid
from sqlalchemy import Column, String, DateTime, Text, Integer, ForeignKey, Float
from sqlalchemy.sql import func
from sqlalchemy.orm import relationship
from database import Base

class Conversation(Base):
    __tablename__ = "conversations"

    id = Column(String, primary_key=True, index=True, default=lambda: str(uuid.uuid4()))
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    messages = relationship("Message", back_populates="conversation", order_by="Message.created_at")


class Message(Base):
    __tablename__ = "messages"

    id = Column(String, primary_key=True, index=True, default=lambda: str(uuid.uuid4()))
    conversation_id = Column(String, ForeignKey("conversations.id"))
    sender_type = Column(String)  # 'user' or 'agent'
    content = Column(Text)
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    conversation = relationship("Conversation", back_populates="messages")
    tool_calls = relationship("ToolCallRecord", back_populates="message")


class ToolCallRecord(Base):
    __tablename__ = "tool_call_records"

    id = Column(String, primary_key=True, index=True, default=lambda: str(uuid.uuid4()))
    message_id = Column(String, ForeignKey("messages.id"))
    tool_name = Column(String)
    arguments = Column(Text)
    result = Column(Text)
    duration = Column(Float) # execution time in seconds
    created_at = Column(DateTime(timezone=True), server_default=func.now())

    message = relationship("Message", back_populates="tool_calls")
