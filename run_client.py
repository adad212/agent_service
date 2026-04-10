import asyncio
import websockets
import urllib.request
import json
import threading

async def test_ws(conversation_id):
    uri = f"ws://127.0.0.1:8080/ws?conversation_id={conversation_id}"
    async with websockets.connect(uri) as websocket:
        print("Connected to WS.")
        
        # Send message after connected
        def send_msg():
            data = json.dumps({"content": "what is the weather in Beijing?"}).encode('utf-8')
            req = urllib.request.Request(
                f'http://127.0.0.1:8080/conversations/{conversation_id}/messages',
                data=data,
                headers={'Content-Type': 'application/json'},
                method='POST'
            )
            urllib.request.urlopen(req)
        
        threading.Thread(target=send_msg).start()

        # Listen for messages
        while True:
            message = await websocket.recv()
            print(f"Received: {message}")
            if "done" in message:
                break

async def main():
    # Create conversation
    req = urllib.request.Request('http://127.0.0.1:8080/conversations', method='POST')
    res = urllib.request.urlopen(req)
    conv = json.loads(res.read().decode('utf-8'))
    print("Created conversation:", conv["id"])
    
    await test_ws(conv["id"])

asyncio.run(main())
