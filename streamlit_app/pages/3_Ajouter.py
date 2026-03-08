import streamlit as st
import requests
import sys
from pathlib import Path

# Add utils directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "utils"))
from geocoding import geocode_address as geocode_query
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Ajouter un Parking", page_icon="➕", layout="wide")

st.title("➕ Ajouter une Nouvelle Place de Parking")

st.markdown("""
Partagez une place de parking gratuite en remplissant le formulaire ci-dessous.

> **Note** : Vous devez être connecté pour ajouter une place de parking.
""")

# Section d'authentification
st.subheader("🔐 Authentification")

with st.expander("Se connecter", expanded='access_token' not in st.session_state):
    col1, col2 = st.columns(2)
    
    with col1:
        email = st.text_input("Email", value="user@parking.com", key="login_email")
    with col2:
        password = st.text_input("Mot de passe", type="password", value="User123!", key="login_password")
    
    login_button = st.button("🔓 Se connecter", type="primary")
    
    if login_button:
        # Authentification via l'API
        try:
            response = requests.post(
                f"{BACKEND_URL}/api/v1/auth/login",
                data={
                    "username": email,
                    "password": password
                }
            )
            
            if response.status_code == 200:
                token_data = response.json()
                st.session_state['access_token'] = token_data['access_token']
                st.session_state['user_email'] = email
                st.success(f"✅ Connecté en tant que {email}")
                st.rerun()
            else:
                st.error("❌ Identifiants incorrects")
        except Exception as e:
            st.error(f"❌ Erreur de connexion: {str(e)}")

# Afficher le statut de connexion
if 'access_token' in st.session_state:
    st.success(f"✅ Connecté en tant que {st.session_state.get('user_email', 'Utilisateur')}")
    
    if st.button("🚪 Se déconnecter"):
        del st.session_state['access_token']
        del st.session_state['user_email']
        st.rerun()
else:
    st.warning("⚠️ Vous devez vous connecter pour ajouter un parking")

st.divider()

# Formulaire d'ajout de parking
st.subheader("📝 Informations de la Place de Parking")

# Fonction pour géocoder une adresse
def geocode_address(street_number, street_name, city, postal_code):
    """Convertit une adresse complète en coordonnées GPS"""
    # Construire l'adresse complète
    address_parts = []
    if street_number:
        address_parts.append(street_number)
    if street_name:
        address_parts.append(street_name)
    if postal_code:
        address_parts.append(postal_code)
    if city:
        address_parts.append(city)
    address_parts.append("France")
    
    full_address = ", ".join(address_parts)
    
    try:
        result = geocode_query(full_address)
        if result:
            return result["lat"], result["lon"], result["display_name"]
        else:
            return None, None, None
    except Exception as e:
        st.error(f"❌ {str(e)}")
        return None, None, None

