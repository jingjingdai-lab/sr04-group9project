import sys
import threading
import tkinter as tk
from gui.app import SimulationApp
from server.brain import TrafficBrain

def run_server():
    brain = TrafficBrain()
    try:
        brain.start()
    except KeyboardInterrupt:
        brain.stop()

def run_client():
    root = tk.Tk()
    app = SimulationApp(root)
    root.protocol("WM_DELETE_WINDOW", app.close)
    root.mainloop()

if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "server":
        run_server()
    elif len(sys.argv) > 1 and sys.argv[1] == "client":
        run_client()
    else:
        # Mode Dev "Tout en un" (Lance le server dans un thread pour tester facile)
        print("Lancement mode DÉVELOPPEMENT (Server Thread + Client GUI)")
        server_thread = threading.Thread(target=run_server, daemon=True)
        server_thread.start()
        run_client()