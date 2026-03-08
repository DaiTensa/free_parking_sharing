import streamlit as st
import folium
from streamlit_folium import folium_static
import requests
import sys
from pathlib import Path

# Add utils directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "utils"))
from geocoding import geocode_address
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Carte des Parkings", page_icon="🗺️", layout="wide")

st.title("🗺️ Carte des Parkings Disponibles")

# Initialiser session_state pour les résultats
if 'parkings_data' not in st.session_state:
    st.session_state.parkings_data = None
if 'search_params' not in st.session_state:
    st.session_state.search_params = {
        'location': 'Lille, France',
        'latitude': 50.6292,
        'longitude': 3.0573,
        'radius': 10,
        'status': 'available'
    }

# Sidebar pour les filtres
with st.sidebar:
    st.header("Recherche")
    
    # Recherche par lieu
    st.subheader("Localisation")
    location_input = st.text_input(
        "Ville ou lieu",
        value=st.session_state.search_params['location'],
        placeholder="Ex: Lille, Roubaix, Place de la République Paris",
        help="Entrez une ville, une adresse ou un lieu"
    )
    
    # Option pour utiliser la géolocalisation du navigateur
    use_my_location = st.checkbox("Utiliser ma position actuelle")
    
    if use_my_location:
        st.info("Astuce : Autorisez la géolocalisation dans votre navigateur")
        # Note: La géolocalisation du navigateur nécessite JavaScript
        # Pour Streamlit, on peut utiliser streamlit-js ou demander manuellement
        st.warning("Fonctionnalité en développement. Utilisez la recherche par ville pour le moment.")
    
    radius = st.slider(
        "Rayon de recherche (km)",
        1, 50,
        st.session_state.search_params['radius']
    )
    
    st.divider()
    
    # Filtres supplémentaires
    st.subheader("Filtres")
    
    status = st.selectbox(
        "Statut",
        ["Tous", "available", "occupied"],
        index=["Tous", "available", "occupied"].index(st.session_state.search_params['status']),
        format_func=lambda x: {
            "Tous": "Tous les statuts",
            "available": "🟢 Disponible",
            "occupied": "🔴 Occupé"
        }[x]
    )
    
    # Filtre par fraîcheur (places récemment ajoutées)
    freshness = st.selectbox(
        "Fraîcheur",
        ["Toutes", "< 1 heure", "< 2 heures"],
        help="Afficher uniquement les places ajoutées récemment (plus susceptibles d'être réellement disponibles)"
    )
    
    if freshness != "Toutes":
        st.info(f"Les places ajoutées {freshness} sont plus susceptibles d'être disponibles")
    
    search_button = st.button("Rechercher", type="primary", use_container_width=True)

# Fonction pour géocoder une adresse
def geocode_location(location_str):
    """Convertit une adresse en coordonnées GPS"""
    try:
        result = geocode_address(location_str)
        if result:
            return result["lat"], result["lon"], result["display_name"]
        else:
            return None, None, None
    except Exception as e:
        st.error(f"❌ {str(e)}")
        return None, None, None

