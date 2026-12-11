# Installasjon i Dockge (hjemmelaben)

Seed calculator kjører som stacken `seed-calculator` i Dockge på `shg4dcontainers01`.
Hosten trenger ikke repoet, bare `docker-compose.yml` og `.env`. Bildet
`ghcr.io/svenemil/seed-calculator-app` bygges av GitHub Actions og er privat.

## 1. Dockge må være logget inn mot ghcr.io (én gang per host)

Har du gjort dette for et annet prosjekt fra samme GitHub-bruker, hopp over steget.

1. Lag en GitHub-nøkkel (Personal access token, *classic*) som **bare** har `read:packages`.
2. Sjekk at Dockge sin `compose.yaml` har dette volumet, så innloggingen overlever omstart:
   ```yaml
   - ./docker-config:/root/.docker
   ```
3. Logg inn, med nøkkelen som passord:
   ```bash
   docker ps --format '{{.Names}}' | grep -i dockge
   docker exec -it <dockge-container> docker login ghcr.io -u <github-bruker>
   ```
   Forventet: `Login Succeeded`

## 2. Første deploy

1. Sjekk at *Actions → Bilder* på GitHub har en grønn kjøring på `main`.
   Før det finnes det ikke noe bilde å hente.
2. I Dockge: **+ Compose**, og kall stacken `seed-calculator`.
   Ikke bytt navnet senere: det er en del av volumnavnet der de lagrede inputene ligger.
3. Lim inn `docker-compose.yml` fra repoet (på GitHub: *Copy raw file*).
4. I `.env`-feltet limer du inn innholdet fra `.env.example`. Endre `SEED_PORT` hvis 8080 er opptatt.
   Ingen passord trengs.
5. Trykk **Deploy**.
6. Containeren skal bli *healthy* og stacken *active*. Nederst i loggen skal det stå noe som:
   ```
   Startet (Seed calculator sha-1a2b3c4 · PR #1 · bygget 2026-12-11 08:15 UTC). Data: /data/seeds.db
   ```
7. Åpne `http://shg4dcontainers01:8080`. Den samme versjonen står nederst på siden.

## Oppdatere

Trykk **Update** i Dockge når *Actions → Bilder* er grønn etter en merge.
Sjekk at versjonslinjen i loggen (eller nederst på siden) viser den nye `sha-…`.
Det skrives også en linje `Kjører (Seed calculator sha-…)` hver time.

## Gå tilbake til en eldre versjon

1. Finn versjonen under GitHub-profilen → *Packages* → `seed-calculator-app`, f.eks. `sha-1a2b3c4`.
2. Sett `SEED_VERSJON=sha-1a2b3c4` i `.env` i Dockge, og trykk **Deploy** (ikke Restart).
3. For å følge `main` igjen: `SEED_VERSJON=latest` og **Deploy**.

## Data og backup

De lagrede inputene ligger i SQLite i volumet `seed-calculator_seed-calculator-data`.
Volumet overlever Restart, Update, Deploy og Stop → Down. Det slettes bare av `down -v` eller
`docker volume prune` mens stacken er stoppet.

Backup, fra `/home/sves/stacks/seed-calculator`:
```bash
docker compose exec app python -c "import sqlite3; s=sqlite3.connect('/data/seeds.db'); d=sqlite3.connect('/data/backup.db'); s.backup(d)"
docker compose cp app:/data/backup.db ./seeds-backup.db
```

## Feilsøking

| Symptom | Løsning |
|---|---|
| `denied` / `unauthorized` ved Deploy eller Update | Steg 1 på nytt. Er nøkkelen utløpt, eller mangler volumet `./docker-config`? |
| Update gir ikke ny versjon | Er *Actions → Bilder* ferdig og grønn? Står `SEED_VERSJON` til en fast `sha-…`? |
| Endret `.env`, men ingenting skjer | Trykk **Deploy**, ikke Restart. |
| Loggen viser `egen bygging` | Bildet er bygget lokalt, ikke av GitHub. |
