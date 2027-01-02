# Notes de version — F95Checker Enhanced

**[English](../CHANGELOG.md)** · [README](../README.fr.md) · [Guide d'utilisation](GUIDE_UTILISATEUR.md)

## 11.2.1.15

### Ajouté :
- **Change a number** (clic droit, pour les jeux qui ne sont pas faits avec Ren'Py : Unity, Unreal, RPG Maker, Godot...) : argent, points, énergie. Pendant que le jeu tourne, tape le nombre affiché, fais-le changer en jeu, tape le nouveau : F95Checker trouve où le jeu le garde. Tape ensuite celui que tu veux
  - *Keep it* le réécrit en permanence, jusqu'à la fermeture du jeu : une énergie ou un temps qui ne baisse plus
  - *Put the old number back* remet l'ancien, *One search back* revient d'une recherche après une faute de frappe
  - Aucun fichier du jeu n'est modifié. Windows et Linux
- La colonne Cheats, l'onglet Status et *Keys in this game* y renvoient pour ces jeux

## 11.2.1.14

### Corrigé :
- **Import Update, jeux Ren'Py** : quand le développeur déplace un script dans un autre dossier, celui de l'ancienne version restait à côté du nouveau. Le jeu lisait les deux, et pouvait planter au démarrage. Pareil pour les traductions qui traduisent deux fois le même texte. Ces vieux scripts sont maintenant mis de côté dans `_f95checker_old_scripts`, dans le dossier du jeu (rien n'est supprimé), et le résumé dit combien. Les mods, les traductions ajoutées et les patchs ne sont pas touchés
- **What went wrong?** :
  - Quand Ren'Py plante une deuxième fois en affichant une erreur, c'est maintenant la première qui est montrée : la vraie
  - Les scripts d'une ancienne version restés dans le dossier sont trouvés, même si la mise à jour a été extraite à la main, avec un bouton pour les mettre de côté
  - Une sauvegarde d'une autre version est reconnue : le jeu lui-même marche, et la fenêtre le dit

## 11.2.1.13

### Ajouté :
- **Vidéoclub redessiné** : un sol ciré qui reflète les étagères, des ombres douces, des néons qui brillent, des boîtes avec de vraies arêtes et des jaquettes plus nettes, une rue qui suit l'heure de ton PC (jour, soir, nuit, parfois la pluie). Le dessin s'adapte à la vitesse de ta carte graphique, et se force avec l'engrenage en haut à droite : automatic, full ou light
- **Coin arcade** près de l'entrée : trois bornes qui se jouent vraiment, sur le thème de ta bibliothèque (des briques faites de tes jaquettes, un mangeur de cassettes, et ta pile de jeux en retard qui te descend dessus). Les meilleurs scores sont gardés. Sans joueur, elles jouent toutes seules
- **Machine à pince** : les boîtes dedans sont des jeux à toi. Attrapes-en une, elle arrive dans ta main
- **Télévision** : prends une boîte, puis *Watch the tape* : les animations de ce jeu sur le grand écran, façon vieille cassette (ses images s'il n'a pas d'animation)
- Un chat habite là. Clique dessus
- Bandeau lumineux au-dessus du comptoir, employé du mois (le jeu auquel tu as le plus joué), et la boîte qui vole jusqu'à ta main puis retourne à sa place
- L'engrenage arrête aussi la vie du magasin quand tu ne fais rien. Il ne bouge que si la fenêtre est devant
- **Keys in this game** (clic droit sur un jeu) : les touches que F95Checker a ajoutées à ce jeu, et ce qu'elles font

### Corrigé :
- Les jeux qui ne sont pas faits avec Ren'Py (Unity, Unreal, RPG Maker...) ne peuvent pas avoir le menu de triche, la console, la lecture mains libres, le mode film, les styles d'image ni la fenêtre 3D. Rien ne le disait : la colonne Cheats, le dos de la boîte et le clic droit le disent maintenant
- Scripts générés : ceux laissés dans un jeu par le mélange de dossiers corrigé en 11.2.1.12 sont retirés à la prochaine génération, et le nombre de scripts affiché est donc juste. Les tiens et ceux des versions plus anciennes ne sont pas touchés

## 11.2.1.12

### Corrigé :
- **Important : jeux rangés en `Nom du jeu\v0.7`** (un dossier par jeu, puis un dossier par version). L'analyse locale prenait chacun de ces dossiers de version pour une version de tous les autres : des jeux pouvaient se retrouver avec l'exe d'un autre jeu, et **Delete old versions pouvait proposer de supprimer d'autres jeux**. Mets à jour avant d'utiliser ce bouton. Les jeux envoyés au mauvais endroit reviennent tout seuls dans leur dossier au prochain scan (bouton Refresh!), avec leurs dates d'installation
- Delete old versions : un dossier qui porte le nom d'un autre jeu de ta bibliothèque est refusé, quoi que dise la liste
- Les mises à jour installées en `Nom du jeu\v0.8` sont maintenant reconnues comme plus récentes que `NomDuJeu-0.7-pc`, où qu'elles soient
- **Scripts générés en échec** :
  - disque plein : la génération attend et reprend dès qu'il y a de la place, au lieu de perdre les scripts
  - certaines animations .ogv ne pouvaient pas être lues
  - les fichiers vides, ceux qui n'ont que du son et les fichiers `._` laissés par les Mac ne sont plus pris pour des animations, ni réessayés à chaque fois. HD & 60 fps, 3D & images vivantes et la galerie ignorent aussi les fichiers `._`
  - la raison d'un échec est maintenant affichée (souris sur la ligne de progression)
- Les scripts que F95Checker ajoute aux jeux Ren'Py sont écrits en entier ou pas du tout : un disque plein ne peut plus laisser un demi-fichier, qui empêchait le jeu de démarrer

## 11.2.1.11

### Ajouté :
- **Vidéoclub** des années 90 : une façon de plus de voir ta bibliothèque, à côté de liste / grille / kanban (bouton caméra en bas à gauche). Promène-toi parmi tes jeux, en boîtes sur des étagères par genre, les mises à jour sur le comptoir, les derniers joués près de l'entrée. Prends une boîte, retourne-la, joue. Il suit les onglets, les filtres, le tri et la recherche. Les autres affichages sont exactement comme avant
- **Mode film** dans les jeux Ren'Py : **Maj+F**, choisis le caractère du héros (Kind gentil, Bold fonceur, Chaotic chaotique) et regarde : le jeu fait les choix lui-même, d'après ce qu'ils changent dans son script, avec un peu de hasard. Jamais tout à fait le même film. Le choix est écrit à l'écran avant d'être fait, un clic sur un autre l'emporte. Pas de sauvegarde automatique pendant ce temps, et tu peux revenir là où le film a commencé
- **Styles d'image** dans les jeux Ren'Py : **Maj+S** fait défiler Cinema, VHS, Comic book (BD), Neon, Film noir et normal, en direct. Seule l'image change, le texte reste net. Ren'Py 7.4 ou plus récent
- **Fenêtre 3D** : **Maj+W** dans les jeux Ren'Py, et l'image suit ta tête, vue par la webcam, comme si l'écran était une fenêtre. Plus fort avec les cartes de relief de 3D & images vivantes, un relief simple sans elles. La webcam n'est allumée que pendant que tu t'en sers, ses images restent en mémoire. Ren'Py 7.4 ou plus récent, F95Checker ouvert
- Tout se désactive dans Library tools > Settings > Ren'Py preferences (le vidéoclub a son bouton). Ajouté à tes jeux au prochain scan, ou tout de suite avec Apply to all Ren'Py games now
- **Generate all** : les scripts déjà là et gardés sont comptés, et la vitesse affichée est celle des 2 dernières minutes

## 11.2.1.10

### Ajouté :
- **Lecture mains libres** dans tous les jeux Ren'Py : **Maj+H** en jeu, et le texte avance tout seul. Chaque ligne reste le temps de la lire (longueur, ponctuation, texte lent, voix). Elle s'arrête aux choix, et attend pendant les menus, les popups et quand le jeu n'est pas devant. Maj+Haut / Maj+Bas changent la vitesse, un clic passe tout de suite à la suite. Aussi dans les jeux sans bouton Auto. Les sauvegardes et préférences du jeu ne sont pas touchées
- Avec un jouet : tant qu'il bouge avec l'animation à l'écran, chaque ligne reste au moins 10 secondes (de 0 à 60)
- Library tools > Settings > Ren'Py preferences : vitesse de lecture, secondes par ligne avec le jouet, attente quand le jeu n'est pas devant. Ajouté à tes jeux au prochain scan, ou tout de suite avec Apply to all Ren'Py games now
- **Scripts générés**, plus vite : une seule file pour tous les jeux (plus aucun cœur n'attend la fin d'un jeu), animations lues sans leur filtre de lissage (inutile pour suivre un mouvement), et les cartes NVIDIA réduisent elles-mêmes les images. La vitesse et le temps restant sont affichés

## 11.2.1.9

### Ajouté :
- **Scripts générés**, plus vite : tous les cœurs du processeur travaillent, et la carte graphique décode aussi des animations (testée d'abord dans son propre processus, et utilisée seulement si elle donne les mêmes images que le processeur). Generate all commence par les derniers jeux lancés. Panneau Toy > Connection & safety : une case désactive la carte graphique
- **60 fps** (RIFE), plus vite : la carte graphique n'attend plus. Pendant qu'elle calcule une vidéo, les suivantes sont préparées et la précédente est encodée, 4 fois plus vite à qualité égale
- **Images HD**, plus vite : Real-ESRGAN démarre une fois pour 24 images au lieu d'une fois par image
- **3D et images vivantes**, plus vite : plusieurs images préparées et écrites en même temps
- Le temps restant est affiché pour les scripts, et il est maintenant juste pour HD & 60 fps

### Corrigé :
- **Les scripts générés avaient une mauvaise durée** pour la plupart des animations qui ne sont pas à 20 images/s : jusqu'à 1,8 fois trop longs à 60 images/s, deux fois trop courts à 10. Le jouet se décalait de l'image. Tous les scripts générés sont refaits : un clic sur Generate all, ou un par un pendant que tu joues. Tes propres scripts ne sont jamais touchés
- F95Checker fermé pendant HD & 60 fps : une vidéo à moitié faite pouvait rester dans le dossier du jeu

## 11.2.1.8

### Ajouté :
- **The Handy** perdu en pleine partie (WiFi) est recherché tout seul toutes les 5 secondes, et repart en douceur quand il revient
- Jeux prévus seulement pour les jouets Lovense : avec The Handy ou un autre stroker, Auto utilise maintenant la synchro de F95Checker (jusqu'ici, il ne bougeait jamais). Le mode choisi à la main est gardé

### Corrigé :
- **The Handy en WiFi** : un arrêt (même d'urgence) perdu sur le réseau, ou envoyé pendant que le service demandait d'attendre, n'était jamais renvoyé et le Handy continuait tout seul. Il est maintenant renvoyé jusqu'à confirmation, pendant une minute au plus, y compris en quittant F95Checker
- **Limite de session** : un jeu Ren'Py relançait le jouet une demi-seconde plus tard
- **Scripts générés** : de vrais va-et-vient étaient perdus autour d'une petite hésitation du mouvement (environ 1 animation rythmée sur 8, parfois tout le script). Generate missing scripts refait aussi ceux-là ; en jeu, ils sont refaits un par un. Tes propres scripts ne sont jamais touchés
- Une animation illisible était recherchée sans fin tant qu'elle était à l'écran
- Jeux Unity / Unreal : Auto ne choisit plus Game Haptics Router pour The Handy et les autres strokers, qu'il ne gère pas : mode audio à la place
- **Installed** : un jeu Ren'Py mis à jour sur place, dans un dossier qui garde le nom d'une ancienne version, était affiché à mettre à jour. La version que le jeu se donne est maintenant lue, et elle l'emporte quand c'est celle du thread
- Plus d'erreur de connexion après un scan local fait hors ligne
- **Size On Disk** et les dates étaient celles de l'exe seul quand le dossier porte un autre nom que le jeu

## 11.2.1.7

### Ajouté :
- Une mise à jour publiée pendant que F95Checker est ouvert est maintenant proposée sans le fermer : vérification au démarrage, puis toutes les 30 minutes, y compris dans la zone de notification (jusqu'ici : seulement après un Refresh, au plus toutes les 6 heures). Si tu réponds No, la même version n'est plus proposée avant le prochain démarrage. Aucun message si tu es hors ligne
- Bouton **Check for updates** (clic sur le numéro de version, en bas à droite) et dans le menu de la zone de notification
- Page de la release : le lien VirusTotal du zip Windows se remplit tout seul

### Corrigé :
- Une version collée au nom du dossier (Game0.3.5-pc) était lue par le milieu (3.5) : la copie locale paraissait plus récente qu'elle ne l'est, et ses mises à jour étaient masquées

## 11.2.1.6

### Corrigé :
- **Installed On** était faux pour les jeux Ren'Py dont les fichiers moteur sont partagés (Library tools > Engine) : les fichiers partagés portent les dates de la copie d'un autre jeu, et le scan croyait ces jeux tout juste réinstallés. Les fichiers partagés sont maintenant ignorés
- À cause de cette date, un jeu sans version dans le nom de son dossier pouvait être coché **Installed** avec la dernière version alors que la copie sur le disque était plus ancienne
- Réparé tout seul au prochain scan (automatique ou manuel) : la vraie date revient, et un jeu coché par erreur affiche de nouveau sa mise à jour. Ce que tu as coché toi-même n'est jamais modifié
- Engine > Separate : les fichiers redevenus des copies séparées ne changent plus la date d'installation

## 11.2.1.5

### Corrigé :
- **Gallery** : les images remplissent maintenant la fenêtre (la grille restait bloquée à 2 colonnes et la « grande vue » à environ 480 px, quelle que soit la taille de l'écran), et le bouton Ok reste visible
- **Gallery** : les miniatures cessaient définitivement de se charger, et le diaporama se figeait, si la souris ne bougeait pas pendant 3 secondes
- **Gallery** : une vidéo sans miniature affiche son nom de fichier ; le ffmpeg indiqué dans le panneau Toy est aussi utilisé
- **Saves** : jusqu'à 5 saves par ligne, les épinglées et le bouton Ok restent visibles
- « Reading... » restait affiché jusqu'au prochain mouvement de souris, dans toutes les fenêtres qui lisent d'abord quelque chose (What's new, Saves, Gallery, fiche de triche...)
- Onglet Status : le nombre de saves oubliait celles présentes dans un seul des deux dossiers de Ren'Py

## 11.2.1.4

### Ajouté :
- **What's new & progress** (Ren'Py, clic droit) : la part de l'histoire que tu as lue, d'après l'enregistrement par Ren'Py des répliques vues (rien n'est exécuté), y compris si tu joues dans une autre langue ou si le développeur a recompilé son jeu ; ce que la dernière mise à jour a ajouté (répliques, mots, temps de lecture, scènes, où ça commence) et la save d'où reprendre. L'Import Update l'affiche à la fin. En jeu, une notice à la première nouvelle réplique (Settings > New content notice)
- **Walkthrough** pour chaque jeu Ren'Py avec les cheats activés : ce que change chaque choix (points, drapeaux, route), lu dans les scripts du jeu. Passif (après le choix, par défaut) ou Indices (à côté de chaque choix), Settings > Walkthrough. Marche aussi dans les jeux traduits (choix repérés par leur position). Retiré avec les cheats
- **Saves...** (Ren'Py, clic droit) : chaque save des deux endroits où Ren'Py les range, avec son image, son nom, sa date, la version du jeu, le temps de jeu et sa position dans l'histoire (label, fichier, ligne). Épingler (copie gardée par F95Checker, restaurée en un clic ; la save remplacée est épinglée d'abord), récupérer les saves d'un dossier d'une ancienne version, tout exporter en zip, supprimer (corbeille)
- **Gallery...** (Ren'Py, clic droit) : les scènes, images et vidéos du jeu hors du jeu, archives .rpa comprises (tailles lues dans l'en-tête des fichiers : les grosses archives sont listées en quelques secondes). Scènes / toutes les images / vidéos / favoris, grande vue avec ← / →, diaporama, vidéos dans ton lecteur. Masquée quand l'écran sage est actif
- Onglet Status : lignes Story (progression), Walkthrough, Saves et Gallery
- Le premier scan local après cette mise à jour lit une fois les scripts de chaque jeu Ren'Py (une à deux secondes par jeu) ; les suivants sautent les jeux qui n'ont pas changé. Les archives chiffrées ou maison ne sont pas lisibles : ces jeux n'ont ni progression ni walkthrough

### Corrigé :
- Fiche de triche : un script compilé contenant un certain type d'objet pouvait interrompre la lecture des variables d'un jeu
- Les archives .rpa réemballées par certains outils tiers étaient ignorées (fiche de triche, scripts jouet, HD & 60 fps, images 3D)

## 11.2.1.3

### Ajouté :
- **The Handy en WiFi** (API Handy REST v3, sans Intiface ni Bluetooth) : saisis la clé de connexion du Handy dans le panneau Toy, puis Connect
  - Synchro des animations Ren'Py : le script de chaque animation est envoyé au Handy, qui le joue en boucle tout seul, calé sur l'horloge du serveur Handy ; F95Checker le recale toutes les 5 s, ou tout de suite quand le jeu saute
  - Sans script (vibrations de manette, son, test du panneau) : le Handy fait le va-et-vient tout seul, l'intensité règle la vitesse et l'amplitude
  - Les plafonds du panneau s'appliquent : position basse / haute, vitesse max, démarrage doux, arrêt d'urgence (Pause / Ctrl+Alt+Fin) ; un Handy aussi vu par Intiface en Bluetooth est laissé de côté pendant ce temps
  - Il faut un identifiant d'application (Application ID) pour l'API Handy (gratuit, portail développeur Handy), demandé une fois dans le panneau

## 11.2.1.2

### Ajouté :
- Verrou par code : option **Lock at startup** (Library tools > Settings, activée par défaut). Désactivée : le code n'est demandé qu'après inactivité, à la réduction (option) ou avec le bouton Lock
- **Skip this game** (passer le jeu) pendant les traitements de tous les jeux : HD & 60 fps (Start all) et images 3D & living pictures (tous les jeux). Le jeu en cours s'arrête tout de suite (ce qui est fait est gardé), le suivant démarre ; le prochain Start all reprend ce jeu. Les jeux passés sont listés à la fin

### Corrigé :
- Le texte de la page de release est écrit même si un des builds échoue (ex. pas de Mac arm64 disponible chez GitHub)
- HD & 60 fps : Cancel n'agissait qu'après le fichier en cours (plusieurs minutes pour une longue vidéo) : Real-ESRGAN / RIFE / ffmpeg sont maintenant arrêtés immédiatement
- Images 3D : une génération interrompue (Cancel, fermeture de F95Checker, plantage) refaisait toutes les cartes de profondeur au lancement suivant au lieu des seules manquantes. Les cartes de la version actuelle déjà faites sont gardées ; seules les anciennes sont refaites
- Les réglages (`local_scan_prefs.json`, code PIN compris), le cache du scan local et le journal de jeu sont enregistrés via un fichier temporaire : un plantage, une coupure de courant ou un disque plein ne peuvent plus laisser un fichier à moitié écrit, qui remettait tous les réglages à zéro au lancement suivant. Un fichier illisible est gardé en `.broken` au lieu d'être remplacé par des réglages vides
- Désinstaller un mod après un Import Update du jeu : les fichiers remplacés par la mise à jour étaient supprimés et les fichiers de l'ancienne version remis par-dessus. Les fichiers modifiés depuis l'installation du mod sont maintenant laissés tels quels (les `.rpyc` que Ren'Py recompile depuis les scripts du mod sont toujours supprimés)
- Install mod : choisir le dossier du jeu lui-même (ou un dossier qui le contient, ou son propre dossier `game`) déplaçait les fichiers du jeu dans la sauvegarde du mod. C'est maintenant refusé, rien n'est modifié

## 11.2.1.1

**F95Checker Enhanced 1**, basé sur F95Checker 11.2.1 de WillyJL. Tout ce qui suit est nouveau par rapport à la 11.2.1 officielle.
Tes données F95Checker (`%APPDATA%\f95checker`) sont utilisées telles quelles : aucune nouvelle colonne en base, revenir à la version officielle ne fait rien perdre.

### Installation :
- Le zip Windows contient tous les outils des nouvelles fonctions (Real-ESRGAN, RIFE, ffmpeg, Depth Anything V2 Small, ONNX Runtime DirectML) : décompresser, lancer, rien d'autre à installer
- Les mises à jour depuis l'appli viennent des versions de F95Checker Enhanced

### Scan de la bibliothèque locale (après chaque Refresh complet) :
- Exe trouvés tout seuls : gardés s'ils sont valides, relocalisés si tu as déplacé ou renommé un dossier, trouvés par nom ou par sigle (`HoS` = House of Shinobi) ; meilleur exe choisi (64 bits, pas de crash handler ni d'installeur, Unity et Godot reconnus)
- Un dossier plus récent du même jeu sur tes disques : l'exe bascule dessus
- **Installed** coché / décoché tout seul d'après la version dans le nom des dossiers, ou les dates des fichiers
- Nouvelles colonnes : **Installed On** (arrivée des fichiers de ta version sur le disque, sauvegardes et logs ignorés), **Size On Disk**, **Engine (detected)**, **Cheats**, **Toy**
- **Last Launched** lu dans les sauvegardes et les logs (Ren'Py, RPG Maker, Unity, Unreal) : marche aussi pour les jeux lancés depuis l'Explorateur
- **Delete old versions** : anciens dossiers et copies en double d'un jeu, à la corbeille ou définitivement, sauvegardes copiées avant
- Mods Ren'Py et sauvegardes RPG Maker reportés vers la nouvelle version ; mods plus anciens que la mise à jour signalés (désactiver / garder / chercher une mise à jour)
- Dossiers de bibliothèque déduits de tes exe, sous-dossiers de catégorie gérés ; clic droit > **Scan Local Copy**

### Mises à jour :
- Fenêtre **Updates to do** : les plus récemment joués d'abord, mention FINAL VERSION, changelog depuis ta version, alerte de place disque, Ignore, Download (page de l'hébergeur dans ton navigateur, ou JDownloader), Import
- **Import Update** (.zip / .7z / .rar) : aperçu, extraction sur le même disque, vérification que le jeu n'est pas lancé, sauvegardes copiées, dossier renommé à la nouvelle version, Installed coché, anciens fichiers moteur Ren'Py mis de côté
- **Surveillance des téléchargements** : une archive terminée qui ressemble à un de tes jeux propose **Import into <jeu>**
- Revue des **jeux finis** : marquer fini, désinstaller en option (sauvegardes copiées)

### Bibliothèque :
- Diaporama des captures du thread au survol, étagère **To play** avec badges UPDATE / NEW, bandeau **Continue**, couleurs des jeux
- **Bannières plus nettes** (Real-ESRGAN, originales jamais modifiées), **What to play tonight?**, **Statistiques** (temps de jeu par semaine, développeurs, tags, moteurs, place par disque)
- Barre latérale **Library tools** et fenêtre de réglages

### Outils Ren'Py :
- Console (Maj+O) et menu développeur dans chaque jeu Ren'Py par défaut, désactivables par jeu
- **Fiche de triche** : les variables du jeu lues dans les .rpy / .rpyc / .rpa (rien n'est exécuté), classées (argent, relations, stats, objets, drapeaux), copie de la ligne, recherche par valeur
- **Menu de triche en jeu (Maj+C)** : boutons -10 / -1 / +1 / +10 / MAX et interrupteurs, réécrit après chaque mise à jour
- **Galerie et replays débloqués** (réversible), **retour arrière et avance rapide toujours permis**, préférences communes (passer le texte non lu, avance auto, volumes, mode fenêtre) appliquées une fois par jeu
- **What went wrong?** après un plantage : l'erreur expliquée, le fichier en cause et une correction en un clic quand il y en a une (fichiers moteur mélangés, mod cassé, script en double / « appeared twice », fichiers manquants…)
- **Installer un mod** (archive ou dossier) et le **désinstaller** ensuite ; liens **Mods & extras** des threads ; **Recommandations** d'après tes notes et ton temps de jeu
- **HD & 60 fps** : images HD pour les jeux Ren'Py 8.4+ faits pour moins que ton écran (1080p / 1440p / 2160p), animations x2 images par seconde par RIFE (même durée, synchro du jouet inchangée), annulation par jeu, **Start all** pour la bibliothèque (s'arrête à 15 Go libres par disque)
- **3D & images vivantes** (Ren'Py 8.1+) : cartes de profondeur calculées une fois par la carte graphique, **Maj+P** en jeu : images vivantes (douces, suivent la souris, le sujet reste immobile) / 3D côte à côte pour la VR (Half SBS) / off ; animations comprises
- **Moteur Ren'Py partagé** : fichiers moteur identiques stockés une fois par disque (liens physiques NTFS), annulable
- Onglet **Status** dans la fiche du jeu : tout ce qui a été ajouté ou trouvé pour le jeu, avec son bouton

### Jouet connecté (Intiface Central) :
- Synchro des animations Ren'Py : scripts générés à partir des animations elles-mêmes (analyse du mouvement, format funscript, boucles respectées), tous les jeux sur plusieurs cœurs
- Vibrations de manette (Game Haptics Router), mode piloté par le son, jeux avec support jouet intégré détectés
- Va-et-vient (The Handy, Keon…) qui suivent les positions du script ; motifs avec éditeur ; les .funscript téléchargés passent toujours en priorité
- Sécurité : arrêt d'urgence (Pause / Ctrl+Alt+Fin / STOP TOY), démarrage doux, plafonds, durée maximale, pause quand le jeu n'est pas au premier plan, arrêt à la fermeture

### Disques et ménage :
- **Compression** (LZX de Windows) avec gain estimé, annulable
- **Rééquilibrage des disques** : les jeux joués il y a le plus longtemps déplacés vers le disque le plus vide, copie vérifiée avant de supprimer l'ancien dossier
- **Clean up** (archives déjà installées, caches Ren'Py, restes), **Tidy up** (dossiers de catégorie appris de ton rangement)

### Discrétion :
- **Touche de discrétion** (Ctrl+Alt+H) : arrête le jouet, réduit les jeux et F95Checker, coupe le son
- **Écran sage** (Ctrl+Alt+B) : bannières, noms, tags et captures masqués dans l'interface
- **Verrou par code** (démarrage, inactivité, réduction), titre de fenêtre neutre, option sans aperçu / sans capture

### Affichage :
- **Profil d'affichage** par jeu : Lossless Scaling (agrandissement ou génération d'images), ReShade activé / désactivé au lancement
- Kit DLSS 5 (avancé, uniquement ton propre kit, non fourni) : installer / retirer par jeu, désactivé par défaut
