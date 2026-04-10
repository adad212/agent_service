import json
import random

class ToolRegistry:
    def __init__(self):
        self.tools = {}
        self.schemas = []

    def register(self, name, description, parameters, func):
        self.tools[name] = func
        self.schemas.append({
            "type": "function",
            "function": {
                "name": name,
                "description": description,
                "parameters": parameters
            }
        })

    def execute(self, name, arguments_str):
        if name not in self.tools:
            return f"Error: Tool '{name}' not found."
        try:
            kwargs = json.loads(arguments_str)
            return self.tools[name](**kwargs)
        except Exception as e:
            return f"Error executing tool {name}: {str(e)}"

registry = ToolRegistry()

# 1. get_weather
def get_weather(city: str):
    # Mock weather data
    temperatures = {"Beijing": "25°C", "Shanghai": "28°C", "New York": "20°C"}
    return json.dumps({
        "city": city,
        "temperature": temperatures.get(city, f"{random.randint(15, 30)}°C"),
        "condition": random.choice(["Sunny", "Cloudy", "Rainy"])
    })

registry.register(
    name="get_weather",
    description="Get the current weather for a given city.",
    parameters={
        "type": "object",
        "properties": {
            "city": {
                "type": "string",
                "description": "The city name, e.g., Beijing"
            }
        },
        "required": ["city"]
    },
    func=get_weather
)

# 2. search_knowledge
def search_knowledge(query: str):
    return f"Knowledge search result for '{query}': AI is the future."

registry.register(
    name="search_knowledge",
    description="Search internal knowledge base for a given query.",
    parameters={
        "type": "object",
        "properties": {
            "query": {
                "type": "string",
                "description": "Search keyword or query"
            }
        },
        "required": ["query"]
    },
    func=search_knowledge
)

# 3. create_task
def create_task(title: str, assignee: str):
    return f"Task '{title}' assigned to {assignee} successfully. Task ID: {random.randint(1000, 9999)}."

registry.register(
    name="create_task",
    description="Create a task and assign it to someone.",
    parameters={
        "type": "object",
        "properties": {
            "title": {
                "type": "string",
                "description": "Title of the task"
            },
            "assignee": {
                "type": "string",
                "description": "Person assigned to the task"
            }
        },
        "required": ["title", "assignee"]
    },
    func=create_task
)
