from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime

class MessageCreate(BaseModel):
    content: str

class ToolCallRecordResponse(BaseModel):
    id: str
    tool_name: str
    arguments: str
    result: Optional[str]
    duration: Optional[float]
    created_at: datetime

    class Config:
        from_attributes = True

class MessageResponse(BaseModel):
    id: str
    conversation_id: str
    sender_type: str
    content: str
    created_at: datetime
    tool_calls: List[ToolCallRecordResponse] = []

    class Config:
        from_attributes = True

class ConversationResponse(BaseModel):
    id: str
    created_at: datetime

    class Config:
        from_attributes = True

class PaginatedMessages(BaseModel):
    messages: List[MessageResponse]
    next_cursor: Optional[str]
