from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import declarative_base
from app.core.config import settings

# SQLite n'accepte pas les paramètres de pool — on les ajoute uniquement pour PostgreSQL
engine_kwargs = {
    "echo": settings.DEBUG,  # Affiche les requêtes SQL dans les logs (pratique en dev, désactivez en prod)
    "future": True,          # API SQLAlchemy 2.0 — toujours mettre True pour les nouveaux projets
}

if "postgresql" in settings.DATABASE_URL:
    engine_kwargs.update({
        "pool_pre_ping": True,   # Teste la connexion avant utilisation — évite les erreurs "connexion perdue"
        "pool_size": 10,         # 10 connexions permanentes dans le pool
        "max_overflow": 20,      # 20 connexions supplémentaires si le pool est saturé (pic de charge)
    })

engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)

# Fabrique de sessions async — expire_on_commit=False évite de recharger tous les objets
# après chaque commit (gain de performance important avec SQLAlchemy 2.0)
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# Classe de base pour tous les modèles SQLAlchemy du projet
Base = declarative_base()


async def get_db() -> AsyncSession:
    """
    Dependency FastAPI — injecte une session de base de données dans chaque route.

    Le context manager async garantit que la session est toujours fermée,
    même en cas d'exception dans la route.

    Yields:
        AsyncSession: Session de base de données
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


async def init_db():
    """Crée toutes les tables au démarrage si elles n'existent pas encore.
    Utilise Base.metadata qui agrège les définitions de tous les modèles importés."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db():
    """Ferme proprement toutes les connexions du pool à l'arrêt de l'application."""
    await engine.dispose()
