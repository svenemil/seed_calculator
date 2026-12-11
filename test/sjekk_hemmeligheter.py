#!/usr/bin/env python3
"""Sjekker at kildekoden og Docker-bildene ikke inneholder hemmeligheter eller personlige data.

    python3 test/sjekk_hemmeligheter.py repo                  # filene git kjenner (git ls-files)
    python3 test/sjekk_hemmeligheter.py bilde <bilde> [...]   # ferdigbygde bilder
    python3 test/sjekk_hemmeligheter.py selvtest              # sjekker at sjekken selv virker

Ser etter:
  - .env-filer (alt som heter .env eller *.env, unntatt .env.example o.l.)
  - private nøkler (-----BEGIN … PRIVATE KEY-----)
  - nøkler og tokens med kjent format (GitHub, AWS, Slack, Google, OpenAI, Anthropic, JWT …)
  - passord, tokens og nøkler satt til en fast verdi i konfigurasjon eller kode
    (PASSWORD=hemmelig, "token": "abc…", api_key = "…"), men ikke henvisninger som
    ${PASSORD}, os.environ[…], <fyll inn> eller plassholdere som bytt-meg/changeme
  - e-postadresser (personlige kontoer), unntatt noreply- og eksempeladresser
I bildene sjekkes miljøvariablene, merkelappene og byggehistorikken (build-args),
og filene i arbeidsmappen (WORKDIR) og eventuelle .env-filer hvor som helst.

Unntak står i .hemmeligheter-tillatt i roten av repoet, én per linje, med en grunn:
    test/test.env            # testpassord for en midlertidig installasjon som slettes
    docs/*.md:eksempel@      # sti-mønster, og valgfritt :regex som bare tillater treff på den
Eller på linjen selv: en kommentar med «hemmelighet-ok».

Avslutter med 1 og lister treffene hvis noe er funnet. Bare Python-standardbiblioteket.
"""

import fnmatch
import io
import json
import re
import subprocess
import sys
import tarfile
from pathlib import Path, PurePosixPath

UNNTAKSFIL = ".hemmeligheter-tillatt"
MAKS_STORRELSE = 2_000_000  # større filer er nesten aldri konfigurasjon eller kode

KJENTE_FORMATER = {
    "privat nøkkel": r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY(?: BLOCK)?-----",
    "GitHub-token": r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{40,})\b",
    "AWS-nøkkel": r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b",
    "Slack-token": r"\bxox[abposr]-[A-Za-z0-9-]{10,}",
    "Google API-nøkkel": r"\bAIza[0-9A-Za-z_\-]{35}\b",
    "OpenAI/Anthropic-nøkkel": r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{32,}",
    "JWT": r"\beyJ[A-Za-z0-9_\-]{10,}\.eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}",
    "passord i adresse": r"\b[a-z][a-z0-9+.\-]*://[^\s:/@\"'<>]+:([^\s@/\"'<>$]{3,})@",
}

NAVN = r"(?:passw(?:or)?d|passord|pwd|secret|hemmelighet|token|api[_-]?key|apinokkel|api[_-]?nokkel|private[_-]?key|access[_-]?key|client[_-]?secret|auth)"
# PASSORD=verdi, password: verdi, "token": "verdi" (konfigurasjon og .env)
TILDELING_KONFIG = re.compile(
    rf"""(?ix)^[\s{{,\[]*(?:export\s+)?["']?[\w.\-]*{NAVN}[\w.\-]*["']?\s*[:=]\s*["']?(?P<verdi>[^\s"'#,}}]+)""")
# PASSWORD = "verdi" (kode: bare tekst i anførselstegn rett etter =, ikke funksjonskall)
TILDELING_KODE = re.compile(
    rf"""(?ix)\b[\w.]*{NAVN}[\w]*\s*[:=]\s*(?P<q>["'])(?P<verdi>[^"'\s]{{8,}})(?P=q)""")
