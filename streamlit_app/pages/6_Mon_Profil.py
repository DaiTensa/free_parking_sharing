import streamlit as st
import requests
from PIL import Image
import io
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Mon Profil", page_icon="👤", layout="wide")

st.title("👤 Mon Profil")

# Section d'authentification
if 'access_token' not in st.session_state:
    st.info("👋 Bienvenue ! Connectez-vous ou créez un compte pour accéder à votre profil")
    
    # Tabs pour connexion / inscription
    tab1, tab2 = st.tabs(["🔓 Se connecter", "📝 S'inscrire"])
    
    with tab1:
        st.subheader("Connexion")
        
        with st.form("login_form"):
            email = st.text_input("Email", placeholder="votre@email.com")
            password = st.text_input("Mot de passe", type="password")
            
            submitted = st.form_submit_button("🔓 Se connecter", type="primary", use_container_width=True)
            
            if submitted:
                if not email or not password:
                    st.error("❌ Veuillez remplir tous les champs")
                else:
                    try:
                        response = requests.post(
                            f"{BACKEND_URL}/api/v1/auth/login",
                            data={"username": email, "password": password}
                        )
                        
                        if response.status_code == 200:
                            token_data = response.json()
                            st.session_state['access_token'] = token_data['access_token']
                            st.session_state['user_email'] = email
                            st.success(f"✅ Connecté en tant que {email}")
                            st.rerun()
                        else:
                            st.error("❌ Email ou mot de passe incorrect")
                    except Exception as e:
                        st.error(f"❌ Erreur de connexion: {str(e)}")
        
        with st.expander("💡 Comptes de test"):
            st.markdown("""
            **Utilisateur :**
            - Email : `user@parking.com`
            - Mot de passe : `User123!`
            
            **Admin :**
            - Email : `admin@parking.com`
            - Mot de passe : `Admin123!`
            """)
    
    with tab2:
        st.subheader("Créer un compte")
        
        with st.form("register_form"):
            reg_email = st.text_input("Email *", placeholder="votre@email.com", key="reg_email")
            reg_full_name = st.text_input("Nom complet *", placeholder="Jean Dupont", key="reg_name")
            reg_password = st.text_input("Mot de passe *", type="password", key="reg_password", 
                                        help="Min 8 caractères, 1 majuscule, 1 chiffre, 1 caractère spécial")
            reg_password_confirm = st.text_input("Confirmer le mot de passe *", type="password", key="reg_password_confirm")
            
            st.caption("* Champs obligatoires")
            
            submitted = st.form_submit_button("📝 Créer mon compte", type="primary", use_container_width=True)
            
            if submitted:
                # Validation
                if not reg_email or not reg_full_name or not reg_password or not reg_password_confirm:
                    st.error("❌ Veuillez remplir tous les champs obligatoires")
                elif reg_password != reg_password_confirm:
                    st.error("❌ Les mots de passe ne correspondent pas")
                elif len(reg_password) < 8:
                    st.error("❌ Le mot de passe doit contenir au moins 8 caractères")
                else:
                    try:
                        # Créer le compte
                        response = requests.post(
                            f"{BACKEND_URL}/api/v1/auth/register",
                            json={
                                "email": reg_email,
                                "password": reg_password,
                                "full_name": reg_full_name
                            }
                        )
                        
                        if response.status_code == 201:
                            st.success("✅ Compte créé avec succès !")
                            st.info("🔄 Connexion automatique en cours...")
                            
                            # Connexion automatique
                            login_response = requests.post(
                                f"{BACKEND_URL}/api/v1/auth/login",
                                data={"username": reg_email, "password": reg_password}
                            )
                            
                            if login_response.status_code == 200:
                                token_data = login_response.json()
                                st.session_state['access_token'] = token_data['access_token']
                                st.session_state['user_email'] = reg_email
                                st.balloons()
                                st.rerun()
                            else:
                                st.warning("⚠️ Compte créé mais erreur de connexion. Utilisez l'onglet 'Se connecter'.")
                        elif response.status_code == 400:
                            error_detail = response.json().get('detail', 'Erreur')
                            if 'already registered' in error_detail.lower():
                                st.error("❌ Cet email est déjà utilisé")
                            else:
                                st.error(f"❌ {error_detail}")
                        else:
                            st.error(f"❌ Erreur {response.status_code}: {response.text}")
                    except Exception as e:
                        st.error(f"❌ Erreur: {str(e)}")
        
        st.info("""
        **📋 Critères du mot de passe :**
        - Minimum 8 caractères
        - Au moins 1 lettre majuscule
        - Au moins 1 chiffre
        - Au moins 1 caractère spécial (!@#$%^&*)
        """)
    
    st.stop()

