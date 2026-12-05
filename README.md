# SeniorLife

Prototip universitari d’Enginyeria del Programari · UAB · Gonzalo & Co.
Acompanyament quotidià: salut, medicació, visites, seguiment cardíac simulat i grups amb activitats.

## Iniciar la demo

Requisits: Python 3.13 amb pip i Internet per instal·lar les dependències.
Descarrega i descomprimeix el ZIP del repositori (o clona'l). Des de la carpeta del projecte, en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.run_medication_demo
```

Obre [http://127.0.0.1:5000](http://127.0.0.1:5000). Les migracions i les dades fictícies es preparen automàticament i es conserven en reiniciar.

En Linux/macOS, crea l'entorn amb `python3.13` i substitueix `.\.venv\Scripts\python.exe` per `.venv/bin/python`.

Pacients: `pacient.a@example.test` i `pacient.b@example.test`.
Metges: `metge.a@example.test` i `metge.b@example.test`.
Contrasenya comuna: `SeniorLifeDemo!13`. A permet provar el registre inicial; B ja té tractament aprovat. Totes les dades són fictícies.
