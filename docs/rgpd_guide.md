# Conformité RGPD

!!! warning "État actuel"
    Les mécanismes décrits dans cette page ne sont **pas encore implémentés** dans l'application.
    Ce document constitue une feuille de route technique décrivant comment ils seraient mis en place pour faire évoluer l'application vers une conformité RGPD complète.

---

## Données personnelles traitées

| Donnée | Table | Base légale | Durée de conservation |
|---|---|---|---|
| Email, prénom, nom | `users` | Exécution du contrat | Durée du compte + 3 ans |
| Adresse IP (logs API) | logs applicatifs | Intérêt légitime (sécurité) | 12 mois |
| Localisation des parkings | `parkings` | Exécution du contrat | Durée du compte |
| Historique des réservations | `reservations` | Obligation légale | 5 ans |
| Avis et commentaires | `reviews` | Consentement | Durée du compte |

---

## Droits des utilisateurs (Art. 15-22 RGPD)

### Droit à l'effacement (Art. 17)

**Principe** : un utilisateur qui supprime son compte ne peut pas faire l'objet d'un simple `DELETE` en raison des contraintes de clés étrangères sur les tables `parkings`, `reservations` et `reviews`. La stratégie retenue est la **pseudonymisation**.

**Implémentation prévue — endpoint FastAPI :**

```python
# app/routers/users.py
@router.delete("/me", status_code=204)
async def delete_my_account(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Pseudonymise le compte sur demande de l'utilisateur.
    Les données historiques (réservations, avis) sont conservées
    de manière anonyme pour l'intégrité métier.
    """
    user_id = current_user.id

    # 1. Pseudonymise l'identité
    current_user.email = f"deleted_{user_id}@anonymous.local"
    current_user.hashed_password = "DELETED"
    current_user.first_name = "Anonyme"
    current_user.last_name = "Anonyme"
    current_user.is_active = False

    # 2. Coupe le lien propriétaire sur les parkings (garde la donnée géo)
    await db.execute(
        update(Parking)
        .where(Parking.owner_id == user_id)
        .values(owner_id=None)
    )

    # 3. Anonymise les réservations (garde l'historique pour le parking)
    await db.execute(
        update(Reservation)
        .where(Reservation.user_id == user_id)
        .values(user_id=None)
    )

    await db.commit()
```

**Pourquoi pseudonymisation et non suppression directe ?**

- Les réservations passées sont nécessaires à l'intégrité comptable (obligation légale 5 ans).
- Les avis contribuent à la qualité des données géographiques.
- La suppression en cascade (`CASCADE DELETE`) détruirait ces données métier.

---

### Droit d'accès et de portabilité (Art. 15 & 20)

**Implémentation prévue — endpoint FastAPI :**

```python
# app/routers/users.py
@router.get("/me/export", response_class=JSONResponse)
async def export_my_data(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    Retourne toutes les données personnelles de l'utilisateur
    dans un format structuré (portabilité RGPD Art. 20).
    """
    reservations = await db.execute(
        select(Reservation).where(Reservation.user_id == current_user.id)
    )
    parkings = await db.execute(
        select(Parking).where(Parking.owner_id == current_user.id)
    )
    reviews = await db.execute(
        select(Review).where(Review.user_id == current_user.id)
    )

    return {
        "profil": {
            "email": current_user.email,
            "prenom": current_user.first_name,
            "nom": current_user.last_name,
            "date_inscription": current_user.created_at.isoformat(),
        },
        "reservations": [r.to_dict() for r in reservations.scalars()],
        "parkings": [p.to_dict() for p in parkings.scalars()],
        "avis": [rv.to_dict() for rv in reviews.scalars()],
    }
```

---

## Purges périodiques automatisées

Les traitements planifiés sont prévus dans **Airflow Cloud** (`orchestration_cloud/dags/`), car ils relèvent d'un traitement batch récurrent.

### DAG prévu : `rgpd_purge_dag`

```
orchestration_cloud/dags/
└── rgpd_purge_dag.py   ← à créer
```

```python
# orchestration_cloud/dags/rgpd_purge_dag.py
from airflow.decorators import dag, task
from datetime import datetime

@dag(
    dag_id="rgpd_purge_dag",
    schedule="0 2 1 * *",   # 1er du mois à 2h00
    start_date=datetime(2025, 1, 1),
    catchup=False,
    tags=["rgpd", "conformite"],
)
def rgpd_purge_dag():

    @task
    def purge_inactive_accounts():
        """
        Pseudonymise les comptes inactifs depuis plus de 3 ans.
        Un compte est considéré inactif si last_login < NOW() - 3 ans.
        """
        # UPDATE users SET email = 'deleted_<id>@anonymous.local', ...
        # WHERE last_login < NOW() - INTERVAL '3 years'
        # AND is_active = TRUE
        pass

    @task
    def purge_old_logs():
        """
        Supprime les logs applicatifs de plus de 12 mois
        (adresses IP, user-agents — données personnelles selon RGPD).
        """
        # DELETE FROM api_logs WHERE created_at < NOW() - INTERVAL '12 months'
        pass

    @task
    def generate_purge_report():
        """
        Génère un rapport de purge (nombre de lignes traitées, date)
        et l'écrit dans Azure Blob Storage pour traçabilité CNIL.
        """
        # Écriture dans ADLS Gen2 : Bronze/rgpd/purge_YYYY_MM.json
        pass

    purge_inactive_accounts() >> purge_old_logs() >> generate_purge_report()


rgpd_purge_dag()
```

### Fréquence et périmètre des purges

| Traitement | Fréquence | Données concernées | Déclencheur |
|---|---|---|---|
| Purge comptes inactifs | Mensuelle (1er du mois) | Comptes sans connexion depuis 3 ans | Airflow DAG |
| Purge logs API | Mensuelle (1er du mois) | Logs > 12 mois | Airflow DAG |
| Effacement à la demande | Immédiat | Compte de l'utilisateur demandeur | Endpoint FastAPI |
| Export données | Immédiat | Toutes données du compte | Endpoint FastAPI |

---

## Architecture décisionnelle

```
Action utilisateur             Traitement planifié
       │                               │
       ▼                               ▼
  FastAPI endpoint             Airflow Cloud DAG
  (synchrone, HTTP)         (asynchrone, mensuel)
       │                               │
       └──────────────┬────────────────┘
                      ▼
              PostgreSQL Azure
                      │
              (rapport de purge)
                      ▼
              ADLS Gen2 Bronze
              rgpd/purge_*.json
```

**Règle de décision :**

- **FastAPI** = action déclenchée par l'utilisateur → réponse immédiate attendue.
- **Airflow** = traitement périodique en arrière-plan → pas d'interaction utilisateur.

---

## Registre des traitements (Art. 30 RGPD)

| Traitement | Finalité | Base légale | Destinataires | Transfert hors UE |
|---|---|---|---|---|
| Gestion des comptes | Identification et authentification | Exécution du contrat | Équipe dev, DBA | Non (Azure Sweden Central) |
| Gestion des réservations | Service de mise en relation | Exécution du contrat | Équipe dev | Non |
| Géocodage des adresses | Calcul de proximité | Intérêt légitime | Nominatim (self-hosted) | Non |
| Logs applicatifs | Sécurité et débogage | Intérêt légitime | Équipe dev | Non |
| Avis utilisateurs | Qualité de service | Consentement | Utilisateurs de la plateforme | Non |
