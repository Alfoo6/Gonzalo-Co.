# SeniorLife

Prototip universitari d’Enginyeria del Programari · UAB · Gonzalo & Co.
Acompanyament quotidià per a persones grans: salut, medicació, visites i seguiment cardíac simulat.

## Iniciar la demo

Amb Python 3.13, des de la carpeta del projecte en PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m scripts.run_medication_demo
```

Obre [http://127.0.0.1:5000](http://127.0.0.1:5000). Les migracions i les dades fictícies es preparen automàticament i es conserven en reiniciar.

Comptes: `pacient.b@example.test` i `metge.b@example.test`.
Contrasenya: `SeniorLifeDemo!13`. També hi ha els comptes equivalents `.a` per provar el registre inicial.

[Especificació](SPEC.md) · [Arquitectura](ARCHITECTURE.md) · [Full de ruta](ROADMAP.md) · [Originals acadèmics](docs/) · [Lliuraments](releases/)
