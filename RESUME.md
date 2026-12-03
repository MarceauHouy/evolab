# Prompt de reprise (à coller dans une session fraîche)

> À METTRE À JOUR à la fin de chaque session (`/relais save`) — c'est le point d'entrée de tout nouvel agent.
> Dernière mise à jour : 2026-12-03.

Contexte : EvoLab, application de bureau d'évolution expérimentale (simulations de génétique des populations pour l'enseignement et la recherche), projet personnel de l'utilisateur à but d'être partagé aux établissements universitaires et lycées. Moteur Python exécuté dans l'app via Pyodide/WebAssembly (100 % hors ligne), interface React 19 + TypeScript, coquille Tauri 2. Version 0.1.0, licences MIT (code) + CC BY 4.0 (contenu).
Projet : racine de ce dépôt (en local : ~/Bureau/Maison de Claude/evolab ; GitHub : MarceauHouy/evolab)
Source de vérité : docs/ (en anglais) — lis d'abord README.md, puis docs/ARCHITECTURE.md et CONTRIBUTING.md. Détails : docs/SPECIFICATION.md (§3 architecture, §4 moteur, §8 distribution), docs/VALIDATION.md, docs/MODELS.md (généré depuis le code), CHANGELOG.md.

CE QUI EST DÉJÀ FAIT (ne pas refaire) — les 6 étapes sont terminées :
- 1. Spécification + état de l'art → docs/SPECIFICATION.md, docs/RESEARCH.md
- 2. Moteur : 7 modèles (engine/evolab/models/ : wf_locus, moran, multilocus, quantitative, spatial, sexual_selection, competition), protocoles, RNG reproductible, CLI, suite de validation → engine/, docs/VALIDATION.md
- 3. Interface : menus, panneaux redimensionnables/masquables, thèmes clair/sombre, modes guidé/recherche, paramètres live, inspecteur, export PNG/SVG/CSV → app/src/
- 4. Analyse : comparaisons de groupes + tailles d'effet, régression, fixation, Ne, équation du sélectionneur ; chaque nombre étiqueté observé / estimation / théorie → engine/evolab/analysis/
- 5. Bibliothèque : 23 expériences guidées (engine/evolab/library/01…23-*.json), générées par engine/tools/make_library.py — SANS conclusions pré-écrites
- 6. Dépôt/distribution : README avec capture, USER_GUIDE, ARCHITECTURE, DATA_FORMATS, MODELS, VALIDATION, licences, CONTRIBUTING, CHANGELOG, CITATION.cff, workflows CI + release, modèles d'issues/PR (.github/)
- Correctifs de la passe finale : clé de styles de ligne (théorie) toujours visible en disposition 4 graphes (détails en infobulle) ; bouton « Export this group » quand « Export all » CSV échoue (groupes avec nb de dèmes/loci différents).

VÉRIFIÉ LE 2026-12-03 :
- Moteur : 123/123 tests passent (~54 s), contre résultats exacts ou théoriques publiés.
- Parité app (Pyodide) vs Python natif : 23/23 expériences identiques (11 au bit près, 12 à ≤1e-12 relatif, arrondi flottant).
- Interface : typecheck, tests unitaires, build de prod OK.
- Linux : .deb et .rpm construits dans le conteneur podman ; .rpm installé en conteneur et lancé sous Xvfb → fenêtre ouverte, moteur chargé (Python 3.14.2, NumPy 2.4.6, SciPy 1.18.0).
- docs/MODELS.md correspond au code.

OUTILLAGE EN PLACE (installé et testé) :
- Moteur : `. .venv/bin/activate && cd engine && pytest -q` (venv à la racine : .venv/)
- Interface (dans app/) : `npm run setup` (une fois : runtime Pyodide + wheels) · `npm run dev` (http://localhost:5174, ré-empaquette le moteur à chaque démarrage) · `npm run typecheck && npm test` · `npm run build`
- Parité : `cd app && node scripts/parity.mjs ../.venv/bin/python`
- Doc modèles : `python engine/tools/make_model_docs.py docs/MODELS.md` (CI : `--check`)
- Bibliothèque : depuis engine/ : `python tools/make_library.py evolab/library`
- Paquets Linux (depuis la racine) : `podman build -t evolab-build -f packaging/linux/Containerfile .` puis `podman run --rm --security-opt label=disable -v "$PWD":/src evolab-build packaging/linux/build.sh`
  → .cache/target/release/bundle/deb/EvoLab_0.1.0_amd64.deb et .cache/target/release/bundle/rpm/EvoLab-0.1.0-1.x86_64.rpm
- PIÈGES :
  - Le binaire (~29,6 Mo) embarque les assets compressés : impossible de grep des chaînes de code dedans pour vérifier une version → le lancer (Xvfb dans le conteneur) et regarder.
  - Le moteur est ré-empaqueté par `dev`/`build` (scripts/pack-engine.mjs) : modifier engine/ sans relancer = ancienne version dans l'app.
  - Sorties de commandes longues tronquées par le hook context-mode → rediriger vers le scratchpad et lire par morceaux.

CONVENTIONS :
- Tout changement de résultats d'un modèle existant (mêmes paramètres + graine) ⇒ nouvelle version du modèle (patch = métadonnées, minor = ajout optionnel sans effet, major sinon) + entrée CHANGELOG.
- `theory()` étiquette honnêtement : deterministic / expectation / approximation ; sinon `unavailable` avec la raison.
- Tirages aléatoires uniquement via les générateurs par réplicat fournis, ordre fixe. Tests Monte Carlo : graines fixes, tolérance 4 erreurs-types.
- Interface sobre : plat, bordures, pas de dégradés, ombres seulement sur menus flottants, pas d'emoji ; variables CSS de app/src/styles.css ; deux thèmes ; chaque axe a un titre avec unité ; distinction observé/estimation/théorie toujours visible.
- docs et code en anglais.

ÉTAT ACTUEL :
- Linux : fini et vérifié.
- Windows / macOS / AppImage / CI : workflows écrits (.github/workflows/ci.yml, release.yml) mais JAMAIS exécutés — pas de dépôt GitHub.
- Git : dépôt initialisé, AUCUN commit (tout est non suivi).

LIMITES CONNUES :
- Builds Windows/macOS non signés (avertissement au 1er lancement).
- Pas de test end-to-end automatisé de l'interface (vérifiée à la main en navigateur headless).
- Modèles individu-centrés 1,5–3× plus lents dans l'app qu'en Python natif.
- Nom « EvoLab » provisoire (deux projets inactifs sans lien l'utilisent ; le README le dit).

PROCHAINES ÉTAPES (dans l'ordre, chacune sur demande de l'utilisateur) :
1. Premier commit (seulement si l'utilisateur le demande ; branche main vide).
2. L'utilisateur crée le dépôt GitHub → push → faire tourner ci.yml, corriger ce qui casse.
3. Lancer release.yml : construire et tester Windows, macOS, AppImage.
4. Optionnel : signature des builds, test E2E de l'interface, performance des modèles individu-centrés, nom définitif.

CONTRAINTES ABSOLUES :
- Ne pas committer/pusher sans demande explicite.
- Exactitude scientifique d'abord ; ne jamais écrire de conclusions dans les guides de la bibliothèque.
- Arrêter les serveurs locaux (vite, etc.) lancés en fin de session.
- Mettre à jour ce fichier en fin de session (`/relais save`, sauvegarde de l'ancien dans .relais/).
