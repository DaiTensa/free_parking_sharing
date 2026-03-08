"""
Composant d'authentification réutilisable pour Streamlit.
"""
import streamlit as st
import requests
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")


def show_auth_form(show_register=True, default_email="", default_password=""):
    """
    Affiche un formulaire d'authentification avec onglets connexion/inscription.
    
    Args:
        show_register: Si True, affiche l'onglet d'inscription
        default_email: Email par défaut pour le formulaire de connexion
        default_password: Mot de passe par défaut pour le formulaire de connexion
    
    Returns:
        bool: True si l'utilisateur est connecté, False sinon
    """
    if 'access_token' in st.session_state:
        return True
    
    st.info("👋 Bienvenue ! Connectez-vous ou créez un compte pour continuer")
    
    if show_register:
        tab1, tab2 = st.tabs(["🔓  Se connecter", "📝 S'inscrire"])
    else:
        tab1 = st.container()
        tab2 = None
    
    with tab1:
        st.subheader("Connexion")
        
        with st.form("login_form"):
            email = st.text_input("Email", value=default_email, placeholder="votre@email.com")
            password = st.text_input("Mot de passe", value=default_password, type="password")
            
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
    
    if show_register and tab2 is not None:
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
                    if not reg_email or not reg_full_name or not reg_password or not reg_password_confirm:
                        st.error("❌ Veuillez remplir tous les champs obligatoires")
                    elif reg_password != reg_password_confirm:
                        st.error("❌ Les mots de passe ne correspondent pas")
                    elif len(reg_password) < 8:
                        st.error("❌ Le mot de passe doit contenir au moins 8 caractères")
                    else:
                        try:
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
                                st.error(f"❌ Erreur {response.status_code}")
                        except Exception as e:
                            st.error(f"❌ Erreur: {str(e)}")
            
            st.info("""
            **📋 Critères du mot de passe :**
            - Minimum 8 caractères
            - Au moins 1 lettre majuscule
            - Au moins 1 chiffre
            - Au moins 1 caractère spécial (!@#$%^&*)
            """)
    
    return False


def show_logout_button():
    """Affiche un bouton de déconnexion."""
    if 'access_token' in st.session_state:
        col1, col2 = st.columns([3, 1])
        with col1:
            st.success(f"✅ Connecté en tant que {st.session_state.get('user_email', 'Utilisateur')}")
        with col2:
            if st.button("🚪 Se déconnecter"):
                del st.session_state['access_token']
                if 'user_email' in st.session_state:
                    del st.session_state['user_email']
                st.rerun()
        return True
    return False
