# Documentation : Initialisation de la Base de Données

Cette documentation explique le fonctionnement de l'initialisation de la base de données, la configuration SQLAlchemy et la création des modèles dans l'application Parking Sharing.

---

## Table des matières

1. [Architecture de la base de données](#architecture-de-la-base-de-données)
2. [Configuration SQLAlchemy (`database.py`)](#configuration-sqlalchemy-databasepy)
3. [Schéma des 5 tables](#schéma-des-5-tables)
4. [Script d'initialisation (`init_db.py`)](#script-dinitialisation-init_dbpy)
5. [DAG Airflow — Local (`database_initialization`)](#dag-airflow--local)
6. [DAG Airflow — Cloud (`database_init_cloud`)](#dag-airflow--cloud-azure)
7. [Utilisation dans FastAPI](#utilisation-dans-fastapi)

---

## Architecture de la base de données

L'application utilise **SQLAlchemy 2.0** avec support asynchrone. Elle supporte deux moteurs :

| Environnement | Moteur | Driver |
|---------------|--------|--------|
| Développement local | SQLite | `aiosqlite` |
| Production / Azure | PostgreSQL Flexible Server | `asyncpg` |

> Il n'y a pas de migrations Alembic. Le schéma est créé via `Base.metadata.create_all()` à chaque initialisation. Les tables ne sont pas recréées si elles existent déjà (`CREATE TABLE IF NOT EXISTS`).

---

## Configuration SQLAlchemy (`database.py`)

Fichier : `app/database.py`

### 1. Moteur asynchrone

```python
engine_kwargs = {
    "echo": settings.DEBUG,  # Logs SQL en mode DEBUG
    "future": True,           # API SQLAlchemy 2.0
}

# Pool de connexions uniquement pour PostgreSQL
if "postgresql" in settings.DATABASE_URL:
    engine_kwargs.update({
        "pool_pre_ping": True,  # Vérifie la connexion avant utilisation
        "pool_size": 10,        # Connexions permanentes dans le pool
        "max_overflow": 20,     # Connexions temporaires supplémentaires
    })

engine = create_async_engine(settings.DATABASE_URL, **engine_kwargs)
```

> SQLite ne supporte pas le pooling — les paramètres sont ignorés pour ce driver.

### 2. Factory de sessions

```python
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Objets accessibles après commit sans rechargement
    autocommit=False,        # Commit explicite requis
    autoflush=False,         # Flush manuel pour meilleures performances
)
```

### 3. Classe de base des modèles

```python
Base = declarative_base()
```

Tous les modèles héritent de `Base`. `Base.metadata.create_all()` crée toutes les tables en une seule passe.

### 4. Dépendance FastAPI `get_db()`

```python
async def get_db() -> AsyncSession:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
```

La session est toujours fermée dans le bloc `finally`, même en cas d'exception.

### 5. Fonctions utilitaires

```python
async def init_db():
    """Crée toutes les tables (CREATE TABLE IF NOT EXISTS)."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

async def close_db():
    """Ferme toutes les connexions du pool."""
    await engine.dispose()
```

`init_db()` est appelée au démarrage de l'application via le lifespan FastAPI (`app/main.py`).

---

## Schéma des 5 tables

### Table `users`

| Colonne | Type | Contraintes |
|---------|------|-------------|
| `id` | Integer | PK, index |
| `email` | String | unique, index, not null |
| `hashed_password` | String | not null |
| `full_name` | String | not null |
| `phone` | String | nullable |
| `bio` | Text | nullable |
| `profile_picture` | String | nullable |
| `average_rating` | Float | default 0.0 |
| `total_reviews` | Integer | default 0 |
| `role` | Enum(UserRole) | not null, default USER |
| `is_active` | Boolean | not null, default True |
| `created_at` | DateTime(tz) | server_default now() |
| `updated_at` | DateTime(tz) | onupdate now() |

**Enum `UserRole`** : `user`, `admin`

### Table `parkings`

| Colonne | Type | Contraintes |
|---------|------|-------------|
| `id` | Integer | PK, index |
| `latitude` | Float | not null, index |
| `longitude` | Float | not null, index |
| `address` | String | not null |
| `city` | String | not null, index |
| `postal_code` | String | not null |
| `status` | Enum(ParkingStatus) | not null, default AVAILABLE, index |
| `description` | Text | nullable |
| `created_by_user_id` | Integer | FK → users.id, not null, index |
| `created_at` | DateTime(tz) | server_default now() |
| `updated_at` | DateTime(tz) | onupdate now() |

**Enum `ParkingStatus`** : `AVAILABLE`, `OCCUPIED`, `RESERVED`

### Table `reviews`

| Colonne | Type | Contraintes |
|---------|------|-------------|
| `id` | Integer | PK, index |
| `reviewer_id` | Integer | FK → users.id, not null, index |
| `reviewed_user_id` | Integer | FK → users.id, not null, index |
| `parking_id` | Integer | FK → parkings.id, nullable, index |
| `rating` | Integer | not null, CHECK(1 ≤ rating ≤ 5) |
| `comment` | Text | nullable |
| `created_at` | DateTime(tz) | server_default now() |
| `updated_at` | DateTime(tz) | onupdate now() |

**Contrainte** : `CHECK (rating >= 1 AND rating <= 5)` nommée `check_rating_range`.

### Table `reservations`

| Colonne | Type | Contraintes |
|---------|------|-------------|
| `id` | Integer | PK, index |
| `user_id` | Integer | FK → users.id, not null, index |
| `parking_id` | Integer | FK → parkings.id, not null, index |
| `start_time` | DateTime(tz) | not null |
| `end_time` | DateTime(tz) | not null |
| `status` | String(20) | not null, index |
| `notes` | Text | nullable |
| `created_at` | DateTime(tz) | server_default now() |
| `cancelled_at` | DateTime(tz) | nullable |

**Valeurs de `status`** : `pending`, `confirmed`, `cancelled`, `completed`

### Table `pbf_metadata`

| Colonne | Type | Contraintes |
|---------|------|-------------|
| `id` | Integer | PK, index |
| `region` | String | not null, index |
| `url` | String | not null |
| `file_size` | Integer | nullable |
| `last_modified` | DateTime(tz) | not null |
| `file_hash` | String | nullable |
| `metadata_text` | Text | nullable |
| `download_status` | String | default "pending" |
| `local_path` | String | nullable |
| `downloaded_at` | DateTime(tz) | nullable |
| `is_current` | Boolean | default False, index |
| `scraped_at` | DateTime(tz) | server_default now() |

---

## Script d'initialisation (`init_db.py`)

**Localisation** : `scripts/init_db.py`

Initialise la base de données SQLite locale avec des données de démonstration.

### Flux d'exécution

```
1. Création des tables      → init_db() → Base.metadata.create_all()
2. Données d'exemple        → create_sample_data()
   ├── Vérification : users existe déjà ?
   │   ├── Oui → skip
   │   └── Non → INSERT admin + user régulier + 3 parkings
3. Avatars par défaut       → assign_default_avatars()
   └── UPDATE users SET profile_picture WHERE profile_picture IS NULL
```

### Données créées

**Utilisateurs** :

| Email | Mot de passe | Rôle |
|-------|--------------|------|
| `admin@parking.com` | `Admin123!` | ADMIN |
| `user@parking.com` | `User123!` | USER |

**Parkings** (3, région Paris) :

| Adresse | Ville | Statut |
|---------|-------|--------|
| Place de la Concorde | Paris 75008 | AVAILABLE |
| Rue de Rivoli (Louvre) | Paris 75001 | AVAILABLE |
| Boulevard Saint-Germain | Paris 75005 | OCCUPIED |

**Avatars** : 5 avatars par défaut disponibles dans `assets/default_avatars/`. Un avatar aléatoire est assigné à chaque utilisateur sans photo de profil.

### Exécution

```bash
# Manuel
./venv/bin/python scripts/init_db.py

# Automatique via start_services.sh (si parking.db absent)
./start_services.sh
```

---

## DAG Airflow — Local

**Fichier** : `orchestration/dags/database_initialization.py`
**DAG ID** : `database_initialization`
**Déclenchement** : Manuel uniquement (`schedule=None`)

### Pipeline (4 tâches)

```
start → check_database_connection → create_tables → insert_sample_data → end
```

| Tâche | Description |
|-------|-------------|
| `check_database_connection` | Exécute `SELECT 1` sur le PostgreSQL applicatif local, retourne la DATABASE_URL |
| `create_tables` | Redéfinit les modèles en local puis appelle `Base.metadata.create_all()` |
| `insert_sample_data` | Vérifie `COUNT(*) FROM users` ; insère si vide |

### Configuration PostgreSQL locale

Les variables sont lues depuis l'environnement Airflow :

| Variable | Défaut |
|----------|--------|
| `POSTGRES_HOST` | `host.docker.internal` |
| `POSTGRES_PORT` | `5436` |
| `POSTGRES_AIRFLOW_USER` | `parking_user` |
| `POSTGRES_AIRFLOW_PASSWORD` | `parking_secure_2024` |
| `POSTGRES_DB` | `parking` |

```bash
# Lancer via l'interface Airflow
# http://localhost:8080 → DAG database_initialization → Play
```

> **retries = 0** : Volontaire pour éviter les insertions en double en cas d'erreur partielle.

---

## DAG Airflow — Cloud (Azure)

**Fichier** : `orchestration_cloud/dags/database_init_cloud.py`
**DAG ID** : `database_init_cloud`
**Déclenchement** : Manuel, une seule fois après le premier `terraform apply`

### Différences par rapport à la version locale

| Aspect | Local | Cloud (Azure) |
|--------|-------|---------------|
| SSL | Non | **Obligatoire** (`?ssl=require`) |
| Port PostgreSQL | 5436 | 5432 |
| Variables env | Optionnelles (défauts) | **Obligatoires** (pas de défaut) |
| Données seed | 3 parkings Paris | 2 parkings : Paris + Lille |

### Pipeline

```
start → check_database_connection → create_tables → insert_sample_data → end
```

Identique au DAG local, avec SSL ajouté à la DATABASE_URL :

```python
DATABASE_URL = (
    f"postgresql+asyncpg://{PG_USER}:{PG_PASSWORD}"
    f"@{PG_HOST}:{PG_PORT}/{PG_DB}"
    f"?ssl=require"
)
```

### Variables d'environnement requises

Définies dans `orchestration_cloud/docker-compose.yaml` :

| Variable | Source |
|----------|--------|
| `POSTGRES_HOST` | Output Terraform `database_server_fqdn` |
| `POSTGRES_PORT` | `5432` |
| `POSTGRES_AIRFLOW_USER` | Configuré dans Terraform |
| `POSTGRES_AIRFLOW_PASSWORD` | Key Vault → variable d'env |
| `POSTGRES_DB` | `parking` |

### Données seed cloud

**Utilisateurs** : identiques à la version locale.

**Parkings** (2 spots) :

| Adresse | Ville | Statut |
|---------|-------|--------|
| Place de la Concorde | Paris 75008 | AVAILABLE |
| Place du Général de Gaulle | Lille 59000 | AVAILABLE |

```bash
# Exécution
cd orchestration_cloud
docker compose up -d
# Puis : http://localhost:8080 → DAG database_init_cloud → Play
```

---

## Utilisation dans FastAPI

### Injection de session (`Depends(get_db)`)

```python
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.database import get_db
from app.models.user import User

router = APIRouter()

@router.get("/users/{user_id}")
async def get_user(user_id: int, db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    return user
```

### Opérations courantes

#### Lecture (SELECT)

```python
# Un seul résultat
result = await db.execute(select(User).where(User.id == user_id))
user = result.scalar_one_or_none()

# Plusieurs résultats
result = await db.execute(select(User).where(User.is_active == True))
users = result.scalars().all()
```

#### Création (INSERT)

```python
new_user = User(email="test@test.com", hashed_password="...")
db.add(new_user)
await db.commit()
await db.refresh(new_user)  # Récupère l'ID généré
```

#### Mise à jour (UPDATE)

```python
result = await db.execute(select(User).where(User.id == user_id))
user = result.scalar_one()
user.full_name = "Nouveau Nom"
await db.commit()
```

#### Suppression (DELETE)

```python
result = await db.execute(select(User).where(User.id == user_id))
user = result.scalar_one()
await db.delete(user)
await db.commit()
```

---

## Résumé

### Fichiers clés

| Fichier | Rôle |
|---------|------|
| `app/database.py` | Configuration SQLAlchemy, sessions, `init_db()` |
| `scripts/init_db.py` | Initialisation locale (SQLite ou PostgreSQL local) |
| `orchestration/dags/database_initialization.py` | DAG Airflow local (PostgreSQL port 5436) |
| `orchestration_cloud/dags/database_init_cloud.py` | DAG Airflow cloud (Azure PostgreSQL, SSL) |
| `app/models/user.py` | Modèle User |
| `app/models/parking.py` | Modèle Parking |
| `app/models/review.py` | Modèle Review (contrainte rating 1-5) |
| `app/models/reservation.py` | Modèle Reservation |
| `app/models/pbf_metadata.py` | Modèle PBFMetadata |

### Workflow par environnement

| Environnement | Méthode d'initialisation |
|---------------|--------------------------|
| **Dev local (SQLite)** | `./start_services.sh` ou `python scripts/init_db.py` |
| **Dev local (PostgreSQL)** | DAG `database_initialization` via Airflow local |
| **Azure** | DAG `database_init_cloud` via Airflow cloud (après `terraform apply`) |
