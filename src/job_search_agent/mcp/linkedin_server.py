"""LinkedIn MCP server configuration and utilities."""

import os
from contextlib import asynccontextmanager
from typing import AsyncGenerator

from agents.mcp import MCPServerStdio


@asynccontextmanager
async def create_linkedin_mcp_server() -> AsyncGenerator[MCPServerStdio, None]:
    """
    Create and configure the LinkedIn MCP server using HarvestAPI.

    The server provides access to LinkedIn data including:
    - search_jobs: Search job listings with filters
    - search_posts: Search posts (for recruiting posts)
    - get_post: Get post details
    - get_profile: Get LinkedIn profile
    - get_company: Get company information
    - get_post_comments: Get comments on a post
    - get_post_reactions: Get reactions on a post
    - search_geo_id: Get geo ID for location filtering

    Yields:
        MCPServerStdio: Configured LinkedIn MCP server instance.

    Raises:
        ValueError: If HARVESTAPI_API_KEY is not set.
    """
    api_key = os.environ.get("HARVESTAPI_API_KEY")
    if not api_key:
        raise ValueError(
            "HARVESTAPI_API_KEY environment variable is required. "
            "Get your API key from https://harvestapi.net"
        )

    mcp_path = os.environ.get(
        "LINKEDIN_MCP_PATH", "/path/to/linkedin-mcp/build/index.js"
    )

    # Build environment for the MCP server
    env = {
        "HARVESTAPI_API_KEY": api_key,
    }

    proxy_url = os.environ.get("PROXY_URL")
    if proxy_url:
        env["PROXY_URL"] = proxy_url

    async with MCPServerStdio(
        name="LinkedIn MCP Server",
        params={
            "command": "node",
            "args": [mcp_path],
            "env": env,
        },
        cache_tools_list=True,
        client_session_timeout_seconds=60,
    ) as server:
        yield server


class LinkedInAPIError(Exception):
    """Base exception for LinkedIn API errors."""

    pass


class RateLimitError(LinkedInAPIError):
    """Raised when API rate limit is hit."""

    pass


class AuthenticationError(LinkedInAPIError):
    """Raised when API authentication fails."""

    pass
