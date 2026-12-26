# IP Architect

Application locale de calcul et de conception de plans d'adressage IP.

## Installation (Windows, Python 3.13+)

```powershell
py -3.13 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
```

## Lancement

```powershell
.venv\Scripts\python main.py 192.168.1.10/24
.venv\Scripts\python main.py
```

Saisies acceptées : `IP`, `IP/préfixe`, `IP/masque`, `IP masque`.
Sans préfixe, il est déduit de la classe (A = /8, B = /16, C = /24, sinon /32).

## Tests

```powershell
.venv\Scripts\python -m pytest
```

## Avancement

- [x] Phase 1 : fondation, modèles, moteur IPv4, tests
- [x] Phase 2 : FLSM, VLSM, validations
- [ ] Phase 3 : interface PySide6
- [ ] Phase 4 : Network Planner
- [ ] Phase 5 : SQLite et exports
- [ ] Phase 6 : finalisation et exécutable Windows
