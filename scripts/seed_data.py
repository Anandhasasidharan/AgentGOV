"""Seed script to populate the database with sample agents for demo/testing."""

import asyncio
from app.database import async_session, init_db, engine
from app.models.agent import Agent


SAMPLE_AGENTS = [
    {
        "name": "CodeReviewBot",
        "version": "2.1.0",
        "framework": "CrewAI",
        "description": "Automated code review agent that checks PRs for security issues and best practices",
        "tool_bindings": [
            {"name": "git_clone", "description": "Clones repositories", "permissions": ["read"]},
            {"name": "static_analysis", "description": "Runs SAST scanners", "permissions": ["read", "execute"]},
            {"name": "comment_pr", "description": "Posts review comments on PRs", "permissions": ["read", "write"]},
        ],
    },
    {
        "name": "DataPipelineAgent",
        "version": "1.3.0",
        "framework": "LangGraph",
        "description": "Orchestrates ETL pipelines, data validation, and schema migration",
        "tool_bindings": [
            {"name": "s3_reader", "description": "Reads data from S3 buckets", "permissions": ["read"]},
            {"name": "sql_executor", "description": "Executes SQL queries on warehouse", "permissions": ["read", "write"]},
            {"name": "schema_validator", "description": "Validates data against schema", "permissions": ["read"]},
        ],
    },
    {
        "name": "CustomerSupportAgent",
        "version": "3.0.0",
        "framework": "AutoGen",
        "description": "Handles customer inquiries, ticket routing, and knowledge base search",
        "tool_bindings": [
            {"name": "ticket_system", "description": "Reads/writes support tickets", "permissions": ["read", "write"]},
            {"name": "kb_search", "description": "Searches knowledge base", "permissions": ["read"]},
            {"name": "email_sender", "description": "Sends email responses", "permissions": ["write"]},
        ],
    },
    {
        "name": "SecurityMonitor",
        "version": "1.0.0",
        "framework": "MCP",
        "description": "Real-time security monitoring and incident response agent",
        "tool_bindings": [
            {"name": "log_reader", "description": "Reads security logs", "permissions": ["read"]},
            {"name": "alert_manager", "description": "Creates and manages alerts", "permissions": ["read", "write"]},
            {"name": "shell_execute", "description": "Executes incident response commands", "permissions": ["read", "write", "execute"]},
            {"name": "network_scanner", "description": "Scans network for anomalies", "permissions": ["read", "execute"]},
        ],
    },
    {
        "name": "ResearchAssistant",
        "version": "2.0.0",
        "framework": "CrewAI",
        "description": "Web research and report generation agent",
        "tool_bindings": [
            {"name": "web_search", "description": "Searches the web", "permissions": ["read"]},
            {"name": "web_scraper", "description": "Scrapes web content", "permissions": ["read"]},
            {"name": "pdf_generator", "description": "Generates PDF reports", "permissions": ["write"]},
        ],
    },
]


async def seed():
    await init_db()
    async with async_session() as session:
        for data in SAMPLE_AGENTS:
            agent = Agent(**data)
            session.add(agent)
        await session.commit()
        print(f"Seeded {len(SAMPLE_AGENTS)} sample agents")
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
