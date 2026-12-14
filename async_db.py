import asyncio
import os

from dotenv import load_dotenv
from sqlalchemy import Integer, String, delete, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

load_dotenv()
ASYNC_DATABASE_URL = os.getenv("ASYNC_DATABASE_URL", "postgresql+asyncpg://app_user:app_password@localhost:5432/week7")
POOL_SIZE = 10
MAX_OVERFLOW = 5

engine = create_async_engine(ASYNC_DATABASE_URL, pool_size=POOL_SIZE, max_overflow=MAX_OVERFLOW)
SessionLocal = async_sessionmaker(engine, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


class Document(Base):
    __tablename__ = "documents"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String)
    content: Mapped[str] = mapped_column(String)


async def set_tenant(session, tenant_id):
    await session.execute(text(f"SET LOCAL app.tenant_id = '{int(tenant_id)}'"))


async def insert_documents():
    new_documents = [
        Document(id=5, tenant_id=1, title="Tenant A shipping rules", content="We ship in 3 days."),
        Document(id=6, tenant_id=1, title="Tenant A support hours", content="Open 9 AM to 6 PM."),
        Document(id=7, tenant_id=2, title="Tenant B leave policy", content="12 leaves per year."),
    ]
    for document in new_documents:
        async with SessionLocal() as session:
            async with session.begin():
                await set_tenant(session, document.tenant_id)
                await session.execute(delete(Document).where(Document.id == document.id))
                session.add(document)
        print(f"Inserted document {document.id} for tenant {document.tenant_id}: {document.title}")


async def show_documents(tenant_id):
    async with SessionLocal() as session:
        async with session.begin():
            await set_tenant(session, tenant_id)
            result = await session.execute(select(Document).order_by(Document.id))
            print(f"Tenant {tenant_id}:", [document.title for document in result.scalars()])


async def main():
    print(f"Pool: size={engine.pool.size()}, max_overflow={MAX_OVERFLOW}")
    await insert_documents()
    await show_documents(1)
    await show_documents(2)
    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
