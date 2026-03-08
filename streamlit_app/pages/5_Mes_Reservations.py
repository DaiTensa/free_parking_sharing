import streamlit as st
import requests
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Mes Réservations", page_icon="📋", layout="wide")

st.title("📋 Mes Réservations")

# Section d'authentification
if 'access_token' not in st.session_state:
    st.warning("⚠️ Vous devez être connecté pour voir vos réservations")
    
    with st.expander("Se connecter", expanded=True):
        col1, col2 = st.columns(2)
        
        with col1:
            email = st.text_input("Email", value="user@parking.com", key="my_reservations_email")
        with col2:
            password = st.text_input("Mot de passe", type="password", value="User123!", key="my_reservations_password")
        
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

# Récupérer mes réservations actives
try:
    headers = {
        "Authorization": f"Bearer {st.session_state['access_token']}"
    }
    
    response = requests.get(
        f"{BACKEND_URL}/api/v1/reservations/me",
        headers=headers
    )
    
    if response.status_code == 200:
        reservations = response.json()
        
        if len(reservations) == 0:
            st.info("📭 Aucune réservation active")
            st.markdown("""
            ### Comment réserver une place ?
            
            1. Allez sur la page **Carte**
            2. Recherchez une place disponible (🟢)
            3. Cliquez sur **"Réserver cette place"**
            4. Confirmez votre réservation
            """)
            
            if st.button("🗺️ Aller à la carte"):
                st.switch_page("pages/1_Carte.py")
        else:
            st.success(f"✅ {len(reservations)} réservation(s) active(s)")
            
            # Afficher chaque réservation
            for res in reservations:
                parking = res['parking']
                with st.container():
                    st.markdown(f"### 🔴 {parking.get('address', 'Sans adresse')}")
                    
                    col1, col2, col3 = st.columns(3)
                    
                    with col1:
                        st.markdown(f"""
                        **📍 Localisation**  
                        Ville: {parking.get('city', 'N/A')}  
                        Code postal: {parking.get('postal_code', 'N/A')}  
                        GPS: {parking['latitude']:.4f}, {parking['longitude']:.4f}
                        """)
                    
                    with col2:
                        st.markdown(f"""
                        **ℹ️ Informations**  
                        ID Réservation: {res['id']}  
                        Début: {res['start_time']}  
                        Fin: {res['end_time']}  
                        Statut: 🔴 Occupé  
                        """)
                        
                        if res.get('notes'):
                            st.info(f"📝 Notes: {res['notes']}")
                    
                    with col3:
                        st.markdown("**🎯 Actions**")
                        
                        # Bouton pour libérer la place
                        if st.button(f"🔓 Libérer cette place", key=f"free_{parking['id']}", type="primary"):
                            try:
                                release_data = {
                                    "parking_id": parking['id']
                                }
                                
                                release_response = requests.post(
                                    f"{BACKEND_URL}/api/v1/reservations/release",
                                    json=release_data,
                                    headers=headers
                                )
                                
                                if release_response.status_code == 200:
                                    st.success("✅ Place libérée avec succès !")
                                    st.balloons()
                                    st.rerun()
                                elif release_response.status_code == 401:
                                    st.error("❌ Session expirée. Reconnectez-vous.")
                                    del st.session_state['access_token']
                                    del st.session_state['user_email']
                                elif release_response.status_code == 404:
                                    st.error("❌ Réservation non trouvée")
                                else:
                                    st.error(f"❌ Erreur {release_response.status_code}: {release_response.text}")
                            except Exception as e:
                                st.error(f"❌ Erreur: {str(e)}")
                        
                        # Bouton pour voir sur la carte
                        if st.button(f"🗺️ Voir sur la carte", key=f"map_{parking['id']}"):
                            st.info("Fonctionnalité à venir : centrer la carte sur cette place")
                    
                    st.divider()
    else:
        st.error(f"❌ Erreur lors de la récupération des réservations (code {response.status_code})")
        
except Exception as e:
    st.error(f"❌ Erreur: {str(e)}")

# Section d'aide
st.divider()
st.subheader("❓ Aide")

with st.expander("Comment gérer mes réservations ?"):
    st.markdown("""
    ### Gestion des réservations
    
    **Voir mes réservations :**
    - Cette page affiche toutes les places actuellement réservées
    - Vous voyez les détails de chaque place (adresse, ville, coordonnées)
    
    **Libérer une place :**
    1. Cliquez sur le bouton **"🔓 Libérer cette place"**
    2. La place passe automatiquement de "réservé" (🟡) à "disponible" (🟢)
    3. D'autres utilisateurs peuvent maintenant la réserver
    
    **Important :**
    - Pensez à libérer vos places après utilisation
    - Cela permet à d'autres conducteurs de les trouver
    - Une place libérée rapidement aide la communauté
    
    ### Bonnes pratiques
    - ✅ Libérez la place dès que vous partez
    - ✅ Ajoutez une description utile lors de la création
    - ✅ Vérifiez régulièrement vos réservations actives
    """)
