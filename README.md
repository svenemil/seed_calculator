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

## Deploy (hjemmelab / Dockge)

Appen kjører som stacken `seed-calculator` i Dockge. Hosten har ikke repoet, bare
`docker-compose.yml` og `.env`. Bildet `ghcr.io/svenemil/seed-calculator-app` er privat og
bygges av GitHub Actions ved hver endring i `main`.

```
 PR  →  Tester + Bilder (bygges, publiseres ikke)
 merge til main  →  Bilder publiseres: latest + sha-<commit>
 Dockge: Update  →  ny versjon kjører
```

Steg for steg, med forventet utskrift: **[docs/installasjon.md](docs/installasjon.md)**.

Kort fortalt: logg Dockge inn mot ghcr.io (én gang), lim inn `docker-compose.yml` som stacken
`seed-calculator`, lim inn `.env.example` som `.env`, og trykk Deploy. Senere oppdateringer: **Update**.

## Utvikling lokalt

```bash
pip install -r requirements-dev.txt
uvicorn app.main:app --reload       # http://localhost:8000
python -m pytest test               # enhetstester
./test/integrasjon.sh               # hele stacken i Docker, som Dockge kjører den
```

Bygge og kjøre fra koden med Docker:
```bash
docker compose -f docker-compose.yml -f docker-compose.bygg.yml up -d --build --wait
```

## Filer

| Fil | Brukes til |
|---|---|
| `docker-compose.yml` | kjøring i Dockge, bare ferdig bilde |
| `docker-compose.bygg.yml` | utvikling og tester: bygger fra koden |
| `.env.example` | variablene (`SEED_VERSJON`, `SEED_PORT`), ingen hemmeligheter |
| `.github/workflows/bilder.yml` | bygger og publiserer bildet (amd64 + arm64) |
| `.github/workflows/tester.yml` | enhetstester, compose-sjekk, hemmelighetssjekk, integrasjonstest |
| `test/sjekk_hemmeligheter.py` | finner hemmeligheter i koden og i bildet |

## API

| Metode | Sti                   | Beskrivelse                                         |
|--------|-----------------------|-----------------------------------------------------|
| GET    | `/api/health`         | Helsesjekk og versjon (brukes av Docker HEALTHCHECK) |
| GET    | `/api/config`         | Konstanter (s, faktorer, maks d) og versjon         |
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
