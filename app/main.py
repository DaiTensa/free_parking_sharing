from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from app.core.config import settings
from app.database import init_db, close_db
from app.routers import auth, parkings, users, reviews, reservations, pbf


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Gestion du cycle de vie de l'application.
    Le code avant yield s'exécute au démarrage, celui après à l'arrêt.
    C'est le remplacement moderne des anciens @app.on_event("startup").
    """
    # Au démarrage : création des tables si elles n'existent pas encore
    await init_db()
    yield
    # À l'arrêt : fermeture propre du pool de connexions PostgreSQL
    await close_db()


# Instance principale FastAPI — le titre et la version apparaissent dans /docs
app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="""
    API REST pour le partage de places de parking gratuites.

    ## Fonctionnalités

    * **Authentification** : Inscription, connexion avec JWT OAuth 2.0
    * **Gestion des parkings** : CRUD complet avec filtres géospatiaux
    * **Autorisation** : Contrôle d'accès basé sur les rôles (user/admin)
    * **Géolocalisation** : Recherche par rayon avec formule Haversine

    ## Authentification

    1. Créer un compte via `/api/v1/auth/register`
    2. Se connecter via `/api/v1/auth/login` pour obtenir un token JWT
    3. Utiliser le token dans l'en-tête `Authorization: Bearer <token>`
    """,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS ouvert en développement (allow_origins=["*"])
# En production : restreindre à l'URL du frontend Streamlit uniquement
# Note : allow_credentials=False est obligatoire avec allow_origins=["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Enregistrement des routers — tous préfixés par /api/v1
# L'ordre n'a pas d'importance ici, FastAPI résout les conflits par ordre de déclaration
app.include_router(auth.router, prefix=settings.API_V1_PREFIX)
app.include_router(parkings.router, prefix=settings.API_V1_PREFIX)
app.include_router(users.router, prefix=settings.API_V1_PREFIX)
app.include_router(reviews.router, prefix=settings.API_V1_PREFIX)
app.include_router(reservations.router, prefix=settings.API_V1_PREFIX)
app.include_router(pbf.router, prefix=settings.API_V1_PREFIX)


@app.get("/")
async def root():
    """Point d'entrée — utile pour vérifier que l'API répond."""
    return {
        "message": "Parking Sharing API",
        "version": settings.APP_VERSION,
        "docs": "/docs",
        "redoc": "/redoc"
    }


@app.get("/health")
async def health_check():
    """Health check utilisé par Docker et Azure Container Apps pour vérifier que l'app est vivante."""
    return {"status": "healthy"}
