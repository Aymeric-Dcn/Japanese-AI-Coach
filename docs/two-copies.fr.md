# Deux copies de l'app synchronisées (PC Linux + Raspberry Pi)

*English version: [two-copies.md](two-copies.md)*

Optionnel. L'idée : l'app tourne sur **deux** machines (par exemple un vieux PC Linux à la maison et le Raspberry Pi
ailleurs). Chacune marche seule quand l'autre est éteinte ou injoignable, et dès qu'elles se voient (Tailscale), elles
s'échangent ce qui a changé, toutes les 10 minutes.

```
 téléphone, iPad, PC ──► PC Linux (principal) ◄──── sync toutes les 10 min ────► Raspberry Pi (secours)
                          SudachiPy + bank.db : complète et génère les exercices
```

Ce qui est échangé : les exercices (nouveaux, et les mots / lectures / traductions qui manquent à l'autre), tes
réponses, les réponses annulées, « réviser aujourd'hui » / suspendre, « Je maîtrise déjà », les examens JLPT, le chat
du prof, les exercices signalés. Le planning des révisions n'est pas copié : pour chaque exercice qui a reçu des
réponses de l'autre côté, il est recalculé à partir de toutes ses réponses dans l'ordre, donc les deux copies
finissent avec le même planning, même si tu as révisé des deux côtés pendant une coupure.

Les réglages (`data/settings.json`, clés API) et ton deck Anki (`known.json`, `lexicon.db`…) ne sont pas échangés : sur un serveur, Anki vient d'AnkiWeb (voir plus bas).

## 1. Installer l'app sur le PC Linux

```sh
sudo apt install -y git python3 python3-pip
git clone https://github.com/Aymeric-Dcn/Japanese-AI-Coach.git
cd Japanese-AI-Coach
mkdir -p data
pip install -r requirements.txt --break-system-packages   # SudachiPy : le PC peut compléter et générer
```

(Sans SudachiPy l'app marche aussi, comme sur le Pi ; elle ne génère simplement pas d'exercices.)

## 2. Reprendre la progression

La copie qui fait foi aujourd'hui est celle du Pi. **Arrête-le**, puis copie ses données vers le PC (depuis le PC) :

```sh
sudo systemctl stop japanese-coach        # sur le Pi
scp pi-relay@raspberrypi:Japanese-AI-Coach/data/{coach.db,settings.json,known.json,lexicon.db,grammar.json,kanji.json} data/
```

Pour générer des exercices sur ce PC, copie aussi `bank.db` depuis ton PC Windows (`C:\Projects\Japanese-AI-Coach\data\bank.db`),
ou fabrique-la : `python3 tools/build_bank.py`.

## 3. Le lancer comme service

```sh
sh deploy/install-linux.sh
sudo tailscale serve --bg 8000
```

Le service démarre avec le PC, et se met à jour depuis GitHub chaque nuit à 4 h 30. Tailscale affiche son adresse
(`https://nom-du-pc.ton-tailnet.ts.net`) : c'est celle que tu utilises désormais sur le téléphone, l'iPad et les PC.

Sur le Pi, relance l'app : `sudo systemctl start japanese-coach`.

## 4. Relier les deux copies

Dans l'app du **PC Linux** : Progrès → « Autre copie de l'app » → l'adresse du Pi
(`https://raspberrypi.ton-tailnet.ts.net`) → Enregistrer → Synchroniser maintenant. La première fois, le Pi reçoit
tous les exercices (une ou deux minutes sur un Pi 1).

Fais la même chose dans l'app du **Pi** avec l'adresse du PC : ainsi chacune va chercher l'autre, même si une seule
des deux a redémarré. La ligne sous les boutons dit quand a eu lieu la dernière synchro, ou que l'autre est
injoignable.

Plus besoin de `bank_sync.py send-texts` vers le Pi : la synchro transmet aussi les mots, lectures et traductions.

## En cas de coupure

Si le PC ne répond plus, ouvre l'adresse du Pi (installe-la aussi en app sur le téléphone, comme la première). Tu y
retrouves ta progression de la dernière synchro. Quand le PC revient, les réponses données sur le Pi lui sont envoyées
dans les 10 minutes, et inversement.

## Anki sur un serveur (AnkiWeb)

Un serveur n'a ni Anki ni fichier de collection : l'app télécharge donc ta collection depuis AnkiWeb elle-même, avec le
moteur d'Anki (sans fenêtre). Anki sur ton PC et ton téléphone continuent de se synchroniser avec AnkiWeb comme
d'habitude ; le serveur ne fait que lire, il ne modifie jamais une carte.

```sh
pip3 install --user --break-system-packages anki     # le moteur d'Anki (~40 Mo, x86_64 et Pi 5 seulement)
sudo systemctl restart japanese-coach
```

Puis **Progrès** → **AnkiWeb** (la carte n'apparaît que là où le moteur d'Anki est installé et Anki lui-même ne l'est pas, donc jamais dans l'app téléchargée sur un ordinateur) : ton e-mail et ton mot de passe AnkiWeb → Se connecter. Le mot de passe est envoyé une
fois à AnkiWeb contre une clé de synchro, gardée dans `data/ankiweb.json` (le mot de passe n'est pas gardé). Le premier
téléchargement prend quelques minutes, puis les mots connus apparaissent. Ensuite, la maintenance du jour récupère les
changements avant la synchro Anki (« Synchroniser mon deck Anki automatiquement » doit rester cochée). Se déconnecter
efface la clé et la copie téléchargée (`data/anki/`).

À faire sur chaque copie qui doit connaître tes mots (le Pi 1 ne peut pas : pas de moteur Anki pour son processeur ; il
garde les mots connus qu'il a déjà). Si AnkiWeb n'a pas encore de collection, synchronise d'abord Anki sur ton PC :
l'app n'envoie jamais rien.

## Bon à savoir

- Une réponse est reconnue par son exercice et son heure à la seconde près : deux réponses au même exercice dans la
  même seconde sur les deux machines n'en feraient qu'une (ça n'arrive pas en pratique).
- Les deux machines n'ont pas besoin d'être à la même heure pour la synchro ; l'heure sert seulement à mettre les
  réponses dans l'ordre pour recalculer le planning (le Pi peut être en heure UTC, ce n'est pas grave).
- Il n'y a pas de mot de passe : seuls les appareils de ton tailnet peuvent joindre les deux adresses.
- Une synchro à la main depuis un terminal : `curl -X POST http://127.0.0.1:8000/api/sync/now`. L'état :
  `curl http://127.0.0.1:8000/api/sync`. Ce qui a été reçu s'affiche dans le journal (`journalctl -u japanese-coach`).
