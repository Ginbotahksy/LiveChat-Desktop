# LiveChat Desktop

Overlay de bureau pour LiveChat : affiche par-dessus ton écran les images, vidéos, tweets, YouTube et TikTok envoyés sur Discord.

- [Installer](#installer)
- [Se connecter à Discord](#se-connecter-à-discord)
- [Passer à la dernière version](#passer-à-la-dernière-version) ⬅️ **lis ça si on t'a dit de mettre à jour**
- [Problèmes fréquents](#problèmes-fréquents)
- [Pour les développeurs](#pour-les-développeurs)

---

## Installer

Tout se télécharge sur la page **[Releases → la dernière version](https://github.com/Ginbotahksy/LiveChat-Desktop/releases/latest)**, en bas, dans **Assets**.

| Ton ordinateur | Le fichier à prendre |
|---|---|
| **Windows** | `livechat-desktop-windows.exe` |
| **Mac Apple Silicon** (M1, M2, M3, M4…) | `livechat-desktop-macos-arm64.dmg` |
| **Mac Intel** | `livechat-desktop-macos-x86_64.dmg` |
| **Linux** (Ubuntu, Debian, Mint…) | `livechat-desktop_X.Y.Z_amd64.deb` |
| Linux, autre distribution | `livechat-desktop-linux` |

> Pas sûr de ton Mac ?  → menu  → **À propos de ce Mac** : « Puce Apple M… » = Apple Silicon, « Processeur Intel » = Intel.

### Windows

1. Télécharge **`livechat-desktop-windows.exe`** :

   ![Le fichier Windows à télécharger](docs/images/release-windows.png)

2. **Range-le dans un dossier à toi** (Documents, Bureau…), **pas** dans `Program Files` : l'appli se remplace elle-même quand elle se met à jour.
3. Double-clique dessus. Si Windows affiche **« Windows a protégé votre ordinateur »** : clique sur **Informations complémentaires**, puis **Exécuter quand même** (l'appli n'est pas signée, c'est normal).
4. L'icône LiveChat apparaît en bas à droite, à côté de l'heure (clique sur la petite flèche **^** si tu ne la vois pas).

### Mac

1. Télécharge le **`.dmg`** de ton Mac (voir le tableau), ouvre-le et **glisse LiveChat Desktop sur le dossier Applications**.
2. Ouvre-le depuis **Applications**. La première fois, macOS dit qu'il ne peut pas vérifier l'appli : ouvre **Réglages Système → Confidentialité et sécurité**, descends tout en bas et clique sur **Ouvrir quand même**.
3. L'icône LiveChat apparaît **en haut à droite**, dans la barre des menus (pas dans le Dock).

### Linux

1. Télécharge le **`.deb`** :

   ![Les fichiers Linux à télécharger](docs/images/release-linux.png)

2. Installe-le :
   ```bash
   sudo apt install ./livechat-desktop_*_amd64.deb
   ```
3. Lance **LiveChat Desktop** depuis le menu des applications.

Autre distribution : prends `livechat-desktop-linux`, puis `chmod +x livechat-desktop-linux && ./livechat-desktop-linux` (il faut `libxcb-cursor0` ou son équivalent).

---

## Se connecter à Discord

1. Clique sur l'icône LiveChat → **Se connecter à Discord**.
2. Discord s'ouvre (dans le navigateur ou dans l'application Discord) : clique sur **Autoriser**.
3. Une page **« Connexion réussie ! »** s'ouvre dans ton navigateur, avec une petite fenêtre qui demande d'ouvrir LiveChat Desktop. **Clique sur « Ouvrir le lien »** (ou « Ouvrir », « Autoriser » selon le navigateur). Coche **Toujours autoriser** pour ne plus avoir la question.

   ![Cliquer sur « Ouvrir le lien »](docs/images/navigateur-ouvrir-le-lien.png)

   ⚠️ Sans ce clic, LiveChat ne reçoit rien et reste **« Non connecté »**.
4. Une notification **« Connexion réussie »** apparaît et le menu affiche **« Connecté »**. Coche les rooms que tu veux suivre.

---

## Passer à la dernière version

### 1. Regarde quelle version tu as

Clique sur l'icône LiveChat (en bas à droite sur Windows, en haut à droite sur Mac) : **la première ligne du menu, c'est ta version**.

![La version est la première ligne du menu](docs/images/menu-version.png)

Compare avec la version marquée **Latest** sur la [page des releases](https://github.com/Ginbotahksy/LiveChat-Desktop/releases/latest).

> ⚠️ **Tu ne vois pas de numéro de version en haut du menu ?** Tu as une vieille version (1.0.7 ou avant) : fais la mise à jour **à la main, une seule fois** → [voir plus bas](#tu-as-la-107-ou-plus-ancienne). Après, tout est automatique.

### 2. La mise à jour se fait toute seule

LiveChat vérifie au démarrage puis toutes les 6 heures. Quand une nouvelle version sort, elle se télécharge toute seule, puis :

- une **notification « Mise à jour disponible »** apparaît : **clique dessus**, ou
- dans le menu, clique sur **« Installer la version … (redémarre) »** :

![Cliquer sur « Installer la version » dans le menu](docs/images/menu-installer.png)

LiveChat se ferme et se relance tout seul avec la nouvelle version. **C'est tout.**

Tu ne cliques pas ? Pas grave : sur Windows, Mac et avec le binaire Linux, **elle s'installe toute seule au prochain lancement**. Avec le `.deb`, ton mot de passe est demandé : il faut cliquer.

### 3. Tu veux vérifier tout de suite ?

Clique sur **« Rechercher des mises à jour »** :

![Rechercher des mises à jour](docs/images/menu-rechercher.png)

Si une version est disponible, le menu affiche le téléchargement, puis **« Installer la version … »** (étape 2) :

![Téléchargement en cours](docs/images/menu-telechargement.png)

Le menu affiche **« À jour »** avec une coche ? Tu as déjà la dernière version, rien à faire.

### Tu as la 1.0.7 ou plus ancienne

Une seule fois, à la main :

1. **Quitte LiveChat** : clic sur l'icône → **Quitter**.
2. Télécharge le fichier de ton système sur la [page des releases](https://github.com/Ginbotahksy/LiveChat-Desktop/releases/latest) (voir [Installer](#installer)).
3. **Windows** : remplace ton ancien `livechat-desktop-windows.exe` par le nouveau (même nom, même dossier).
   **Linux** : `sudo apt install ./livechat-desktop_*_amd64.deb`.
4. Relance LiveChat : la version doit apparaître en haut du menu. Les prochaines mises à jour seront automatiques.

---

## Problèmes fréquents

| Problème | Solution |
|---|---|
| « Échec de la mise à jour » dans le menu | Clique dessus pour réessayer. Si ça recommence : mise à jour [à la main](#tu-as-la-107-ou-plus-ancienne). |
| Windows : la mise à jour échoue à chaque fois | L'exe est sûrement dans un dossier protégé (`Program Files`…) : déplace-le dans Documents. |
| Mac : la mise à jour échoue | L'appli doit être dans **Applications** (pas lancée depuis le `.dmg` ni depuis Téléchargements). |
| Toujours « Non connecté » après la connexion Discord | Tu n'as pas cliqué sur **Ouvrir le lien** dans le navigateur : refais [la connexion](#se-connecter-à-discord). |
| Rien ne s'affiche | Menu → vérifie que tu es **connecté** et qu'au moins une **room est cochée**. |
| L'overlay s'affiche sur le mauvais écran | Menu → **Écran d'affichage**. |
| Je relance l'appli et rien ne se passe | Elle tourne déjà : son icône est dans la barre des tâches (une notification te le rappelle). |

---

## Pour les développeurs

### Lancer depuis les sources

```bash
python3 -m venv venv && source venv/bin/activate
pip install -e . pytest
LIVECHAT_DEBUG=1 python -m livechat_desktop   # LIVECHAT_DEBUG=1 : affiche les logs
```

### Tests

```bash
python -m pytest                       # tests unitaires (tests/unit)
python -m livechat_desktop --self-test # démarre le moteur web, la vidéo, HTTPS... et quitte
```

`tests/*.py` (hors `tests/unit`) sont d'anciens scripts d'essai à lancer à la main.

### Versions

La version **est le tag git** ([hatch-vcs](https://github.com/ofek/hatch-vcs)) : pas de numéro à modifier dans le code.

```
tag v1.0.8               → 1.0.8
3 commits après v1.0.8   → 1.0.8.post1.dev3   (affichée « (dev) » dans le menu)
```

`hatch version` affiche la version courante ; `hatch build` écrit `livechat_desktop/_version.py` (non versionné), lu par l'appli.

### Publier une version

```bash
git tag v1.0.8
git push origin v1.0.8
```

La CI ([release.yml](.github/workflows/release.yml)) lance les tests, construit l'exe Windows, le binaire et le `.deb` Linux et les `.dmg` Mac (Apple Silicon + Intel), **lance `--self-test` sur chacun**, puis publie la release GitHub et le paquet PyPI. Si un seul build échoue, rien n'est publié.

Pour essayer sans publier : onglet **Actions → Release Build & Publish → Run workflow**. Les fichiers sont téléchargeables en bas de la page du run (**Artifacts**).

⚠️ Ne renommez pas les fichiers publiés (`livechat-desktop-windows.exe`, `livechat-desktop-linux`, `*_amd64.deb`, `livechat-desktop-macos-*.dmg`) : les versions installées les cherchent par leur nom pour se mettre à jour.

### Construire l'exécutable en local

```bash
pip install hatch pyinstaller pillow
hatch build
python -m PyInstaller --noconfirm packaging/livechat-desktop.spec
packaging/build_deb.sh "$(hatch version)"   # Linux uniquement
```

Le [`.spec`](packaging/livechat-desktop.spec) retire de Qt tout ce que l'appli n'utilise pas (QML, Quick 3D, traductions, outils de dev de Chromium…). Si vous ajoutez une fonctionnalité Qt, vérifiez qu'elle n'est pas dans la liste, puis relancez `--self-test` sur l'exécutable.
