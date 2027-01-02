# F95Checker Enhanced — Guide d'utilisation

**[English](USER_GUIDE.md)** · [README](../README.fr.md) · [Notes de version](PATCH_NOTES.fr.md)

Les captures sont prises avec l'**écran sage** activé (Ctrl+Alt+B) : les bannières sont des tuiles grises et les noms des
jeux sont remplacés par « Title 01234 ». Chez toi, tu verras tes vrais jeux. L'interface est en anglais.

Sommaire :
[1. Installation](#1-installation) ·
[2. Premier scan](#2-premier-scan-et-nouvelles-colonnes) ·
[3. Library tools](#3-library-tools-et-réglages) ·
[4. Mises à jour](#4-mises-à-jour) ·
[5. Onglet Status](#5-longlet-status) ·
[6. Triche et outils](#6-triche-et-outils) ·
[7. HD & 60 fps](#7-hd--60-fps) ·
[8. 3D & images vivantes](#8-3d--images-vivantes) ·
[9. Bibliothèque](#9-bibliothèque) ·
[10. Jouet connecté](#10-jouet-connecté) ·
[11. Disques](#11-disques-et-ménage) ·
[12. Discrétion](#12-discrétion) ·
[13. Profil d'affichage](#13-profil-daffichage) ·
[14. Annuler, problèmes, bugs](#14-annuler-problèmes-signaler-un-bug)

---

## 1. Installation

1. Télécharge `F95Checker_Enhanced-Windows.zip` depuis la
   [dernière version](https://github.com/Alex200295/F95Checker_Enhanced/releases/latest).
2. Décompresse-le dans **un dossier vide rien que pour lui** (ex. `C:\Programmes\F95Checker Enhanced`). Pas dans
   `%APPDATA%\f95checker`.
3. Lance `F95Checker.exe`. Windows SmartScreen peut prévenir d'un éditeur inconnu : *Informations complémentaires →
   Exécuter quand même*.
4. Nouveau sur F95Checker : connecte-toi à F95zone quand c'est demandé, puis ajoute tes jeux (colle le lien d'un thread
   dans la barre du bas, ou *Manage → Import*). Si tu viens de F95Checker : ta bibliothèque est déjà là.

Le dossier `tools` à côté de l'exe contient Real-ESRGAN, RIFE, ffmpeg et le modèle de profondeur. Laisse-le en place. Les
mises à jour sont proposées par l'appli elle-même (fenêtre *Update available*) et remplacent tout le dossier.

## 2. Premier scan et nouvelles colonnes

Le **scan local** se lance tout seul à la fin de chaque **Refresh** complet. La première fois :

1. Attends qu'aucun Refresh ne tourne.
2. Barre latérale → **Manage** → **Local scan: Scan** → **Yes**. La confirmation liste les dossiers de bibliothèque
   trouvés (déduits des exe de tes jeux, plus *Set exe dir*) : vérifie que tous tes disques de jeux y sont.
3. À la fin, une fenêtre résume ce qui a changé ; **Details** donne la liste jeu par jeu.

Pour chaque jeu, le scan :
- garde l'exe s'il est valide, le retrouve si tu as déplacé ou renommé le dossier, ou le trouve par son nom / son sigle ;
- bascule sur un **dossier plus récent du même jeu** s'il y en a un ;
- coche **Installed** quand ta copie est la dernière version (version dans le nom du dossier, ou dates des fichiers), et
  la décoche quand ta copie est plus ancienne ;
- lit la date **Installed On** (quand les fichiers de ta version sont arrivés sur le disque ; jouer ne la change pas), la
  taille, le vrai moteur, les mods de triche présents et ta dernière partie (d'après les sauvegardes et les logs) ;
- liste les **anciennes versions et les copies en double** avec un bouton **Delete old versions** (corbeille ou
  définitif ; les sauvegardes sont d'abord copiées dans `%APPDATA%\f95checker\saves_backup` ; un dossier qui contient
  l'exe d'un jeu n'est jamais supprimé).

Vue liste (1ʳᵉ icône en bas à gauche) → clic droit sur un en-tête de colonne pour afficher les nouvelles colonnes :
**Installed On**, **Size On Disk**, **Engine (detected)**, **Cheats**, **Toy**. Clic sur un en-tête pour trier.

![Vue liste avec les nouvelles colonnes](images/main-list.png)

Un seul jeu tout de suite : clic droit → **Scan Local Copy**.

## 3. Library tools et réglages

Tous les nouveaux outils sont dans la section **Library tools** de la barre latérale (et **Toy & Discover**). Le **(?)** à
côté de chacun l'explique.

![Library tools dans la barre latérale](images/sidebar-library-tools.png)

**Settings: Open** regroupe toutes les options :

![Réglages, haut](images/settings-1.png)
![Réglages, bas](images/settings-2.png)

Chemins d'outils vides (Real-ESRGAN, RIFE, Depth model) = ceux fournis dans `tools`. Ne les remplis que pour utiliser une
autre copie.

## 4. Mises à jour

**Manage → Updates to do: Open** — les jeux dont ta copie est plus ancienne que la dernière version, les plus récemment
joués en premier.

![Updates to do](images/updates-to-do.png)

- **What's new since …** : le changelog coupé à ta version.
- **Download** : ouvre la page de l'hébergeur dans **ton navigateur** (ou envoie le lien à JDownloader si tu coches la
  case).
- **Import** : installe l'archive téléchargée (voir ci-dessous). **Ignore** : masque cette mise à jour jusqu'à la
  suivante.

**Import Update** (fiche du jeu, clic droit, ou *Import* ci-dessus) : choisis le `.zip` / `.7z` / `.rar` (le `.rar`
demande 7-Zip ou WinRAR installé). Un aperçu montre le dossier cible, les fichiers remplacés / ajoutés, la version, et
propose de renommer le dossier à la nouvelle version. **Install** extrait sur le même disque, vérifie que le jeu n'est pas
lancé, copie ses sauvegardes, remplace les fichiers, coche Installed et le date du jour. Les fichiers absents de l'archive
(tes mods, tes sauvegardes) sont gardés.
Jeux Ren'Py : les scripts de l'ancienne version que la nouvelle a déplacés sont mis de côté dans `_f95checker_old_scripts`,
dans le dossier du jeu (le jeu lirait les deux et pourrait planter au démarrage). Rien n'est supprimé.

**Surveillance des téléchargements** (active par défaut, sur ton dossier Téléchargements) : quand une archive qui
ressemble à un de tes jeux finit de se télécharger, une fenêtre propose **Import into <jeu>**.

**Jeux finis** (Manage → *Finished games: Review*) : les jeux terminés dont tu as la dernière version et auxquels tu n'as
pas joué depuis 60 jours. Marque-les finis, et désinstalle-les si tu veux (sauvegardes copiées avant).

## 5. L'onglet Status

Fiche du jeu → onglet **Status** : tout ce que F95Checker Enhanced a ajouté ou trouvé pour ce jeu, une ligne par sujet,
avec son bouton (mise à jour, dossier, taille et compression, triche, galerie, menu de triche, HD & 60 fps, 3D, mods,
dernière erreur, jouet).

![Onglet Status](images/status-tab.png)

## 6. Triche et outils

### Jeux qui ne sont pas faits avec Ren'Py

**Change a number** (clic droit, ou fiche du jeu) : argent, points, énergie... dans les jeux Unity, Unreal, RPG Maker ou Godot.

1. Lance le jeu, **sauvegarde**, et va là où le nombre est affiché. Dans F95Checker : clic droit → *Change a number*, tape-le
   comme le jeu l'affiche, **Search**.
2. Retourne en jeu, fais-le changer (dépense ou gagne un peu), puis tape le nouveau : **Search again**. Recommence s'il
   reste beaucoup d'endroits.
3. Tape le nombre que tu veux : **Change**. *Keep it* le réécrit en permanence (une énergie qui ne baisse plus).

Seule la mémoire du jeu en cours change : refais la recherche à chaque lancement. Certains jeux n'affichent le nouveau nombre
qu'au changement suivant. Quelques-uns cachent ou codent leurs nombres : rien n'est trouvé alors. 0, 1 ou 100 sont partout :
fais-les changer d'abord.

### Jeux Ren'Py

Ils n'ajoutent que de petits fichiers dans le dossier `game` du jeu, et se retirent tous.

- **Console** (active par défaut) : en jeu, **Maj+O** ouvre la console, **Maj+D** le menu développeur. Clic droit →
  *Disable Cheats* la retire de ce jeu, et elle reste retirée.
- **Fiche de triche** (clic droit → *Cheat sheet*) : les variables du jeu lues dans ses scripts (rien n'est exécuté),
  classées en Money, Relationships, Stats, Items, Flags. **Copy** sur une ligne, puis en jeu : **sauvegarde d'abord**,
  Maj+O, Ctrl+V, Entrée. *value on screen* + *Copy search by value* retrouve une variable à partir du nombre affiché
  par le jeu.

  ![Fiche de triche](images/cheat-sheet.png)
- **Menu de triche en jeu** (actif par défaut) : en jeu, **Maj+C** ouvre un menu avec des boutons -10 / -1 / +1 / +10 /
  MAX et des interrupteurs pour chaque variable. Réécrit après chaque mise à jour. Clic droit → *Remove in-game cheat
  menu* pour un jeu.
- **Unlock gallery & replays** (clic droit) : chaque image de la galerie et chaque replay compte comme « déjà vu ».
  *Lock* remet comme avant.
- **What's new & progress** (clic droit) : la part de l'histoire que tu as lue (d'après l'enregistrement de Ren'Py
  lui-même), et ce que la dernière mise à jour a ajouté : répliques, mots, temps de lecture, scènes, et la save d'où
  reprendre. En jeu, une notice montre où commence le nouveau contenu (Settings → *New content notice*).
- **Keys in this game** (clic droit) : les touches que F95Checker a ajoutées à ce jeu. Jeux Ren'Py seulement : rien ne peut
  s'ajouter de cette façon aux jeux Unity, Unreal ou RPG Maker. Pour eux, voir *Change a number* plus haut.
- **Walkthrough** (jeux avec les cheats activés) : ce que change chaque choix (points, drapeaux, route), lu dans les
  scripts. *Passive* l'affiche après ton choix, *Hints* à côté de chaque choix (Settings → *Walkthrough*). Retiré avec
  les cheats.
- **Saves...** (clic droit) : chaque save avec son image, sa date, sa version, son temps de jeu et sa position dans
  l'histoire. *Pin* en garde une copie dans F95Checker (restaurable à tout moment), récupérer les saves d'un dossier
  d'une ancienne version, exporter, supprimer.
- **Gallery...** (clic droit) : les scènes, images et vidéos du jeu hors du jeu, archives comprises : grande vue,
  ← / →, diaporama, favoris. Masquée quand l'écran sage est actif.
- **Préférences Ren'Py** (Settings) : passer aussi le texte non lu, **retour arrière et avance rapide toujours
  permis**, vitesse d'avance auto, volumes, mode fenêtre — appliqués une fois à chaque jeu Ren'Py (seulement là où le jeu
  est encore à sa valeur de départ).
- **Lecture mains libres** (active par défaut dans les mêmes réglages) : en jeu, **Maj+H** et le texte avance tout seul, chaque
  ligne restant le temps de la lire. Arrêt aux choix, attente pendant les menus, les popups, la voix, et quand le jeu n'est pas
  devant. **Maj+Haut / Maj+Bas** : vitesse. Un clic passe à la suite. Tant que le jouet bouge avec l'animation, une ligne reste
  au moins 10 s (réglable). Un petit « Hands-free » en haut à droite indique que le mode est actif ; un clic dessus l'arrête.
- **Mode film** : en jeu, **Maj+F**, puis *Kind* (gentil), *Bold* (fonceur) ou *Chaotic*. Le texte avance tout seul et les choix aussi,
  écrits en haut avant d'être faits (clique sur un autre pour décider toi-même). « Your turn » en haut : une carte ou un mini-jeu, à
  toi de jouer. **Maj+F** encore : changer de caractère, s'arrêter ici, ou s'arrêter et revenir là où le film a commencé. Pas de
  sauvegarde automatique pendant le film ; les lignes vues comptent comme lues.
- **Styles d'image** : en jeu, **Maj+S** pour le suivant (Cinema, VHS, Comic book, Neon, Film noir, normal). Chaque jeu garde son
  style. Ren'Py 7.4 ou plus récent, et pas en même temps que la 3D côte à côte.
- **Fenêtre 3D** : en jeu, **Maj+W**, tiens-toi droit une seconde, puis bouge la tête. **Maj+W** encore l'arrête, et la webcam avec.
  F95Checker doit être ouvert : c'est lui qui lit la webcam. Réglages : force, quelle webcam, et *Try the webcam* sans lancer de jeu.
  Les images de la webcam sont regardées en mémoire sur ton PC, jamais enregistrées ni envoyées.
- **What went wrong?** : s'ouvre tout seul quand un jeu lancé depuis F95Checker se ferme sur une erreur, ou clic droit →
  *What went wrong?*. Explique l'erreur et propose la correction quand il y en a une (fichiers moteur mélangés, mod
  cassé, script resté de la version précédente, fichiers manquants…). Elle dit aussi quand le jeu va bien et que seule la sauvegarde ouverte vient d'une autre version.
- **Install a mod** (clic droit) : depuis l'archive ou le dossier extrait ; posé là où le mod l'attend, sauvegardes
  copiées, fichiers remplacés gardés. Clic droit → *Installed mods* → **Uninstall** remet tout comme avant.
- **Mods & extras** (Toy & Discover → *Mods: List*) : liens de mods / walkthrough / patchs trouvés dans les threads de
  tes jeux.

## 7. HD & 60 fps

Clic droit sur un jeu Ren'Py → **HD & 60 fps...** La fenêtre analyse le jeu et propose :

![HD & 60 fps pour un jeu](images/hd60-game.png)

- **Images HD** : pour les jeux en **Ren'Py 8.4 ou plus** faits pour une définition plus petite que ton écran. Chaque
  image est agrandie par Real-ESRGAN et enregistrée à côté de l'originale en `nom@2.png` ; Ren'Py l'utilise tout seul en
  plein écran. Settings → **HD for** : 1080p (par défaut), 1440p ou 2160p (écran 4K, casque VR). Environ 3 à 4 fois la
  place des images du jeu.
- **Animations plus fluides** : les vidéos sous 50 i/s reçoivent leurs images intermédiaires, calculées par RIFE sur la
  carte graphique (30 → 60 i/s, 24 → 48 i/s), **même durée** (le timing du jeu ne change pas). Les vidéos avec son ou
  transparence restent telles quelles.

**Start**, puis laisse tourner en arrière-plan (tu peux fermer la fenêtre). **Undo** retire tout ce qui a été ajouté.

Toute la bibliothèque : **Library tools → HD & 60 fps: Open → Start all**. Un jeu après l'autre ; **Cancel** ou fermer
F95Checker l'arrête, Start all reprend là où il s'était arrêté. Un disque avec moins de 15 Go libres est laissé de côté.
**Skip this game** passe le jeu en cours (ce qui est fait est gardé) et continue avec le suivant ; le prochain Start all y revient.

![HD & 60 fps pour tous les jeux](images/hd60-every-game.png)

## 8. 3D & images vivantes

Pour les jeux **Ren'Py 8.1+**. Clic droit → **3D & living pictures... → Start** : chaque image et animation du jeu
reçoit une carte de profondeur, calculée une seule fois par ta carte graphique (la ligne de progression affiche
*DmlExecutionProvider* quand c'est la carte graphique qui calcule). Les fichiers du jeu et tes sauvegardes ne sont pas
touchés.

![3D & images vivantes pour un jeu](images/3d-game.png)

En jeu, **Maj+P** fait défiler :
- **Images vivantes** : la vue tourne doucement vers la souris ; le sujet reste immobile, le décor glisse derrière et ce
  qui est proche passe légèrement devant. Rien ne bouge si la souris ne bouge pas. Settings → *Living motion: slow sway*
  pour un mouvement automatique, *Living pictures* pour l'amplitude.
- **3D côte à côte** : une image par œil. Dans un casque VR (ex. Quest 3 + **Virtual Desktop**) : joue en plein écran,
  puis dans la barre de Virtual Desktop choisis le mode 3D **Half SBS**. Settings → *3D depth* règle l'intensité (3 %
  par défaut).
- **off**.

Toute la bibliothèque : **Library tools → 3D pictures: Open → Start all** (long : laisse tourner la nuit).
**Skip this game** passe le jeu en cours (cartes déjà faites gardées) ; le prochain Start all le reprend là où il en était.

![3D pour tous les jeux](images/3d-every-game.png)

Option, modèle plus précis : télécharge toi-même *Depth Anything V2 Base*
(huggingface.co/onnx-community/depth-anything-v2-base → `onnx/model.onnx`) et enregistre-le sous
`depth_anything_v2_base.onnx` dans Téléchargements ; il remplace le Small (plus lent ; licence non commerciale, donc il
ne peut pas être fourni).

## 9. Bibliothèque

- **Vidéoclub** (bouton caméra en bas à gauche, après liste / grille / kanban) : tes jeux en boîtes, sur des étagères par genre. Marche
  avec les flèches, ZQSD ou la molette (Maj : plus vite), glisse pour regarder autour, *Go to...* en haut à droite. Clic : prendre une
  boîte (clique dessus pour la retourner, Échap pour la reposer). Double clic : jouer. Clic droit : le menu habituel. Les onglets, les
  filtres, le tri et la recherche changent ce qu'il y a sur les étagères ; sors la souris de l'image pour taper une recherche. Un autre
  bouton d'affichage te ramène à la vue normale.
  - Bornes d'arcade, machine à pince et télévision : approche-toi (ou *Go to...*), clique. Échap : quitter.
  - *Watch the tape* (une boîte en main) : les animations de ce jeu sur la télévision.
  - Engrenage en haut à droite : dessin complet ou léger (automatique par défaut), vie du magasin, touches affichées ou non.
- **Diaporama au survol** : laisse la souris sur la carte d'un jeu, ses captures du thread défilent.
- Étagère **To play** : les jeux mis à jour depuis ta dernière partie (UPDATE) ou installés et jamais lancés (NEW).
- Bandeau **Continue** : le dernier jeu lancé, avec Play.
- **Bannières plus nettes** : les petites bannières agrandies par Real-ESRGAN (originales intactes).
- **What to play tonight?** (bouton au-dessus de la grille, ou *Tonight*) : un jeu tiré parmi tes jeux installés et pas
  finis, avec les raisons.

  ![What to play tonight](images/what-to-play-tonight.png)
- **Statistiques** (*Stats*) : temps de jeu par semaine, développeurs et tags préférés, moteurs, place par disque.

  ![Statistiques](images/statistics.png)
- **Recommandations** (Toy & Discover → *Discover*) : des jeux qui pourraient te plaire, d'après tes notes et ton temps
  de jeu.

## 10. Jouet connecté

Il faut **[Intiface Central](https://intiface.com/central)** (gratuit) : installe-le, *Settings → Start Server when
Intiface Central launches*, allume ton jouet, *Devices → Start Scanning*. Puis **Toy & Discover → Toy: Panel**.

![Panneau Toy](images/toy-panel.png)

- **Jeux Ren'Py** : un petit script dit à F95Checker quelle animation est à l'écran ; le jouet suit un script généré à
  partir du mouvement de cette animation (une pulsation par va-et-vient). **Scripts: Generate all** prépare tous les
  jeux à l'avance, en commençant par les derniers lancés (long : le temps restant est affiché ; processeur et carte
  graphique) ; sinon chaque animation est analysée la première fois qu'elle
  s'affiche.
- **Unity / Unreal** : les vibrations de manette, via Intiface Game Haptics Router (pas pour The Handy et les autres strokers : le son). **Autres jeux** : suit le son.
- **Va-et-vient** (The Handy, Keon…) : suivent les positions du script.
- **The Handy en WiFi** (sans Intiface) : Handy sur ton WiFi (LED rose), sa clé de connexion (appli Handy) dans le panneau →
  *Connect*. Il joue le script de chaque animation tout seul, calé sur le jeu. Un identifiant d'application (Application ID)
  pour l'API Handy est demandé une fois (gratuit, portail développeur Handy). WiFi ou Bluetooth, pas les deux.
- **Sécurité** : plafonds de puissance, démarrage doux, pause quand le jeu n'est pas au premier plan, durée maximale,
  arrêt quand le jeu se ferme. **Arrêt d'urgence : touche Pause ou Ctrl+Alt+Fin**, partout dans Windows, ou le bouton
  rouge STOP TOY.
- Par jeu : clic droit → *Toy* (synchro oui / non, mode, intensité, décalage).

## 11. Disques et ménage

- **Compress** : la compression intégrée à Windows (comme CompactGUI). Gain estimé par jeu, *Compress selected*, *Undo*.
  Gros gain sur Unity / Unreal / RPG Maker, faible sur Ren'Py. Disques NTFS uniquement.

  ![Compression](images/compression.png)
- **Drives** : déplace les jeux joués il y a le plus longtemps d'un disque plein vers un disque plus vide, copie vérifiée
  avant de supprimer l'ancien dossier.
- **Clean up** : archives déjà installées, caches Ren'Py, restes d'imports interrompus.
- **Tidy up** : range les jeux posés à la racine d'une bibliothèque dans tes dossiers de catégorie, appris de ton
  rangement.
- **Engine** : les fichiers moteur Ren'Py identiques stockés une seule fois par disque (liens physiques NTFS). *Undo*
  les sépare de nouveau.

## 12. Discrétion

- **Touche de discrétion** (Ctrl+Alt+H par défaut) : arrête le jouet, réduit les jeux et F95Checker, coupe le son. Encore
  une fois : tout revient (le jouet reste arrêté).
- **Écran sage** (Ctrl+Alt+B ou *Safe* dans la barre latérale) : bannières, noms, tags, notes et captures masqués dans
  l'interface, F95Checker reste utilisable.
- **Verrou par code** (Settings) : demandé au démarrage, après X minutes d'inactivité, quand F95Checker est réduit. En
  option : titre de fenêtre neutre et « pas d'aperçu, pas de capture ». Code oublié : ferme F95Checker, ouvre
  `%APPDATA%\f95checker\local_scan_prefs.json` et vide `"lock_hash"`.

## 13. Profil d'affichage

Clic droit → **Display profile** :
- **Lossless Scaling** (payant, Steam) : *scaling* ou *frame generation* lancé avec le jeu.
- **ReShade** : activé / désactivé au lancement pour les jeux où tu l'as installé.
- **Kit DLSS 5** (avancé) : seulement si tu as préparé ton propre dossier de kit ; rien n'est fourni. Désactivé par
  défaut.

## 14. Annuler, problèmes, signaler un bug

- Chaque ajout a son *Remove / Undo / Lock / Uninstall* (clic droit ou onglet Status). Décoche une option dans Settings
  pour l'arrêter sur tous les jeux au prochain Refresh.
- Un jeu ne démarre plus après un ajout → clic droit → **What went wrong?**, ou retire le dernier ajout.
- Erreurs *Real-ESRGAN / RIFE / Vulkan* : mets à jour le pilote de ta carte graphique.
- Revenir au F95Checker officiel : lance-le simplement ; tes données sont compatibles.
- **Bugs** : ouvre une *issue* sur https://github.com/Alex200295/F95Checker_Enhanced/issues avec ce que tu as fait, ce qui
  s'est passé, et le `traceback.txt` du jeu si c'est une erreur de jeu. Pas chez WillyJL.
