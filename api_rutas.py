"""
Módulo para el cálculo de rutas óptimas utilizando la API de Google Maps.
Incluye clases para representar nodos, grafo y optimizador de rutas.
"""

import os
import math
import requests
from typing import List, Tuple, Dict, Optional
from dataclasses import dataclass

GOOGLE_API_KEY = "AIzaSyAIm-lNbFztvlP4ucD5Ly_jFs0Og93vvKA"

@dataclass
class Node:
    """
    Representa un punto en el mapa con etiqueta y coordenadas.
    
    Attributes:
        label: Nombre o descripción del punto
        latlng: Tupla (latitud, longitud) con las coordenadas
    """
    label: str
    latlng: Tuple[float, float]

class Graph:
    """Matriz completa entre nodos usando Distance Matrix API (para n pequeño)."""
    def __init__(self, nodes: List[Node], api_key: Optional[str] = None):
        self.nodes = nodes
        self.n = len(nodes)
        self.api_key = api_key or GOOGLE_API_KEY
        self.dist = [[math.inf]*self.n for _ in range(self.n)]   # metros
        self.time = [[math.inf]*self.n for _ in range(self.n)]   # segundos

    def build(self):
        origins = ["{:.6f},{:.6f}".format(*n.latlng) for n in self.nodes]
        destinations = origins.copy()
        url = "https://maps.googleapis.com/maps/api/distancematrix/json"
        params = {
            "origins": "|".join(origins),
            "destinations": "|".join(destinations),
            "key": self.api_key,
            "units": "metric"
        }
        r = requests.get(url, params=params)
        r.raise_for_status()
        data = r.json()
        if data.get("status") != "OK":
            raise RuntimeError("Distance Matrix API error: " + str(data))
        for i, row in enumerate(data["rows"]):
            for j, elem in enumerate(row["elements"]):
                if elem.get("status") == "OK":
                    self.dist[i][j] = elem["distance"]["value"]
                    self.time[i][j] = elem["duration"]["value"]
                else:
                    self.dist[i][j] = math.inf
                    self.time[i][j] = math.inf

class RouteOptimizer:
    """Branch-and-bound muy básico para origen/destino fijos."""
    def __init__(self, graph: Graph, optimize_by_time: bool = False):
        self.g = graph
        self.n = graph.n
        self.by_time = optimize_by_time
        self.best_order: Optional[List[int]] = None
        self.best_cost = math.inf

    def edge_cost(self, i: int, j: int) -> float:
        return self.g.time[i][j] if self.by_time else self.g.dist[i][j]

    def solve_fixed_ends(self, origin_idx: int = 0, dest_idx: int = -1):
        """
        Resuelve la ruta óptima con origen y destino fijos.
        
        Args:
            origin_idx: Índice del nodo de origen (default 0)
            dest_idx: Índice del nodo de destino (default -1, último nodo)
        
        Returns:
            Tupla (orden_nodos, costo_total) con la mejor ruta encontrada
        """
        if dest_idx == -1:
            dest_idx = self.n - 1
        waypoints = [i for i in range(self.n) if i not in (origin_idx, dest_idx)]

        # heurística greedy para upper bound
        init = self._greedy(origin_idx, dest_idx, waypoints)
        if init is not None:
            cost_init = self._path_cost([origin_idx] + init + [dest_idx])
            self.best_cost = cost_init
            self.best_order = [origin_idx] + init + [dest_idx]

        # recursión con poda
        def dfs(curr: int, path: List[int], acc_cost: float):
            # poda
            if acc_cost >= self.best_cost:
                return
            if len(path) == len(waypoints):
                total = acc_cost + self.edge_cost(curr, dest_idx)
                if total < self.best_cost:
                    self.best_cost = total
                    self.best_order = [origin_idx] + path + [dest_idx]
                return
            # candidatos ordenados por coste ascendente (mejora poda)
            candidates = []
            for w in waypoints:
                if w not in path:
                    c = self.edge_cost(curr, w)
                    candidates.append((c, w))
            candidates.sort(key=lambda x: x[0])
            for c, w in candidates:
                if math.isinf(c):
                    continue
                dfs(w, path + [w], acc_cost + c)

        dfs(origin_idx, [], 0.0)
        return self.best_order, self.best_cost

    def _greedy(self, origin, dest, waypoints):
        curr = origin
        remaining = set(waypoints)
        order = []
        while remaining:
            nxt = min(remaining, key=lambda x: self.edge_cost(curr, x))
            if math.isinf(self.edge_cost(curr, nxt)):
                return None
            order.append(nxt)
            remaining.remove(nxt)
            curr = nxt
        return order

    def _path_cost(self, path: List[int]) -> float:
        s = 0.0
        for a, b in zip(path, path[1:]):
            s += self.edge_cost(a, b)
        return s

def request_directions(nodes: List[Node], order: List[int], api_key: Optional[str] = None) -> Dict:
    api_key = api_key or GOOGLE_API_KEY
    origin = "{:.6f},{:.6f}".format(*nodes[order[0]].latlng)
    dest = "{:.6f},{:.6f}".format(*nodes[order[-1]].latlng)
    waypoints = "|".join("{:.6f},{:.6f}".format(*nodes[i].latlng) for i in order[1:-1]) if len(order) > 2 else None
    url = "https://maps.googleapis.com/maps/api/directions/json"
    params = {"origin": origin, "destination": dest, "key": api_key, "units": "metric"}
    if waypoints:
        params["waypoints"] = waypoints
    r = requests.get(url, params=params)
    r.raise_for_status()
    data = r.json()
    return data

# pequeña util para decodificar polyline (usada en interfaz para folium)
def decode_polyline(polyline_str: str):
    index, lat, lng = 0, 0, 0
    coordinates = []
    while index < len(polyline_str):
        result, shift = 0, 0
        while True:
            b = ord(polyline_str[index]) - 63
            index += 1
            result |= (b & 0x1f) << shift
            shift += 5
            if b < 0x20:
                break
        dlat = ~(result >> 1) if (result & 1) else (result >> 1)
        lat += dlat

        result, shift = 0, 0
        while True:
            b = ord(polyline_str[index]) - 63
            index += 1
            result |= (b & 0x1f) << shift
            shift += 5
            if b < 0x20:
                break
        dlng = ~(result >> 1) if (result & 1) else (result >> 1)
        lng += dlng

        coordinates.append((lat / 1e5, lng / 1e5))
    return coordinates
