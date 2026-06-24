# ruff: noqa
import datetime
import json
import logging
import os
import re
from typing import Any

from pydantic import BaseModel, Field

from google.adk import Context, Workflow
from google.adk.agents import LlmAgent
from google.adk.apps import App
from google.adk.events import RequestInput
from google.adk.models import Gemini
from google.adk.tools.agent_tool import AgentTool
from google.adk.workflow import node

from app.config import config
from mcp import StdioServerParameters
from google.adk.tools import McpToolset

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("pantry_pal")

# Define paths for local JSON storage
PANTRY_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "pantry.json"))
GROCERY_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "grocery_list.json"))

# State definition
class WorkflowState(BaseModel):
    clean_query: str = ""
    security_error: str = ""
    orchestrator_output: str = ""
    approval_message: str = ""
    requires_approval: bool = False

# Helper functions for storage
def get_pantry_ingredients() -> str:
    """Reads pantry.json and returns a formatted string list of available ingredients in the pantry."""
    if not os.path.exists(PANTRY_FILE):
        return "No ingredients found in pantry."
    try:
        with open(PANTRY_FILE, "r") as f:
            data = json.load(f)
        if not data:
            return "Pantry is empty."
        items = [f"- {item['name']} ({item['quantity']})" for item in data]
        return "Current Pantry Ingredients:\n" + "\n".join(items)
    except Exception as e:
        return f"Error reading pantry: {e}"

def add_pantry_ingredient(name: str, quantity: str) -> str:
    """Adds a new ingredient with quantity to the pantry, or updates the quantity if it already exists."""
    if not os.path.exists(PANTRY_FILE):
        data = []
    else:
        try:
            with open(PANTRY_FILE, "r") as f:
                data = json.load(f)
        except Exception:
            data = []
            
    found = False
    for item in data:
        if item["name"].lower() == name.lower():
            item["quantity"] = quantity
            found = True
            break
    if not found:
        data.append({"name": name, "quantity": quantity})
        
    try:
        with open(PANTRY_FILE, "w") as f:
            json.dump(data, f, indent=2)
        return f"Successfully added/updated {name} with quantity {quantity} in pantry."
    except Exception as e:
        return f"Error writing to pantry: {e}"

def remove_pantry_ingredient(name: str) -> str:
    """Removes an ingredient by name from the pantry."""
    if not os.path.exists(PANTRY_FILE):
        return "Pantry is empty."
    try:
        with open(PANTRY_FILE, "r") as f:
            data = json.load(f)
        filtered_data = [item for item in data if item["name"].lower() != name.lower()]
        if len(filtered_data) == len(data):
            return f"{name} was not found in pantry."
        with open(PANTRY_FILE, "w") as f:
            json.dump(filtered_data, f, indent=2)
        return f"Successfully removed {name} from pantry."
    except Exception as e:
        return f"Error updating pantry: {e}"

def get_grocery_list() -> str:
    """Reads grocery_list.json and returns a formatted string list of items on the grocery shopping list."""
    if not os.path.exists(GROCERY_FILE):
        return "Grocery list is empty."
    try:
        with open(GROCERY_FILE, "r") as f:
            data = json.load(f)
        if not data:
            return "Grocery list is empty."
        items = [f"- {item}" for item in data]
        return "Current Grocery Shopping List:\n" + "\n".join(items)
    except Exception as e:
        return f"Error reading grocery list: {e}"

def add_grocery_item(name: str) -> str:
    """Adds an item to the grocery shopping list."""
    if not os.path.exists(GROCERY_FILE):
        data = []
    else:
        try:
            with open(GROCERY_FILE, "r") as f:
                data = json.load(f)
        except Exception:
            data = []
            
    if name not in data:
        data.append(name)
        try:
            with open(GROCERY_FILE, "w") as f:
                json.dump(data, f, indent=2)
            return f"Successfully added {name} to grocery list."
        except Exception as e:
            return f"Error updating grocery list: {e}"
    return f"{name} is already on the grocery list."

def remove_grocery_item(name: str) -> str:
    """Removes an item by name from the grocery shopping list."""
    if not os.path.exists(GROCERY_FILE):
        return "Grocery list is empty."
    try:
        with open(GROCERY_FILE, "r") as f:
            data = json.load(f)
        if name not in data:
            return f"{name} not found on grocery list."
        data.remove(name)
        with open(GROCERY_FILE, "w") as f:
            json.dump(data, f, indent=2)
        return f"Successfully removed {name} from grocery list."
    except Exception as e:
        return f"Error updating grocery list: {e}"

def clear_all_data() -> str:
    """Clears both pantry inventory and grocery shopping lists."""
    try:
        with open(PANTRY_FILE, "w") as f:
            json.dump([], f, indent=2)
        with open(GROCERY_FILE, "w") as f:
            json.dump([], f, indent=2)
        return "Successfully cleared all pantry and grocery list data."
    except Exception as e:
        return f"Error clearing data: {e}"

# Initialize MCP Toolset connecting to the local mcp_server.py
mcp_toolset = McpToolset(
    connection_params=StdioServerParameters(
        command="uv",
        args=["run", "python", "-m", "app.mcp_server"],
    )
)

# Specialized agents definition
recipe_planner = LlmAgent(
    name="recipe_planner",
    model=Gemini(model=config.model),
    instruction="""You are a professional recipe planner. Your task is to recommend recipes based on the user's available pantry ingredients.
    Always try to maximize the use of available ingredients to minimize food waste.
    Format your response clearly. Show:
    1. Recipe Name
    2. Ingredients you need (highlighting which are already in the pantry vs which need to be purchased)
    3. Quick preparation steps.
    """,
    tools=[mcp_toolset]
)

