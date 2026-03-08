"""
DAG d'initialisation de la base de données parking.

Ce DAG permet d'initialiser manuellement la base de données parking avec :
1. Création des tables (users, parkings, reservations, reviews, pbf_metadata)
2. Insertion de données d'exemple (utilisateurs et parkings)
3. Configuration des avatars par défaut

Utilisation : Exécution manuelle uniquement
"""
from airflow.decorators import dag, task
from airflow.operators.empty import EmptyOperator
from datetime import datetime, timedelta
import os
import sys
from pathlib import Path

# Ajouter le répertoire parent au PYTHONPATH pour importer les modules de l'application
sys.path.insert(0, '/opt/airflow')

@dag(
    dag_id="database_initialization",
    description="Initialisation de la base de données parking avec tables et données d'exemple",
    start_date=datetime(2024, 1, 1),
    schedule=None,  # Exécution manuelle uniquement
    catchup=False,
    tags=["database", "initialization", "setup"],
    default_args={
        "owner": "data_engineer",
        "retries": 0,  # Pas de retry pour éviter les doublons
    }
)
def database_initialization():
    
    @task()
    def check_database_connection():
        """Vérifie la connexion à la base de données parking."""
        import asyncio
        from sqlalchemy.ext.asyncio import create_async_engine
        
        # Configuration PostgreSQL
        PG_HOST = os.getenv("POSTGRES_HOST", "host.docker.internal")
        PG_PORT = int(os.getenv("POSTGRES_PORT", 5436))
        PG_USER = os.getenv("POSTGRES_AIRFLOW_USER", "parking_user")
        PG_PASSWORD = os.getenv("POSTGRES_AIRFLOW_PASSWORD", "parking_secure_2024")
        PG_DB = os.getenv("POSTGRES_DB", "parking")
        
        DATABASE_URL = f"postgresql+asyncpg://{PG_USER}:{PG_PASSWORD}@{PG_HOST}:{PG_PORT}/{PG_DB}"
        
        async def test_connection():
            from sqlalchemy import text
            engine = create_async_engine(DATABASE_URL, echo=False)
            try:
                async with engine.connect() as conn:
                    result = await conn.execute(text("SELECT 1"))
                    print(" Connexion à la base de données réussie")
                    return True
            except Exception as e:
                print(f" Erreur de connexion : {str(e)}")
                raise
            finally:
                await engine.dispose()
        
        asyncio.run(test_connection())
        return DATABASE_URL
    
    @task()
    def create_tables(database_url: str):
        """Crée toutes les tables de la base de données."""
        import asyncio
        from sqlalchemy.ext.asyncio import create_async_engine
        from sqlalchemy.orm import declarative_base
        from sqlalchemy import Column, Integer, String, Float, Text, Boolean, DateTime, ForeignKey, Enum as SQLEnum, CheckConstraint
        from datetime import datetime as dt
        import enum
        
        Base = declarative_base()
        
        # Définition des enums
        class UserRole(str, enum.Enum):
            USER = "user"
            ADMIN = "admin"
        
        class ParkingStatus(str, enum.Enum):
            AVAILABLE = "AVAILABLE"
            OCCUPIED = "OCCUPIED"
            RESERVED = "RESERVED"
        
        class ReservationStatus(str, enum.Enum):
            PENDING = "pending"
            CONFIRMED = "confirmed"
            CANCELLED = "cancelled"
            COMPLETED = "completed"
        
        # Définition des modèles
        class User(Base):
            __tablename__ = "users"
            id = Column(Integer, primary_key=True, index=True)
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
            id = Column(Integer, primary_key=True, index=True)
            latitude = Column(Float, nullable=False, index=True)
            longitude = Column(Float, nullable=False, index=True)
            address = Column(String, nullable=False)
            city = Column(String, nullable=False, index=True)
            postal_code = Column(String, nullable=False)
            status = Column(SQLEnum(ParkingStatus), default=ParkingStatus.AVAILABLE, nullable=False, index=True)
            description = Column(Text)
            created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
            created_at = Column(DateTime(timezone=True), server_default="now()", nullable=False)
            updated_at = Column(DateTime(timezone=True), onupdate=dt.now)
        
        class Review(Base):
            __tablename__ = "reviews"
            id = Column(Integer, primary_key=True, index=True)
            reviewer_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
            reviewed_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
            parking_id = Column(Integer, ForeignKey("parkings.id"), index=True)
            rating = Column(Integer, nullable=False)
            comment = Column(Text)
            created_at = Column(DateTime(timezone=True), server_default="now()", nullable=False)
            updated_at = Column(DateTime(timezone=True), onupdate=dt.now)
            __table_args__ = (CheckConstraint('rating >= 1 AND rating <= 5', name='check_rating_range'),)
        
        class Reservation(Base):
            __tablename__ = "reservations"
            id = Column(Integer, primary_key=True, index=True)
            user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
            parking_id = Column(Integer, ForeignKey("parkings.id"), nullable=False, index=True)
            start_time = Column(DateTime(timezone=True), nullable=False)
            end_time = Column(DateTime(timezone=True), nullable=False)
            status = Column(String(20), nullable=False, index=True)
            notes = Column(Text)
            created_at = Column(DateTime(timezone=True), server_default="now()", nullable=False)
            cancelled_at = Column(DateTime(timezone=True))
        
        class PBFMetadata(Base):
            __tablename__ = "pbf_metadata"
            id = Column(Integer, primary_key=True, index=True)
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
        
        async def create_all_tables():
            engine = create_async_engine(database_url, echo=True)
            try:
                async with engine.begin() as conn:
                    await conn.run_sync(Base.metadata.create_all)
                print(" Toutes les tables ont été créées avec succès")
            except Exception as e:
                print(f" Erreur lors de la création des tables : {str(e)}")
                raise
            finally:
                await engine.dispose()
        
        asyncio.run(create_all_tables())
        return "Tables créées"
    
    @task()
    def insert_sample_data(database_url: str):
        """Insère des données d'exemple dans la base de données."""
        import asyncio
        from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
        from sqlalchemy.orm import sessionmaker
        from sqlalchemy import select, text
        import random
        
        async def insert_data():
            engine = create_async_engine(database_url, echo=False)
            AsyncSessionLocal = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
            
            try:
                async with AsyncSessionLocal() as db:
                    # Vérifier si des utilisateurs existent déjà
                    result = await db.execute(text("SELECT COUNT(*) FROM users"))
                    user_count = result.scalar()
                    
                    if user_count > 0:
                        print(f"  Données d'exemple déjà présentes ({user_count} utilisateurs), passage...")
                        return "Données déjà présentes"
                    
                    # Créer les utilisateurs
                    print(" Insertion des utilisateurs...")
                    await db.execute(text("""
                        INSERT INTO users (email, hashed_password, full_name, role, is_active, average_rating, total_reviews)
                        VALUES 
                            ('admin@parking.com', '$2b$12$zKCinUO1.Ibu/MBEmXp99OJQ.BJQi/c58Gf.lL.Q6DhmPVqjdGFhS', 'Admin User', 'admin', true, 0.0, 0),
                            ('user@parking.com', '$2b$12$XZbhWGu.dSbo1SLSSGJaduq5KDsiSI1OLYlfT3dAxC3pedCeNuHRi', 'Regular User', 'user', true, 0.0, 0)
                    """))
                    
                    # Récupérer les IDs des utilisateurs
                    result = await db.execute(text("SELECT id FROM users WHERE email = 'user@parking.com'"))
                    user_id = result.scalar()
                    
                    result = await db.execute(text("SELECT id FROM users WHERE email = 'admin@parking.com'"))
                    admin_id = result.scalar()
                    
                    # Créer les parkings
                    print(" Insertion des parkings...")
                    await db.execute(text(f"""
                        INSERT INTO parkings (latitude, longitude, address, city, postal_code, status, description, created_by_user_id)
                        VALUES 
                            (48.8566, 2.3522, 'Place de la Concorde', 'Paris', '75008', 'AVAILABLE', 'Place gratuite près de la Concorde', {user_id}),
                            (48.8606, 2.3376, 'Rue de Rivoli', 'Paris', '75001', 'AVAILABLE', 'Parking gratuit Louvre', {user_id}),
                            (48.8529, 2.3499, 'Boulevard Saint-Germain', 'Paris', '75005', 'OCCUPIED', 'Place occupée temporairement', {admin_id})
                    """))
                    
                    # Assigner des avatars par défaut
                    print("🖼  Attribution des avatars par défaut...")
                    avatars = [
                        "default_avatar_1.png",
                        "default_avatar_2.png", 
                        "default_avatar_3.png",
                        "default_avatar_4.png",
                        "default_avatar_5.png"
                    ]
                    
                    await db.execute(text(f"""
                        UPDATE users 
                        SET profile_picture = 'assets/default_avatars/{random.choice(avatars)}'
                        WHERE profile_picture IS NULL OR profile_picture = ''
                    """))
                    
                    await db.commit()
                    
                    print(" Données d'exemple insérées avec succès")
                    print("   • Admin: admin@parking.com / Admin123!")
                    print("   • User: user@parking.com / User123!")
                    print("   • 3 parkings à Paris")
                    
                    return "Données insérées"
                    
            except Exception as e:
                print(f" Erreur lors de l'insertion des données : {str(e)}")
                raise
            finally:
                await engine.dispose()
        
        asyncio.run(insert_data())
        return "Données d'exemple créées"
    
    # Tâches du workflow
    start = EmptyOperator(task_id='start')
    end = EmptyOperator(task_id='end')
    
    # Définir le workflow
    db_url = check_database_connection()
    tables_created = create_tables(db_url)
    data_inserted = insert_sample_data(db_url)
    
    start >> db_url >> tables_created >> data_inserted >> end

# Instancier le DAG
database_initialization()
