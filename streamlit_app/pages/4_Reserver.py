import streamlit as st
import requests
from datetime import datetime, timedelta
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Réserver une Place", page_icon="🎯", layout="wide")

st.title("🎯 Réserver une Place de Parking")

# Vérifier si un parking est sélectionné
if 'parking_to_reserve' not in st.session_state:
    st.warning("⚠️ Aucune place sélectionnée")
    st.info("👉 Retournez à la page Carte pour sélectionner une place disponible")
    
    if st.button("🗺️ Aller à la carte"):
        st.switch_page("pages/1_Carte.py")
    st.stop()

parking_id = st.session_state['parking_to_reserve']

# Section d'authentification
st.subheader("🔐 Authentification")

if 'access_token' not in st.session_state:
    with st.expander("Se connecter", expanded=True):
        col1, col2 = st.columns(2)
        
        with col1:
            email = st.text_input("Email", value="user@parking.com", key="reserve_email")
        with col2:
            password = st.text_input("Mot de passe", type="password", value="User123!", key="reserve_password")
        
        login_button = st.button("🔓 Se connecter", type="primary")
        
        if login_button:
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
                    st.write(token_data)
                    st.session_state['user_email'] = email
                    st.success(f"✅ Connecté en tant que {email}")
                    st.rerun()
                else:
                    st.error("❌ Identifiants incorrects")
            except Exception as e:
                st.error(f"❌ Erreur de connexion: {str(e)}")
    
    st.stop()
else:
    st.success(f"✅ Connecté en tant que {st.session_state.get('user_email', 'Utilisateur')}")
    
    if st.button("🚪 Se déconnecter"):
        del st.session_state['access_token']
        del st.session_state['user_email']
        st.rerun()

st.divider()

