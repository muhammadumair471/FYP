"""Launch the real API against the disposable database provisioned by test_auth."""

import asyncio
import os
import socket
from pathlib import Path

import uvicorn

from app.core.config import settings
from app.database.session import postgres_url


async def main():
    db = postgres_url(settings.database_url)
    if db.host != "127.0.0.1" or not db.database.startswith("dispatch_scratch_"):
        raise RuntimeError("Use scripts.test_auth --live-market")
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        server = uvicorn.Server(
            uvicorn.Config("app.main:app", log_level="warning", access_log=False)
        )
        task = asyncio.create_task(server.serve(sockets=[sock]))
        try:
            async with asyncio.timeout(30):
                while not server.started:
                    if task.done():
                        await task
                        raise RuntimeError("API startup failed")
                    await asyncio.sleep(0.1)
            # The browser and Vite need no database or signing credentials.
            env = {
                k: v
                for k, v in os.environ.items()
                if k.upper()
                not in {
                    "DATABASE_URL",
                    "MIGRATION_DATABASE_URL",
                    "JWT_SECRET",
                    "DISPATCH_TEST_ADMIN_PASSWORD",
                    "PGPASSWORD",
                }
            }
            proc = await asyncio.create_subprocess_exec(
                "node",
                "live-market.mjs",
                cwd=Path(__file__).resolve().parents[2] / "frontend-web",
                env={
                    **env,
                    "DISPATCH_API_TARGET": f"http://127.0.0.1:{port}",
                    "VITE_API_BASE_URL": "/api/v1",
                },
            )
            if await proc.wait():
                raise RuntimeError("Live marketplace browser test failed")
        finally:
            server.should_exit = True
            await task


if __name__ == "__main__":
    asyncio.run(main())
