"""
DAG d'initialisation de la base de donnees - Mode Cloud Azure.

Ce DAG cree les tables de la base de donnees applicative
sur le PostgreSQL Azure Flexible Server et insere des donnees d'exemple.

Cible : Azure Database for PostgreSQL Flexible Server (SSL requis)
Execution : Manuelle, une seule fois apres le premier deploiement Terraform.
"""
from airflow.decorators import dag, task
from airflow.operators.empty import EmptyOperator
from datetime import datetime
import os


@dag(
    dag_id="database_init_cloud",
    description="Initialisation des tables sur PostgreSQL Azure Flexible Server",
    start_date=datetime(2024, 1, 1),
    schedule=None,
    catchup=False,
    tags=["database", "initialization", "azure", "postgresql"],
    default_args={
        "owner": "data_engineer",
        "retries": 0,
    }
)
def database_init_cloud():

    # PostgreSQL Azure Flexible Server (SSL obligatoire)
    PG_HOST = os.environ["POSTGRES_HOST"]
    PG_PORT = int(os.environ.get("POSTGRES_PORT", 5432))
    PG_USER = os.environ["POSTGRES_AIRFLOW_USER"]
    PG_PASSWORD = os.environ["POSTGRES_AIRFLOW_PASSWORD"]
    PG_DB = os.environ["POSTGRES_DB"]

    DATABASE_URL = (
        f"postgresql+asyncpg://{PG_USER}:{PG_PASSWORD}"
        f"@{PG_HOST}:{PG_PORT}/{PG_DB}"
        f"?ssl=require"
    )

    @task()
    def check_database_connection():
        """Verifie la connexion SSL au PostgreSQL Azure."""
        import asyncio
        from sqlalchemy.ext.asyncio import create_async_engine
        from sqlalchemy import text

        async def test():
            engine = create_async_engine(DATABASE_URL, echo=False)
            try:
                async with engine.connect() as conn:
                    await conn.execute(text("SELECT 1"))
                    print(f"Connexion reussie: {PG_HOST}:{PG_PORT}/{PG_DB} (SSL)")
            finally:
                await engine.dispose()

        asyncio.run(test())
        return DATABASE_URL

    @task()
    def create_tables(database_url: str):
        """Cree toutes les tables de la base de donnees sur Azure PostgreSQL."""
        import asyncio
        import enum
        from sqlalchemy.ext.asyncio import create_async_engine
        from sqlalchemy.orm import declarative_base
        from sqlalchemy import (
            Column, Integer, String, Float, Text, Boolean,
            DateTime, ForeignKey, Enum as SQLEnum, CheckConstraint
        )
        from datetime import datetime as dt

        Base = declarative_base()

        class UserRole(str, enum.Enum):
            USER = "user"
            ADMIN = "admin"

        class ParkingStatus(str, enum.Enum):
            AVAILABLE = "AVAILABLE"
            OCCUPIED = "OCCUPIED"
            RESERVED = "RESERVED"

        class User(Base):
            __tablename__ = "users"
            id = Column(Integer, primary_key=True)
            email = Column(String, unique=True, index=True, nullable=False)
            hashed_password = Column(String, nullable=False)
            full_name = Column(String, nullable=False)
            phone = Column(String)
            bio = Column(Text)
            profile_picture = Column(String)
            average_rating = Column(Float, default=0.0)
            total_reviews = Column(Integer, default=0)
            role = Column(SQLEnum(UserRole), default=UserRole.USER, nullable=False)
            is_active = Column(Boolean, default=True, nullable=False)
            created_at = Column(DateTime(timezone=True), server_default="now()", nullable=False)
            updated_at = Column(DateTime(timezone=True), onupdate=dt.now)

        class Parking(Base):
            __tablename__ = "parkings"
            id = Column(Integer, primary_key=True)
            latitude = Column(Float, nullable=False, index=True)
            longitude = Column(Float, nullable=False, index=True)
            address = Column(String, nullable=False)
            city = Column(String, nullable=False, index=True)
            postal_code = Column(String, nullable=False)
            status = Column(SQLEnum(ParkingStatus), default=ParkingStatus.AVAILABLE, nullable=False)
            description = Column(Text)
            created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
            created_at = Column(DateTime(timezone=True), server_default="now()", nullable=False)
            updated_at = Column(DateTime(timezone=True), onupdate=dt.now)

        class Review(Base):
            __tablename__ = "reviews"
            id = Column(Integer, primary_key=True)
            reviewer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
            reviewed_user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
            parking_id = Column(Integer, ForeignKey("parkings.id"))
            rating = Column(Integer, nullable=False)
            comment = Column(Text)
            created_at = Column(DateTime(timezone=True), server_default="now()", nullable=False)
            __table_args__ = (
                CheckConstraint('rating >= 1 AND rating <= 5', name='check_rating_range'),
            )

        class Reservation(Base):
            __tablename__ = "reservations"
            id = Column(Integer, primary_key=True)
            user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
            parking_id = Column(Integer, ForeignKey("parkings.id"), nullable=False)
            start_time = Column(DateTime(timezone=True), nullable=False)
            end_time = Column(DateTime(timezone=True), nullable=False)
            status = Column(String(20), nullable=False)
            notes = Column(Text)
            created_at = Column(DateTime(timezone=True), server_default="now()", nullable=False)
            cancelled_at = Column(DateTime(timezone=True))

        class PBFMetadata(Base):
            __tablename__ = "pbf_metadata"
            id = Column(Integer, primary_key=True)
            region = Column(String, nullable=False, index=True)
            url = Column(String, nullable=False)
            file_size = Column(Integer)
            last_modified = Column(DateTime(timezone=True), nullable=False)
            file_hash = Column(String)
            metadata_text = Column(Text)
            download_status = Column(String, default="pending")
            local_path = Column(String)
            downloaded_at = Column(DateTime(timezone=True))
            is_current = Column(Boolean, default=False, index=True)
            scraped_at = Column(DateTime(timezone=True), server_default="now()", nullable=False)

        async def create_all():
            engine = create_async_engine(database_url, echo=True)
            try:
                async with engine.begin() as conn:
                    await conn.run_sync(Base.metadata.create_all)
                print("Toutes les tables creees avec succes sur PostgreSQL Azure")
            finally:
                await engine.dispose()

        asyncio.run(create_all())
        return "Tables creees"

    @task()
    def insert_sample_data(database_url: str):
        """Insere des donnees d'exemple si la base est vide."""
        import asyncio
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy import text
        import random

        async def insert():
            engine = create_async_engine(database_url, echo=False)
            AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

            async with AsyncSessionLocal() as db:
                result = await db.execute(text("SELECT COUNT(*) FROM users"))
                count = result.scalar()

                if count > 0:
                    print(f"Donnees deja presentes ({count} utilisateurs), passage.")
                    return

                await db.execute(text("""
                    INSERT INTO users (email, hashed_password, full_name, role, is_active, average_rating, total_reviews)
                    VALUES
                        ('admin@parking.com', '$2b$12$zKCinUO1.Ibu/MBEmXp99OJQ.BJQi/c58Gf.lL.Q6DhmPVqjdGFhS', 'Admin User', 'ADMIN', true, 0.0, 0),
                        ('user@parking.com', '$2b$12$XZbhWGu.dSbo1SLSSGJaduq5KDsiSI1OLYlfT3dAxC3pedCeNuHRi', 'Regular User', 'USER', true, 0.0, 0)
                """))

                result = await db.execute(text("SELECT id FROM users WHERE email = 'user@parking.com'"))
                user_id = result.scalar()
                result = await db.execute(text("SELECT id FROM users WHERE email = 'admin@parking.com'"))
                admin_id = result.scalar()

                await db.execute(text(f"""
                    INSERT INTO parkings (latitude, longitude, address, city, postal_code, status, description, created_by_user_id)
                    VALUES
                        (48.8566, 2.3522, 'Place de la Concorde', 'Paris', '75008', 'AVAILABLE', 'Place gratuite pres de la Concorde', {user_id}),
                        (50.6292, 3.0573, 'Place du General de Gaulle', 'Lille', '59000', 'AVAILABLE', 'Place gratuite centre Lille', {admin_id})
                """))

                await db.commit()
                print("Donnees d'exemple inserees:")
                print("  admin@parking.com / Admin123!")
                print("  user@parking.com / User123!")

            await engine.dispose()

        asyncio.run(insert())
        return "Donnees d'exemple inserees"

    start = EmptyOperator(task_id='start')
    end = EmptyOperator(task_id='end')

    db_url = check_database_connection()
    tables = create_tables(db_url)
    data = insert_sample_data(db_url)

    start >> db_url >> tables >> data >> end


database_init_cloud()
