"""
Módulo para la geocodificación de direcciones utilizando la API de Google Maps.
Permite convertir direcciones en texto a coordenadas geográficas.
"""

import os
import requests
from typing import Tuple, Optional

GOOGLE_API_KEY = os.getenv("GOOGLE_API_KEY", "AIzaSyAIm-lNbFztvlP4ucD5Ly_jFs0Og93vvKA")

class Geocoder:
    """
    Clase para convertir direcciones en coordenadas geográficas.
    
    Utiliza la API de Geocodificación de Google Maps para convertir direcciones
    en texto a coordenadas (latitud, longitud). También acepta coordenadas
    directamente en formato 'lat,lng'.
    """
    def __init__(self, api_key: Optional[str] = None):
        self.api_key = api_key or GOOGLE_API_KEY
        if not self.api_key:
            raise ValueError("Falta GOOGLE_API_KEY - definir en variable de entorno o pasar a Geocoder")

    @staticmethod
    def looks_like_coords(text: str) -> bool:
        parts = [p.strip() for p in text.split(",")]
        if len(parts) != 2: 
            return False
        try:
            lat = float(parts[0]); lng = float(parts[1])
            return -90 <= lat <= 90 and -180 <= lng <= 180
        except:
            return False

    def geocode(self, text: str) -> Tuple[float, float]:
        """
        Si text ya es 'lat,lng' lo retorna; si es dirección usa Geocoding API.
        """
        if self.looks_like_coords(text):
            lat, lng = map(float, text.split(","))
            return (lat, lng)

        url = "https://maps.googleapis.com/maps/api/geocode/json"
        params = {"address": text, "key": self.api_key}
        r = requests.get(url, params=params)
        r.raise_for_status()
        data = r.json()
        if data.get("status") != "OK" or not data.get("results"):
            raise ValueError(f"No se geocodificó: {text} - status {data.get('status')}")
        loc = data["results"][0]["geometry"]["location"]
        return (loc["lat"], loc["lng"])
