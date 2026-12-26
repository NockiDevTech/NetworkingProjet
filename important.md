# PROMPT — Développement de IP Architect

Tu es un ingénieur logiciel senior spécialisé en Python, en ingénierie réseau, en algorithmique IP et en développement d'applications desktop avec PySide6.

Ta mission est de concevoir et développer une application desktop professionnelle appelée **IP Architect**, destinée aux administrateurs réseau, étudiants en réseaux informatiques et ingénieurs systèmes.

L'application doit permettre de calculer, concevoir, organiser et optimiser automatiquement des plans d'adressage IP.

## 1. Technologies imposées

- Python 3.13+
- PySide6 pour l'interface graphique.
- ipaddress pour les opérations natives de manipulation IP.
- SQLite pour la persistance locale.
- Matplotlib pour les visualisations réseau.
- OpenPyXL pour les exports Excel.
- ReportLab pour les rapports PDF.
- Pytest pour les tests unitaires.

L'application doit fonctionner entièrement en local, sans connexion Internet obligatoire.

## 2. Identité visuelle et interface

Créer une interface desktop moderne inspirée des logiciels professionnels d'administration réseau.

Nom : IP Architect.

Style graphique :
- Thème sombre.
- Bleu nuit comme couleur principale.
- Cyan et bleu électrique pour les éléments interactifs.
- Blanc pour les textes.
- Vert pour les validations.
- Rouge pour les erreurs.
- Interface fluide, propre et ergonomique.
- Icônes cohérentes.
- Tableaux modernes.
- Navigation latérale persistante.

La fenêtre principale doit comporter :

1. Dashboard
2. Calculateur IPv4
3. Calculateur IPv6
4. Subnetting
5. VLSM Planner
6. FLSM Planner
7. Network Planner
8. Topologie réseau
9. Rapports
10. Paramètres

Prévoir une interface responsive au redimensionnement de la fenêtre.

## 3. Architecture logicielle

Respecter impérativement une architecture modulaire séparant :

- La logique métier.
- Les algorithmes de calcul réseau.
- La couche de données.
- Les services d'exportation.
- L'interface graphique.

Architecture initiale souhaitée :

IP-Architect/
│
├── main.py
├── requirements.txt
├── README.md
│
├── core/
│   ├── ipv4.py
│   ├── ipv6.py
│   ├── subnetting.py
│   ├── vlsm.py
│   ├── flsm.py
│   ├── validation.py
│   └── network_planner.py
│
├── models/
│   ├── network.py
│   ├── subnet.py
│   └── department.py
│
├── database/
│   ├── connection.py
│   ├── repositories.py
│   └── migrations.py
│
├── services/
│   ├── export_pdf.py
│   ├── export_excel.py
│   └── report.py
│
├── ui/
│   ├── main_window.py
│   ├── dashboard.py
│   ├── calculator_ipv4.py
│   ├── calculator_ipv6.py
│   ├── vlsm_view.py
│   ├── flsm_view.py
│   ├── network_planner.py
│   ├── topology.py
│   ├── reports.py
│   └── components/
│
├── assets/
│   ├── icons/
│   └── styles/
│
└── tests/
    ├── test_ipv4.py
    ├── test_ipv6.py
    ├── test_vlsm.py
    └── test_flsm.py

Tu peux améliorer cette architecture si nécessaire, mais conserve la séparation des responsabilités.

## 4. Fonctionnalités du moteur réseau

### A. Calculateur IPv4

L'utilisateur doit pouvoir saisir une adresse IP avec ou sans notation CIDR.

Afficher automatiquement :
- Adresse IP.
- Adresse réseau.
- Adresse broadcast.
- Masque décimal.
- Masque binaire.
- Préfixe CIDR.
- Nombre total d'adresses.
- Nombre d'adresses utilisables.
- Première adresse utilisable.
- Dernière adresse utilisable.
- Classe historique de l'adresse.
- Type d'adresse : privée, publique, loopback, link-local, etc.

Gérer correctement les cas particuliers comme /31 et /32.

### B. Calculateur IPv6

Prévoir :
- Adresse réseau IPv6.
- Préfixe.
- Adresse réseau canonique.
- Nombre d'adresses disponibles.
- Première et dernière adresses du bloc.
- Validation IPv6.
- Compression et décompression des adresses.

### C. Subnetting FLSM

Permettre de diviser un réseau principal en plusieurs sous-réseaux de taille identique.

L'utilisateur fournit :
- Le réseau principal.
- Le nombre de sous-réseaux souhaité ou le nombre d'hôtes par sous-réseau.

Le programme calcule automatiquement les sous-réseaux et leurs caractéristiques.

### D. Subnetting VLSM

C'est l'une des fonctionnalités centrales du logiciel.

L'utilisateur fournit un réseau principal et plusieurs besoins en adresses IP.

Exemple :

Réseau principal : 192.168.10.0/24

