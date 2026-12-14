# Kaoly (.kao) · Remontada Analysis

[![Écrit en Kaoly](../../assets/kaoly.svg)](../../KAOLY.md)

[English](../../README.md) · [Español](../es/README.md) · [Català](../ca/README.md) · [简体中文](../zh-CN/README.md) · [Français](README.md) · [Nederlands](../nl/README.md)

> Moi, c’est Gabriel. J’ai créé ce projet avec **Kaoly**, mon propre langage de programmation. **Envie d’essayer .kao ?** [Racontez-moi ce que vous aimeriez créer](https://github.com/gabe-maxxing/remontada-analysis/issues/new?title=I%27d%20like%20to%20try%20Kaoly&body=I%27d%20use%20Kaoly%20for%20). Une phrase suffit.

*Cada passada, una nota.* Chaque passe, une note. Écoutez les 97 passes réussies de Messi à Wembley, revivez l’action qui a permis à Villa de marquer le quatrième but ou découvrez ce qui se passe quand un système de suivi perd un joueur de vue.

[Écouter Para Leo](https://para-leo-remontada.lithenoodle8.chatgpt.site) · [Télécharger la version 0.8.0](https://github.com/gabe-maxxing/remontada-analysis/releases/tag/v0.8.0) · [Guide de Kaoly](../../KAOLY.md) · [Bibliothèque Python](../../LIBRARY.md)

## Langage et technologies

| Langage de programmation | [**Kaoly (`.kao`)**](../../KAOLY.md) |
| --- | --- |
| Environnement d’exécution | Python 3 |
| Suivi des joueurs | YOLO11n · ByteTrack |
| Son et musique | NumPy · MIDI |
| Graphisme et vidéo | Pillow · SVG · FFmpeg |

## Messi 10 · suivre un joueur

**[Téléchargez Messi 10](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Messi-10.zip)**, décompressez l’archive et ouvrez `follow.html`. Suivez l’ID `1.10` ou un autre dans une simulation avec des joueurs anonymes. La flèche blanche indique qui pourrait contrôler le ballon.

Après avoir installé l’outil en ligne de commande, [ouvrez un fichier .messi](../../docs/MESSI.md) depuis la racine du dépôt.

```sh
remontada follow examples/drill.messi --player 1.10 --out follow.html
```

[Calibrez les deux maillots](../../docs/SHIRTREF.md) sur la vidéo originale. [Les quatre palettes de contraste](../../docs/KITVIEW.md) modifient uniquement l’affichage. Mettez la vidéo en pause pour [marquer le ballon à la main](../../docs/SEEDBALL.md), [examiner le contrôle possible du ballon](../../docs/TOUCH.md) ou consulter les [trajectoires compressées](../../docs/ROUTES.md).

[Les tests de suivi](../../benchmark/ID-GAPS.md) expliquent comment HOTA combine détection et suivi et comment IDF1 mesure si chaque joueur conserve le bon identifiant. [Guide de Claude Code](../../CLAUDE.md)

## Cinq expériences en Kaoly

[Téléchargez le laboratoire hors ligne](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Remontada-Lab.zip), décompressez l’archive et ouvrez `lab.html`.

Avec [Messi Vision et Football Multiverse](../../benchmark/VISION.md), classez les options de passe, déplacez un défenseur et observez comment le classement évolue. Explorez un exercice simulé au niveau de la pelouse dans **3D Digital Twin**. Utilisez [Kaoly Football Queries et Camp Nou Orchestra](../../docs/FOOTBALL.md) pour filtrer les passes et transformer la finale de Wembley de 2011 en 1 059 notes.

[Guide du laboratoire](../../docs/LAB.md) · [Envoyer uniquement les fichiers nécessaires](../../docs/PACKETS.md)

[Cinq tirs à Wembley](../../docs/SHOTS.md) · [Suivi en direct](../../docs/LIVE.md) · [Sélection accélérée](../../docs/PREPARED.md)

## Suivi des joueurs · classer les identifiants

Sur trois secondes de Bundesliga, le système de suivi a attribué **37 identifiants temporaires**. Une même personne peut en recevoir plusieurs si le système la perd de vue. Quelles trajectoires peut-on relier entre elles ?

**[Explorer les 37 identifiants en ligne](https://para-leo-remontada.lithenoodle8.chatgpt.site/ids/)**

Cliquez sur **Start review** pour comparer les trajectoires en commençant par le score le plus faible. **Below cutoff** limite la sélection aux scores inférieurs au seuil. Les deux trajectoires correspondent-elles à la même personne ? Choisissez **Same** (oui), **Different** (non) ou **Unsure** (incertain). Les étiquettes ne fusionnent pas les identifiants.

[Téléchargez l’exemple interactif](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/ids.html) et ouvrez `ids.html` sur votre ordinateur. Enregistrez vos étiquettes avec **Download JSON** avant de fermer l’onglet. Pour reprendre l’examen du même rapport, cliquez sur **Load JSON**.

### Pourquoi neuf images peuvent avoir des poids différents

Les ID `1.24` et `1.47` apparaissent chacun sur neuf images. Leur valeur informative moyenne (`information_value`) est de **0,230** et **0,135** respectivement. Une position répétée apporte peu d’information. Le poids de chaque observation dépend du déplacement entre les images, de la visibilité et de la proximité des autres trajectoires.

Le modèle combine ces indices avec la couverture, les interruptions et le mouvement pour estimer dans quelle mesure un ID suit la même personne. Les scores `identity_weight` sont de **0,765** et **0,077**. Un autre modèle compare la fin d’une trajectoire au début de la suivante et attribue au raccord un `selection_score` de **0,942**. Ces scores ne sont pas étalonnés. L’identité du joueur reste à vérifier.

Pour obtenir le classement en **Kaoly** (`.kao`), utilisez ce code.

```kao
from remontada.selection import select_ids
import json
from pathlib import Path
let report = json.loads(Path('examples/tracks.json').read_text())
let result = select_ids(report)
for track in result['tracks']:
    if track['id'] in ('1.24', '1.47'):
        show(track['id'], track['information_value'], track['identity_weight'])
for link in result['links']:
    if link['selected']:
        show(link['source'], link['target'], link['selection_score'])
```

Depuis une copie locale du dépôt, utilisez Python 3.10 ou une version ultérieure dans un environnement virtuel. Le compilateur Kaoly est privé. Le paquet contient les sources originales et le code Python généré. Les commandes suivantes fonctionnent donc sans le compilateur.

```sh
python -m pip install .
remontada rank examples/tracks.json --out my-ranking.json
remontada select examples/tracks.json --out my-selection.json
remontada review examples/tracks.json --out my-review.html
```

Comparez le résultat avec [le classement fourni](../../examples/ranking.json). Le **test de référence sur SportsMOT** constitue une expérience distincte. On soumet à ByteTrack les cadres annotés qui délimitent les joueurs, après en avoir supprimé certains et décalé d’autres. L’expérience utilise 15 séquences de football pour l’entraînement et 15 pour la validation. Elle mesure le comportement du classement face à des erreurs contrôlées. Dans l’exemple aux 37 identifiants, aucune annotation vérifiée ne permet de savoir qui est qui.

### v0.6 · Quand les joueurs se croisent

Avec des données sur les maillots, `--hybrid` compare l’apparence et le mouvement. Il signale les cas ambigus à vérifier et utilise uniquement le mouvement si les indices visuels manquent. [Comparer les données complètes et partielles sur les maillots](../../benchmark/HYBRID.md)

### v0.5 · Davantage de raccords retrouvés sur SportsMOT

Dans la même simulation contrôlée sur les séquences de validation de SportsMOT, le modèle optionnel `--recall` a retrouvé **717 des 740** raccords possibles (**96,89 % de rappel**). Sur les 731 raccords retenus, 14 étaient erronés (**98,08 % de précision**). Le modèle a retrouvé 205 des 227 raccords que la version 0.4 avait manqués et en a manqué un qu’elle avait détecté.

Dans une simulation distincte où les joueurs se croisent, le rappel a atteint 44,67 % et la précision est tombée à 56,36 %. Vérifiez les liens proposés avant de relier les trajectoires.

```sh
remontada select examples/tracks.json --recall --out my-recall.json
```

[Comparer les deux modèles sur cette simulation](../../benchmark/RECALL.md)

### v0.4 · 96,98 % de précision et 69,32 % de rappel sur SportsMOT

Avec les seules données de mouvement, la version 0.4 a sélectionné **529 raccords** sur les 15 mêmes séquences de validation que la prépublication. On compte **513 raccords corrects** et **16 erreurs**. Le modèle a retrouvé 513 des 740 raccords possibles. Les résultats cumulés dépassent les deux objectifs (95 % de précision et au moins 25 % de rappel). La précision reste inférieure à 95 % pour une des vidéos sources.

Sur 120 clips synthétiques où les joueurs se croisent, le sélecteur avec tous ses indices optionnels atteint **60,91 % de précision et 29,08 % de rappel**. Ces erreurs nous ont conduits à ajouter un contrôle facultatif du mouvement et des maillots. Les [résultats sur de nouvelles simulations](../../benchmark/VERIFICATION.md) concernent uniquement ce générateur. La précision visuelle en match réel reste à mesurer.

[Sélecteur en Kaoly](../../src/remontada/selection.kao) · [Évaluations et méthodes](../../benchmark/SUITE.md)

#### Résultats précédents

**v0.2** · À **80 % des observations conservées**, la part des observations appartenant à une autre personne que la personne majoritaire de chaque ID est passée de **6,82 % à 4,25 %** par rapport au classement par durée. Sur les 775 raccords proposés, 653 étaient corrects et 122 erronés.

**v0.3** · Sur les séquences de validation, le seuil choisi à partir des séquences d’entraînement a signalé **376 rapprochements sur 775** à vérifier. Parmi eux figuraient **92 des 122 erreurs** et 284 rapprochements corrects. Les 30 autres erreurs sont passées inaperçues.

[Code source du classement](../../src/remontada/identity.kao) · [Prépublication en anglais](../../paper/identity.pdf) · [Reproduire le test](../../benchmark/README.md) · [SportsMOT, par Cui et ses collègues](https://github.com/MCG-NJU/SportsMOT) (CC BY-NC 4.0)

## Para Leo · 97 passes, 97 notes

À Wembley en 2011, onze coéquipiers ont reçu des passes de Messi. Chacun a son propre timbre dans la partition. La seconde illustration retrace les deux passes décisives du pied gauche de Messi à David Villa lors du Clásico remporté 5–0.

<img width="20%" alt="Messi brandit son maillot numéro 10 le 23 avril 2017." src="https://github.com/user-attachments/assets/92e1fbe9-ebe8-411e-9b68-d05df38dee4d" />
<a href="https://para-leo-remontada.lithenoodle8.chatgpt.site"><img width="38%" src="../../examples/para-leo/para-leo.png" alt="Para Leo, un disque où 97 marques de couleur représentent les passes réussies de Messi."></a>
<a href="../../examples/para-leo/antes-del-gol.svg"><img width="38%" src="../../examples/para-leo/antes-del-gol.png" alt="Deux passes de Messi à Villa lors du Clásico de 2010."></a>

[Dédicace en espagnol](../../examples/para-leo/) · [Étude du match de Wembley](../../WEMBLEY.md) · [MP4, MP3, MIDI et illustrations](../../downloads/README.md) · [Sources en Kaoly](../../src/remontada/)

### Para Leo · Les 46 dernières notes

J’ai préparé cet extrait vertical de 20,5 secondes avec Kaoly, Pillow et FFmpeg. La consigne ci-dessous est prête à être utilisée dans Compound sur Mac. Les finitions dans Compound restent à faire.

**[Voir le montage et copier le prompt](https://para-leo-remontada.lithenoodle8.chatgpt.site/compound/)** · [Télécharger le MP4 de départ](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/examples/compound/para-leo-vertical.mp4) · [Préparation et crédits](../../examples/compound/) · [Fichier de consignes](../../examples/compound/prompt.txt) · [Kit de montage pour Compound](https://raw.githubusercontent.com/gabe-maxxing/remontada-analysis/main/downloads/Para-Leo-Compound.zip)

<details>
<summary>Copier la consigne pour Compound</summary>

```text
Finish para-leo-vertical.mp4 as a 9:16 tribute to Leo Messi in the style of a printed record sleeve. Warm the paper slightly, add a faint print texture to the blank margins and keep the navy disc crisp. Preserve all 615 frames in order, the pass colours, names, credits and original stereo mix in sync. Hold the existing “Gràcies, Leo.” ending. Add no footage, captions, logos, voice or music. Export 20.5 seconds at 1080 × 1920, 30 fps, H.264 with stereo AAC.
```

</details>

Editing workflow inspired by [Compound](https://compound.mov/).

### Dessiner une passe en Python

Après l’installation, dessinez une scène et exportez-la aux formats SVG et PNG.

```python
from remontada import Scene

scene = Scene(600, 400, '#101f3a')
scene.line(60, 315, 500, 94, '#ffcc67', 7).circle(60, 315, 14, '#8ce1cc')
scene.text(42, 72, 'La zurda del 10', 34, '#fcf1d9')
scene.save('pass.svg').save('pass.png', scale=2)
```

Le [guide de la bibliothèque](../../LIBRARY.md) propose des exemples avec Pillow et FFmpeg, ainsi que des exemples musicaux.

## Explorer les matchs

| Barcelone 5–0 Real Madrid · quatrième but | Suivi vidéo · séquence distincte de Bundesliga |
| --- | --- |
| ![Dernière passe de Messi à Villa en doré](../../examples/goal-4.png) | ![Positions estimées des pieds et courtes trajectoires sur le terrain](../../examples/pitch.png) |
| [1–0](../../examples/goal-1.png) · [2–0](../../examples/goal-2.png) · [3–0](../../examples/goal-3.png) · [4–0](../../examples/goal-4.png) · [5–0](../../examples/goal-5.png) | [Observations](../../examples/tracks.json) · [Points de calibrage](../../sample.json) |

[Architecture et technologies](../../ARCHITECTUUR.md) · [Guide d’analyse du football](../../SKILL.md) · [Suivi vidéo](../../trace.kao) · [Analyse des matchs](../../barca.kao)

### Commencer par le plan du terrain

Exécutez ces commandes à la racine du dépôt. Pour le plan du terrain et le tableau tactique, seule la bibliothèque Pillow s’ajoute à la bibliothèque standard de Python. Les tests ont été réalisés sous Linux avec Python 3.12 et la police DejaVu Sans Bold, disponible dans le paquet `fonts-dejavu-core` sous Debian et Ubuntu.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install Pillow==13.0.0
python generated/map.py
```

Ouvrez `pitch.png`. Pour examiner une autre des 75 images de l’exemple, essayez `FRAME=39 python generated/map.py`.

### Tableau tactique du Barça

Lisez les [conditions de StatsBomb](https://github.com/hudl/open-data/blob/master/LICENSE.pdf) avant de récupérer les données. Le script de téléchargement vérifie quatre empreintes SHA-256 et s’arrête en cas de divergence.

```sh
python generated/data.py
python generated/barca.py
python generated/board.py
python generated/check.py
```

Ouvrez le fichier local `Barca.html` dans un navigateur. Choisissez le Clásico de 2010 ou la finale de la Ligue des champions de 2011. Déplacez le curseur pour suivre le ballon, puis sélectionnez un joueur au moment du tir. Ces positions proviennent des événements enregistrés pendant le match. Le suivi vidéo fonctionne de manière indépendante.

### Analyser votre propre séquence

Installez FFmpeg avec libx264 ainsi que les versions de [PyTorch et torchvision](https://pytorch.org/get-started/locally/) adaptées à votre matériel. Le test sur processeur utilisait torch 2.15.0 et torchvision 0.29.2. Choisissez une vidéo à fréquence d’images constante. La première exécution peut télécharger les poids de YOLO11n. Pour l’éviter, indiquez dans `MODEL` le chemin d’un fichier local fiable.

```sh
python -m pip install -r requirements.txt
CLIP=/path/to/attack.mp4 FRAMES=150 python generated/trace.py
```

Sauvegardez vos résultats avant de relancer le script. Celui-ci écrit une vidéo muette `review.mp4` et le fichier `tracks.json` dans le répertoire de travail. Les identifiants ne valent que pour un seul plan et peuvent aussi désigner des arbitres. Chaque détection du ballon reste à confirmer. L’appartenance à une équipe, le nom des joueurs, la possession du ballon et la synchronisation avec le chronomètre du match exigent des vérifications distinctes.

Ajoutez `--enrich` à `generated/trace.py` pour compenser les mouvements de caméra, décrire la couleur des maillots, les regrouper provisoirement et estimer les chevauchements. Le [module d’apprentissage](../../src/remontada/feedback.kao) utilise vos réponses **Same** et **Different** pour présenter en priorité les cas incertains. La sélection reste inchangée.

Pour **projeter les positions sur le terrain**, fournissez au moins quatre paires de points de repère par image de calibrage. Répartissez-les sur le terrain en évitant les alignements. À chaque position en pixels sur l’image redimensionnée à 960 px de large, associez une position en mètres à partir du coin supérieur gauche d’un terrain de 105 × 68 m. Le fichier `sample.json` fourni ne vaut que pour la séquence de Roboflow. Dans `CUTS`, indiquez le numéro de la première image de chaque nouveau plan. La numérotation commence à zéro. Recalibrez après chaque changement de plan et vérifiez les éventuelles dérives et permutations d’identifiants.

```sh
CLIP=/path/to/attack.mp4 PITCH=pitch.json CUTS='[80]' FRAMES=150 python generated/trace.py
TRACKS=tracks.json FRAME=40 python generated/map.py
```

### Travailler en Kaoly

Les fichiers de `generated/` ont été produits par Kaoly 1.2.0. Modifiez les sources `.kao` correspondantes à la racine du projet. Si vous avez accès au compilateur, utilisez `kaoly run <name>.kao` avec les mêmes variables d’environnement. Choisissez un chemin de sortie encore inutilisé, car le compilateur crée uniquement de nouveaux fichiers.

```sh
kaoly run map.kao
kaoly build map.kao -o /tmp/remontada-map.py
diff generated/map.py /tmp/remontada-map.py
```

## Vérifications et crédits

- Les [vérifications](../../check.kao) portent sur cinq schémas, neuf buts, la projection sur le terrain et les observations enregistrées. Exécutez Python sans optimisation pour garder les assertions actives.
- L’[exemple de Roboflow Sports](https://github.com/roboflow/sports/blob/main/examples/soccer/setup.sh) reprend les 75 premières images de `2e57b9_0.mp4` à 25 images par seconde. Avec `PITCH=sample.json FRAMES=75`, le système a enregistré 1 339 observations de personnes visibles. Une même personne peut apparaître sur plusieurs images. La précision doit être évaluée séparément.
- [StatsBomb Open Data](https://github.com/hudl/open-data) a fourni les données des matchs 69299 et 18236. Réservez les analyses à un usage non commercial, conservez le [logo](https://github.com/hudl/open-data/tree/master/img) et respectez les conditions d’utilisation des données. Gardez en local les fichiers JSON téléchargés et le tableau HTML qui intègre ces données.
- Le dépôt ne contient ni vidéos des matchs, ni poids du détecteur YOLO, ni compilateur Kaoly. Avant toute réutilisation, vérifiez la [licence d’Ultralytics](https://www.ultralytics.com/license) et vos droits sur les images.

<img src="../../assets/statsbomb.png" width="210" alt="StatsBomb">
