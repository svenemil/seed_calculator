# Seed calculator (v0.1.0-alpha)

En liten webapp som regner ut hvor mange dager med frø du høster. Den bygger på
*The Karma of Love* av Geshe Michael Roach (Q42, s. 244–250).

```
            (n × i)^d
    R = -----------------  ÷  f
         n × s × (n / 2)
```

| Symbol | Betydning                                                      |
|--------|----------------------------------------------------------------|
| n      | nye frø per sekund                                             |
| i      | varighet av hendelsen i sekunder                               |
| d      | dager til høsting (heltall, 0–100 000)                         |
| s      | sekunder i et døgn = 86 400                                    |
| f      | Four powers-faktor: 1 · 16,25 · 32,5 · 65 · 130 (deler resultatet) |

Eksempel fra PDF-en: n = 65, i = 20, d = 3, f = 1 → (65×20)³ / (65×86400×32,5) ≈ **12,037 dager**.

> Ikke eksakt vitenskap. Faktisk ikke vitenskap i det hele tatt …

## Funksjoner

- Kalkulator som oppdateres mens du skriver
- Norsk og engelsk (språkvalget huskes i nettleseren)
- Graf over hvordan resultatet vokser dag for dag. Y-aksen er logaritmisk.
- Lagrede input (navn, notat, n/i/d/f) i SQLite på serveren

### Om store tall

Resultatet vokser eksponentielt med `d`. Med i = 3600 og d = 365 får du for eksempel
omtrent 10¹⁹⁴⁹ dager. Derfor:

- **Bare input lagres**, aldri resultatet. Resultatet regnes ut på nytt hver gang,
  og det tar bare millisekunder.
- Backend regner med Pythons `Decimal`, med 40 sifre presisjon og ubegrenset eksponent.
  Det gir ingen overflow.
- Store tall vises som `9,786 × 10¹⁹⁴⁹`.

## Deploy med Dockge

1. Lag en ny stack i Dockge, for eksempel med navnet `seed-calculator`.
2. Klon repoet inn i stack-mappen (for eksempel `/opt/stacks/seed-calculator`):
   ```bash
   cd /opt/stacks
   git clone -b claude/affectionate-edison-8pdhlh https://github.com/svenemil/seed_calculator.git seed-calculator
   ```
   Dockge finner `compose.yaml` automatisk.
3. Trykk **Deploy** i Dockge. Imaget bygges lokalt. Appen svarer på
   `http://<host>:8080`.

Velg en annen port ved å sette `SEED_PORT=9000` i stackens `.env`.

Dataene ligger i Docker-volumet `seed-data`, montert på `/data/seeds.db`.
De overlever omstart og nybygg.

Oppdatere: kjør `git pull` i stack-mappen, og trykk så **Deploy** (eller kjør `docker compose up -d --build`).

Backup:
```bash
docker compose exec seed-calculator python -c "import sqlite3; s=sqlite3.connect('/data/seeds.db'); d=sqlite3.connect('/data/backup.db'); s.backup(d)"
docker compose cp seed-calculator:/data/backup.db ./seeds-backup.db
```

## Utvikling lokalt

```bash
pip install -r requirements-dev.txt
uvicorn app.main:app --reload       # http://localhost:8000
pytest
```

## API

| Metode | Sti                   | Beskrivelse                                         |
|--------|-----------------------|-----------------------------------------------------|
| GET    | `/api/health`         | Helsesjekk (brukes av Docker HEALTHCHECK)           |
| GET    | `/api/config`         | Konstanter (s, faktorer, maks d)                    |
| POST   | `/api/calculate`      | `{n, i, d, f}` → resultat + serie for grafen        |
| GET    | `/api/inputs`         | Liste over lagrede input                            |
| POST   | `/api/inputs`         | `{name, note?, n, i, d, f}` → lagrer                |
| DELETE | `/api/inputs/{id}`    | Sletter                                             |

Interaktiv API-dokumentasjon: `/docs`.

## Åpne spørsmål (fra PDF-en)

- Hvor mye påvirker de fire stegene veksten? Nå deler f resultatet direkte.
- Kan man påvirke `d`, altså dager til høsting?
- Ingen innlogging ennå. Ikke eksponer appen åpent på internett uten en
  reverse proxy med autentisering.
