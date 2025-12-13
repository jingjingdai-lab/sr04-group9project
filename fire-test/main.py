import multiprocessing
import tkinter as tk
from server.brain import TrafficBrain
from gui.app import SimulationApp

def run_brain():
    """Fonction exécutée dans le processus séparé pour démarrer le Brain IA."""
    brain = TrafficBrain()
    try:
        brain.start()  # Démarrer la boucle du cerveau (écoute des métriques et décisions)
    except KeyboardInterrupt:
        brain.stop()   # Permet d'interrompre proprement le Brain si nécessaire

if __name__ == "__main__":
    # Lancer le processus du Brain en arrière-plan
    brain_process = multiprocessing.Process(target=run_brain, daemon=True)
    brain_process.start()
    # Démarrer l'interface graphique de simulation dans le processus principal
    root = tk.Tk()
    app = SimulationApp(root)
    # Gestion de la fermeture de la fenêtre principale
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()
