# Documentation API - Parking Sharing

## Installation et Lancement

### Prérequis

- Python 3.10+
- pip
- Docker (pour PostgreSQL)

### Installation

```bash
# Créer un environnement virtuel
python -m venv venv
source venv/bin/activate  # Linux/Mac

# Installer les dépendances
pip install -r requirements.txt

# Copier le fichier de configuration
cp .env.example .env
# Vérifier que DATABASE_URL pointe sur postgresql+asyncpg://...@localhost:5436/parking
```

### Démarrage de PostgreSQL (obligatoire)

L'API se connecte à PostgreSQL via Docker (port **5436**).
Ce conteneur doit être démarré **avant** l'API.

```bash
cd orchestration
docker compose up -d parking-postgres
cd ..

# Vérifier que le conteneur est actif
docker ps | grep parking-postgres
```

### Lancement de l'API et du frontend

```bash
./start_services.sh
```

L'API sera accessible sur :
- **API** : http://localhost:8000
- **Documentation Swagger** : http://localhost:8000/docs
- **Documentation ReDoc** : http://localhost:8000/redoc
- **Frontend Streamlit** : http://localhost:8501

### Arrêt des services

```bash
./stop_services.sh

# Arrêt du conteneur PostgreSQL (optionnel)
cd orchestration && docker compose stop parking-postgres
```

> **Dépannage :** Si l'API ne démarre pas et que `logs/fastapi.log` affiche `ConnectionRefusedError`,
> c'est que le conteneur `parking-postgres` n'est pas démarré. Relancer `docker compose up -d parking-postgres`.

---

## Exemples d'Utilisation

### 1. Inscription d'un Utilisateur

**Requête** :
```bash
curl -X POST "http://localhost:8000/api/v1/auth/register" \
  -H "Content-Type: application/json" \
  -d '{
    "email": "nouveau@example.com",
    "password": "SecurePass123!",
    "full_name": "Nouveau Utilisateur"
  }'
```

**Réponse (201)** :
```json
{
  "id": 3,
  "email": "nouveau@example.com",
  "full_name": "Nouveau Utilisateur",
  "role": "user",
  "is_active": true,
  "created_at": "2025-11-25T10:00:00Z"
}
```

---

### 2. Connexion (Obtenir un Token JWT)

**Requête** :
```bash
curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=user@parking.com&password=User123!"
```

**Réponse (200)** :
```json
{
  "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
  "token_type": "bearer"
}
```

**Utilisation du Token** :
```bash
# Stocker le token dans une variable
TOKEN="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."

# Utiliser dans les requêtes suivantes
curl -H "Authorization: Bearer $TOKEN" ...
```

---

### 3. Récupérer la Liste des Parkings

**Sans Authentification** :
```bash
curl "http://localhost:8000/api/v1/parkings"
```

**Avec Filtres Géospatiaux** :
```bash
# Parkings dans un rayon de 5km autour de Paris
curl "http://localhost:8000/api/v1/parkings?latitude=48.8566&longitude=2.3522&radius=5"
```

**Avec Filtre de Statut** :
```bash
curl "http://localhost:8000/api/v1/parkings?status=available&limit=10"
```

**Réponse (200)** :
```json
{
  "total": 3,
  "parkings": [
    {
      "id": 1,
      "latitude": 48.8566,
      "longitude": 2.3522,
      "address": "Place de la Concorde",
      "city": "Paris",
      "postal_code": "75008",
      "status": "available",
      "description": "Place gratuite près de la Concorde",
      "created_by_user_id": 2,
      "created_at": "2025-11-25T09:00:00Z",
      "updated_at": null
    }
  ]
}
```

---

### 4. Récupérer un Parking Spécifique

**Requête** :
```bash
curl "http://localhost:8000/api/v1/parkings/1"
```

**Réponse (200)** :
```json
{
  "id": 1,
  "latitude": 48.8566,
  "longitude": 2.3522,
  "address": "Place de la Concorde",
  "city": "Paris",
  "postal_code": "75008",
  "status": "available",
  "description": "Place gratuite près de la Concorde",
  "created_by_user_id": 2,
  "created_at": "2025-11-25T09:00:00Z",
  "updated_at": null
}
```

---

### 5. Créer un Nouveau Parking (Authentification Requise)

**Requête** :
```bash
curl -X POST "http://localhost:8000/api/v1/parkings" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "latitude": 48.8584,
    "longitude": 2.2945,
    "address": "Avenue des Champs-Élysées",
    "city": "Paris",
    "postal_code": "75008",
    "status": "available",
    "description": "Place gratuite Champs-Élysées"
  }'
```

**Réponse (201)** :
```json
{
  "id": 4,
  "latitude": 48.8584,
  "longitude": 2.2945,
  "address": "Avenue des Champs-Élysées",
  "city": "Paris",
  "postal_code": "75008",
  "status": "available",
  "description": "Place gratuite Champs-Élysées",
  "created_by_user_id": 2,
  "created_at": "2025-11-25T10:30:00Z",
  "updated_at": null
}
```

---

### 6. Mettre à Jour un Parking (Propriétaire ou Admin)

