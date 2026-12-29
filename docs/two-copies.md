# Two synced copies of the app (Linux PC + Raspberry Pi)

*Version française : [two-copies.fr.md](two-copies.fr.md)*

Optional. The idea: the app runs on **two** machines (for example an old Linux PC at home and the Raspberry Pi
somewhere else). Each works alone while the other is off or unreachable, and as soon as they can see each other
(Tailscale) they exchange what changed, every 10 minutes.

```
 phone, iPad, PC ──► Linux PC (main) ◄──── sync every 10 min ────► Raspberry Pi (backup)
                     SudachiPy + bank.db: completes and generates exercises
```

What is exchanged: exercises (new ones, and the words / readings / translations the other one lacks), your answers,
undone answers, « review today » / suspend, « I already know this », JLPT exams, the teacher chat, reported exercises.
The review schedule is not copied: for every exercise that got answers from the other side, it is computed again from
all its answers in order, so both copies end with the same schedule, even if you practised on both during an outage.

Settings (`data/settings.json`, API keys) and your Anki deck (`known.json`, `lexicon.db`…) are not exchanged: on a server, Anki comes from AnkiWeb (see below).

## 1. Install the app on the Linux PC

```sh
sudo apt install -y git python3 python3-pip
git clone https://github.com/Aymeric-Dcn/Japanese-AI-Coach.git
cd Japanese-AI-Coach
mkdir -p data
pip install -r requirements.txt --break-system-packages   # SudachiPy: the PC can complete and generate
```

(Without SudachiPy the app works too, like on the Pi; it just does not generate exercises.)

## 2. Bring the progress over

The copy that counts today is the Pi's. **Stop it**, then copy its data to the PC (from the PC):

```sh
sudo systemctl stop japanese-coach        # on the Pi
scp pi-relay@raspberrypi:Japanese-AI-Coach/data/{coach.db,settings.json,known.json,lexicon.db,grammar.json,kanji.json} data/
```

To generate exercises on this PC, also copy `bank.db` from your Windows PC (`C:\Projects\Japanese-AI-Coach\data\bank.db`),
or build it: `python3 tools/build_bank.py`.

## 3. Start it as a service

```sh
sh deploy/install-linux.sh
sudo tailscale serve --bg 8000
```

The service starts with the PC and updates itself from GitHub every night at 4:30. Tailscale prints its address
(`https://pc-name.your-tailnet.ts.net`): use that one from now on, on the phone, the iPad and the PCs.

On the Pi, start the app again: `sudo systemctl start japanese-coach`.

## 4. Link the two copies

In the **Linux PC**'s app: Progress → « Another copy of the app » → the Pi's address
(`https://raspberrypi.your-tailnet.ts.net`) → Save → Sync now. The first time, the Pi receives every exercise (a minute
or two on a Pi 1).

Do the same in the **Pi**'s app with the PC's address: then each one fetches the other, even if only one of them
restarted. The line under the buttons says when the last sync happened, or that the other one cannot be reached.

`bank_sync.py send-texts` to the Pi is no longer needed: the sync carries the words, readings and translations too.

## During an outage

If the PC does not answer, open the Pi's address (install it as an app on the phone too, like the first one). Your
progress of the last sync is there. When the PC is back, the answers given on the Pi reach it within 10 minutes, and
the other way round.

## Anki on a server (AnkiWeb)

A server has no Anki and no collection file, so the app downloads your collection from AnkiWeb itself, with Anki's own
engine (no window). Anki on your PC and phone keep syncing with AnkiWeb as usual; the server only reads, never changes
a card.

```sh
pip3 install --user --break-system-packages anki     # Anki's engine (~40 MB, x86_64 and Pi 5 only)
sudo systemctl restart japanese-coach
```

Then **Progress** → **AnkiWeb** (the card only shows where Anki's engine is installed and Anki itself is not, so never in the downloaded app on a computer): your AnkiWeb e-mail and password → Sign in. The password is sent once to AnkiWeb for a
sync key, kept in `data/ankiweb.json` (the password is not kept). The first download takes a few minutes, then the
known words appear. After that, the daily maintenance fetches the changes before the Anki sync (« Sync my Anki deck
automatically » must stay ticked). Sign out deletes the key and the downloaded copy (`data/anki/`).

Do it on each copy that should know your words (the Pi 1 cannot: no Anki engine for its processor; it keeps the known
words it already has). If AnkiWeb has no collection yet, sync Anki on your PC first: the app never uploads.

## Good to know

- An answer is identified by its exercise and its time to the second: two answers to the same exercise in the same
  second on both machines would count as one (it does not happen in practice).
- The two machines do not need to agree on the time for the sync; time only orders the answers to compute the
  schedule again (the Pi may be on UTC, that is fine).
- There is no password: only the devices of your tailnet can reach the two addresses.
- A sync by hand from a terminal: `curl -X POST http://127.0.0.1:8000/api/sync/now`. The state:
  `curl http://127.0.0.1:8000/api/sync`. What was received shows in the journal (`journalctl -u japanese-coach`).
