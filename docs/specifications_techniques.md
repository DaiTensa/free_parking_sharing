# Spécifications Techniques - API REST Parking Sharing

## Vue d'Ensemble

API REST développée avec **FastAPI** pour la gestion et le partage de places de parking gratuites. Conforme aux exigences de certification Data Engineer (Bloc 2) pour les compétences **C11 (BDD SQL)** et **C12 (API REST)**.

**Base URL** : `/api/v1`

---

## Architecture de l'API REST (C12)

### Endpoints — Authentification (`/api/v1/auth`)

| Endpoint | Méthode | Description | Auth |
|----------|---------|-------------|------|
| `/auth/register` | POST | Inscription | Non |
| `/auth/login` | POST | Connexion OAuth 2.0 (retourne JWT) | Non |
| `/auth/me` | GET | Profil de l'utilisateur connecté | Oui |

### Endpoints — Parkings (`/api/v1/parkings`)

| Endpoint | Méthode | Description | Auth |
|----------|---------|-------------|------|
| `/parkings` | GET | Liste avec filtres géospatiaux et pagination | Non |
| `/parkings/{id}` | GET | Détails d'un parking | Non |
| `/parkings` | POST | Créer un parking | Oui (User) |
| `/parkings/{id}` | PUT | Mettre à jour | Oui (Owner/Admin) |
| `/parkings/{id}` | DELETE | Supprimer | Oui (Admin) |

### Endpoints — Utilisateurs (`/api/v1/users`)

| Endpoint | Méthode | Description | Auth |
|----------|---------|-------------|------|
| `/users/{user_id}/profile` | GET | Profil public d'un utilisateur | Non |
| `/users/me/profile` | PUT | Modifier son profil | Oui (Owner) |
| `/users/me/profile/picture` | POST | Uploader une photo de profil | Oui (Owner) |
| `/users/{user_id}/reviews` | GET | Avis reçus par un utilisateur | Non |

### Endpoints — Réservations (`/api/v1/reservations`)

| Endpoint | Méthode | Description | Auth |
|----------|---------|-------------|------|
| `/reservations` | POST | Créer une réservation | Oui (User) |
| `/reservations/me` | GET | Lister ses réservations | Oui (User) |
| `/reservations/release` | POST | Libérer une place réservée | Oui (Owner) |

### Endpoints — Avis (`/api/v1/reviews`)

| Endpoint | Méthode | Description | Auth |
|----------|---------|-------------|------|
| `/reviews` | POST | Laisser un avis sur un utilisateur | Oui (User) |
| `/reviews` | GET | Lister les avis (filtres disponibles) | Non |

### Endpoints — PBF (`/api/v1/pbf`)

| Endpoint | Méthode | Description | Auth |
|----------|---------|-------------|------|
| `/pbf/current` | GET | Métadonnées du fichier PBF actif | Non |
| `/pbf/history` | GET | Historique des versions PBF | Non |
| `/pbf/stats` | GET | Statistiques globales PBF | Non |

---

## Schémas de Données (Pydantic)

### Parking

```json
{
  "latitude": 48.8566,
  "longitude": 2.3522,
  "address": "Place de la Concorde",
  "city": "Paris",
  "postal_code": "75008",
  "status": "available",
  "description": "Place gratuite"
}
```

**Validations** :
- `latitude` : -90 à 90
- `longitude` : -180 à 180
- `status` : `available`, `occupied`, `reserved`, `inactive`

### Utilisateur

```json
{
  "email": "user@example.com",
  "password": "SecurePass123!",
  "full_name": "John Doe"
}
```

**Validations** :
- Email valide (RFC 5322)
- Mot de passe : min 8 caractères, 1 majuscule, 1 chiffre

### Réservation

```json
{
  "parking_id": 1,
  "start_time": "2026-03-10T09:00:00",
  "end_time": "2026-03-10T18:00:00"
}
```

### Avis

```json
{
  "reviewed_user_id": 2,
  "parking_id": 1,
  "rating": 5,
  "comment": "Très sympa !"
}
```

