# Free Parking Sharing

Plateforme collaborative de mutualisation des places de stationnement gratuites en milieu urbain, conçue comme projet de certification **RNCP Data Engineer (Niveau 7)**.

---

## Vue d'ensemble

**Free Parking Sharing** permet aux utilisateurs de déclarer, rechercher et réserver des emplacements libres en temps réel. Au-delà de l'aspect applicatif, le projet constitue un système Data Engineering complet :

- **Pipeline ETL automatisé** : scraping Geofabrik → ADLS Gen2 → Nominatim via Apache Airflow
- **API REST sécurisée** : FastAPI + OAuth2 JWT, 24 endpoints documentés OpenAPI
- **Infrastructure Cloud** : Terraform sur Azure (9 modules), architecture Medallion Bronze/Silver/Gold
- **Géocodage auto-hébergé** : Nominatim OpenStreetMap, sans dépendance API externe

---

## Accès aux Services Cloud

| Service | Lien |
|---|---|
| **API REST (Swagger)** | [Accéder à l'API](https://backend-api.jollyplant-bf42bd53.swedencentral.azurecontainerapps.io/docs) |
| **Interface Streamlit** | [Accéder au Frontend](https://frontend-streamlit.jollyplant-bf42bd53.swedencentral.azurecontainerapps.io/) |

---

## Architecture Globale

```
[Geofabrik OSM]  [Utilisateurs]
      |                |
   [Scrapy]       [FastAPI API]
      |                |
   [Airflow]      [PostgreSQL]
      |                |
  [ADLS Gen2]    [Streamlit UI]
      |
  [Nominatim VM]
```

---

## Stack Technique

| Composant | Technologie |
|---|---|
| Backend API | Python 3.11 / FastAPI / SQLAlchemy 2.x |
| Base de données | PostgreSQL 15 |
| Orchestration ETL | Apache Airflow 2.10 |
| Géocodage | Nominatim / OpenStreetMap |
| Scraping | Scrapy |
| Infrastructure | Terraform / Azure (9 modules) |
| Stockage Big Data | Azure Data Lake Gen2 (Medallion) |
| Catalogue | OpenMetadata |
| Frontend | Streamlit |
| Tests | pytest-asyncio (55 tests) |

---

## Compétences RNCP Couvertes

| Bloc | Compétences |
|---|---|
| **Bloc 2** — Collecte, Stockage, Mise à disposition | C8, C9, C10, C11, C12 |
| **Bloc 4** — Data Lake | C18, C19, C20, C21 |

---

## Navigation

=== "Architecture"
    - [Spécifications Techniques](specifications_techniques.md) — Choix technologiques, modèles de données
    - [Architecture Géolocalisation](geolocalization_architecture.md) — Nominatim local et Azure
    - [Plan de Déploiement Azure](azure_deployment_plan.md) — Infrastructure Terraform

=== "API & Base de Données"
    - [Documentation API](api_documentation.md) — Tous les endpoints REST
    - [Initialisation Base de Données](database_initialization.md) — Schéma, DAGs, données de test

=== "Data Engineering"
    - [Pipeline PBF & Airflow](pbf_orchestration_guide.md) — DAGs locaux et cloud
    - [Intégration Nominatim](nominatim_integration_guide.md) — Communication API ↔ Nominatim
    - [Guide DBeaver](dbeaver_nominatim_guide.md) — Connexion aux bases de données
    - [Catalogue de Données](data_catalog_guide.md) — OpenMetadata, ingestion PostgreSQL & ADLS Gen2

=== "Déploiement & Dev"
    - [Guide de Déploiement](deployment_guide.md) — Local et Azure
    - [Guide des Tests](testing_guide.md) — 55 tests, règles métier
    - [Troubleshooting](troubleshooting_airflow_nominatim.md) — Résolution des problèmes courants

=== "Conformité"
    - [RGPD — Feuille de route](rgpd_guide.md) — Droits utilisateurs, purges périodiques, registre Art.30

---

## Comptes de Test

Des comptes de démonstration sont disponibles pour tester l'application. Les credentials sont fournis sur demande lors de la session de présentation.