# Récupérer les détails du parking
try:
    response = requests.get(f"{BACKEND_URL}/api/v1/parkings/{parking_id}")
    
    if response.status_code == 200:
        parking = response.json()
        
        # Vérifier si le parking est toujours disponible
        if parking['status'] != 'available':
            st.error(f"❌ Cette place n'est plus disponible (statut actuel: {parking['status']})")
            st.info("👉 Retournez à la carte pour chercher une autre place")
            
            if st.button("🗺️ Retour à la carte"):
                del st.session_state['parking_to_reserve']
                st.switch_page("pages/1_Carte.py")
            st.stop()
        
        # Afficher les détails du parking
        st.subheader("📍 Détails de la Place")
        
        col1, col2 = st.columns(2)
        
        with col1:
            st.markdown(f"""
            **Adresse:** {parking.get('address', 'N/A')}  
            **Ville:** {parking.get('city', 'N/A')}  
            **Code postal:** {parking.get('postal_code', 'N/A')}
            """)
        
        with col2:
            st.markdown(f"""
            **Statut:** 🟢 {parking['status']}  
            **Coordonnées GPS:** {parking['latitude']:.4f}, {parking['longitude']:.4f}  
            """)
        
        if parking.get('description'):
            st.info(f"📝 {parking['description']}")
        
        st.divider()
        
        # Formulaire de réservation
        st.subheader("📅 Informations de Réservation")
        
        st.info("""
        **Note importante :** Cette fonctionnalité de réservation est une démonstration.
        
        Dans l'implémentation actuelle de l'API, nous allons simplement changer le statut de la place 
        de "available" à "reserved". Une implémentation complète nécessiterait :
        - Un système de réservations avec dates/heures
        - Une table de réservations dans la base de données
        - Un système de notifications
        - Une gestion des annulations
        """)
        
        with st.form("reservation_form"):
            col1, col2 = st.columns(2)
            
            with col1:
                start_date = st.date_input(
                    "Date de début",
                    value=datetime.now().date(),
                    min_value=datetime.now().date()
                )
                start_time = st.time_input(
                    "Heure de début",
                    value=datetime.now().time()
                )
            
            with col2:
                end_date = st.date_input(
                    "Date de fin",
                    value=(datetime.now() + timedelta(hours=2)).date(),
                    min_value=datetime.now().date()
                )
                end_time = st.time_input(
                    "Heure de fin",
                    value=(datetime.now() + timedelta(hours=2)).time()
                )
            
            notes = st.text_area(
                "Notes (optionnel)",
                placeholder="Ajoutez des informations supplémentaires...",
                help="Par exemple : numéro de plaque, type de véhicule, etc."
            )
            
            st.divider()
            
            # Récapitulatif
            st.markdown("### 📋 Récapitulatif")
            
            start_datetime = datetime.combine(start_date, start_time)
            end_datetime = datetime.combine(end_date, end_time)
            duration = end_datetime - start_datetime
            
            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Début", start_datetime.strftime("%d/%m/%Y %H:%M"))
            with col2:
                st.metric("Fin", end_datetime.strftime("%d/%m/%Y %H:%M"))
            with col3:
                hours = duration.total_seconds() / 3600
                st.metric("Durée", f"{hours:.1f}h")
            
            submitted = st.form_submit_button(
                "✅ Confirmer la réservation",
                type="primary",
                use_container_width=True
            )
            
            if submitted:
                # Vérifier que la durée est valide
                if end_datetime <= start_datetime:
                    st.error("❌ La date/heure de fin doit être après la date/heure de début")
                else:
                    # Créer la réservation
                    try:
                        headers = {
                            "Authorization": f"Bearer {st.session_state['access_token']}"
                        }
                        
                        reservation_data = {
                            "parking_id": parking_id,
                            "start_time": start_datetime.isoformat(),
                            "end_time": end_datetime.isoformat(),
                            "notes": notes
                        }
                        
                        response = requests.post(
                            f"{BACKEND_URL}/api/v1/reservations",
                            json=reservation_data,
                            headers=headers
                        )
                    
                        if response.status_code == 201:
                            st.success("✅ Réservation confirmée !")
                            st.balloons()
                            
                            # Afficher le récapitulatif
                            with st.expander("📋 Détails de votre réservation", expanded=True):
                                st.markdown(f"""
                                **Place réservée:** {parking.get('address', 'N/A')}, {parking.get('city', 'N/A')}  
                                **Période:** Du {start_datetime.strftime("%d/%m/%Y à %H:%M")} au {end_datetime.strftime("%d/%m/%Y à %H:%M")}  
                                **Durée:** {hours:.1f} heures  
                                **Statut:** � Occupé
                                """)
                                
                                if notes:
                                    st.write(f"**Notes:** {notes}")
                            
                            st.info("""
                            **Prochaines étapes :**
                            - Notez bien l'adresse de la place
                            - Arrivez à l'heure prévue
                            - Libérez la place à la fin de votre réservation
                            """)
                            
                            # Nettoyer la session
                            if st.button("🗺️ Retour à la carte"):
                                del st.session_state['parking_to_reserve']
                                st.switch_page("pages/1_Carte.py")
                            
                        elif response.status_code == 401:
                            st.error("❌ Session expirée. Veuillez vous reconnecter.")
                            del st.session_state['access_token']
                            del st.session_state['user_email']
                        elif response.status_code == 403:
                            st.error("❌ Vous n'avez pas les permissions pour réserver cette place.")
                        else:
                            st.error(f"❌ Erreur {response.status_code}: {response.text}")
                            
                    except requests.exceptions.ConnectionError:
                        st.error("❌ Impossible de se connecter à l'API.")
                    except Exception as e:
                        st.error(f"❌ Erreur inattendue: {str(e)}")
        
    else:
        st.error(f"❌ Impossible de récupérer les détails du parking (erreur {response.status_code})")
        
except Exception as e:
    st.error(f"❌ Erreur: {str(e)}")

# Section d'aide
st.divider()
st.subheader("❓ Aide")

with st.expander("Comment fonctionne la réservation ?"):
    st.markdown("""
    ### Processus de réservation :
    
    1. **Sélection** : Choisissez une place disponible (🟢) sur la carte
    2. **Connexion** : Connectez-vous avec vos identifiants
    3. **Période** : Définissez la date et l'heure de début et de fin
    4. **Confirmation** : Validez votre réservation
    5. **Statut** : La place passe de "disponible" à "réservé" (🟡)
    
    ### Important :
    - Seules les places **disponibles** peuvent être réservées
    - Vous devez être **connecté** pour réserver
    - La réservation change le statut de la place
    - Pensez à **libérer la place** après utilisation
    
    ### Fonctionnalités futures :
    - Système de réservations avec base de données dédiée
    - Notifications par email
    - Gestion des annulations
    - Historique des réservations
    - Rappels automatiques
    """)
