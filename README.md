# Clapdle

Un jeu de devinette façon Wordle sur le cinéma, en français. Un film mystère par jour, pioché parmi 1 500 films sortis entre 1910 et 2010.

Jouer : https://axrk.github.io/clapdle/

## Jeux et formats

Trois jeux, chacun jouable en deux formats.

- **Classique** : comparez chaque proposition au film mystère (année, genres, réalisateur, pays, durée, acteurs parmi les 8 premiers rôles). Les personnes comptent aussi par leurs liens :
  - réalisateur en jaune s'il a travaillé (réalisation, écriture, production ou rôle) sur un autre film avec le réalisateur mystère ;
  - acteur en vert s'il joue aussi dans le film mystère, en jaune s'il a joué dans un autre film du réalisateur mystère.
- **Scène** : une image du film sans texte, floutée au départ (20 % de netteté), elle s'éclaircit de 10 % à chaque erreur. Le pays est donné dès le départ, puis des indices se débloquent aux erreurs 2, 5, 8 et 11 : décennie, genres, premier rôle, réalisateur.
- **Synopsis** : le résumé en français, révélé par paliers à chaque erreur. Les mots du titre sont masqués.

Formats :

- **Quotidien** : un film par jour et par jeu, identique pour tous, changement à minuit (heure de Paris). Statistiques et série par jeu.
- **Entraînement** : parties illimitées, hors statistiques. Chaque jeu garde sa partie en cours.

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
python3 scripts/build-links.py
```

`build-links.py` produit `links.json` (collaborations entre réalisateurs, acteurs ayant joué pour un réalisateur) à partir des filmographies TMDB. Il fait plusieurs milliers d'appels et prend quelques minutes ; les filmographies déjà récupérées sont réutilisées (cache local `.links-cache.json`, ignoré par git).

Le script prend les films les plus votés sortis entre 1910 et 2010 (hors documentaires et téléfilms, 45 min minimum). Les films de 2000 à 2010 sont plafonnés à 45 % du pool (`--max-recent 0.45`) : sans plafond, ils en représenteraient plus de la moitié, car les films récents cumulent le plus de votes. Les places restantes vont aux films plus anciens les plus votés. Le film du jour dépend de cette liste : la régénérer change les films des jours à venir. À faire rarement.

## Tirage des films

Le film du jour et les parties d'entraînement sont tirés avec une pondération : les films les plus votés reviennent plus souvent, et un second facteur rééquilibre les époques (`ERA_POWER` dans `index.html`, 0,6 par défaut). Sans lui, près de 60 % des tirages viendraient de 2000-2010, qui forment plus de la moitié du pool. Avec 0,6, ils tombent à environ 32 %, contre 22 % pour les années 90 et 10 % pour les films d'avant 1950. À 0, plus de rééquilibrage ; à 1, toutes les décennies à égalité.

Le film du jour est calculé dans le navigateur : quelqu'un qui lit le code peut le deviner à l'avance.
