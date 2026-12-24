# Clapdle

Un jeu de devinette façon Wordle sur le cinéma, en français. Un film mystère par jour, pioché parmi 1 500 films sortis entre 1910 et 1990.

Jouer : https://axrk.github.io/clapdle/

## Modes

- **Quotidien** : un film par jour, identique pour tous, changement à minuit (heure de Paris).
- **Entraînement** : parties illimitées dans chacun des trois modes (Classique, Scène, Synopsis), hors statistiques.
- **Scène** : une image du film sans texte, floutée sur 10 niveaux. Chaque erreur l'éclaircit. Des indices gratuits se débloquent aux erreurs 0, 2, 4, 6 et 8 : décennie et genres, pays, premier rôle, réalisateur, forme du titre.
- **Synopsis** : le résumé en français, révélé par paliers à chaque erreur. Les mots du titre sont masqués.
- **Indices** : année, genres, réalisateur, pays, durée, et acteurs en commun (parmi les 8 premiers rôles de chaque film, affichés en vert).

## Architecture

Page statique, sans build, hébergée sur GitHub Pages. `scripts/build-pool.py` interroge TMDB une fois (clé dans `.env`, jamais commitée) et écrit `movies.json`. Le navigateur ne fait aucun appel API.

Ce produit utilise l'API TMDB mais n'est ni approuvé ni certifié par TMDB.

## Lancer en local

```bash
python3 -m http.server 8000
```

Puis ouvrir http://localhost:8000.

## Mettre à jour la liste des films

`movies.json` est généré, pas édité à la main. Il faut une clé API TMDB (v3) dans un fichier `.env` (voir `.env.example`, ignoré par git) :

```bash
python3 scripts/build-pool.py --size 1500
```

Le script prend les films les plus votés sortis entre 1910 et 1990 (hors documentaires et téléfilms, 45 min minimum). Le film du jour dépend de cette liste : la régénérer change les films des jours à venir. À faire rarement.

Le film du jour est calculé dans le navigateur : quelqu'un qui lit le code peut le deviner à l'avance.
