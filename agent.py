import os
import time
import json
import asyncio
from typing import AsyncGenerator
from openai import AsyncOpenAI
from tools import registry
from sqlalchemy.orm import Session
from models import Message, ToolCallRecord
from dotenv import load_dotenv
from openai import AsyncOpenAI

load_dotenv()

# 从环境变量中读取配置，优先使用 DEEPSEEK_API_KEY，如果没有则回退到 OPENAI_API_KEY
api_key = os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY", "mock-key")
# 优先使用 DEEPSEEK_BASE_URL，如果没有则回退到 OPENAI_BASE_URL，DeepSeek 的默认地址是 https://api.deepseek.com
base_url = os.getenv("DEEPSEEK_BASE_URL") or os.getenv("OPENAI_BASE_URL", "https://api.deepseek.com")
# 模型名称也支持从环境变量配置，默认为 deepseek-chat
model_name = os.getenv("LLM_MODEL", "deepseek-chat")

client = AsyncOpenAI(
    api_key=api_key,
    base_url=base_url
)

MAX_LOOP = 10

class AgentRunner:
    def __init__(self, db: Session, conversation_id: str):
        self.db = db
        self.conversation_id = conversation_id
        
    def _get_history(self):
        # Fetch the conversation history from DB
        msgs = self.db.query(Message).filter_by(conversation_id=self.conversation_id).order_by(Message.created_at).all()
        history = []
        for m in msgs:
            role = "user" if m.sender_type == "user" else "assistant"
            history.append({"role": role, "content": m.content})
        # If we have a system prompt, prepend it
        history.insert(0, {"role": "system", "content": "You are a helpful AI assistant with tool calling capabilities."})
        return history

    async def run(self) -> AsyncGenerator[str, None]:
        history = self._get_history()
        loop_count = 0
        
        # We need a message to attach tool calls to, or we can just append a final agent message.
        # But wait, in the loop we might have multiple tool calls. 
        # For simplicity, we can accumulate the final text and save it at the end.
        
        final_content = ""
        tool_records = []
        
        try:
            while loop_count < MAX_LOOP:
                loop_count += 1
                
                # Mock handling for when OPENAI_API_KEY is not valid or "mock-key"
                if client.api_key == "mock-key":
                    # Simulate a tool call on the first loop, then text on the second loop
                    if loop_count == 1:
                        # Yield tool call
                        tool_name = "get_weather"
                        arguments = '{"city": "Beijing"}'
                        yield json.dumps({"type": "tool_call", "data": {"tool": tool_name, "arguments": arguments}})
                        
                        start_time = time.time()
                        result = registry.execute(tool_name, arguments)
                        duration = time.time() - start_time
                        
                        yield json.dumps({"type": "tool_result", "data": {"tool": tool_name, "result": result}})
                        
                        tool_records.append({
                            "tool_name": tool_name,
                            "arguments": arguments,
                            "result": result,
                            "duration": duration
                        })
                        continue # loop again
                    else:
                        mock_text = f"The weather in Beijing is nice. (Mock reply after {len(tool_records)} tool calls)"
                        for i in range(0, len(mock_text), 5):
                            yield json.dumps({"type": "text_delta", "data": mock_text[i:i+5]})
                            await asyncio.sleep(0.05)
                        final_content = mock_text
                        break
                    
                response = await client.chat.completions.create(
                    model=model_name,
                    messages=history,
                    tools=registry.schemas,
                    tool_choice="auto",
                    stream=False
                )
                
                msg = response.choices[0].message
                history.append(msg.model_dump(exclude_none=True))
                
                if msg.tool_calls:
                    for tool_call in msg.tool_calls:
                        tool_name = tool_call.function.name
                        arguments = tool_call.function.arguments
                        
                        yield json.dumps({"type": "tool_call", "data": {"tool": tool_name, "arguments": arguments}})
                        
                        start_time = time.time()
                        # Execute the tool
                        result = registry.execute(tool_name, arguments)
                        duration = time.time() - start_time
                        
                        yield json.dumps({"type": "tool_result", "data": {"tool": tool_name, "result": result}})
                        
                        history.append({
                            "tool_call_id": tool_call.id,
                            "role": "tool",
                            "name": tool_name,
                            "content": result,
                        })
                        
                        tool_records.append({
                            "tool_name": tool_name,
                            "arguments": arguments,
                            "result": result,
                            "duration": duration
                        })
                else:
                    # Stream the text delta if we wanted to stream from OpenAI, 
                    # but since we used stream=False above to get tool calls easier, 
                    # we just yield the full text as delta or change to stream=True.
                    # For simplicity of handling tool calls in python openai < 1.0 vs >= 1.0, 
                    # let's just yield the final text.
                    content = msg.content or ""
                    final_content += content
                    
                    # Yielding in chunks to simulate streaming
                    chunk_size = 10
                    for i in range(0, len(content), chunk_size):
                        yield json.dumps({"type": "text_delta", "data": content[i:i+chunk_size]})
                        await asyncio.sleep(0.05)
                        
                    break
        except Exception as e:
            yield json.dumps({"type": "error", "data": str(e)})
            final_content = f"Error: {str(e)}"
            
        # After loop, save agent message to DB
        agent_msg = Message(
            conversation_id=self.conversation_id,
            sender_type="agent",
            content=final_content
        )
        self.db.add(agent_msg)
        self.db.flush() # get agent_msg.id
        
        # Save tool records
        for tr in tool_records:
            tcr = ToolCallRecord(
                message_id=agent_msg.id,
                tool_name=tr["tool_name"],
                arguments=tr["arguments"],
                result=tr["result"],
                duration=tr["duration"]
            )
            self.db.add(tcr)
            
        self.db.commit()
        
        yield json.dumps({"type": "done", "data": "completed"})