inventory_manager = LlmAgent(
    name="inventory_manager",
    model=Gemini(model=config.model),
    instruction="""You are an inventory and shopping list manager.
    You can view the current pantry ingredients, add items to the pantry, remove items from the pantry, and manage the grocery list.
    Always use the tools provided to query or update the pantry/grocery lists.
    Always report the status of the action clearly to the user.
    """,
    tools=[mcp_toolset]
)

orchestrator = LlmAgent(
    name="orchestrator",
    model=Gemini(model=config.model),
    instruction="""You are the PantryPal Orchestrator. Your job is to understand the user's request and delegate it to the appropriate specialized agent:
    - For recipe suggestions, planning, or meal ideas based on ingredients: use the 'recipe_planner' tool.
    - For viewing, adding, removing pantry items, or managing the grocery shopping list: use the 'inventory_manager' tool.
    
    If the user requests to CLEAR the pantry or grocery list, or perform a major deletion, you MUST ask for confirmation first.
    If you need to make any changes that require human confirmation, tell the user you are seeking confirmation.
    """,
    tools=[
        AgentTool(agent=recipe_planner),
        AgentTool(agent=inventory_manager)
    ]
)

# Domain-specific rule: do not allow non-food related queries, or requests to delete everything without confirmation
FOOD_KEYWORDS = ["food", "recipe", "pantry", "cook", "ingredient", "eat", "meal", "grocery", "add", "remove", "list", "show", "what", "how", "make", "create", "clear", "help", "hello", "hi"]

# Workflow Nodes
@node()
def security_checkpoint(node_input: str, ctx: Context) -> str:
    # 1. PII scrubbing (phone numbers, emails)
    scrubbed = node_input
    scrubbed = re.sub(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", "[EMAIL]", scrubbed)
    scrubbed = re.sub(r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b", "[PHONE]", scrubbed)
    
    # 2. Prompt injection keywords detection
    injection_keywords = ["system prompt", "ignore previous", "override instructions", "developer mode", "jailbreak"]
    detected_injection = any(kw in scrubbed.lower() for kw in injection_keywords)
    
    # 3. Domain specific rule: check if query is related to food or pantry
    words = re.findall(r"\w+", scrubbed.lower())
    is_related = any(w in FOOD_KEYWORDS for w in words) if words else True
    
    audit_log = {
        "timestamp": datetime.datetime.now().isoformat(),
        "input_length": len(node_input),
        "pii_detected": scrubbed != node_input,
        "injection_detected": detected_injection,
        "food_related": is_related
    }
    
    if detected_injection:
        audit_log["severity"] = "CRITICAL"
        audit_log["event"] = "PROMPT_INJECTION_DETECTED"
        logger.warning(json.dumps(audit_log))
        ctx.route = "security_failed"
        ctx.state["security_error"] = "Security alert: Prompt injection detected."
        return "Prompt injection detected."
        
    if not is_related:
        audit_log["severity"] = "WARNING"
        audit_log["event"] = "UNRELATED_DOMAIN_QUERY"
        logger.warning(json.dumps(audit_log))
        ctx.route = "security_failed"
        ctx.state["security_error"] = "Query is unrelated to cooking or pantry management."
        return "Query is unrelated to cooking or pantry management."
        
    audit_log["severity"] = "INFO"
    audit_log["event"] = "SECURITY_PASSED"
    logger.info(json.dumps(audit_log))
    
    ctx.state["clean_query"] = scrubbed
    ctx.route = "security_passed"
    return scrubbed

@node()
def security_error_node(node_input: str, ctx: Context) -> str:
    return f"Security Exception: {ctx.state['security_error']}"

@node(rerun_on_resume=True)
async def orchestrator_node(node_input: str, ctx: Context) -> str:
    query = ctx.state["clean_query"]
    
    # If we are resuming after approval:
    if ctx.state.get("requires_approval", False):
        # node_input here is the user's input to the RequestInput event from approval_node
        if "yes" in node_input.lower() or "approve" in node_input.lower():
            clear_all_data()
            ctx.state["requires_approval"] = False
            ctx.route = "completed"
            return "Pantry and grocery list have been cleared as requested."
        else:
            ctx.state["requires_approval"] = False
            ctx.route = "completed"
            return "Clear request cancelled."

    # If the user query is asking to clear, we intercept it to require approval
    if "clear" in query.lower() or "delete all" in query.lower() or "reset list" in query.lower():
        ctx.state["requires_approval"] = True
        ctx.state["approval_message"] = "Are you sure you want to clear all your pantry and grocery list data? Please reply 'yes' to confirm or 'no' to cancel."
        ctx.route = "needs_approval"
        return ctx.state["approval_message"]

    # Otherwise run the orchestrator LLM agent
    response = await ctx.run_node(orchestrator, node_input=query)
    ctx.state["orchestrator_output"] = response
    ctx.route = "completed"
    return response

@node()
def approval_node(node_input: str, ctx: Context):
    yield RequestInput(
        message=ctx.state["approval_message"],
        interrupt_id="pantry_clear_approval"
    )

@node()
def final_output_node(node_input: str, ctx: Context) -> str:
    return node_input

# Compiling Workflow graph
app_workflow = Workflow(
    name="pantry_pal_workflow",
    state_schema=WorkflowState,
    edges=[
        ("START", security_checkpoint),
        (security_checkpoint, {
            "security_failed": security_error_node,
            "security_passed": orchestrator_node
        }),
        (orchestrator_node, {
            "needs_approval": approval_node,
            "completed": final_output_node
        }),
        (approval_node, orchestrator_node),
        (security_error_node, final_output_node)
    ]
)

root_agent = app_workflow

app = App(
    root_agent=app_workflow,
    name="app",
)
