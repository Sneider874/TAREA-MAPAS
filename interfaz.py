# interfaz.py
import tkinter as tk
from tkinter import messagebox, scrolledtext
import os
import folium
from typing import List
from geocodificacion import Geocoder
from api_rutas import Node, Graph, RouteOptimizer, request_directions, decode_polyline

# Asegúrate de tener GOOGLE_API_KEY en las variables de entorno
geocoder = Geocoder()

class App:
    """Interfaz gráfica para el cálculo de rutas óptimas con paradas intermedias."""
    
    def __init__(self, master):
        """Inicializa la interfaz gráfica con todos sus componentes."""
        self.master = master
        master.title("Ruteo básico (Colombia) - Demo")

        # Campo de origen
        tk.Label(master, text="Origen").grid(row=0, column=0, sticky="w")
        tk.Label(master, text="Ejemplo: 'Ibagué, Tolima' o '4.4389,-75.2322'", 
                font=('Arial', 8, 'italic')).grid(row=1, column=1, sticky="w")
        self.entry_origin = tk.Entry(master, width=60)
        self.entry_origin.grid(row=0, column=1, padx=4, pady=2)
        self.entry_origin.insert(0, "Ibagué, Tolima, Colombia")

        # Campo de destino
        tk.Label(master, text="Destino").grid(row=2, column=0, sticky="w")
        tk.Label(master, text="Ejemplo: 'Bogotá, Colombia' o '4.6097,-74.0817'",
                font=('Arial', 8, 'italic')).grid(row=3, column=1, sticky="w")
        self.entry_dest = tk.Entry(master, width=60)
        self.entry_dest.grid(row=2, column=1, padx=4, pady=2)
        self.entry_dest.insert(0, "Bogotá, Colombia")

        # Campo de paradas intermedias
        tk.Label(master, text="Paradas intermedias").grid(row=4, column=0, sticky="nw")
        tk.Label(master, text="Una parada por línea. Ejemplo:\nEspinal, Tolima\nMelgar, Tolima",
                font=('Arial', 8, 'italic')).grid(row=5, column=1, sticky="w")
        self.text_waypoints = scrolledtext.ScrolledText(master, width=45, height=8)
        self.text_waypoints.grid(row=4, column=1, padx=4, pady=2)
        self.text_waypoints.insert("1.0", "Espinal, Tolima, Colombia\nMelgar, Tolima, Colombia")

        # Opciones de optimización
        self.opt_var = tk.StringVar(value="dist")
        tk.Label(master, text="Criterio de optimización:").grid(row=6, column=0, sticky="w")
        tk.Radiobutton(master, text="Optimizar Distancia", variable=self.opt_var, value="dist").grid(row=6, column=1, sticky="w")
        tk.Radiobutton(master, text="Optimizar Tiempo", variable=self.opt_var, value="time").grid(row=7, column=1, sticky="w")

        # Botones de acción
        button_frame = tk.Frame(master)
        button_frame.grid(row=8, column=0, columnspan=2, pady=6)
        
        self.run_btn = tk.Button(button_frame, text="Calcular ruta óptima", command=self.run)
        self.run_btn.pack(side=tk.LEFT, padx=5)
        
        self.clear_btn = tk.Button(button_frame, text="Limpiar campos", command=self.clear_fields)
        self.clear_btn.pack(side=tk.LEFT, padx=5)

        self.log = scrolledtext.ScrolledText(master, width=80, height=10)
        self.log.grid(row=5, column=0, columnspan=2, padx=4, pady=4)

    def log_print(self, *args):
        self.log.insert("end", " ".join(map(str,args)) + "\n")
        self.log.see("end")

    def clear_fields(self):
        """Limpia todos los campos de entrada de la interfaz."""
        self.entry_origin.delete(0, tk.END)
        self.entry_dest.delete(0, tk.END)
        self.text_waypoints.delete("1.0", tk.END)
        self.log.delete("1.0", tk.END)
        self.opt_var.set("dist")

    def run(self):
        """Ejecuta el cálculo de la ruta óptima con los datos ingresados."""
        origin_text = self.entry_origin.get().strip()
        dest_text = self.entry_dest.get().strip()
        way_text = self.text_waypoints.get("1.0", "end").strip()
        way_lines = [l.strip() for l in way_text.splitlines() if l.strip()]

        try:
            self.log_print("Geocodificando...")
            origin_coord = geocoder.geocode(origin_text)
            dest_coord = geocoder.geocode(dest_text)
            nodes = [Node("Origen", origin_coord)]
            for i, w in enumerate(way_lines):
                coord = geocoder.geocode(w)
                nodes.append(Node(f"Parada {i+1}", coord))
            nodes.append(Node("Destino", dest_coord))
            self.log_print(f"Nodos: {[n.label for n in nodes]}")

            self.log_print("Construyendo grafo (Distance Matrix)...")
            g = Graph(nodes)
            g.build()

            self.log_print("Optimizando orden de paradas (recursivo con poda)...")
            opt_time = (self.opt_var.get() == "time")
            optimizer = RouteOptimizer(g, optimize_by_time=opt_time)
            order, cost = optimizer.solve_fixed_ends(origin_idx=0, dest_idx=len(nodes)-1)
            if order is None:
                messagebox.showerror("Error", "No se encontró ruta factible.")
                return
            self.log_print("Orden óptimo (indices):", order)
            labels_order = [nodes[i].label for i in order]
            self.log_print("Orden óptimo (labels):", labels_order)
            unidad = "segundos" if opt_time else "metros"
            self.log_print(f"Costo total: {cost} {unidad}")

            self.log_print("Solicitando ruta detallada a Directions API...")
            directions = request_directions(nodes, order)
            if directions.get("routes"):
                poly = directions["routes"][0]["overview_polyline"]["points"]
                coords = decode_polyline(poly)
                # generar mapa
                centro = coords[0] if coords else nodes[0].latlng
                m = folium.Map(location=centro, zoom_start=7)
                folium.PolyLine(coords, weight=6, opacity=0.8).add_to(m)
                # marcadores
                for idx in order:
                    n = nodes[idx]
                    folium.Marker(location=n.latlng, popup=n.label).add_to(m)
                out = "ruta_optima.html"
                m.save(out)
                self.log_print(f"Mapa guardado en {out}")
                messagebox.showinfo("Listo", f"Ruta calculada. Se creó '{out}'. Ábrelo en tu navegador.")
            else:
                messagebox.showwarning("Directions", "Directions API no retornó rutas (ver log).")
        except Exception as e:
            self.log_print("Error:", e)
            messagebox.showerror("Excepción", str(e))


if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()

