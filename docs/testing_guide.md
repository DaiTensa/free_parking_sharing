# Guide des Tests

Ce document explique comment exécuter et comprendre la suite de tests automatisés du backend FastAPI.

> **Convention** : à chaque ajout ou modification de test, ce fichier doit être mis à jour pour refléter le nouveau comportement vérifié et la règle métier associée.

---

## 1. Prérequis

Les tests nécessitent les dépendances de développement :

```bash
source venv/bin/activate
pip install -r requirements-dev.txt
```

Contenu de `requirements-dev.txt` :

| Package | Version | Rôle |
|---------|---------|------|
| `pytest` | 7.4.3 | Framework de test |
| `pytest-asyncio` | 0.21.1 | Support des fonctions `async`/`await` |
| `pytest-cov` | 4.1.0 | Rapport de couverture de code |
| `httpx` | ≥ 0.27 | Client HTTP pour simuler les requêtes API (utilise `ASGITransport`) |
| `aiosqlite` | latest | Driver SQLite asynchrone pour la base de test |
| `faker` | 20.1.0 | Génération de données de test aléatoires |

---

## 2. Configuration (`pytest.ini`)

```ini
[pytest]
asyncio_mode = auto
testpaths = tests
python_files = test_*.py
python_classes = Test*
python_functions = test_*
```

- `asyncio_mode = auto` : toutes les fonctions `async def test_*` sont automatiquement traitées comme des coroutines — `@pytest.mark.asyncio` est présent dans le code mais redondant.
- `testpaths = tests` : pytest ne cherche les tests que dans le dossier `tests/`.

---

## 3. Lancer les Tests

```bash
# Tous les tests, mode verbeux
./venv/bin/pytest -v

# Stopper à la première erreur
./venv/bin/pytest -x

# Filtrer par nom ou fichier
./venv/bin/pytest -k "auth"
./venv/bin/pytest tests/test_parkings.py -v

# Avec rapport de couverture
./venv/bin/pytest --cov=app --cov-report=term-missing
./venv/bin/pytest --cov=app --cov-report=html   # → htmlcov/index.html
```

---

## 4. Architecture des Tests

### Isolation complète

Chaque test s'exécute sur une **base de données SQLite en mémoire** (`sqlite+aiosqlite:///:memory:`), créée et détruite à chaque fonction de test. La base PostgreSQL de développement (port 5436) n'est jamais touchée.

```
Fixture db_session (scope=function)
  → CREATE TABLE (toutes les tables)
  → yield session
  → DROP TABLE (nettoyage complet)
```

La dépendance `get_db()` de FastAPI est remplacée par la fixture via `app.dependency_overrides`, ce qui force l'API à utiliser la base de test pour toute la durée du test.

### Structure du dossier `tests/`

```
tests/
├── conftest.py           # Fixtures partagées
├── test_auth.py          # Authentification et endpoints système (6 tests)
├── test_parkings.py      # CRUD parkings (11 tests)
├── test_users.py         # Profils utilisateurs (8 tests)
├── test_reservations.py  # Réservations (9 tests)
├── test_reviews.py       # Avis utilisateurs (14 tests)
└── test_geolocation.py   # Logique GPS unitaire (7 tests)
```

**Total : 55 tests**

---

## 5. Fixtures (`conftest.py`)

| Fixture | Scope | Description |
|---------|-------|-------------|
| `event_loop` | session | Boucle asyncio partagée pour toute la session de tests |
| `db_session` | function | Session SQLite in-memory, tables créées/détruites à chaque test |
| `client` | function | `AsyncClient` httpx avec override `get_db` → base de test |
| `test_user` | function | Utilisateur `testuser@example.com` / `Test123!` (rôle USER) |
| `test_admin` | function | Utilisateur `admin@example.com` / `Admin123!` (rôle ADMIN) |
| `auth_headers` | function | Header `Authorization: Bearer <token>` pour `test_user` |
| `admin_headers` | function | Header `Authorization: Bearer <token>` pour `test_admin` |
| `test_parking` | function | Parking à Paris (48.8566, 2.3522) lié à `test_user` |

