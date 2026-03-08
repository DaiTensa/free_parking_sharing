# Parking Sharing — API & Data Pipeline

Plateforme complète de partage de places de parking gratuites avec géolocalisation auto-hébergée et pipeline de données automatisé.

## Fonctionnalités

### Application
- Authentification OAuth 2.0 avec JWT (rôles User/Admin)
- Gestion des parkings : CRUD complet
- Système de réservation et avis
- Recherche géospatiale par rayon (Haversine)
- Frontend Streamlit multi-pages (7 pages)

### Data Engineering & Infrastructure
- Géocodage auto-hébergé via Nominatim (OpenStreetMap)
- Pipeline ETL automatisé avec Apache Airflow (4 DAGs local, 6 DAGs cloud)
- Scraping des métadonnées PBF Geofabrik (Scrapy)
- Infrastructure Azure déployée avec Terraform (9 modules, 41 ressources)
- Architecture Data Lake ADLS Gen2 Medallion (Bronze / Silver / Gold)

---

## Démarrage en local

### Prérequis

- Python 3.10+
- Docker

### 1. Environnement Python

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 2. Démarrer PostgreSQL (obligatoire avant l'API)

L'API se connecte à PostgreSQL via Docker sur le port **5436**.

```bash
cd orchestration
docker compose up -d parking-postgres
cd ..

# Vérifier que le conteneur est actif
docker ps | grep parking-postgres
```

### 3. Lancer l'API et le frontend

```bash
./start_services.sh
```

| Service | URL |
|---------|-----|
| API FastAPI | http://localhost:8000 |
| Swagger UI | http://localhost:8000/docs |
| Frontend Streamlit | http://localhost:8501 |

### 4. Arrêt

```bash
./stop_services.sh

# Arrêt du conteneur PostgreSQL (optionnel)
cd orchestration && docker compose stop parking-postgres
```

> **Dépannage :** Si l'API ne démarre pas, consulter `logs/fastapi.log`.
> Une erreur `ConnectionRefusedError` indique que le conteneur `parking-postgres` n'est pas démarré.

---

## Structure du projet

```
free_parking_sharing/
├── app/                    # Backend FastAPI (6 routers, SQLAlchemy async)
├── streamlit_app/          # Frontend Streamlit (7 pages)
├── orchestration/          # Airflow local (docker-compose + 4 DAGs)
├── orchestration_cloud/    # Airflow cloud (docker-compose + 6 DAGs)
├── scraper/                # Spider Scrapy (métadonnées Geofabrik)
├── infrastructure/         # Terraform Azure (9 modules)
├── tests/                  # Tests pytest async (55 tests)
├── docs/                   # Documentation technique
├── scripts/                # Scripts utilitaires
├── start_services.sh       # Démarrage API + frontend
└── stop_services.sh        # Arrêt des services
```

---

## Stack technique

| Couche | Technologies |
|--------|-------------|
| Backend | FastAPI, SQLAlchemy (async), asyncpg, PostgreSQL/PostGIS |
| Frontend | Streamlit |
| Orchestration | Apache Airflow 2.10.4 |
| Scraping | Scrapy |
| Géolocalisation | Nominatim (OpenStreetMap) |
| Infrastructure | Terraform, Azure (Container Apps, ADLS Gen2, Key Vault, VM) |
| Tests | pytest, httpx, aiosqlite (SQLite in-memory) |

---

## Documentation

| Guide | Description |
|-------|-------------|
| [Documentation API](docs/api_documentation.md) | Endpoints, exemples curl, authentification |
| [Guide de déploiement](docs/deployment_guide.md) | Dev local et déploiement Azure |
| [Spécifications techniques](docs/specifications_techniques.md) | Choix d'architecture |
| [Pipeline PBF / Airflow](docs/pbf_orchestration_guide.md) | DAGs et orchestration |
| [Architecture géolocalisation](docs/geolocalization_architecture.md) | Nominatim et géocodage |
| [Intégration Nominatim](docs/nominatim_integration_guide.md) | Communication API ↔ Nominatim |
| [Guide de tests](docs/testing_guide.md) | Stratégie de test, règles métier |
| [Plan de déploiement Azure](docs/azure_deployment_plan.md) | Infrastructure cloud |

---

## Comptes de test

| Rôle | Email | Mot de passe |
|------|-------|--------------|
| Admin | `admin@parking.com` | `Admin123!` |
| User | `user@parking.com` | `User123!` |

---

## Certification RNCP Data Engineer

| Bloc | Compétences |
|------|-------------|
| Bloc 2 — Collecte & Stockage | C8–C12 (API REST, PostgreSQL, Airflow, SQL) |
| Bloc 4 — Data Lake & Gouvernance | C18–C21 (ADLS Gen2, Terraform, Key Vault, Monitoring) |

---

Projet éducatif — licence MIT.
