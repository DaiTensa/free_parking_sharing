import streamlit as st
import requests
import os

# Configuration globale de la page Streamlit
st.set_page_config(
    page_title="Parking Sharing",
    page_icon="🚗",
    layout="wide",
    initial_sidebar_state="expanded"
)

# URL du backend FastAPI
# En local : http://localhost:8000
# Sur Azure Container Apps : injectée automatiquement par deploy_frontend.sh via BACKEND_URL
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

# Page d'accueil
st.title("Parking Plateforme de Gestion")

st.markdown("""
## Bienvenue sur la plateforme de gestion des parkings

Cette application vous permet de :
- **Visualiser** les places de parking sur une carte interactive
- **Analyser** les statistiques d'occupation
- **Gérer** les places de parking

### Démarrage Rapide

Utilisez le menu latéral pour naviguer entre les différentes pages :

1. **Carte** : Recherchez et visualisez les parkings disponibles
2. **Statistiques** : Consultez les métriques et graphiques

---

### Aperçu Rapide

""")

# Petit aperçu des statistiques en temps réel — timeout court pour ne pas bloquer l'affichage
try:
    response = requests.get(f"{BACKEND_URL}/api/v1/parkings", params={"limit": 100}, timeout=2)

    if response.status_code == 200:
        data = response.json()
        parkings = data["parkings"]

        # Comptage côté client — l'API ne renvoie pas de stats agrégées sur cet endpoint
        total = len(parkings)
        available = sum(1 for p in parkings if p["status"] == "available")
        occupied = sum(1 for p in parkings if p["status"] == "occupied")

        col1, col2, col3 = st.columns(3)
        with col1:
            st.metric("Total de parkings", total)
        with col2:
            st.metric("Disponibles", available, f"{available/total*100:.0f}%" if total > 0 else "0%")
        with col3:
            st.metric("Occupés", occupied, f"{occupied/total*100:.0f}%" if total > 0 else "0%")

        st.success("Connexion à l'API réussie")
    else:
        st.warning("L'API est accessible mais a retourné une erreur")

except requests.exceptions.ConnectionError:
    st.error("Impossible de se connecter à l'API. Assurez-vous que le serveur FastAPI est en cours d'exécution sur http://localhost:8000")
except Exception as e:
    st.error(f"Erreur: {str(e)}")

st.markdown(f"""
---

### Documentation

- [Documentation API]({BACKEND_URL}/docs)
- [Guide d'utilisation](../docs/api_documentation.md)
- [Specifications techniques](../docs/specifications_techniques.md)
""")