| Département | Nombre d'équipements |
|---|---:|
| Commercial | 100 |
| Administration | 50 |
| Informatique | 25 |
| Serveurs | 10 |

L'algorithme doit :

1. Trier les besoins par ordre décroissant.
2. Calculer le nombre de bits hôtes nécessaires.
3. Déterminer le préfixe CIDR optimal.
4. Attribuer les blocs sans chevauchement.
5. Calculer les adresses réseau et broadcast.
6. Déterminer les plages utilisables.
7. Calculer les masques.
8. Déterminer les passerelles selon la stratégie choisie.
9. Vérifier que chaque sous-réseau appartient au réseau principal.
10. Détecter les dépassements de capacité.

Ne jamais attribuer des sous-réseaux qui se chevauchent.

Prévoir une option permettant de comptabiliser la passerelle en supplément du nombre d'équipements demandé.

### E. Network Planner

Cette fonctionnalité doit permettre de concevoir automatiquement un plan d'adressage complet à partir d'un cahier des charges.

L'utilisateur pourra :
- Créer une entreprise.
- Ajouter des bâtiments.
- Ajouter des départements.
- Définir le nombre d'équipements par département.
- Définir les VLAN.
- Définir les passerelles.
- Définir les besoins DHCP.
- Choisir un réseau principal.
- Choisir le mode FLSM ou VLSM.

Le logiciel doit générer un plan d'adressage global.

## 5. Visualisation graphique

Créer une page Topologie réseau permettant de représenter graphiquement :

- Le routeur principal.
- Les switches.
- Les VLAN.
- Les différents sous-réseaux.
- Les départements.
- Les plages IP attribuées.

Utiliser Matplotlib ou une solution graphique adaptée à PySide6.

Les couleurs doivent permettre de distinguer facilement les sous-réseaux.

## 6. Gestion des projets

L'utilisateur doit pouvoir :

- Créer un nouveau projet.
- Ouvrir un projet existant.
- Modifier un plan d'adressage.
- Enregistrer les modifications.
- Supprimer un projet.
- Consulter l'historique.
- Sauvegarder les données dans SQLite.

Les projets doivent être conservés après fermeture du logiciel.

## 7. Exportation

Permettre de générer :

- Des rapports PDF professionnels.
- Des tableaux Excel.
- Des fichiers CSV.

Les rapports doivent contenir les informations du réseau principal, les sous-réseaux, les masques, les passerelles, les plages utilisables et les statistiques d'utilisation.

## 8. Qualité et sécurité du code

Exigences obligatoires :

- Code propre et modulaire.
- Fonctions clairement documentées.
- Gestion des exceptions.
- Validation des entrées utilisateur.
- Aucun calcul réseau directement dans les widgets graphiques.
- Aucun code métier dans main_window.py.
- Tests unitaires pour les algorithmes.
- Aucune donnée fictive présentée comme un résultat réel.
- Éviter les dépendances inutiles.
- Utiliser les signaux et slots PySide6 correctement.
- Éviter de bloquer le thread graphique pendant les traitements.

## 9. Méthode de développement

Ne développe pas toute l'application dans un seul fichier.

Travaille progressivement.

**Phase 1 : Fondation**
- Créer l'arborescence.
- Configurer l'environnement Python.
- Créer les modèles de données.
- Développer le moteur IPv4.
- Développer les tests IPv4.
- Vérifier les résultats.

**Phase 2 : Algorithmes**
- Développer le FLSM.
- Développer le VLSM.
- Développer les validations.
- Tester les chevauchements et les limites de capacité.

**Phase 3 : Interface**
- Créer la fenêtre principale.
- Ajouter le menu latéral.
- Créer le Dashboard.
- Développer les pages de calcul.

**Phase 4 : Network Planner**
- Ajouter la création des projets.
- Ajouter les départements.
- Générer automatiquement les plans d'adressage.

**Phase 5 : Persistance et exports**
- SQLite.
- PDF.
- Excel.
- CSV.

**Phase 6 : Finalisation**
- Tests complets.
- Optimisation.
- Gestion des erreurs.
- Génération d'un exécutable Windows.

## 10. Première tâche à exécuter maintenant

Commence uniquement par la PHASE 1.

Je veux que tu :

1. Analyses les besoins.
2. Crées l'arborescence du projet.
3. Configures les dépendances.
4. Implémentes les premiers modèles de données.
5. Développes un moteur IPv4 fiable.
6. Écrives les tests unitaires.
7. Exécutes les tests.
8. Corriges les erreurs éventuelles.

L'application doit pouvoir être lancée avec :

python main.py

Ne te contente pas de me donner des exemples de code ou des explications : travaille directement dans les fichiers du projet.

À chaque phase, vérifie que le code existant fonctionne avant de passer à la suivante.

Ne supprime pas les fonctionnalités déjà développées lors des améliorations futures.

**Objectif final :** obtenir un véritable logiciel professionnel de conception, de calcul et d'optimisation d'adressage IP, utilisable par des étudiants et des professionnels des réseaux informatiques.