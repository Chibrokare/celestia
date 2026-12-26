# Vérifier un téléchargement · Verifying a download

## Français

Les fichiers publiés sont fabriqués par GitHub Actions à partir du code de l'étiquette de version (`.github/workflows/release.yml`), pas sur l'ordinateur d'un contributeur.

### 1. Empreinte SHA-256

Chaque version publie `SHA256SUMS.txt`. Comparer l'empreinte du fichier téléchargé :

```powershell
Get-FileHash .\CELESTIA-windows-x64.exe -Algorithm SHA256      # Windows
```
```sh
sha256sum CELESTIA-linux-x86_64                                # Linux
```

### 2. Attestation de provenance

Avec l'outil `gh` de GitHub, vérifier que le fichier sort bien de ce dépôt :

```sh
gh attestation verify CELESTIA-windows-x64.exe --repo <compte>/<dépôt>
```

### 3. Antivirus

CELESTIA est empaqueté par PyInstaller. Les exécutables de ce type, non signés, sont parfois signalés à tort par des antivirus (heuristique, pas détection d'un code malveillant). Mesures prises :

- fabrication publique et vérifiable (points 1 et 2), code source complet dans le dépôt ;
- pas de compression UPX ; ressource de version renseignée ;
- **variante dossier** (`…-dossier.zip` / `.tar.gz`) : le même programme non empaqueté en un seul fichier ; il ne s'extrait pas dans un dossier temporaire au lancement, ce que certaines heuristiques n'aiment pas. À préférer si le fichier unique est bloqué ;
- signature de code : une demande auprès de SignPath Foundation (signature gratuite pour les logiciels libres) est prévue ; voir `CODE_SIGNING_POLICY.md`. Tant qu'elle n'est pas accordée, Windows SmartScreen affiche « éditeur inconnu ».

Si votre antivirus signale CELESTIA : vérifier l'empreinte, puis déclarer le faux positif à l'éditeur de l'antivirus (pour Microsoft Defender : <https://www.microsoft.com/wdsi/filesubmission>).

Vous pouvez aussi ne pas utiliser l'exécutable : `pip install .` puis `python -m celestia` lance le même programme depuis les sources.

## English

Published files are built by GitHub Actions from the code of the release tag (`.github/workflows/release.yml`), not on a contributor's computer.

1. **SHA-256**: each release publishes `SHA256SUMS.txt`. Compare with `Get-FileHash <file> -Algorithm SHA256` (Windows) or `sha256sum <file>` (Linux).
2. **Provenance attestation**: `gh attestation verify <file> --repo <account>/<repository>` checks that the file was built from this repository.
3. **Antivirus**: CELESTIA is packaged with PyInstaller. Unsigned executables of this kind are sometimes flagged by antivirus heuristics. The build is public and verifiable, is not UPX-compressed and carries a version resource. A **folder variant** (`…-dossier.zip` / `.tar.gz`) holds the same program unpacked; prefer it if the single file is blocked. Code signing through SignPath Foundation (free for open source) is planned; until then Windows SmartScreen shows "unknown publisher". If your antivirus flags CELESTIA, check the hash, then report the false positive to its vendor (Microsoft Defender: <https://www.microsoft.com/wdsi/filesubmission>).

You can also skip the executable: `pip install .` then `python -m celestia` runs the same program from source.