---

## Modèles de Données (SQLAlchemy)

| Modèle | Champs clés | Relations |
|--------|-------------|-----------|
| `User` | email, hashed_password, full_name, phone, bio, profile_picture, role, average_rating | parkings, reservations, reviews_given, reviews_received |
| `Parking` | latitude, longitude, address, city, postal_code, status, description | creator (User), reviews, reservations |
| `Reservation` | user_id, parking_id, start_time, end_time, status | user, parking |
| `Review` | reviewer_id, reviewed_user_id, parking_id, rating, comment | reviewer, reviewed_user, parking |
| `PbfMetadata` | region, url, file_size, file_hash, local_path, download_status, is_current | — |

---

## Codes de Statut HTTP

| Code | Signification | Utilisation |
|------|---------------|-------------|
| 200 | OK | GET, PUT réussis |
| 201 | Created | POST réussi |
| 204 | No Content | DELETE réussi |
| 400 | Bad Request | Données invalides |
| 401 | Unauthorized | Token manquant/invalide |
| 403 | Forbidden | Permissions insuffisantes |
| 404 | Not Found | Ressource introuvable |
| 422 | Unprocessable Entity | Erreur de validation Pydantic |

---

## Filtres et Recherche

### Recherche Géospatiale

```
GET /api/v1/parkings?latitude=48.8566&longitude=2.3522&radius=5
```

- Utilise la **formule de Haversine** pour calculer les distances
- `radius` en kilomètres
- Retourne uniquement les parkings dans le rayon spécifié

### Filtres Supplémentaires

- `status` : Filtrer par statut (`available`, `occupied`, etc.)
- `limit` : Nombre max de résultats (1-100, défaut : 50)
- `offset` : Pagination

---

## Sécurité et Autorisation

### Authentification OAuth 2.0

- **Type** : Bearer Token (JWT)
- **Algorithme** : HS256
- **Durée de validité** : 30 minutes (configurable)

### Flux d'Authentification

1. **Inscription** : `POST /auth/register`
2. **Connexion** : `POST /auth/login` → Retourne `access_token`
3. **Utilisation** : Header `Authorization: Bearer <token>`

### Rôles et Permissions

| Rôle | Permissions |
|------|-------------|
| **User** | Créer/modifier ses propres parkings, réserver, laisser des avis |
| **Admin** | Toutes les permissions + suppression de n'importe quel parking |

### Pseudonymisation (RGPD)

Le droit à l'effacement est appliqué par UPDATE, pas par DELETE :
- Email remplacé par `deleted_<ID>@anonymous.local`
- Mot de passe remplacé par `"DELETED"`
- Les données de stationnement sont conservées anonymisées (`user_id = NULL`)

---

## Gestion des Erreurs

### Format de Réponse d'Erreur

```json
{
  "detail": "Description de l'erreur"
}
```

### Exemples

**Token invalide (401)** :
```json
{
  "detail": "Could not validate credentials"
}
```

**Permissions insuffisantes (403)** :
```json
{
  "detail": "Not enough permissions. Admin role required."
}
```

**Validation échouée (422)** :
```json
{
  "detail": [
    {
      "loc": ["body", "latitude"],
      "msg": "Latitude must be between -90 and 90",
      "type": "value_error"
    }
  ]
}
```

---

## Architecture Applicative

```
app/
├── main.py              # Point d'entrée FastAPI, 6 routers enregistrés
├── database.py          # Async SQLAlchemy engine + session factory
├── core/
│   ├── config.py        # Settings Pydantic (chargé depuis .env)
│   ├── security.py      # Hachage bcrypt, création/vérification JWT
│   └── dependencies.py  # get_current_active_user(), require_admin()
├── models/              # Modèles SQLAlchemy ORM
├── routers/             # Endpoints FastAPI (auth, parkings, users, reservations, reviews, pbf)
├── schemas/             # Modèles Pydantic (validation I/O)
└── utils/
    └── geolocation.py   # Haversine, recherche par rayon, intégration Nominatim
```
