from fastapi import FastAPI, Depends
from sqlalchemy import text 

from app.core.database import SessionDep, engine

async def database():
    # Before yield: runs once at startup
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    yield
    # After yield: runs once at shutdown
    await engine.dispose()


app = FastAPI(dependencies=[Depends(database, scope="lifespan")])

@app.get("/health")
async def health():
    return {"status": "ok"}

