import streamlit as st
import requests
from datetime import datetime
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Profil Utilisateur", page_icon="👥", layout="wide")

st.title("👥 Profil Utilisateur")

# Vérifier si un user_id est passé en paramètre
if 'user_to_view' not in st.session_state:
    st.info("👈 Sélectionnez un utilisateur depuis la page Carte pour voir son profil")
    
    # Formulaire pour entrer un ID manuellement
    with st.form("user_id_form"):
        user_id = st.number_input("ID de l'utilisateur", min_value=1, step=1)
        submitted = st.form_submit_button("Voir le profil")
        
        if submitted:
            st.session_state['user_to_view'] = user_id
            st.rerun()
    
    st.stop()

user_id = st.session_state['user_to_view']

# Récupérer le profil public
try:
    response = requests.get(f"{BACKEND_URL}/api/v1/users/{user_id}/profile")
    
    if response.status_code == 200:
        profile = response.json()
        
        # Affichage du profil
        col1, col2 = st.columns([1, 2])
        
        with col1:
            st.subheader("📸 Photo")
            
            # Afficher la photo
            if profile.get('profile_picture'):
                if profile['profile_picture'].startswith('assets/'):
                    avatar_path = f"streamlit_app/{profile['profile_picture']}"
                    try:
                        st.image(avatar_path, width=200)
                    except:
                        st.info("📷 Photo de profil")
                else:
                    st.info("📷 Photo uploadée")
            else:
                st.info("📷 Aucune photo")
            
            # Statistiques
            st.divider()
            rating = profile.get('average_rating', 0.0)
            stars = "⭐" * int(rating) + "☆" * (5 - int(rating))
            st.metric("Note moyenne", f"{rating:.1f}/5")
            st.caption(stars)
            st.metric("Avis reçus", profile.get('total_reviews', 0))
        
        with col2:
            st.subheader(f"👤 {profile.get('full_name', 'Utilisateur')}")
            
            if profile.get('bio'):
                st.info(f"📝 {profile['bio']}")
            else:
                st.caption("Aucune bio")
            
            try:
                created_at = datetime.fromisoformat(profile['created_at'].replace('Z', '+00:00'))
                if created_at.tzinfo is not None:
                    created_at = created_at.replace(tzinfo=None)
                st.caption(f"Membre depuis {created_at.strftime('%B %Y')}")
            except:
                pass
        
        st.divider()
        
        # Section pour laisser un avis
        st.subheader("✍️ Laisser un avis")
        
        if 'access_token' not in st.session_state:
            st.warning("⚠️ Vous devez être connecté pour laisser un avis")
            
            with st.expander("Se connecter"):
                col1, col2 = st.columns(2)
                
                with col1:
                    email = st.text_input("Email", value="user@parking.com", key="review_email")
                with col2:
                    password = st.text_input("Mot de passe", type="password", value="User123!", key="review_password")
                
                login_button = st.button("🔓 Se connecter", type="primary")
                
                if login_button:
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
                            st.error("❌ Identifiants incorrects")
                    except Exception as e:
                        st.error(f"❌ Erreur: {str(e)}")
        else:
            with st.form("leave_review_form"):
                rating = st.select_slider(
                    "Note",
                    options=[1, 2, 3, 4, 5],
                    value=5,
                    format_func=lambda x: "⭐" * x
                )
                
                comment = st.text_area(
                    "Commentaire (optionnel)",
                    placeholder="Partagez votre expérience...",
                    max_chars=500,
                    height=100
                )
                
                submitted = st.form_submit_button("📤 Publier l'avis", type="primary")
                
                if submitted:
                    try:
                        headers = {"Authorization": f"Bearer {st.session_state['access_token']}"}
                        
                        review_data = {
                            "reviewed_user_id": user_id,
                            "rating": rating,
                            "comment": comment if comment else None
                        }
                        
                        response = requests.post(
                            f"{BACKEND_URL}/api/v1/reviews",
                            headers=headers,
                            json=review_data
                        )
                        
                        if response.status_code == 201:
                            st.success("✅ Avis publié avec succès !")
                            st.balloons()
                            st.rerun()
                        elif response.status_code == 400:
                            error = response.json().get('detail', 'Erreur')
                            st.error(f"❌ {error}")
                        elif response.status_code == 401:
                            st.error("❌ Session expirée. Reconnectez-vous.")
                            del st.session_state['access_token']
                            del st.session_state['user_email']
                        else:
                            st.error(f"❌ Erreur {response.status_code}")
                    except Exception as e:
                        st.error(f"❌ Erreur: {str(e)}")
        
        st.divider()
        
        # Avis reçus
        st.subheader("💬 Avis reçus")
        
        try:
            reviews_response = requests.get(
                f"{BACKEND_URL}/api/v1/users/{user_id}/reviews",
                params={"limit": 20}
            )
            
            if reviews_response.status_code == 200:
                reviews = reviews_response.json()
                
                if len(reviews) == 0:
                    st.info("📭 Cet utilisateur n'a pas encore reçu d'avis")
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
                                else:
                                    st.caption("_Aucun commentaire_")
                            
                            with col2:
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
        
        # Bouton retour
        if st.button("🔙 Retour"):
            del st.session_state['user_to_view']
            st.switch_page("pages/1_Carte.py")
        
    elif response.status_code == 404:
        st.error("❌ Utilisateur non trouvé")
        if st.button("🔙 Retour"):
            del st.session_state['user_to_view']
            st.rerun()
    else:
        st.error(f"❌ Erreur {response.status_code}")
        
except Exception as e:
    st.error(f"❌ Erreur: {str(e)}")

# Section d'aide
st.divider()
st.subheader("❓ Aide")

with st.expander("Comment laisser un avis ?"):
    st.markdown("""
    ### Laisser un avis
    
    **Prérequis :**
    - Vous devez être connecté
    - Vous ne pouvez pas vous noter vous-même
    
    **Étapes :**
    1. Sélectionnez une note de 1 à 5 étoiles
    2. (Optionnel) Ajoutez un commentaire
    3. Cliquez sur "📤 Publier l'avis"
    
    **Modification/Suppression :**
    - Vous pouvez modifier ou supprimer votre avis dans les 24 heures
    - Après 24h, l'avis devient permanent
    
    **Bonnes pratiques :**
    - Soyez honnête et constructif
    - Basez votre avis sur une expérience réelle
    - Respectez les autres utilisateurs
    """)
