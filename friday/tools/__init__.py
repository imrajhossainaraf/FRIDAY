"""
Tool registry — imports and registers all tool modules with the MCP server.
Add new tool modules here as you build them.
"""

from friday.tools import web, system, utils, control, memory, skills, market, knowledge


def register_all_tools(mcp):
    """Register all tool groups onto the MCP server instance."""
    web.register(mcp)
    system.register(mcp)
    utils.register(mcp)
    control.register(mcp)
    memory.register(mcp)
    skills.register(mcp)
    market.register(mcp)
    knowledge.register(mcp)