# Récupérer les parkings depuis l'API
if search_button:
    # Géocoder le lieu recherché
    with st.spinner(f"Recherche de '{location_input}'..."):
        lat, lon, full_address = geocode_location(location_input)
    
    if lat and lon:
        st.success(f"Position trouvée: {full_address}")
        
        params = {
            "latitude": lat,
            "longitude": lon,
            "radius": radius
        }
        if status != "Tous":
            params["status"] = status
        
        # Sauvegarder les paramètres de recherche
        st.session_state.search_params = {
            'location': location_input,
            'latitude': lat,
            'longitude': lon,
            'radius': radius,
            'status': status
        }
        
        try:
            response = requests.get(f"{BACKEND_URL}/api/v1/parkings", params=params)
            
            if response.status_code == 200:
                data = response.json()
                parkings = data["parkings"]
                
                # Filtrer par fraîcheur si nécessaire
                if freshness != "Toutes":
                    from datetime import datetime, timedelta
                    
                    now = datetime.now()
                    if freshness == "< 1 heure":
                        cutoff = now - timedelta(hours=1)
                    else:  # < 2 heures
                        cutoff = now - timedelta(hours=2)
                    
                    # Filtrer les parkings créés après le cutoff
                    filtered_parkings = []
                    for p in parkings:
                        try:
                            # Parser la date de création (format ISO)
                            created_at = datetime.fromisoformat(p['created_at'].replace('Z', '+00:00'))
                            # Convertir en temps local si nécessaire
                            if created_at.tzinfo is not None:
                                created_at = created_at.replace(tzinfo=None)
                            
                            if created_at >= cutoff:
                                filtered_parkings.append(p)
                        except:
                            # Si erreur de parsing, inclure quand même
                            filtered_parkings.append(p)
                    
                    parkings = filtered_parkings
                    st.info(f"Filtré par fraîcheur: {len(parkings)} place(s) ajoutée(s) {freshness}")
                
                st.session_state.parkings_data = parkings
            else:
                st.error(f"Erreur API: {response.status_code}")
                st.session_state.parkings_data = None
        except Exception as e:
            st.error(f"Erreur de connexion: {str(e)}")
            st.session_state.parkings_data = None
    else:
        st.error(f"Impossible de trouver '{location_input}'. Essayez avec une autre adresse ou ville.")

