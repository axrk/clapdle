# Clapdle

Un jeu de devinette façon Wordle sur le cinéma, en français. Un film mystère par jour, pioché parmi 1 500 films sortis entre 1910 et 1990.

Statut : en construction. Cette page d'attente sert d'adresse publique pour demander la clé API TMDB.

## Prévu

- **Quotidien** : un film par jour, identique pour tous, changement à 00:00 UTC.
- **Entraînement** : parties illimitées, hors statistiques.
- **Scène** : une image du film, floutée par niveaux.
- **Synopsis** : le résumé en français, révélé phrase par phrase.
- **Indices** : année, genres, réalisateur, pays, durée, acteurs principaux.

## Architecture

Page statique, sans build, hébergée sur GitHub Pages. `scripts/build-pool.py` interroge TMDB une fois (clé dans `.env`, jamais commitée) et écrit `movies.json`. Le navigateur ne fait aucun appel API.

Ce produit utilise l'API TMDB mais n'est ni approuvé ni certifié par TMDB.