**Requête** :
```bash
curl -X PUT "http://localhost:8000/api/v1/parkings/4" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "status": "occupied"
  }'
```

**Réponse (200)** :
```json
{
  "id": 4,
  "latitude": 48.8584,
  "longitude": 2.2945,
  "address": "Avenue des Champs-Élysées",
  "city": "Paris",
  "postal_code": "75008",
  "status": "occupied",
  "description": "Place gratuite Champs-Élysées",
  "created_by_user_id": 2,
  "created_at": "2025-11-25T10:30:00Z",
  "updated_at": "2025-11-25T11:00:00Z"
}
```

---

### 7. Supprimer un Parking (Admin Uniquement)

**Requête** :
```bash
# Se connecter en tant qu'admin
TOKEN_ADMIN=$(curl -X POST "http://localhost:8000/api/v1/auth/login" \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@parking.com&password=Admin123!" \
  | jq -r '.access_token')

# Supprimer
curl -X DELETE "http://localhost:8000/api/v1/parkings/4" \
  -H "Authorization: Bearer $TOKEN_ADMIN"
```

**Réponse (204)** : Pas de contenu

---

### 8. Gestion des Réservations

**Réserver une Place** :
```bash
curl -X POST "http://localhost:8000/api/v1/reservations" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "parking_id": 1
  }'
```

**Libérer une Place** :
```bash
curl -X POST "http://localhost:8000/api/v1/reservations/release" \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "parking_id": 1
  }'
```

**Mes Réservations** :
```bash
curl "http://localhost:8000/api/v1/reservations/me" \
  -H "Authorization: Bearer $TOKEN"
```

---

### 9. Données Géographiques (PBF & Engineering)

Endpoints dédiés à l'automatisation de la mise à jour des données OpenStreetMap (Pipeline Airflow).

**Métadonnées Actuelles** :
```bash
curl "http://localhost:8000/api/v1/pbf/current"
```
Réponse :
```json
{
  "region": "nord-pas-de-calais",
  "url": "https://download.geofabrik.de/europe/france/nord-pas-de-calais-latest.osm.pbf",
  "file_hash": "7f8g9h0i...",
  "file_size": 45000000,
  "downloaded_at": "2025-11-25T12:00:00Z"
}
```

**Historique et Statistiques** :
```bash
# Historique des téléchargements
curl "http://localhost:8000/api/v1/pbf/history"

# Statistiques d'usage
curl "http://localhost:8000/api/v1/pbf/stats"
```

---

## Authentification OAuth 2.0

### Mécanisme

L'API utilise le flux **OAuth 2.0 Password Grant** avec tokens JWT.

**Étapes** :
1. L'utilisateur envoie email + mot de passe à `/auth/login`
2. L'API vérifie les identifiants
3. Si valides, l'API génère un **JWT** contenant :
   - `sub` : email de l'utilisateur
   - `user_id` : ID de l'utilisateur
   - `role` : rôle (user/admin)
   - `exp` : date d'expiration
4. L'utilisateur inclut le token dans l'en-tête `Authorization: Bearer <token>`

### Structure du Token JWT

**Header** :
```json
{
  "alg": "HS256",
  "typ": "JWT"
}
```

**Payload** :
```json
{
  "sub": "user@parking.com",
  "user_id": 2,
  "role": "user",
  "exp": 1732534800
}
```

**Signature** : HMACSHA256(base64UrlEncode(header) + "." + base64UrlEncode(payload), SECRET_KEY)

---

## Gestion des Erreurs

### Erreur 401 - Non Authentifié

```json
{
  "detail": "Could not validate credentials"
}
```

**Solution** : Vérifier que le token est valide et non expiré.

---

### Erreur 403 - Permissions Insuffisantes

```json
{
  "detail": "Not enough permissions. Admin role required."
}
```

**Solution** : Cette action nécessite un compte admin.

---

### Erreur 422 - Validation Échouée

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

**Solution** : Corriger les données envoyées selon les contraintes de validation.

---

## Exemple avec Python (requests)

```python
import requests

BASE_URL = "http://localhost:8000/api/v1"

# 1. Connexion
response = requests.post(
    f"{BASE_URL}/auth/login",
    data={"username": "user@parking.com", "password": "User123!"}
)
token = response.json()["access_token"]

# 2. Headers avec authentification
headers = {"Authorization": f"Bearer {token}"}

# 3. Créer un parking
new_parking = {
    "latitude": 48.8566,
    "longitude": 2.3522,
    "address": "Test Address",
    "city": "Paris",
    "status": "available"
}
response = requests.post(
    f"{BASE_URL}/parkings",
    json=new_parking,
    headers=headers
)
print(response.json())

# 4. Rechercher des parkings
params = {
    "latitude": 48.8566,
    "longitude": 2.3522,
    "radius": 5,
    "status": "available"
}
response = requests.get(f"{BASE_URL}/parkings", params=params)
print(response.json())
```

---

## Documentation Interactive

### Swagger UI

Accédez à http://localhost:8000/docs pour :
- Tester tous les endpoints directement
- Voir les schémas de données
- Gérer l'authentification avec le bouton "Authorize"

### ReDoc

Accédez à http://localhost:8000/redoc pour une documentation alternative plus lisible.