# Afficher les résultats si disponibles
if st.session_state.parkings_data is not None:
    parkings = st.session_state.parkings_data
    
    st.success(f"{len(parkings)} parking(s) trouvé(s) dans un rayon de {st.session_state.search_params['radius']} km")
    
    # Créer la carte
    m = folium.Map(
        location=[st.session_state.search_params['latitude'],
                  st.session_state.search_params['longitude']],
        zoom_start=13,
        tiles="OpenStreetMap"
    )
    
    # Ajouter un cercle pour visualiser le rayon de recherche
    folium.Circle(
        location=[st.session_state.search_params['latitude'],
                  st.session_state.search_params['longitude']],
        radius=st.session_state.search_params['radius'] * 1000,  # Convertir km en mètres
        color='blue',
        fill=True,
        fillOpacity=0.1,
        popup=f"Rayon de recherche: {st.session_state.search_params['radius']} km"
    ).add_to(m)
    
    # Ajouter un marqueur pour la position de recherche
    folium.Marker(
        [st.session_state.search_params['latitude'],
         st.session_state.search_params['longitude']],
        popup=f"{st.session_state.search_params['location']}",
        icon=folium.Icon(color="blue", icon="search", prefix='fa')
    ).add_to(m)
    
    # Ajouter les parkings
    for parking in parkings:
        # Couleur selon le statut
        if parking["status"] == "available":
            color = "green"
            icon = "car"
        elif parking["status"] == "reserved":
            color = "orange"
            icon = "clock"
        else:  # occupied
            color = "red"
            icon = "ban"
        
        popup_html = f"""
        <div style="min-width: 200px;">
            <h4>{parking.get('address', 'Adresse inconnue')}</h4>
            <p><b>Statut:</b> {parking['status']}</p>
            <p><b>Ville:</b> {parking.get('city', 'N/A')}</p>
            <p><b>Code postal:</b> {parking.get('postal_code', 'N/A')}</p>
            <p><i>{parking.get('description', '')}</i></p>
            <p><b>Créateur:</b> {parking.get('creator_name', 'Inconnu')}</p>
            <p><b>Réservé par:</b> {parking.get('reserved_by_user_name') or 'Aucun'}</p>
        </div>
        """
        
        folium.Marker(
            [parking["latitude"], parking["longitude"]],
            popup=folium.Popup(popup_html, max_width=300),
            icon=folium.Icon(color=color, icon=icon, prefix='fa')
        ).add_to(m)
    
    # Afficher la carte avec folium_static (plus robuste derrière les proxys Cloud)
    folium_static(m, width=1200, height=600)
    
    # Tableau des résultats
    st.subheader("Liste des parkings")
    
    if len(parkings) == 0:
        st.info("Aucun parking trouvé dans cette zone. Essayez d'augmenter le rayon de recherche.")
    else:
        for parking in parkings:
            status_emoji = {
                "available": "🟢",
                "occupied": "🔴"
            }.get(parking["status"], "⚪")
            
            with st.expander(f"{status_emoji} {parking.get('address', 'Sans adresse')} - {parking.get('city', 'Ville inconnue')}"):
                col1, col2 = st.columns(2)
                with col1:
                    st.write(f"Adresse:** {parking.get('address', 'N/A')}")
                    st.write(f"Ville:** {parking.get('city', 'N/A')}")
                    st.write(f"Code postal:** {parking.get('postal_code', 'N/A')}")
                with col2:
                    st.write(f"Statut:** {parking['status']}")
                    st.write(f"GPS:** {parking['latitude']:.4f}, {parking['longitude']:.4f}")
                    st.write(f"ID:** {parking['id']}")
                    st.write(f"Créateur:** {parking.get('creator_name', 'Inconnu')}")
                    st.write(f"Réservé par:** {parking.get('reserved_by_user_name') or 'Aucun'}")
                
                if parking.get('description'):
                    st.write(f"Description:** {parking['description']}")
                
                # Afficher la date de création
                try:
                    from datetime import datetime
                    created_at = datetime.fromisoformat(parking['created_at'].replace('Z', '+00:00'))
                    if created_at.tzinfo is not None:
                        created_at = created_at.replace(tzinfo=None)
                    
                    now = datetime.now()
                    time_diff = now - created_at
                    
                    if time_diff.total_seconds() < 3600:  # Moins d'1 heure
                        minutes = int(time_diff.total_seconds() / 60)
                        time_str = f"il y a {minutes} minute(s)"
                        st.success(f"Ajouté {time_str}")
                    elif time_diff.total_seconds() < 7200:  # Moins de 2 heures
                        time_str = f"il y a {int(time_diff.total_seconds() / 3600)} heure(s)"
                        st.info(f"Ajouté {time_str}")
                    else:
                        st.caption(f"Ajouté le {created_at.strftime('%d/%m/%Y à %H:%M')}")
                except:
                    pass
                
                st.divider()
                
                # Boutons d'action selon le statut
                if parking['status'] == 'available':
                    if st.button(f"Réserver cette place", key=f"reserve_{parking['id']}"):
                        st.session_state['parking_to_reserve'] = parking['id']
                        st.switch_page("pages/4_Reserver.py")
                
                elif parking['status'] == 'occupied':
                    # Bouton pour annuler la réservation (libérer la place)
                    if 'access_token' in st.session_state:
                        # On vérifie si c'est l'utilisateur courant qui a réservé
                        is_reserver = parking.get('reserved_by_user_name') == st.session_state.get('user_email')
                        # Note: Idéalement on vérifierait l'ID utilisateur, mais ici on simplifie avec le nom/email
                        # Le backend fera la vérification de sécurité finale
                        
                        if st.button(f"Libérer cette place", key=f"cancel_{parking['id']}", type="secondary"):
                            try:
                                headers = {
                                    "Authorization": f"Bearer {st.session_state['access_token']}"
                                }
                                
                                release_data = {
                                    "parking_id": parking['id']
                                }
                                
                                response = requests.post(
                                    f"{BACKEND_URL}/api/v1/reservations/release",
                                    json=release_data,
                                    headers=headers
                                )
                                
                                if response.status_code == 200:
                                    st.success("Place libérée avec succès !")
                                    st.info("Actualisez la page pour voir les changements")
                                    # Forcer le rechargement des données
                                    st.session_state.parkings_data = None
                                    st.rerun()
                                elif response.status_code == 401:
                                    st.error("Session expirée. Reconnectez-vous.")
                                elif response.status_code == 404:
                                    st.warning("Aucune réservation active trouvée pour vous sur cette place")
                                else:
                                    st.error(f"Erreur {response.status_code}: {response.text}")
                            except Exception as e:
                                st.error(f"Erreur: {str(e)}")
                    else:
                        st.info("Connectez-vous pour libérer cette place")
else:
    st.info("Utilisez les filtres dans la barre latérale et cliquez sur 'Rechercher' pour afficher les parkings sur la carte.")
    
    # Afficher une carte par défaut
    st.subheader("Carte de France")
    default_map = folium.Map(
        location=[46.603354, 1.888334],  # Centre de la France
        zoom_start=6,
        tiles="OpenStreetMap"
    )
    folium_static(default_map, width=1200, height=400)