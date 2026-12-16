# Paralelización (GPU y CPU)

Aceleración del porkchop Tierra–Júpiter (misión Europa) mediante dos enfoques complementarios:

| Carpeta | Enfoque | Contenido |
| :--- | :--- | :--- |
| [`GPU/`](GPU/README.md) | **Paralelización en GPU (CUDA/CuPy)** | Lambert vectorizado + propagador GBS en kernel CUDA (1 hilo/trayectoria) y validación en GMAT. |
| [`CPU/`](CPU/README.md) | **Paralelización en CPU (1 → 16 núcleos)** | Script simple (`gmat_cpu.py`) que reparte celdas reales de GMAT en una cola dinámica entre `K` procesos GMAT simultáneos y guarda los tiempos en JSON. |
