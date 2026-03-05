"""
Database connection helpers for asyncpg.

Provides thin wrappers around the asyncpg connection pool so that route
handlers can execute queries and get results back as plain Python dicts
instead of asyncpg Record objects.
"""

from fastapi import FastAPI, Request
import asyncpg


def get_pool(app: FastAPI) -> asyncpg.Pool:
    """Retrieve the asyncpg connection pool stored on the app instance."""
    return app.state.pool


async def fetch_all(pool: asyncpg.Pool, query: str, *args) -> list[dict]:
    """Execute a query and return every row as a list of dicts."""
    async with pool.acquire() as conn:
        rows = await conn.fetch(query, *args)
        return [dict(row) for row in rows]


async def fetch_one(pool: asyncpg.Pool, query: str, *args) -> dict | None:
    """Execute a query and return the first row as a dict, or None."""
    async with pool.acquire() as conn:
        row = await conn.fetchrow(query, *args)
        return dict(row) if row else None


async def execute(pool: asyncpg.Pool, query: str, *args) -> str:
    """Execute a query (INSERT / UPDATE / DELETE) and return the status."""
    async with pool.acquire() as conn:
        return await conn.execute(query, *args)
