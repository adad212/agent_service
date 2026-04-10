import asyncio
from typing import List, Optional
from fastapi import FastAPI, Depends, HTTPException, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session
from sqlalchemy import desc

from database import engine, Base, get_db
import models, schemas
from agent import AgentRunner

# Create tables
Base.metadata.create_all(bind=engine)

app = FastAPI(title="Agent Conversation Service")

@app.get("/")
def read_root():
    return {
        "message": "Welcome to Agent Conversation Service",
        "docs_url": "/docs",
        "redoc_url": "/redoc"
    }

# WebSocket Connection Manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[str, List[WebSocket]] = {}

    async def connect(self, websocket: WebSocket, conversation_id: str):
        await websocket.accept()
        if conversation_id not in self.active_connections:
            self.active_connections[conversation_id] = []
        self.active_connections[conversation_id].append(websocket)

    def disconnect(self, websocket: WebSocket, conversation_id: str):
        if conversation_id in self.active_connections:
            self.active_connections[conversation_id].remove(websocket)
            if not self.active_connections[conversation_id]:
                del self.active_connections[conversation_id]

    async def broadcast(self, conversation_id: str, message: str):
        if conversation_id in self.active_connections:
            for connection in self.active_connections[conversation_id]:
                await connection.send_text(message)

manager = ConnectionManager()

# --- RESTful APIs ---

@app.post("/conversations", response_model=schemas.ConversationResponse)
def create_conversation(db: Session = Depends(get_db)):
    db_conv = models.Conversation()
    db.add(db_conv)
    db.commit()
    db.refresh(db_conv)
    return db_conv

@app.get("/conversations", response_model=List[schemas.ConversationResponse])
def list_conversations(skip: int = 0, limit: int = 10, db: Session = Depends(get_db)):
    conversations = db.query(models.Conversation).order_by(desc(models.Conversation.created_at)).offset(skip).limit(limit).all()
    return conversations

@app.get("/conversations/{conversation_id}/messages", response_model=schemas.PaginatedMessages)
def get_messages(conversation_id: str, cursor: Optional[str] = None, limit: int = 20, db: Session = Depends(get_db)):
    query = db.query(models.Message).filter(models.Message.conversation_id == conversation_id).order_by(models.Message.created_at)
    
    # Cursor pagination could be based on created_at or id. Using simple skip/limit for cursor as offset string here.
    offset = int(cursor) if cursor else 0
    messages = query.offset(offset).limit(limit).all()
    
    next_cursor = str(offset + limit) if len(messages) == limit else None
    
    return {"messages": messages, "next_cursor": next_cursor}

@app.post("/conversations/{conversation_id}/messages", response_model=schemas.MessageResponse)
async def send_message(conversation_id: str, message: schemas.MessageCreate, db: Session = Depends(get_db)):
    # Check if conversation exists
    conv = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")

    # Save user message
    db_msg = models.Message(
        conversation_id=conversation_id,
        sender_type="user",
        content=message.content
    )
    db.add(db_msg)
    db.commit()
    db.refresh(db_msg)

    # Trigger Agent in background task or run it here and stream to WS
    # For a real app, this might enqueue a task. Here we just run the agent logic.
    # To demonstrate integration, we will trigger agent to start generating and broadcasting via WS.
    
    # The actual requirement says: POST /messages -> sends message and triggers agent reply.
    # We can use asyncio.create_task to run the agent in the background so POST returns immediately.
    asyncio.create_task(run_agent_and_broadcast(conversation_id))

    return db_msg

async def run_agent_and_broadcast(conversation_id: str):
    # Need a new db session for background task
    from database import SessionLocal
    db = SessionLocal()
    try:
        runner = AgentRunner(db, conversation_id)
        async for chunk in runner.run():
            await manager.broadcast(conversation_id, chunk)
    except Exception as e:
        print(f"Error in background task: {e}")
    finally:
        db.close()


# --- WebSocket API ---

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket, conversation_id: str = Query(...)):
    await manager.connect(websocket, conversation_id)
    try:
        while True:
            # Keep connection alive, wait for client messages if any
            data = await websocket.receive_text()
            # We don't necessarily process incoming text here as POST handles it, but we could.
            pass
    except WebSocketDisconnect:
        manager.disconnect(websocket, conversation_id)
