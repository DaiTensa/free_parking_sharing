import streamlit as st
import plotly.express as px
import plotly.graph_objects as go
import requests
import pandas as pd
import os
BACKEND_URL = os.environ.get("BACKEND_URL", "http://localhost:8000")

st.set_page_config(page_title="Statistiques", page_icon="📊", layout="wide")

st.title("Statistiques des Parkings")

# Récupérer tous les parkings
response = requests.get(f"{BACKEND_URL}/api/v1/parkings", params={"limit": 100})

if response.status_code == 200:
    data = response.json()
    parkings = data["parkings"]
    
    # Métriques principales
    col1, col2, col3, col4 = st.columns(4)
    
    total = len(parkings)
    available = sum(1 for p in parkings if p["status"] == "available")
    occupied = sum(1 for p in parkings if p["status"] == "occupied")
    reserved = sum(1 for p in parkings if p["status"] == "reserved")
    
    col1.metric("Total", total)
    col2.metric("Disponibles", available, f"{available/total*100:.1f}%" if total > 0 else "0%")
    col3.metric("Occupés", occupied, f"{occupied/total*100:.1f}%" if total > 0 else "0%")
    col4.metric("Réservés", reserved, f"{reserved/total*100:.1f}%" if total > 0 else "0%")
    
    # Graphique en camembert
    st.subheader("Répartition par statut")
    
    status_counts = pd.DataFrame({
        'Statut': ['Disponible', 'Occupé', 'Réservé'],
        'Nombre': [available, occupied, reserved]
    })
    
    fig = px.pie(
        status_counts,
        values='Nombre',
        names='Statut',
        color='Statut',
        color_discrete_map={
            'Disponible': '#00CC96',
            'Occupé': '#EF553B',
            'Réservé': '#FFA15A'
        }
    )
    st.plotly_chart(fig, use_container_width=True)
    
    # Répartition par ville
    st.subheader("Parkings par ville")
    
    cities = {}
    for p in parkings:
        city = p.get('city', 'Inconnu')
        cities[city] = cities.get(city, 0) + 1
    
    city_df = pd.DataFrame(list(cities.items()), columns=['Ville', 'Nombre'])
    city_df = city_df.sort_values('Nombre', ascending=False)
    
    fig2 = px.bar(city_df, x='Ville', y='Nombre', color='Nombre')
    st.plotly_chart(fig2, use_container_width=True)