with st.form("add_parking_form"):
    st.markdown("### 📮 Adresse de la Place")
    
    col1, col2 = st.columns([1, 3])
    
    with col1:
        street_number = st.text_input(
            "Numéro *",
            placeholder="Ex: 123",
            help="Numéro de rue"
        )
    
    with col2:
        street_name = st.text_input(
            "Nom de la rue *",
            placeholder="Ex: Rue de la République",
            help="Nom complet de la rue"
        )
    
    col3, col4 = st.columns(2)
    
    with col3:
        city = st.text_input(
            "Ville *",
            placeholder="Ex: Lille",
            help="Nom de la ville"
        )
    
    with col4:
        postal_code = st.text_input(
            "Code postal *",
            placeholder="Ex: 59000",
            help="Code postal de la ville"
        )
    
    st.markdown("### ℹ️ Détails Supplémentaires")
    
    description = st.text_area(
        "Description (optionnel)",
        placeholder="Ajoutez des informations utiles : proximité de commerces, facilité d'accès, horaires recommandés...",
        height=100,
        help="Toute information qui pourrait aider les autres utilisateurs"
    )
    
    st.divider()
    
    st.info("""
    **📍 Géolocalisation automatique**
    
    Les coordonnées GPS seront automatiquement calculées à partir de l'adresse que vous avez saisie.
    Assurez-vous que l'adresse est correcte pour une localisation précise sur la carte.
    """)
    
    # Bouton de soumission
    submitted = st.form_submit_button(
        "✅ Ajouter la place de parking",
        type="primary",
        use_container_width=True
    )
    
    if submitted:
        # Vérifier l'authentification
        if 'access_token' not in st.session_state:
            st.error("❌ Vous devez être connecté pour ajouter un parking")
        # Vérifier que les champs obligatoires sont remplis
        elif not street_name or not city or not postal_code:
            st.error("❌ Veuillez remplir tous les champs obligatoires (marqués par *)")
        else:
            # Géocoder l'adresse
            with st.spinner("🔍 Recherche des coordonnées GPS..."):
                lat, lon, full_address = geocode_address(street_number, street_name, city, postal_code)
            
            if lat and lon:
                st.success(f"📍 Adresse trouvée: {full_address}")
                st.info(f"🌐 Coordonnées GPS: {lat:.6f}, {lon:.6f}")
                
                # Construire l'adresse pour la base de données
                address_str = f"{street_number} {street_name}" if street_number else street_name
                
                # Préparer les données
                parking_data = {
                    "latitude": lat,
                    "longitude": lon,
                    "address": address_str,
                    "city": city,
                    "postal_code": postal_code,
                    "status": "available",  # Toujours disponible à la création
                }
                
                # Ajouter la description si elle est remplie
                if description:
                    parking_data["description"] = description
                
                # Envoyer la requête à l'API
                try:
                    headers = {
                        "Authorization": f"Bearer {st.session_state['access_token']}"
                    }
                    
                    response = requests.post(
                        f"{BACKEND_URL}/api/v1/parkings",
                        json=parking_data,
                        headers=headers
                    )
                    
                    if response.status_code == 201:
                        created_parking = response.json()
                        st.success("✅ Place de parking ajoutée avec succès !")
                        
                        # Afficher les détails du parking créé
                        with st.expander("📋 Détails de la place créée", expanded=True):
                            col1, col2 = st.columns(2)
                            with col1:
                                st.write(f"**🆔 ID:** {created_parking['id']}")
                                st.write(f"**📍 Adresse:** {created_parking['address']}")
                                st.write(f"**🏙️ Ville:** {created_parking['city']}")
                            with col2:
                                st.write(f"**📮 Code postal:** {created_parking['postal_code']}")
                                st.write(f"**📊 Statut:** {created_parking['status']}")
                                st.write(f"**📅 Créé le:** {created_parking['created_at']}")
                        
                        st.balloons()
                        
                        # Proposer de voir sur la carte
                        if st.button("🗺️ Voir sur la carte"):
                            st.switch_page("pages/1_Carte.py")
                        
                    elif response.status_code == 401:
                        st.error("❌ Session expirée. Veuillez vous reconnecter.")
                        if 'access_token' in st.session_state:
                            del st.session_state['access_token']
                            del st.session_state['user_email']
                    elif response.status_code == 422:
                        error_detail = response.json().get('detail', [])
                        st.error("❌ Erreur de validation des données:")
                        for error in error_detail:
                            st.write(f"- {error.get('msg', 'Erreur inconnue')}")
                    else:
                        st.error(f"❌ Erreur {response.status_code}: {response.text}")
                        
                except requests.exceptions.ConnectionError:
                    st.error("❌ Impossible de se connecter à l'API. Vérifiez que le serveur est en cours d'exécution.")
                except Exception as e:
                    st.error(f"❌ Erreur inattendue: {str(e)}")
            else:
                st.error(f"❌ Impossible de localiser l'adresse. Vérifiez que l'adresse est correcte.")
                st.info("💡 Essayez de vérifier l'orthographe de la ville et du nom de rue.")

# Section d'aide
st.divider()
st.subheader("❓ Aide")

with st.expander("Comment ajouter une place de parking ?"):
    st.markdown("""
    ### Étapes pour ajouter une place :
    
    1. **Connectez-vous** avec vos identifiants (section en haut)
    2. **Remplissez l'adresse complète** :
       - Numéro de rue (optionnel mais recommandé)
       - Nom de la rue (obligatoire)
       - Ville (obligatoire)
       - Code postal (obligatoire)
    3. **Ajoutez une description** pour donner plus d'informations (optionnel)
    4. **Cliquez sur "Ajouter la place de parking"**
    5. Les coordonnées GPS seront **automatiquement calculées** à partir de l'adresse
    
    ### Comptes de test :
    - **Utilisateur** : `user@parking.com` / `User123!`
    - **Admin** : `admin@parking.com` / `Admin123!`
    
    ### Champs obligatoires :
    - Nom de la rue
    - Ville
    - Code postal
    
    ### Statut de la place :
    Toutes les places ajoutées sont automatiquement marquées comme **disponibles** 🟢
    """)

with st.expander("Pourquoi mes coordonnées GPS ne sont pas demandées ?"):
    st.markdown("""
    ### Géolocalisation automatique 🌐
    
    Pour simplifier l'ajout de places de parking, nous utilisons un système de **géocodage automatique**.
    
    **Comment ça marche ?**
    1. Vous saisissez l'adresse complète (rue, ville, code postal)
    2. Notre système utilise OpenStreetMap pour trouver les coordonnées GPS exactes
    3. La place est automatiquement positionnée sur la carte
    
    **Avantages :**
    - ✅ Plus simple et rapide
    - ✅ Moins d'erreurs de saisie
    - ✅ Localisation précise garantie
    - ✅ Pas besoin de connaître les coordonnées GPS
    
    **Note :** Assurez-vous que l'adresse est correcte pour une localisation précise !
    """)
