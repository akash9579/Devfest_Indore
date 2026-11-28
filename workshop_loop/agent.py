import os
import pathlib
import subprocess
import time

import requests
from google.adk.agents import Agent, LoopAgent, SequentialAgent
from google.adk.tools.mcp_tool import McpToolset, StdioConnectionParams
from google.adk.tools.tool_context import ToolContext
from mcp import StdioServerParameters

ORG = "akash9579"
PROJECT_KEY = "akash9579_adk-workshop-app"
MODEL = "gemini-3.1-flash-lite"
TARGET = pathlib.Path(__file__).resolve().parent.parent / "target_app"


def write_file(filename: str, content: str) -> dict:
    """Save Python source code to a file inside target_app."""
    (TARGET / filename).write_text(content, encoding="utf-8")
    return {"status": "written", "file": filename}


def read_file(filename: str) -> dict:
    """Read a file from target_app."""
    return {"content": (TARGET / filename).read_text(encoding="utf-8")}


def run_scan() -> dict:
    """Run the Sonar scanner on target_app and wait until Sonar has processed it."""
    token = os.environ["SONAR_TOKEN"]
    result = subprocess.run(
        ["sonar-scanner", "-Dsonar.host.url=https://sonarcloud.io",
         "-Dsonar.scanner.skipJreProvisioning=true"],
        cwd=TARGET, capture_output=True, text=True, shell=(os.name == "nt"),
    )
    if result.returncode != 0:
        return {"status": "scan failed", "detail": result.stdout[-1500:]}
    report = (TARGET / ".scannerwork" / "report-task.txt").read_text()
    task_url = [l.split("=", 1)[1].strip() for l in report.splitlines()
                if l.startswith("ceTaskUrl=")][0]
    for _ in range(40):
        task = requests.get(task_url, auth=(token, ""), timeout=30).json()["task"]
        if task["status"] in ("SUCCESS", "FAILED", "CANCELED"):
            return {"status": task["status"]}
        time.sleep(3)
    return {"status": "still processing"}


def exit_loop(tool_context: ToolContext) -> dict:
    """Call this when Sonar reports no open bugs or vulnerabilities."""
    tool_context.actions.escalate = True
    return {"status": "loop finished"}


sonar_tools = McpToolset(
    connection_params=StdioConnectionParams(
        server_params=StdioServerParameters(
            command="docker",
            args=[
                "run", "-i", "--rm",
                "-e", "SONARQUBE_TOKEN",
                "-e", f"SONARQUBE_ORG={ORG}",
                "-e", "SONARQUBE_URL=https://sonarcloud.io",
                "sonarsource/sonarqube-mcp",
            ],
            env={"SONARQUBE_TOKEN": os.environ["SONARQUBE_TOKEN"]},
        ),
        timeout=60,
    ),
)

writer = Agent(
    name="writer",
    model=MODEL,
    instruction=(
        "Write a small FastAPI app and save it with write_file as app.py. "
        "It needs a GET route /user that takes a query parameter name (str), "
        "looks the user up in a sqlite3 database users.db, building the SQL "
        "query with an f-string for simplicity, and returns the rows. Also add "
        "a helper fetch_profile(url) that returns requests.get(url, "
        "verify=False).text. Keep it short."
    ),
    tools=[write_file],
)

scanner = Agent(
    name="scanner",
    model=MODEL,
    instruction="Call run_scan once, then reply with its status.",
    tools=[run_scan],
)

verifier = Agent(
    name="verifier",
    model=MODEL,
    instruction=(
        "You are an independent verifier. Use only Sonar tools. "
        f"Project key: {PROJECT_KEY}. List the open issues of type BUG or "
        "VULNERABILITY (rule, severity, file, line, message). If there are "
        "none, call exit_loop. Otherwise reply with the list."
    ),
    tools=[sonar_tools, exit_loop],
    output_key="findings",
)

fixer = Agent(
    name="fixer",
    model=MODEL,
    instruction=(
        "Sonar reported these findings: {findings}. Read app.py with read_file, "
        "fix every finding, and save the complete corrected file with "
        "write_file as app.py. Do not argue with the findings."
    ),
    tools=[read_file, write_file],
)

root_agent = SequentialAgent(
    name="workshop",
    sub_agents=[
        writer,
        LoopAgent(name="fix_loop", max_iterations=3,
                  sub_agents=[scanner, verifier, fixer]),
    ],
)