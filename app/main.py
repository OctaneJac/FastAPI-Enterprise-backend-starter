from fastapi import FastAPI, Depends
from sqlalchemy import text 

from app.core.database import engine
from app.core.settings import get_settings
from app.modules.identity import module as identity
from app.modules.orders import module as orders
from app.shared.exceptions import ExceptionService
from fastapi.middleware.cors import CORSMiddleware

async def database():
    # Before yield: runs once at startup
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    yield
    # After yield: runs once at shutdown
    await engine.dispose()


app = FastAPI(dependencies=[Depends(database, scope="lifespan")])

# Origins
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().CORS_ALLOW_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
identity.register(app)
orders.register(app)

# Utilities
ExceptionService.register(app)

# Health Routes
@app.get("/health")
async def health():
    return {"status": "ok"}

