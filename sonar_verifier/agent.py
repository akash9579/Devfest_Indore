import os
from google.adk.agents import Agent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from mcp import StdioServerParameters

sonar_tools = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="docker",
            args=[
                "run", "-i", "--rm",
                "-e", "SONARQUBE_TOKEN",
                "-e", "SONARQUBE_ORG=akash9579",
                "-e", "SONARQUBE_URL=https://sonarcloud.io",
                "sonarsource/sonarqube-mcp",
            ],
            env={"SONARQUBE_TOKEN": os.environ["SONARQUBE_TOKEN"]},
        ),
        timeout=60,
    ),
)

root_agent = Agent(
    name="sonar_verifier",
    model="gemini-3.1-flash-lite",
    instruction=(
        "You are an independent code verifier. You only use Sonar tools. "
        "Project key: akash9579_adk-workshop-app. "
        "When asked, report open issues (rule, severity, file, line) "
        "and the quality gate status."
    ),
    tools=[sonar_tools],
)