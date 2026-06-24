# 📝 ADK Agent Builder Competition - Submission Write-Up

## Project: PantryPal

PantryPal is an intelligent, secure, and robust multi-agent assistant designed using the Google Agent Development Kit (ADK) and Model Context Protocol (MCP) to help users manage home pantries, optimize grocery shopping, and receive customized recipe recommendations based on real-time pantry inventory.

---

## 💡 Problem Statement

In modern households, food waste is a significant problem, often caused by poor inventory awareness and lack of inspiration for using up existing ingredients. At the same time, maintaining grocery shopping lists manually is tedious. 

PantryPal resolves these challenges by acting as a personal pantry assistant that:
1. Tracks available ingredients dynamically.
2. Automates grocery list additions when stock runs low.
3. Suggests creative recipes maximizing the use of ingredients on hand.
4. Ensures all operations are secure (filtering out non-food interactions and prompt injections) and requires explicit confirmation for destructive actions (e.g., clearing the entire inventory).

---

## 🏗️ Solution Architecture

PantryPal utilizes a structured multi-agent graph orchestration pattern:

```mermaid
graph TD
    Start[START] --> SecCheck[Security Checkpoint]
    SecCheck -- Passed --> Orch[Orchestrator Agent]
    SecCheck -- Failed --> SecErr[Security Error Node]
    
    Orch -- Suggest Recipe --> RecipePlanner[Recipe Planner Agent]
    Orch -- Manage Inventory --> InvMgr[Inventory Manager Agent]
    Orch -- Reset/Clear All --> HITL[Approval Node - HITL]
    
    RecipePlanner --> Final[Final Output Node]
    InvMgr --> Final
    SecErr --> Final
    
    HITL -- Approved --> ClearData[Clear Data] --> Final
    HITL -- Cancelled --> Final
    
    subgraph MCP Server
        PantryPalServer[PantryPalServer]
    end
    
    RecipePlanner -.-> PantryPalServer
    InvMgr -.-> PantryPalServer
```

---

## 🧪 Concepts Used (ADK Framework)

- **ADK 2.0 Workflow Graph**: The application uses a compiled [Workflow](file:///c:/adk-workspace/pantry-pal/app/agent.py#L302-L318) consisting of function nodes and edges to enforce order of operations (e.g. running the security checkpoint before any LLM processing).
- **LlmAgent**: Three specialized agents are configured using the ADK `LlmAgent` API:
  - `recipe_planner`: Professional chef recommending dishes based on available ingredients.
  - `inventory_manager`: Asset manager querying and updating pantry or grocery lists.
  - `orchestrator`: Master router that parses user intent and delegates to sub-agents.
- **AgentTool**: The `orchestrator` uses `AgentTool` definitions to cleanly delegate execution to `recipe_planner` or `inventory_manager`.
- **McpToolset**: Installed inside both sub-agents to dynamically interface with the local Model Context Protocol server.
- **Context State (`ctx.state`)**: Sharing variables across workflow nodes (e.g. passing `clean_query`, `requires_approval`, and `security_error` between checkpoints).
- **Human-in-the-Loop (`RequestInput`)**: Halting workflow execution for destructive `clear` actions to seek human permission.

---

## 🛡️ Security Design

The **[Security Checkpoint](file:///c:/adk-workspace/pantry-pal/app/agent.py#L209-L254)** node acts as the entry gate for all user inputs:
1. **PII Scrubbing**: Regular expressions match and scrub emails and phone numbers to ensure user privacy.
2. **Prompt Injection Prevention**: Blocks malicious inputs attempting to override instructions (e.g. "ignore previous instructions", "jailbreak").
3. **Domain Guardrail**: Rejects unrelated commands (e.g., trying to write code, ask history questions, or run terminal scripts) by verifying user queries contain food-related keywords.
4. **Structured JSON Audit Logs**: Every incoming request prints a structured log with security evaluation results, providing observability.

---

## 🔌 MCP Server Design

The **[PantryPal MCP Server](file:///c:/adk-workspace/pantry-pal/app/mcp_server.py)** is implemented using the official python `mcp` SDK over stdio transport. It exposes the following tools:
- `get_pantry_ingredients`: Returns current pantry stock.
- `add_pantry_ingredient`: Adds/updates ingredients.
- `remove_pantry_ingredient`: Deletes an ingredient from the pantry.
- `get_grocery_list`: Reads the shopping list.
- `add_grocery_item`: Adds items to the shopping list.
- `remove_grocery_item`: Removes items from the shopping list.

By encapsulating file access in the MCP server, the agent core remains decoupled from storage-specific code, making it modular.

---

## ✋ Human-in-the-Loop (HITL) Flow

To prevent accidental data loss, clearing or resetting the pantry/grocery lists is gated:
- When a user query matches destructive intent, the orchestrator sets `ctx.state.requires_approval = True` and routes to the **[Approval Node](file:///c:/adk-workspace/pantry-pal/app/agent.py#L290-L296)**.
- The `Approval Node` yields a `RequestInput` event, presenting a confirmation message.
- Only when the user responds with "yes" / "approve" will the workflow run `clear_all_data()`. Otherwise, the request is safely aborted.

---

## 🎬 Demo Walkthrough

We demonstrate three primary execution paths:
1. **Recipe Recommendation (Autonomous MCP Read)**:
   - Input: *"Recommend a quick recipe using what I have in stock."*
   - Execution: Security validation passes -> Orchestrator routes to Recipe Planner -> Recipe Planner queries MCP server (`get_pantry_ingredients`) -> Chef agent generates customized dish steps.
2. **Pantry Update (MCP Write)**:
   - Input: *"Add 3 bananas to my pantry."*
   - Execution: Orchestrator routes to Inventory Manager -> Inventory Manager invokes `add_pantry_ingredient` -> JSON store updated -> Status returned.
3. **Destructive Clearing (Gated HITL)**:
   - Input: *"Reset my list and clear the pantry."*
   - Execution: Orchestrator intercepts query -> routes to HITL approval node -> interrupts execution to ask *"Are you sure?"* -> user responds *"yes"* -> lists cleared.

---

## 📈 Value Statement

PantryPal is a practical, enterprise-ready template for home economics automation. It demonstrates that combining security filters, multi-agent coordination, external system tools via MCP, and human confirmation guards results in a highly reliable agent that fits into everyday life without risking data corruption or API abuse.
