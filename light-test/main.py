import multiprocessing
import tkinter as tk
from server.brain import TrafficBrain
from gui.app import SimulationApp

def run_brain():
    """Fonction exécutée dans le processus séparé pour démarrer le Brain IA."""
    brain = TrafficBrain()
    try:
        brain.start()
    except KeyboardInterrupt:
        brain.stop()

if __name__ == "__main__":
    brain_process = multiprocessing.Process(target=run_brain, daemon=True)
    brain_process.start()

    root = tk.Tk()
    app = SimulationApp(root)

    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()