---

## 6. Règles Métier et Tests Associés

### `test_auth.py` — 6 tests

**Règles métier couvertes** :
- L'inscription crée un compte avec le rôle `user` par défaut ; le mot de passe haché n'est jamais exposé dans la réponse.
- Le login retourne un JWT (`access_token`) uniquement si les identifiants sont corrects.
- Un token valide donne accès à l'identité de l'utilisateur connecté.
- Des identifiants incorrects retournent une erreur 401.

| Test | Règle métier | Résultat attendu |
|------|-------------|-----------------|
| `test_root` | L'API est opérationnelle | `GET /` → 200, `message == "Parking Sharing API"` |
| `test_health_check` | Le service est vivant | `GET /health` → 200, `status == "healthy"` |
| `test_register_user` | Inscription : rôle par défaut USER, mot de passe non exposé | `POST /auth/register` → 201, `role == "user"`, pas de `hashed_password` |
| `test_login` | Login valide → JWT retourné | `POST /auth/login` → 200, `access_token` présent |
| `test_get_current_user` | Token valide → identité de l'utilisateur | `GET /auth/me` → 200, email correspondant |
| `test_invalid_credentials` | Mauvais identifiants → accès refusé | `POST /auth/login` → 401 |

---

### `test_parkings.py` — 11 tests

**Règles métier couvertes** :
- La liste des parkings est publique (accessible sans authentification).
- La liste peut être filtrée par position géographique et statut.
- La création d'un parking nécessite un compte authentifié.
- Les coordonnées sont validées : latitude ∈ [-90, 90], longitude ∈ [-180, 180].
- La modification d'un parking est réservée au propriétaire ou à un admin.
- La suppression d'un parking est réservée aux admins.
- Un parking inexistant retourne 404.

| Test | Règle métier | Résultat attendu |
|------|-------------|-----------------|
| `test_get_parkings` | Liste publique | `GET /parkings` → 200, champs `total` et `parkings` présents |
| `test_get_parkings_with_filters` | Filtrage géospatial | `GET /parkings?latitude=...&radius=10&status=available` → 200 |
| `test_create_parking_without_auth` | Création réservée aux utilisateurs connectés | `POST /parkings` sans token → 401 |
| `test_create_parking_with_auth` | Création avec données valides | `POST /parkings` → 201, lat/lon/status corrects |
| `test_get_parking_by_id` | Détail d'un parking existant | `GET /parkings/{id}` → 200, `id` et `city` corrects |
| `test_get_parking_not_found` | Parking inexistant → 404 | `GET /parkings/9999` → 404 |
| `test_update_parking` | Le propriétaire peut modifier son parking | `PUT /parkings/{id}` → 200, `status == "occupied"` |
| `test_update_parking_wrong_user` | Un autre utilisateur (non-admin) ne peut pas modifier | `PUT /parkings/{id}` par tiers → 403 |
| `test_delete_parking` | Un admin peut supprimer tout parking | `DELETE /parkings/{id}` par admin → 204 |
| `test_delete_parking_without_auth` | Suppression réservée aux utilisateurs connectés | `DELETE /parkings/{id}` sans token → 401 |
| `test_invalid_coordinates` | Latitude hors plage rejetée par Pydantic | `POST /parkings` avec `latitude=200` → 422 |

---

### `test_users.py` — 8 tests

**Règles métier couvertes** :
- Un utilisateur connecté peut consulter et modifier son propre profil.
- Le mot de passe haché n'est jamais exposé dans aucune réponse.
- Le profil public d'un utilisateur est accessible sans authentification mais n'expose pas l'email.
- Un profil public expose `average_rating` et `total_reviews`.
- Un utilisateur inexistant retourne 404.

