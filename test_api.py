import urllib.request
import json

data = json.dumps({"content": "what is the weather in Beijing?"}).encode('utf-8')
req = urllib.request.Request(
    'http://127.0.0.1:8000/conversations/ddbe0048-c464-4dcc-9840-881f2589dee6/messages',
    data=data,
    headers={'Content-Type': 'application/json'},
    method='POST'
)
response = urllib.request.urlopen(req)
print(response.read().decode('utf-8'))