EPOST = re.compile(r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b")

KONFIGFILER = {".env", ".yml", ".yaml", ".json", ".ini", ".conf", ".cfg", ".toml", ".properties", ".opml", ".xml"}
KODEFILER = {".py", ".js", ".ts", ".mjs", ".go", ".rs", ".java", ".kt", ".rb", ".php", ".sh", ".bash", ".cs", ".swift"}
TILLATTE_ENV = re.compile(r"(?i)(^|[./])(example|sample|template|eksempel|mal)(\.env)?$|\.env\.(example|sample|template|eksempel)$")

# Verdier som er henvisninger eller plassholdere, ikke ekte hemmeligheter.
# Henvisninger kjennes på starten ($VAR, ${VAR}, ${{ secrets.X }}, <fyll inn>, %(x)s, {{ x }}),
# plassholdere på hele verdien.
PLASSHOLDER = re.compile(r"""(?ix)^(\$|<|%\(|\{\{|\[|__\w+__$|(
      \*+|x{3,}|\.{3}|…|
      (bytt|change|replace|fyll|endre)[-_]?(meg|me|inn|this|deg).*|
      changeme|placeholder|dummy|example|eksempel|todo|none|null|nil|true|false|
      your[-_].*|din[-_].*|ditt[-_].*|
      secrets\.\w+.*|env\.\w+.*|os\.environ.*|process\.env.*|getenv.*|
      required|optional|string|str|bool|int
    )$)""")
OK_EPOST = re.compile(r"(?i)(@(?:[\w.\-]*\.)?(?:example|eksempel)\.(?:com|org|net|no)$|^noreply@|^no-reply@|@users\.noreply\.github\.com$|^git@github\.com$|@localhost$)")


def les_unntak(rot: Path) -> list[tuple[str, re.Pattern | None]]:
    fil = rot / UNNTAKSFIL
    if not fil.is_file():
        return []
    ut = []
    for linje in fil.read_text(encoding="utf-8").splitlines():
        linje = linje.split("#", 1)[0].strip()
        if linje:
            sti, _, regex = linje.partition(":")
            ut.append((sti.strip(), re.compile(regex) if regex else None))
    return ut


def er_unntatt(unntak, sti: str, tekst: str = "") -> bool:
    return any(fnmatch.fnmatch(sti, m) and (r is None or r.search(tekst)) for m, r in unntak)


def sjekk_tekst(sti: str, tekst: str) -> list[tuple[int, str, str]]:
    """(linjenummer, hva, utdrag) for hvert treff i én fil."""
    treff = []
    suffiks = PurePosixPath(sti).suffix.lower()
    navn = PurePosixPath(sti).name.lower()
    er_env = navn == ".env" or navn.endswith(".env") or navn.startswith(".env.")
    er_konfig = er_env or suffiks in KONFIGFILER or navn in {"dockerfile", "containerfile"} or navn.endswith(".dockerfile")
    er_kode = suffiks in KODEFILER
    for nr, linje in enumerate(tekst.splitlines(), 1):
        if "hemmelighet-ok" in linje:
            continue
        for hva, mønster in KJENTE_FORMATER.items():
            m = re.search(mønster, linje)
            if m and not (hva == "passord i adresse" and PLASSHOLDER.match(m.group(1))):
                treff.append((nr, hva, linje.strip()))
        if er_konfig:
            m = TILDELING_KONFIG.search(linje)
            if m and not PLASSHOLDER.match(m.group("verdi")) and not linje.lstrip().startswith(("#", "//")):
                treff.append((nr, "fast passord/token/nøkkel", linje.strip()))
        if er_kode or er_konfig:
            m = TILDELING_KODE.search(linje)
            if m and not PLASSHOLDER.match(m.group("verdi")) and not linje.lstrip().startswith(("#", "//")):
                if not any(t[0] == nr and t[1] == "fast passord/token/nøkkel" for t in treff):
                    treff.append((nr, "fast passord/token/nøkkel", linje.strip()))
        for e in EPOST.findall(linje):
            if not OK_EPOST.search(e):
                treff.append((nr, f"e-postadresse ({e})", linje.strip()))
    return treff


def sjekk_fil(sti: str, data: bytes, unntak) -> list[str]:
    funn = []
    navn = PurePosixPath(sti).name
    if (navn == ".env" or navn.endswith(".env") or navn.startswith(".env.")) and not TILLATTE_ENV.search(navn):
        if not er_unntatt(unntak, sti):
            funn.append(f"{sti}: .env-fil (skal ikke sjekkes inn eller ligge i et bilde)")
    if len(data) > MAKS_STORRELSE or b"\0" in data[:8192]:
        return funn  # binær eller stor: hopp over innholdet
    tekst = data.decode("utf-8", "replace")
    for nr, hva, utdrag in sjekk_tekst(sti, tekst):
        if not er_unntatt(unntak, sti, utdrag):
            funn.append(f"{sti}:{nr}: {hva}: {utdrag[:120]}")
    return funn


def sjekk_repo(rot: Path) -> list[str]:
    unntak = les_unntak(rot)
    filer = subprocess.run(["git", "ls-files", "-z"], cwd=rot, capture_output=True, check=True).stdout.split(b"\0")
    funn = []
    for f in filter(None, filer):
        sti = f.decode()
        if sti == UNNTAKSFIL or not (rot / sti).is_file():
            continue
        funn += sjekk_fil(sti, (rot / sti).read_bytes(), unntak)
    return funn


def docker(*args: str) -> bytes:
    return subprocess.run(["docker", *args], capture_output=True, check=True).stdout


def sjekk_bilde(bilde: str, unntak) -> list[str]:
    info = json.loads(docker("image", "inspect", bilde))[0]
    konfig = info.get("Config") or {}
    funn = []
    # Miljøvariabler og merkelapper som de ville stått i en .env-fil.
    linjer = list(konfig.get("Env") or []) + [f"{k}={v}" for k, v in (konfig.get("Labels") or {}).items()]
    for linje in linjer:
        for _, hva, utdrag in sjekk_tekst("bilde.env", linje):
            if not er_unntatt(unntak, f"{bilde}:env", utdrag):
                funn.append(f"{bilde}: miljø/merkelapp: {hva}: {utdrag[:120]}")
    # Byggehistorikken viser build-args og RUN-kommandoer.
    historikk = docker("history", "--no-trunc", "--format", "{{.CreatedBy}}", bilde).decode("utf-8", "replace")
    for linje in historikk.splitlines():
        for hva, mønster in KJENTE_FORMATER.items():
            if re.search(mønster, linje) and not er_unntatt(unntak, f"{bilde}:historikk", linje):
                funn.append(f"{bilde}: byggehistorikk: {hva}: {linje.strip()[:120]}")
        for m in re.finditer(rf"(?i)\b(\w*{NAVN}\w*)=(\S+)", linje):
            if not PLASSHOLDER.match(m.group(2)) and not er_unntatt(unntak, f"{bilde}:historikk", linje):
                funn.append(f"{bilde}: byggehistorikk: build-arg/ENV med fast verdi: {m.group(0)[:120]}")
    # Filene: arbeidsmappen sjekkes helt, .env-filer og private nøkler hvor som helst.
    arbeidsmappe = (konfig.get("WorkingDir") or "").strip("/")
    beholder = docker("create", bilde).decode().strip()
    try:
        arkiv = subprocess.run(["docker", "export", beholder], capture_output=True, check=True).stdout
    finally:
        docker("rm", beholder)
    with tarfile.open(fileobj=io.BytesIO(arkiv)) as tar:
        for medlem in tar:
            if not medlem.isfile():
                continue
            sti = medlem.name.lstrip("./")
            navn = PurePosixPath(sti).name
            i_arbeidsmappe = arbeidsmappe and (sti == arbeidsmappe or sti.startswith(arbeidsmappe + "/"))
            er_env = navn == ".env" or navn.endswith(".env") or navn.startswith(".env.")
            er_nokkelfil = navn in {"id_rsa", "id_ed25519", "id_ecdsa"} or navn.endswith((".pem", ".key", ".p12", ".pfx"))
            if not (i_arbeidsmappe or er_env or er_nokkelfil):
                continue
            if er_nokkelfil and sti.startswith(("etc/ssl/", "usr/share/ca-certificates/", "usr/lib/ssl/", "usr/local/lib/python")):
                continue  # offentlige sertifikater og testdata fra grunnbildet
            data = tar.extractfile(medlem).read()
            funn += [f"{bilde}: /{f}" for f in sjekk_fil(sti, data, unntak)]
    return funn


def selvtest() -> int:
    """Kjente treff og kjente ikke-treff. Rett mønstrene hvis denne feiler."""
    skal_treffe = {
        ".env": "ADMIN_PASSWORD=hemmelig123",
        "a.yml": "    password: Sup3rHemmelig",
        "b.json": '{"api_key": "abcdef123456"}',
        "c.py": 'TOKEN = "abcd1234efgh"',
        "d.sh": "curl -H 'Authorization: token ghp_" + "a" * 36 + "'",
        "e.txt": "-----BEGIN OPENSSH PRIVATE KEY-----",
        "f.md": "Kontakt ola.nordmann@gmail.com",
        "g.yml": "DATABASE_URL: postgres://bruker:hemmelig@db/app",
        "h.js": "const apiKey = 'sk-ant-" + "b" * 40 + "'",
    }
    skal_ikke_treffe = {
        ".env.example": "ADMIN_PASSWORD=",
        "a.yml": "      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}",
        "b.yml": "          password: ${{ secrets.GITHUB_TOKEN }}",
        "c.py": 'passord = env.get("ADMIN_PASSWORD", "")',
        "d.py": 'token = api("POST", "/v1/api-keys", {"description": NAVN})["token"]',
        "e.env.example": "POSTGRES_PASSWORD=bytt-meg-database",
        "f.md": "Co-Authored-By: Claude <noreply@anthropic.com>",
        "g.yml": "DATABASE_URL: postgres://miniflux:${POSTGRES_PASSWORD}@db/miniflux",
        "h.md": "| `ADMIN_PASSWORD` | brukeren du logger inn med |",
        "i.py": "# PASSWORD=hemmelig er et eksempel",
        "j.yml": "API_KEY: <fyll inn>",
    }
    feil = []
    for sti, tekst in skal_treffe.items():
        if not sjekk_fil(sti, tekst.encode(), []):
            feil.append(f"fant ikke: {sti}: {tekst}")
    for sti, tekst in skal_ikke_treffe.items():
        for f in sjekk_fil(sti, tekst.encode(), []):
            feil.append(f"falskt treff: {f}")
    print("\n".join(feil) or f"Selvtest OK ({len(skal_treffe)} treff, {len(skal_ikke_treffe)} ikke-treff)")
    return 1 if feil else 0


def main(argv: list[str]) -> int:
    if not argv or argv[0] not in {"repo", "bilde", "selvtest"}:
        print(__doc__)
        return 2
    if argv[0] == "selvtest":
        return selvtest()
    rot = Path(subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True).stdout.strip() or ".")
    if argv[0] == "repo":
        funn, hva = sjekk_repo(rot), "kildekoden"
    else:
        if len(argv) < 2:
            print("Mangler bildenavn: sjekk_hemmeligheter.py bilde <bilde> [...]")
            return 2
        unntak = les_unntak(rot)
        funn, hva = [f for b in argv[1:] for f in sjekk_bilde(b, unntak)], ", ".join(argv[1:])
    funn = list(dict.fromkeys(funn))  # samme treff kan stå flere steder i byggehistorikken
    if funn:
        print(f"Fant {len(funn)} mulige hemmeligheter eller personlige data i {hva}:")
        print("\n".join(f"  {f}" for f in funn))
        print(f"\nFjern dem (og bytt nøkler/passord som har vært sjekket inn). Er et treff ufarlig,"
              f" legg det i {UNNTAKSFIL} med en grunn, eller skriv «hemmelighet-ok» i en kommentar på linjen.")
        return 1
    print(f"Ingen hemmeligheter eller personlige data i {hva}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
