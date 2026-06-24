import os
import json
from mcp.server.fastmcp import FastMCP

# Create the FastMCP instance
mcp = FastMCP("PantryPalServer")

# File paths for storage
PANTRY_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "pantry.json"))
GROCERY_FILE = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "grocery_list.json"))

@mcp.tool()
def get_pantry_ingredients() -> str:
    """Gets the current list of available ingredients in the pantry with their quantities.
    
    Returns:
        A formatted string listing current pantry ingredients.
    """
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

@mcp.tool()
def add_pantry_ingredient(name: str, quantity: str) -> str:
    """Adds a new ingredient to the pantry or updates its quantity if it already exists.
    
    Args:
        name: Name of the ingredient (e.g., 'milk', 'eggs').
        quantity: The amount or quantity (e.g., '1 liter', '6 pcs').
        
    Returns:
        Confirmation message.
    """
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

@mcp.tool()
def remove_pantry_ingredient(name: str) -> str:
    """Removes an ingredient by name from the pantry.
    
    Args:
        name: Name of the ingredient to remove.
        
    Returns:
        Confirmation message.
    """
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

@mcp.tool()
def get_grocery_list() -> str:
    """Gets the current list of items on the grocery shopping list.
    
    Returns:
        A formatted string listing the grocery items.
    """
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

@mcp.tool()
def add_grocery_item(name: str) -> str:
    """Adds a new item to the grocery shopping list.
    
    Args:
        name: Name of the item to add (e.g., 'apples', 'flour').
        
    Returns:
        Confirmation message.
    """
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

@mcp.tool()
def remove_grocery_item(name: str) -> str:
    """Removes an item by name from the grocery shopping list.
    
    Args:
        name: Name of the item to remove from the grocery list.
        
    Returns:
        Confirmation message.
    """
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

if __name__ == "__main__":
    mcp.run()
