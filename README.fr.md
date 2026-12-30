# MD Browser pour Home Assistant

🇬🇧 [Read in English](https://github.com/Patafoin/ha-md-browser/blob/main/README.md) · 🇩🇪 [Auf Deutsch lesen](https://github.com/Patafoin/ha-md-browser/blob/main/README.de.md)

[![Marketplace (HACS)](https://img.shields.io/badge/Marketplace%20%28HACS%29-default-41BDF5.svg)](https://hacs.xyz/)
[![GitHub release](https://img.shields.io/github/v/release/Patafoin/ha-md-browser)](https://github.com/Patafoin/ha-md-browser/releases)
[![Validate](https://github.com/Patafoin/ha-md-browser/actions/workflows/validate.yml/badge.svg)](https://github.com/Patafoin/ha-md-browser/actions/workflows/validate.yml)
[![Tests](https://github.com/Patafoin/ha-md-browser/actions/workflows/tests.yml/badge.svg)](https://github.com/Patafoin/ha-md-browser/actions/workflows/tests.yml)

Lisez un dossier de notes **Markdown** depuis la barre latérale de Home Assistant : l'arborescence à gauche, la page choisie au centre, mise en forme avec votre thème. En lecture seule.

![Une page](https://raw.githubusercontent.com/Patafoin/ha-md-browser/main/docs/images/fr/page.png)

## Fonctionnalités

- Une **entrée de barre latérale par dossier** (ajoutez l'intégration plusieurs fois pour plusieurs dossiers), avec son titre et son icône.
- **Arborescence** des dossiers et fichiers Markdown (`.md`, `.markdown`), avec un filtre. Les dossiers sans fichier Markdown ne sont pas affichés.
- Un dossier qui contient un `README.md` ou un `index.md` l'affiche ; sinon son contenu est listé.
- **Rendu** : CommonMark, tableaux, listes de tâches, texte barré, notes de bas de page, ancres de titres. L'en-tête YAML (Obsidian, sites statiques) est masqué.
- Les **liens relatifs** entre pages (`../guide/installation.md`, `installation.md#etapes`, `/index.md` depuis la racine du dossier) s'ouvrent dans le panneau ; le bouton retour et les favoris fonctionnent. Les liens externes s'ouvrent dans un nouvel onglet.
- Les **images** du dossier (`png`, `jpg`, `gif`, `webp`, `avif`, `svg`…) sont affichées.
- Utilisable sur téléphone : l'arborescence devient un volet.

## Sécurité

L'intégration est conçue pour ne montrer *que* ce que vous avez choisi, *qu'à* qui vous l'avez choisi.

- **Confinée au dossier.** Le navigateur n'envoie jamais qu'un chemin relatif au dossier. `..`, chemins absolus, lettres de lecteur, antislashs, fichiers et dossiers cachés (`.git`, `.obsidian`, `.env`…) sont refusés. Les liens symboliques sont résolus, et refusés s'ils mènent hors du dossier. Sous Linux et macOS, le fichier réellement ouvert est revérifié après l'ouverture.
- **Uniquement du Markdown et des images.** Rien d'autre n'est jamais lu, même dans le dossier : un lien nommé `notes.md` qui pointe vers `secrets.yaml` est refusé.
- **Aucun script.** Les pages sont rendues sur le serveur et assainies par liste blanche ([nh3](https://github.com/messense/nh3), l'assainisseur Rust *ammonia*) : aucun `<script>`, gestionnaire d'événement, lien `javascript:`, iframe, formulaire, SVG ou style en ligne ne passe. Les liens vers des fichiers hors du dossier perdent leur URL.
- Les **images** sont servies par une vue authentifiée, via des URL signées pour l'utilisateur courant et valables une heure, avec `X-Content-Type-Options: nosniff` et une `Content-Security-Policy` qui isole le fichier (un SVG ouvert seul n'exécute aucun script).
- **Administrateurs uniquement par défaut.** L'option *Administrateurs uniquement* masque l'entrée de la barre latérale aux autres utilisateurs **et** refuse leurs requêtes côté serveur. Décochez-la pour ouvrir un dossier à tous.
- Le dossier de configuration de Home Assistant (ou un dossier qui le contient) et le disque entier ne peuvent pas être choisis.
- Les requêtes refusées sont journalisées en avertissement, avec le nom de l'utilisateur.

## Installation

[![HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=Patafoin&repository=ha-md-browser&category=integration)

1. Paramètres → **Marketplace** → cherchez **MD Browser**, puis installez-la. Avant Home Assistant 2026.11, faites de même dans **HACS**.
2. Redémarrez Home Assistant s'il le demande.
3. **Paramètres → Appareils et services → Ajouter une intégration → MD Browser**.

[![Config flow](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=md_browser)

## Configuration

| Champ | |
|---|---|
| Dossier | Chemin absolu **tel que Home Assistant le voit**. Docker : le chemin dans le container (montez un volume). Home Assistant OS : `/share/…`, `/media/…` ou un stockage réseau. Windows/macOS (Core) : un chemin complet comme `C:\Docs` ou `/Users/moi/Docs`. |
| Titre, icône | Modifiables ensuite dans les options. L'adresse de la page (`/md-browser-<titre>`) est fixée à la création. |
| Administrateurs uniquement | Coché par défaut. |

Pour changer le dossier d'une entrée : ⋮ → *Reconfigurer*.

## Limites

- Lecture seule : pas d'édition.
- Les fichiers de plus de 2 Mo (pages) ou 20 Mo (images) ne sont pas affichés ; les très gros dossiers (plus de 10 000 entrées) sont listés en partie.
- Les URL des images expirent au bout d'une heure : rouvrez la page pour les renouveler.
- Les images externes (`https://…`) sont chargées par votre navigateur depuis leur site.

## Licence

MIT