# Récupérer le profil
try:
    headers = {"Authorization": f"Bearer {st.session_state['access_token']}"}
    response = requests.get(f"{BACKEND_URL}/api/v1/users/me/profile", headers=headers)
    
    if response.status_code == 200:
        profile = response.json()
        
        # Header avec déconnexion
        col1, col2 = st.columns([3, 1])
        with col1:
            st.success(f"✅ Connecté en tant que {profile['email']}")
        with col2:
            if st.button("🚪 Se déconnecter"):
                del st.session_state['access_token']
                del st.session_state['user_email']
                st.rerun()
        
        st.divider()
        
        # Affichage du profil
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.subheader("📸 Photo de profil")
            
            # Afficher la photo actuelle
            if profile.get('profile_picture'):
                # Vérifier si c'est un avatar par défaut ou une photo uploadée
                if profile['profile_picture'].startswith('assets/'):
                    # Avatar par défaut
                    avatar_path = f"streamlit_app/{profile['profile_picture']}"
                    try:
                        st.image(avatar_path, width=200)
                    except:
                        st.info("📷 Photo de profil")
                else:
                    # Photo uploadée
                    st.info("📷 Photo uploadée (affichage à implémenter)")
            else:
                st.info("📷 Aucune photo de profil")
            
            # Upload de photo
            uploaded_file = st.file_uploader(
                "Changer la photo",
                type=['png', 'jpg', 'jpeg'],
                help="Max 2MB, formats: PNG, JPG, JPEG"
            )
            
            if uploaded_file is not None:
                if st.button("📤 Uploader", type="primary"):
                    try:
                        files = {"file": (uploaded_file.name, uploaded_file.getvalue(), uploaded_file.type)}
                        response = requests.post(
                            f"{BACKEND_URL}/api/v1/users/me/profile/picture",
                            headers=headers,
                            files=files
                        )
                        
                        if response.status_code == 200:
                            st.success("✅ Photo mise à jour !")
                            st.rerun()
                        else:
                            st.error(f"❌ Erreur: {response.text}")
                    except Exception as e:
                        st.error(f"❌ Erreur: {str(e)}")
        
        with col2:
            st.subheader("ℹ️ Informations")
            
            # Mode édition
            edit_mode = st.toggle("✏️ Éditer le profil")
            
            if edit_mode:
                with st.form("edit_profile_form"):
                    full_name = st.text_input(
                        "Nom complet",
                        value=profile.get('full_name', ''),
                        placeholder="Ex: Jean Dupont"
                    )
                    
                    phone = st.text_input(
                        "Téléphone",
                        value=profile.get('phone', ''),
                        placeholder="Ex: 06 12 34 56 78"
                    )
                    
                    bio = st.text_area(
                        "Bio",
                        value=profile.get('bio', ''),
                        placeholder="Parlez un peu de vous...",
                        max_chars=500,
                        height=100
                    )
                    
                    submitted = st.form_submit_button("💾 Sauvegarder", type="primary")
                    
                    if submitted:
                        try:
                            update_data = {
                                "full_name": full_name if full_name else None,
                                "phone": phone if phone else None,
                                "bio": bio if bio else None
                            }
                            
                            response = requests.put(
                                f"{BACKEND_URL}/api/v1/users/me/profile",
                                headers=headers,
                                json=update_data
                            )
                            
                            if response.status_code == 200:
                                st.success("✅ Profil mis à jour !")
                                st.rerun()
                            else:
                                st.error(f"❌ Erreur: {response.text}")
                        except Exception as e:
                            st.error(f"❌ Erreur: {str(e)}")
            else:
                # Mode affichage
                st.markdown(f"**📧 Email:** {profile['email']}")
                st.markdown(f"**👤 Nom:** {profile.get('full_name', 'Non renseigné')}")
                st.markdown(f"**📱 Téléphone:** {profile.get('phone', 'Non renseigné')}")
                st.markdown(f"**📝 Bio:** {profile.get('bio', 'Aucune bio')}")
                st.markdown(f"**🎭 Rôle:** {profile['role']}")
        
        st.divider()
        
        # Statistiques
        st.subheader("📊 Statistiques")
        
        col1, col2, col3 = st.columns(3)
        
        with col1:
            # Note moyenne avec étoiles
            rating = profile.get('average_rating', 0.0)
            stars = "⭐" * int(rating) + "☆" * (5 - int(rating))
            st.metric("Note moyenne", f"{rating:.1f}/5", stars)
        
        with col2:
            st.metric("Nombre d'avis", profile.get('total_reviews', 0))
        
        with col3:
            # Compter les parkings créés
            try:
                parkings_response = requests.get(
                    f"{BACKEND_URL}/api/v1/parkings",
                    params={"limit": 1000}
                )
                if parkings_response.status_code == 200:
                    all_parkings = parkings_response.json()['parkings']
                    # Filtrer par créateur (à améliorer avec un endpoint dédié)
                    my_parkings = len(all_parkings)  # Temporaire
                    st.metric("Places partagées", my_parkings)
            except:
                st.metric("Places partagées", "N/A")
        
        st.divider()
        
        # Avis reçus
        st.subheader("💬 Avis reçus")
        
        try:
            reviews_response = requests.get(
                f"{BACKEND_URL}/api/v1/users/{profile['id']}/reviews",
                params={"limit": 10}
            )
            
            if reviews_response.status_code == 200:
                reviews = reviews_response.json()
                
                if len(reviews) == 0:
                    st.info("📭 Vous n'avez pas encore reçu d'avis")
                else:
                    for review in reviews:
                        with st.container():
                            col1, col2 = st.columns([3, 1])
                            
                            with col1:
                                reviewer_name = review.get('reviewer_name', 'Utilisateur')
                                stars = "⭐" * review['rating']
                                st.markdown(f"**{reviewer_name}** {stars}")
                                
                                if review.get('comment'):
                                    st.write(review['comment'])
                            
                            with col2:
                                from datetime import datetime
                                try:
                                    created_at = datetime.fromisoformat(review['created_at'].replace('Z', '+00:00'))
                                    if created_at.tzinfo is not None:
                                        created_at = created_at.replace(tzinfo=None)
                                    st.caption(created_at.strftime('%d/%m/%Y'))
                                except:
                                    pass
                            
                            st.divider()
            else:
                st.error("❌ Impossible de charger les avis")
        except Exception as e:
            st.error(f"❌ Erreur: {str(e)}")
        
    elif response.status_code == 401:
        st.error("❌ Session expirée. Veuillez vous reconnecter.")
        del st.session_state['access_token']
        del st.session_state['user_email']
        st.rerun()
    else:
        st.error(f"❌ Erreur {response.status_code}")
        
except Exception as e:
    st.error(f"❌ Erreur: {str(e)}")

# Section d'aide
st.divider()
st.subheader("❓ Aide")

with st.expander("Comment gérer mon profil ?"):
    st.markdown("""
    ### Gestion du profil
    
    **Modifier mes informations :**
    1. Activez le mode "✏️ Éditer le profil"
    2. Modifiez vos informations
    3. Cliquez sur "💾 Sauvegarder"
    
    **Changer ma photo :**
    1. Cliquez sur "Changer la photo"
    2. Sélectionnez une image (max 2MB)
    3. Cliquez sur "📤 Uploader"
    
    **Mes statistiques :**
    - **Note moyenne** : Calculée automatiquement à partir des avis reçus
    - **Nombre d'avis** : Total des avis que vous avez reçus
    - **Places partagées** : Nombre de places que vous avez ajoutées
    
    **Avis reçus :**
    - Consultez les avis laissés par d'autres utilisateurs
    - Les avis sont affichés du plus récent au plus ancien
    """)
