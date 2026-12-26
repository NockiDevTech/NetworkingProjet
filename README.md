# IP Architect

Application locale de calcul et de conception de plans d'adressage IP
(Windows, Linux, macOS — Python 3.11+ ; visé : 3.13+).

## Installation

```bash
python -m venv .venv
# Windows : .venv\Scripts\activate
# Linux/macOS : source .venv/bin/activate
pip install -r requirements.txt
```

## Lancement

Interface graphique (démarre sur le **VLSM Planner**) :

```bash
python main.py
```

Calculateur IPv4 en console :

```bash
python main.py 192.168.1.10/24
python main.py            # sans argument et sans PySide6 : console interactive
```

Saisies IPv4 acceptées : `IP`, `IP/préfixe`, `IP/masque`, `IP masque`.
Sans préfixe, il est déduit de la classe (A = /8, B = /16, C = /24, sinon /32).

## Tests

```bash
python -m pytest                    # tests du moteur (core/models)
python -m pytest tests/test_ui.py   # tests d'interface (ignorés sans PySide6)
```

Sur Linux sans affichage, les tests d'interface utilisent le mode offscreen :

```bash
QT_QPA_PLATFORM=offscreen python -m pytest tests/test_ui.py
```

## Fonctionnalités actuelles

- **Dashboard** : accès aux outils et résumé du plan en cours.
- **Calculateur IPv4** : réseau, broadcast, masques (décimal/binaire), plages
  utilisables, classe historique, type d'adresse (gère /31 et /32).
- **Calculateur IPv6** : forme canonique et décompressée, réseau, préfixe,
  nombre d'adresses du bloc, première/dernière adresse, type.
- **Subnetting (FLSM)** : par nombre de sous-réseaux ou par nombre d'hôtes.
- **VLSM Planner** : besoins par service, génération sans chevauchement,
  passerelles (première/dernière/aucune, comptées en supplément ou non),
  jauge d'utilisation et statistiques réelles.
- **Network Planner** : entreprise, bâtiments et départements (VLAN, DHCP),
  génération d'un plan d'adressage global en mode VLSM ou FLSM.
- **Topologie réseau** : schéma routeur → sous-réseaux du plan en cours.
- **Rapports** : résumé du plan (exports et impression en Phase 5).
- **Paramètres** : passerelle par défaut des planificateurs (QSettings).

La maquette de référence est `Planificateur VLSM IP Architect.png` ;
l'illustration d'en-tête se remplace dans
`assets/illustrations/header_network.svg`, les icônes dans `assets/icons/`,
le thème dans `assets/styles/app.qss`.

## Avancement

- [x] Phase 1 : fondation, modèles, moteur IPv4, tests
- [x] Phase 2 : FLSM, VLSM, validations
- [x] Phase 3 : interface PySide6 (fenêtre, navigation, pages de calcul,
      VLSM Planner conforme à la maquette, topologie)
- [x] Phase 4 : Network Planner (entreprise, bâtiments, départements,
      VLAN, DHCP, passerelles, génération globale VLSM/FLSM)
- [ ] Phase 5 : SQLite et exports (PDF, Excel, CSV)
- [ ] Phase 6 : finalisation et exécutable Windows
