from google.adk.agents import Agent

root_agent = Agent(
    name="hello_agent",
    model="gemini-3.1-flash-lite",
    instruction="You are a helpful assistant. Answer briefly.",
)