| Test | Règle métier | Résultat attendu |
|------|-------------|-----------------|
| `test_get_my_profile` | Profil propre accessible avec token | `GET /users/me/profile` → 200, email correct, pas de `hashed_password` |
| `test_get_my_profile_without_auth` | Profil propre inaccessible sans token | `GET /users/me/profile` → 401 |
| `test_update_my_profile` | Mise à jour complète du profil | `PUT /users/me/profile` → 200, `full_name`, `phone`, `bio` mis à jour |
| `test_update_my_profile_partial` | Mise à jour partielle (un seul champ) | `PUT /users/me/profile` avec `bio` seulement → 200, seul `bio` modifié |
| `test_update_my_profile_without_auth` | Modification interdite sans token | `PUT /users/me/profile` → 401 |
| `test_get_user_profile` | Profil public sans données sensibles | `GET /users/{id}/profile` → 200, pas d'`email` ni de `hashed_password` |
| `test_get_user_profile_not_found` | Utilisateur inexistant | `GET /users/9999/profile` → 404 |
| `test_get_user_profile_shows_rating` | Le profil public expose les statistiques de notation | `GET /users/{id}/profile` → 200, `average_rating` et `total_reviews` présents |

---

### `test_reservations.py` — 9 tests

**Règles métier couvertes** :
- Réserver un parking nécessite un compte authentifié.
- On ne peut pas réserver un parking inexistant.
- Une réservation réussie passe le statut du parking à `occupied`.
- On ne peut pas réserver deux fois le même parking (déjà occupé → 400).
- Libérer une réservation passe son statut à `completed` et le parking revient à `available`.
- On ne peut pas libérer une réservation inexistante.
- Un utilisateur ne voit que ses propres réservations actives.

| Test | Règle métier | Résultat attendu |
|------|-------------|-----------------|
| `test_create_reservation_without_auth` | Réservation réservée aux connectés | `POST /reservations` sans token → 401 |
| `test_create_reservation_parking_not_found` | Parking inexistant → non réservable | `POST /reservations` avec `parking_id=9999` → 404 |
| `test_create_reservation_success` | Réservation d'un parking disponible | `POST /reservations` → 201, `status == "reserved"`, `notes` correct |
| `test_create_reservation_parking_not_available` | Double réservation du même parking | Deuxième `POST /reservations` sur même parking → 400 |
| `test_release_reservation` | Libérer une réservation active | `POST /reservations/release` → 200, `status == "completed"` |
| `test_release_reservation_not_found` | Libérer sans réservation active | `POST /reservations/release` → 404 |
| `test_get_my_reservations_empty` | Liste vide si aucune réservation | `GET /reservations/me` → 200, `[]` |
| `test_get_my_reservations` | Liste avec réservation active | `GET /reservations/me` → 200, 1 élément avec `status == "reserved"` |
| `test_get_my_reservations_without_auth` | Liste inaccessible sans token | `GET /reservations/me` → 401 |

---

### `test_reviews.py` — 14 tests

**Règles métier couvertes** :
- Laisser un avis nécessite un compte authentifié.
- On ne peut pas se noter soi-même.
- On ne peut pas noter un utilisateur inexistant.
- La note est comprise entre 1 et 5 inclus (validation Pydantic).
- Seul l'auteur d'un avis peut le modifier ou le supprimer.
- La création/modification/suppression d'un avis met à jour `average_rating` et `total_reviews` de l'utilisateur noté.
- Un avis inexistant retourne 404.

