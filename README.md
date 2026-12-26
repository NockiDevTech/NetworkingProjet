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
- **Concepteur de topologie** : canevas libre — palette routeurs, switches,
  serveurs et clients, déplacement libre, liens à la souris, interfaces
  associées à un VLAN et une adresse IP (avec le réseau correspondant et le
  sous-réseau du plan). Le schéma est sauvegardé avec le projet dans SQLite
  et exportable en PNG/SVG.
- **Planificateur de routage** : adossé au schéma du concepteur — routes
  connectées déduites automatiquement des interfaces IP, routes statiques
  et route par défaut saisies par routeur, vérification de chaque route
  (saut suivant joignable, recouvrement, doublons) et joignabilité de tous
  les réseaux depuis le routeur choisi (routage inter-VLAN). Export de la
  configuration Cisco IOS des routeurs du schéma.
- **Rapports** : résumé du plan, exports PDF/Excel/CSV, impression du
  rapport et historique des actions (projets).
- **Persistance (Phase 5)** : projets enregistrés dans SQLite
  (`data/ip_architect.db`, 100 % local), restauration de la dernière
  session, duplication/suppression. L'application démarre **à vide**
  (aucune donnée fictive) : à vous de saisir vos réseaux et vos projets.
- **Exports** (menu « Exporter ») : rapport PDF, tableau Excel, données CSV,
  configuration Cisco IOS (routeur « router-on-a-stick » + pools DHCP),
  projet JSON portable (export/import), **projet compact partageable
  (.ipa)** — plan, schéma du concepteur et routes de routage en un seul
  fichier JSON compressé (gzip), à envoyer à un ami qui l'importe via
  « Ouvrir un projet (JSON ou .ipa) », image PNG de la topologie.
- **Détail des calculs (mode apprentissage)** : dans chaque page, un
  panneau dépliable « Voir le détail du calcul » montre les étapes
  effectuées en coulisse — conversion binaire octet par octet, opérations
  ET/OU sur les masques, puissances de 2, bits empruntés, alignement des
  blocs VLSM — pour savoir refaire les calculs à la main, sans l'outil.
- **Aides à la lecture** : carte d'occupation proportionnelle du bloc
  principal, plages DHCP suggérées par sous-réseau, conseils automatiques
  d'optimisation et infobulle « pourquoi ce préfixe ? » sur chaque service.
- **Paramètres** : passerelle par défaut des planificateurs (QSettings) et
  **thème de l'interface** clair ou sombre (bascule instantanée, logo de la
  barre latérale adapté, palettes du concepteur/routage/topologie suivent).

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
- [x] Phase 5 : persistance SQLite (projets, historique, session), exports
      PDF/Excel/CSV, impression, configuration Cisco IOS, JSON, carte
      d'occupation, conseils d'optimisation ; démarrage à vide (aucune
      donnée fictive préchargée)
- [x] Concepteur de topologie : équipements et liens dessinés librement,
      interfaces VLAN/IP, schéma persisté avec le projet, exports PNG/SVG
- [x] Planificateur de routage : routes connectées déduites des interfaces,
      routes statiques et route par défaut, vérification inter-VLAN,
      configuration Cisco
- [x] Phase 6 : finalisation — spécification PyInstaller
      (`IPArchitect.spec`), icône multi-tailles (`app.ico`), métadonnées de
      version Windows et script `build_windows.bat` ; l'exécutable
      `IPArchitect.exe` se construit sous Windows par
      `build_windows.bat` (PyInstaller ne cross-compile pas)