| Test | Règle métier | Résultat attendu |
|------|-------------|-----------------|
| `test_create_review_without_auth` | Avis réservé aux connectés | `POST /reviews` sans token → 401 |
| `test_create_review_self` | Auto-notation interdite | `POST /reviews` sur soi-même → 400 |
| `test_create_review_user_not_found` | Utilisateur cible inexistant | `POST /reviews` avec `reviewed_user_id=9999` → 404 |
| `test_create_review_success` | Création d'un avis valide | `POST /reviews` → 201, `rating` et `comment` corrects |
| `test_create_review_invalid_rating` | Note hors plage [1-5] rejetée | `rating=0` → 422 ; `rating=6` → 422 |
| `test_get_review` | Consultation d'un avis existant | `GET /reviews/{id}` → 200, `id` et `rating` corrects |
| `test_get_review_not_found` | Avis inexistant | `GET /reviews/9999` → 404 |
| `test_update_review` | L'auteur peut modifier son avis | `PUT /reviews/{id}` → 200, `rating` et `comment` mis à jour |
| `test_update_review_wrong_user` | Modification par un tiers interdite | `PUT /reviews/{id}` par autre utilisateur → 403 |
| `test_delete_review` | L'auteur peut supprimer son avis | `DELETE /reviews/{id}` → 204, puis `GET` → 404 |
| `test_delete_review_wrong_user` | Suppression par un tiers interdite | `DELETE /reviews/{id}` par autre utilisateur → 403 |
| `test_get_user_reviews` | Liste des avis reçus par un utilisateur | `GET /users/{id}/reviews` → 200, 1 élément avec `rating` et `reviewer_id` corrects |
| `test_get_user_reviews_not_found` | Utilisateur inexistant | `GET /users/9999/reviews` → 404 |
| `test_review_updates_user_rating` | Un avis met à jour les stats de l'utilisateur noté | Après création → `average_rating == 4.0`, `total_reviews == 1` |

---

### `test_geolocation.py` — 7 tests unitaires

Tests purs (synchrones, sans base de données ni HTTP) sur `app/utils/geolocation.py`.

**Règles métier couvertes** :
- La distance entre deux points géographiques est calculée avec la formule de Haversine.
- La distance d'un point à lui-même est 0.
- Un point est considéré "dans le rayon" si sa distance est inférieure ou égale au rayon donné.
- Une coordonnée est valide si latitude ∈ [-90, 90] et longitude ∈ [-180, 180].

| Test | Règle métier | Résultat attendu |
|------|-------------|-----------------|
| `test_haversine_distance` | Distance Paris–Lyon ≈ 392 km | 390 < distance < 395 |
| `test_haversine_same_point` | Distance d'un point à lui-même | `== 0` |
| `test_is_within_radius_true` | Deux points à ~2 km dans rayon de 5 km | `True` |
| `test_is_within_radius_false` | Paris–Lyon dans rayon de 10 km | `False` |
| `test_validate_coordinates_valid` | (48.8566, 2.3522) est valide | `is_valid=True`, `message=""` |
| `test_validate_coordinates_invalid_latitude` | Latitude = 100 hors plage | `is_valid=False`, "Latitude" dans le message |
| `test_validate_coordinates_invalid_longitude` | Longitude = 200 hors plage | `is_valid=False`, "Longitude" dans le message |

---

## 7. Interprétation des Résultats

```
tests/test_auth.py::test_root PASSED
tests/test_auth.py::test_register_user PASSED
...
========== 55 passed in 17.19s ==========
```

- **PASSED** : le test a réussi, la règle métier est respectée
- **FAILED** : assertion échouée — lire le traceback pour identifier la ligne et la valeur reçue
- **ERROR** : erreur pendant le setup/teardown de la fixture (problème de configuration)

### Warnings attendus

Des `DeprecationWarning` apparaissent, provenant de `jose` et `pydantic` (`datetime.utcnow()` déprécié). Ils n'affectent pas la validité des tests — seul le statut final compte.

---

## 8. Couverture de Code

```bash
# Rapport dans le terminal
./venv/bin/pytest --cov=app --cov-report=term-missing

# Rapport HTML (ouvrir htmlcov/index.html)
./venv/bin/pytest --cov=app --cov-report=html
```

Le rapport indique les lignes de `app/` non couvertes par les tests actuels.
