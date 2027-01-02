## 11.2.1.15

### Added:
- **Change a number** (right click, for games that are not made with Ren'Py: Unity, Unreal, RPG Maker, Godot...): money, points, energy. While the game runs, type the number on the screen, make it change in the game, type the new one: F95Checker finds where the game keeps it. Then type the one you want
  - *Keep it* writes it again all the time, until the game closes: energy or time that never goes down
  - *Put the old number back*, *One search back* after a typing mistake
  - None of the files of the game is changed. Windows and Linux
- The Cheats column, the Status tab and *Keys in this game* point to it for these games

## 11.2.1.14

### Fixed:
- **Import Update, Ren'Py games**: when the developer moves a script to another folder, the script of the older version stayed next to the new one. The game read both, and could stop at start. The same goes for translations that translate a text again. These old scripts are now set aside in `_f95checker_old_scripts` in the game folder (nothing is deleted), and the summary says how many. Mods, added translations and patches are not touched
- **What went wrong?**:
  - When Ren'Py fails a second time while it shows an error, the first error is now displayed: the real one
  - Scripts of an older version left in the folder are found, for updates extracted by hand too, with a button to set them aside
  - A save of another version is recognized: the game itself works, and the window says so

## 11.2.1.13

### Added:
- **Video shop, drawn again**: a polished floor that reflects the shelves, soft shadows, neon that glows, boxes with real edges and sharper covers, a street that follows the clock of your PC (day, evening, night, sometimes rain). The drawing is chosen by the speed of your graphics card, and can be forced (cog, top right): automatic, full or light
- **Arcade corner** by the entrance: three machines that really play, about your library (bricks made of your covers, a tape eater, and your backlog coming down on you). Best scores are kept. Nobody in front: they play by themselves
- **Crane machine**: the boxes inside are games of yours. Catch one, and it lands in your hand
- **Television**: take a box, then *Watch the tape*: the animations of that game on the big screen, as an old tape (its pictures when it has no animation)
- A cat lives there. Click it
- Ticker above the counter, employee of the month (the game you played the most), and a box that flies to your hand and back to its place
- The cog also stops the life of the shop when you do nothing. It only moves when the window is in front
- **Keys in this game** (right click on a game): which keys F95Checker added to it, and what they do

### Fixed:
- Games that are not made with Ren'Py (Unity, Unreal, RPG Maker...) cannot have the cheat menu, the console, hands-free reading, film mode, picture styles or the 3D window. Nothing said so: the Cheats column, the back of the box and the right click menu now do
- Generated scripts: those left in a game by the folder mix-up fixed in 11.2.1.12 are removed at the next generation, so the number of scripts shown is right. Yours, and those of older versions, are not touched

## 11.2.1.12

### Fixed:
- **Important: games sorted as `Game name\v0.7`** (a folder per game, a folder per version inside). The local scan took every one of those version folders for a version of all the others: games could end up with the executable of another game, and **Delete old versions could offer to delete other games**. Please update before using that button. Games sent to the wrong folder go back to theirs by themselves at the next scan (the Refresh! button), with their install dates
- Delete old versions: a folder that has the name of another game of your library is refused, whatever the list says
- Updates installed as `Game name\v0.8` are now recognized as newer versions of `Game-0.7-pc`, wherever they are
- **Generated scripts that failed**:
  - drive full: the generation waits and goes on as soon as there is some room, instead of losing the scripts
  - some .ogv animations could not be read
  - empty files, sound-only files and the `._` files that Macs leave behind are no longer taken for animations, nor tried again each time. HD & 60 fps, 3D & living pictures and the gallery leave out the `._` files too
  - the reason of a failure is now shown (mouse over the progress line)
- The scripts that F95Checker adds to Ren'Py games are written whole or not at all: a full drive can no longer leave half a file, which kept the game from starting

## 11.2.1.11

### Added:
- **Video shop** of the 90s: one more way to see your library, next to list / grid / kanban (camera button at the bottom left). Walk among your games, in boxes on shelves by genre, the updates on the counter, the last ones played by the entrance. Take a box, turn it over, play. It follows the tabs, filters, sorting and search. The other views are exactly as before
- **Film mode** in Ren'Py games: **Shift+F**, pick the character of the lead (kind, bold, chaotic), and watch: the game makes the choices itself, from what they change in its script, with a little chance. Never quite the same film twice. The choice is written on screen before it is made, a click on another one wins. No automatic save meanwhile, and you can go back to where the film started
- **Picture styles** in Ren'Py games: **Shift+S** goes through Cinema, VHS, Comic book, Neon, Film noir and normal, live. Only the picture changes, the text stays sharp. Ren'Py 7.4 or newer
- **3D window**: **Shift+W** in Ren'Py games, and the picture follows your head, seen by the webcam, as if the screen was a window. Best with the depth maps of 3D & living pictures, a simple relief without. The webcam is on only while you use it, its pictures stay in memory. Ren'Py 7.4 or newer, F95Checker open
- All four can be turned off in Library tools > Settings > Ren'Py preferences (the shop has its button). Added to your games at the next scan, or at once with Apply to all Ren'Py games now
- **Generate all**: the scripts already there and kept are counted, and the speed shown is the one of the last 2 minutes

## 11.2.1.10

### Added:
- **Hands-free reading** in every Ren'Py game: **Shift+H** in the game, and the text goes on by itself. Each line stays the time needed to read it (length, punctuation, slow text, voice). It stops at choices, and waits for menus, popups and when the game is not in front. Shift+Up / Shift+Down change the speed, a click goes to the next line at once. Also in games without an Auto button. The game's saves and preferences are not touched
- With a toy: while it moves with the animation on screen, each line stays at least 10 seconds (0 to 60)
- Library tools > Settings > Ren'Py preferences: reading speed, seconds per line with the toy, wait when the game is not in front. Added to your games at the next scan, or at once with Apply to all Ren'Py games now
- **Generated scripts**, faster: one waiting line for all the games (no core waits for the end of a game any more), animations read without their smoothing filter (useless to follow a movement), and NVIDIA cards also reduce the pictures themselves. The speed and the time left are shown

## 11.2.1.9

### Added:
- **Generated scripts**, faster: every core of the processor is used, and the graphics card decodes animations too (tested first in its own process, and used only if it gives the same pictures as the processor). Generate all starts with the games you played last. Toy panel > Connection & safety: a box turns the graphics card off
- **60 fps** (RIFE), faster: the graphics card no longer waits. While it works on a video, the next ones are prepared and the previous one is encoded, 4 times faster at the same quality
- **HD pictures**, faster: Real-ESRGAN is started once for 24 pictures instead of once per picture
- **3D & living pictures**, faster: several pictures are prepared and written at once
- The time left is shown for the scripts, and is now right for HD & 60 fps

### Fixed:
- **Generated scripts had the wrong length** for most animations that are not at 20 fps: up to 1.8 times too long at 60 fps, twice too short at 10 fps. The toy drifted away from the picture. Every generated script is made again: click Generate all once, or let them be made again one by one while you play. Your own scripts are never touched
- F95Checker closed during HD & 60 fps: a half-made video could stay in the game's folder

## 11.2.1.8

### Added:
- **The Handy** lost during a game (WiFi) is looked for again by itself every 5 seconds, and starts softly when it is back
- Games with built-in support for Lovense toys only: with The Handy or another stroker, Auto now uses F95Checker's own sync (until now the stroker never moved). The mode you choose by hand is kept

### Fixed:
- **The Handy over WiFi**: a stop (emergency stop included) lost on the network, or sent while the service asked to wait, was never sent again and the Handy went on by itself. It is now sent again until the Handy confirms it, for one minute at most, also when you quit F95Checker
- **Session limit**: a Ren'Py game started the toy again half a second later
- **Generated scripts**: real strokes were lost around a small hesitation of the movement (about 1 rhythmic animation in 8, sometimes the whole script). Generate missing scripts also makes those again; while you play, they are made again one by one. Your own scripts are never touched
- An animation that cannot be read was looked for again without end while it was on screen
- Unity / Unreal games: Auto no longer picks Game Haptics Router for The Handy and other strokers, which it does not support: audio mode instead
- **Installed**: a Ren'Py game updated in place, in a folder that keeps the name of an older version, was shown as to be updated. The version the game gives itself is now read, and it wins when it is the one of the thread
- No more connection error after a local scan made offline
- **Size On Disk** and the dates were those of the exe alone when the game's folder has another name than the game

## 11.2.1.7

### Added:
- An update published while F95Checker is open is now offered without closing it: checked at startup, then every 30 minutes, in the tray too (until now: only after a Refresh, at most every 6 hours). If you answer No, the same version is not offered again until the next start. No message when you are offline
- **Check for updates** button (click on the version number, bottom right) and in the tray menu
- Release page: the VirusTotal link of the Windows zip is filled in by itself

### Fixed:
- A version stuck to the name of the folder (Game0.3.5-pc) was read from its middle (3.5): the local copy looked newer than it is, and its updates were hidden

## 11.2.1.6

### Fixed:
- **Installed On** was wrong for the Ren'Py games whose engine files are shared (Library tools > Engine): the shared files carry the dates of another game's copy, so the scan believed these games had just been installed again. Shared files are now ignored
- Because of that date, a game without a version in its folder name could be ticked **Installed** with the latest version while the copy on disk was older
- Repaired by itself at the next scan (automatic or manual): the real date comes back, and a game ticked by mistake shows its update again. What you ticked by hand is never changed
- Engine > Separate: the files that become separate copies again no longer change the install date

## 11.2.1.5

### Fixed:
- **Gallery**: the pictures now fill the window (the grid was stuck at 2 columns and the "big view" at about 480 px, whatever the size of the screen), and the Ok button stays in sight
- **Gallery**: thumbnails stopped loading for good, and the slideshow froze, when the mouse did not move for 3 seconds
- **Gallery**: a video without a thumbnail shows its file name; the ffmpeg set in the Toy panel is used too
- **Saves**: up to 5 saves per row, the pinned ones and the Ok button stay in sight
- "Reading..." stayed on screen until the mouse moved, in every window that reads something first (What's new, Saves, Gallery, Cheat sheet...)
- Status tab: the number of saves missed those found in only one of Ren'Py's two folders

## 11.2.1.4

### Added:
- **What's new & progress** (Ren'Py, right click): how much of the story you have read, read from Ren'Py's own record of the lines you have seen (nothing run), also when you play in another language or when the developer rebuilt the game; what the last update added (new lines, words, reading time, scenes, where it starts) and the save to resume from. Import Update shows it at the end. In the game, a notice at the first new line (Settings > New content notice)
- **Walkthrough** for every Ren'Py game with cheats on: what each choice changes (points, flags, route), read from the game's scripts. Passive (after the choice, default) or Hints (next to each choice), Settings > Walkthrough. Works in translated games (choices found by position). Removed with the cheats
- **Saves...** (Ren'Py, right click): every save from both places Ren'Py keeps them, with its picture, name, date, game version, play time and where it is in the story (label, file, line). Pin (a copy kept by F95Checker, restored in one click; the save it replaces is pinned first), bring the saves of an older version folder, export all to a zip, delete (recycle bin)
- **Gallery...** (Ren'Py, right click): the scenes, pictures and videos of the game outside the game, .rpa archives included (sizes read from the file headers: big archives listed in seconds). Scenes / all pictures / videos / favourites, big view with ← / →, slideshow, videos in your player. Hidden while the Safe screen is on
- Status tab: Story (progress), Walkthrough, Saves and Gallery rows
- The first local scan after this update reads the scripts of every Ren'Py game once (a second or two per game); the next scans skip the games that did not change. Encrypted or custom archives cannot be read: these games have no progress and no walkthrough

### Fixed:
- Cheat sheet: a compiled script holding a certain kind of object (seen in saves) could stop the reading of a game's variables
- .rpa archives packed again by some third-party tools were ignored (cheat sheet, toy scripts, HD & 60 fps, 3D pictures)

## 11.2.1.3

### Added:
- **The Handy over WiFi** (Handy REST API v3, no Intiface or Bluetooth needed): enter the Handy's connection key in the Toy panel, then Connect
  - Ren'Py animation sync: each animation's script is sent to the Handy, which plays it in a loop by itself, locked to the Handy server clock; F95Checker puts it back in step every 5 s, or at once when the game jumps
  - Without a script (gamepad rumble, audio, panel test): the Handy strokes by itself, the level sets speed and depth
  - The toy panel caps apply: lowest / highest position, max speed, soft start, emergency stop (Pause / Ctrl+Alt+End); a Handy also seen by Intiface over Bluetooth is left alone meanwhile
  - Needs an Application ID for the Handy API (free, Handy developer portal), asked once in the panel

## 11.2.1.2

### Added:
- PIN lock: **Lock at startup** option (Library tools > Settings, on by default). Off: the PIN is only asked after inactivity, when minimised (option) or with the Lock button
- **Skip this game** while every game is worked on: HD & 60 fps (Start all) and 3D pictures & living pictures (every game). The current game stops at once (what is made is kept), the next one starts; the next Start all comes back to it. The skipped games are listed at the end

### Fixed:
- Release page text written even when one of the builds fails (e.g. no macOS arm64 runner available)
- HD & 60 fps: Cancel stopped only after the current file (several minutes for a long video): Real-ESRGAN / RIFE / ffmpeg are now stopped at once
- 3D pictures: an interrupted run (Cancel, closing F95Checker, a crash) made every depth map again at the next start instead of only the missing ones. Depth maps of the current version you already made are kept; only the older ones are made again
- Settings (`local_scan_prefs.json`, PIN included), the local scan cache and the play log are saved through a temporary file: a crash, a power cut or a full drive can no longer leave a half-written file, which reset every setting at the next start. A file that cannot be read is kept as `.broken` instead of being replaced by empty settings
- Uninstall a mod after an Import Update of the game: the files the update replaced were deleted and the old version's files put back over them. The files changed since the mod was installed are now left as they are (the `.rpyc` Ren'Py recompiles from the mod's scripts are still removed)
- Install mod: choosing the game folder itself (or a folder containing it, or its own `game` folder) moved the game's files into the mod backup. Refused now, nothing is changed

## 11.2.1.1

**F95Checker Enhanced 1**, based on F95Checker 11.2.1 by WillyJL. Everything below is new compared to the official 11.2.1.
Your F95Checker data (`%APPDATA%\f95checker`) is used as it is: no new database column, going back to the official version loses nothing.

### Install:
- The Windows zip ships every tool the new features use (Real-ESRGAN, RIFE, ffmpeg, Depth Anything V2 Small, ONNX Runtime DirectML): unzip, run, nothing else to install
- In-app updates come from the F95Checker Enhanced releases

### Local library scan (runs after every full Refresh):
- Executables found by themselves: kept when valid, relocated when you moved or renamed a folder, found by name or acronym (`HoS` = House of Shinobi); best exe picked (64-bit, no crash handler / installer, Unity and Godot recognised)
- A newer folder of the same game on your drives: the exe switches to it
- **Installed** ticked / unticked by itself from the version in folder names, or from file dates
- New columns: **Installed On** (when your version's files arrived on the disk, saves and logs ignored), **Size On Disk**, **Engine (detected)**, **Cheats**, **Toy**
- **Last Launched** read from saves and logs (Ren'Py, RPG Maker, Unity, Unreal): works for games started from Explorer too
- **Delete old versions**: older folders and duplicate copies of a game, to the recycle bin or for good, saves copied first
- Ren'Py mods and RPG Maker saves carried over to the new version; mods older than the update flagged (Disable / keep / find an update)
- Library folders deduced from your executables, category sub-folders supported; right click > **Scan Local Copy**

### Updates:
- **Updates to do** window: most recently played first, FINAL VERSION mark, changelog since your version, low-space warning, Ignore, Download (host page in your browser, or JDownloader), Import
- **Import Update** (.zip / .7z / .rar): preview, extraction on the same drive, running-game check, saves backup, folder renamed to the new version, Installed ticked, old Ren'Py engine files set aside
- **Downloads watcher**: a finished archive that looks like one of your games pops up with **Import into <game>**
- **Finished games** review: mark finished, optionally uninstall (saves backed up)

### Library:
- Hover slideshow of the thread screenshots, **To play** shelf with UPDATE / NEW badges, **Continue** banner, game colours
- **Sharper banners** (Real-ESRGAN, originals never touched), **What to play tonight?**, **Statistics** (play time per week, developers, tags, engines, space per drive)
- **Library tools** sidebar and settings window

### Ren'Py tools:
- Console (Shift+O) and developer menu in every Ren'Py game by default, off per game
- **Cheat sheet**: the game's variables read from .rpy / .rpyc / .rpa (nothing run), sorted (money, relationships, stats, items, flags), copy line, search by value
- **In-game cheat menu (Shift+C)**: -10 / -1 / +1 / +10 / MAX buttons and switches, rewritten after each update
- **Unlock gallery & replays** (reversible), **always allow rollback and skipping**, shared preferences (skip unread text, auto-forward, volumes, window mode) applied once per game
- **What went wrong?** after a crash: the error explained, the file at fault and a one-click fix when there is one (mixed engine files, broken mod, duplicated script / "appeared twice", missing files...)
- **Install a mod** (archive or folder) and **Uninstall** it later; **Mods & extras** links from the threads; **Recommendations** from your ratings and play time
- **HD & 60 fps**: HD pictures for Ren'Py 8.4+ games made for less than your screen (1080p / 1440p / 2160p), x2 fps animations by RIFE (same length, toy sync unchanged), Undo per game, **Start all** for the library (stops at 15 GB free per drive)
- **3D & living pictures** (Ren'Py 8.1+): depth maps computed once on the graphics card, **Shift+P** in game: living pictures (gentle, mouse-driven, subject stays still) / 3D side by side for VR (Half SBS) / off; animations included
- **Ren'Py engine sharing**: identical engine files stored once per drive (NTFS hard links), Undo
- **Status** tab in the game info: everything added or found for the game, with its button

### Connected toy (Intiface Central):
- Ren'Py animation sync: scripts generated from the animations themselves (motion analysis, funscript format, loops respected), all games on several cores
- Controller rumble (Game Haptics Router), sound-driven mode, games with built-in toy support detected
- Strokers (The Handy, Keon...) follow the script positions; patterns with editor; downloaded .funscript files always win
- Safety: emergency stop (Pause / Ctrl+Alt+End / STOP TOY), soft start, caps, session limit, pause when the game is not in front, stop on quit

### Disks and housekeeping:
- **Compression** (Windows LZX) with estimated gain, Undo
- **Drives balance**: least recently played games moved to the emptier drive, copy verified before the old folder is deleted
- **Clean up** (installed archives, Ren'Py caches, leftovers), **Tidy up** (category folders learnt from how you sort your games)

### Privacy:
- **Discretion key** (Ctrl+Alt+H): stops the toy, minimises the games and F95Checker, mutes the sound
- **Safe screen** (Ctrl+Alt+B): banners, names, tags and screenshots hidden in the interface
- **PIN lock** (startup, idle, minimised), neutral window title, no preview / no capture option

### Display:
- **Display profile** per game: Lossless Scaling (scaling or frame generation), ReShade on / off at launch
- DLSS 5 kit (advanced, your own kit only, not shipped): install / remove per game, off by default

## 11.2.1

### Fixed:
- Fix Windows notifications with PyWinRT 4.0 (#326 by @zerebos)

## 11.2

### Added:
- Preview images in More Info popup (#285 by @Crykon & @WillyJL):
  - Opt-in from Settings > Images > Preview images
  - Downloads on-demand only while the game's More Info popup is open, resuming/interrupting as it's opened/closed
  - Caches to disk, which can take a lot of space, so off by default
- Fullscreen image viewer (by @WillyJL):
  - From More Info popup, click either on cover image or on a preview image
  - Image will stay in fullscreen until your next click
  - Use arrow keys to cycle this game's images
  - Can also press space to toggle the viewer instead of clicking with mouse
  - Scroll to zoom then move mouse to pan
- Parallelized image I/O and decoding (by @WillyJL):
  - Multiple threads can now be allocated for image loading
  - Customizable parameters In Settings > Images for how many threads to use for I/O, decoding and limit to concurrent GIF decoding
  - Means that next images in queue can start being fetched from disk while previous images are still decoding, and multiple of these can happen at once
  - Source images (with Tex compress option disabled) can now load much faster, like they should have to begin with
  - Compressed images (with Tex compress option enabled) can now load even faster, making loading truly unnoticeable, though the tradeoff might not be worth to most users
  - Due to this, Settings > Images > Unload off-screen is now on by default, and existing users who have it off should consider enabling it to save RAM and VRAM
  - The default (4 I/O threads, 3 Decode threads, 2 Decode GIFs) should be fine for most users, but tweaking for your hardware can help (if you go all out you might get stutters)
  - If you want the previous behavior (one image at a time) set all 3 parameters (I/O threads, Decode threads and Decode GIFs) to 1
  - Note that changing these parameters requires restarting the app
- Exe launch wrappers (#289 by @cicklolwut & @WillyJL):
  - Allows setting custom arguments and wrapper commands for launching
  - Support for Wine/Proton on Linux/macOS
- Allow selecting folders as executables (by @WillyJL):
  - Works great together with Exe launch wrappers, so you can:
    - specify all Video/GIF collections to be opened with a custom command for your media player
    - select the folder as executable for each collection
    - clicking Play will open all files in your media player
  - Video and Pinup collections and such, default to seleting a folder when adding an executable
- F95Checker Beta auto-update (by @WillyJL):
  - Enable in Settings > Manage > F95Checker Beta
- Show launch state on the play button (#288 by @cicklolwut)
- Locally tracked playtime duration (#290 by @cicklolwut)
- Label reordering (#291 by @px-pole & WillyJL)
- Donor DDL downloads can now be retried when failed (by @WillyJL)
- Option to archive game when thread isn't found (by @WillyJL)
- Setting to disable Donor DDL extraction, in Settings > Manage > Extract downloads (by @WillyJL)

### Updated:
- Tex Compress transparently in background (by @WillyJL):
  - If Settings > Images > Tex Compress is enabled, images are now compressed in background
  - The uncompressed copy of an image is visible on screen while it is being / waiting to be compressed
  - Other images can be loaded while compression is running
  - Overall substancially improves usability of Tex Compress option
  - Only "downside" is all images will be compressed and in "random" order, instead of only compressing images when they are shown on screen
  - But once enabled and the backlog of existing images are compressed, future image additions/updates in your library will be compressed quicker and unobtrusively
- Animations (Video and GIF) and Comics (CG, Comics, Manga and Pinup) thread types are detected properly now, "Collection" and "SiteRip" prefixes are now ignored (by @WillyJL)
- Notes textbox now resizes with how many lines are in the notes, so it is not the textbox that scrolls but rather the info popup (by @WillyJL)
- Removing labels now asks for confirmation if Settings > Manage > Confirm when removing is enabled (by @WillyJL)
- The label remove button now respects Settings > Manage > Show remove button, there is a new option to remove the label in right click menu over the text field (by @WillyJL)
- Updated dependencies (by @WillyJL):
  - New cx-Freeze version skips unused PyQt6 .dll/.so/.dylib libraries, Windows/Linux install sizes reduced by 70-100MB
  - Possibly better Linux support with GLFW and desktop-notifier updates
- Make most remaining popups closable by clicking outside the popup (by @WillyJL)
- Adding a duplicate game via the bottom add/search bar will show its More Info popup instead of a duplicate warning (by @WillyJL)
- Bulk game import actions will show a summary even if just 1 game was added instead of adding silently (by @WillyJL)

### Fixed:
- Fix window show/hide from other threads and from tray icon (#286 by @cicklolwut & @WillyJL)
- Restrict RPC server CORS to the browser addon and f95zone.to (#287 by @cicklolwut)
- Redraw UI when popups are opened/closed (by @WillyJL)
- Donor DDL downloads can now be aborted correctly when stuck (by @WillyJL)
- Limit image downloads to 2 per second just in case (by @WillyJL)
- Fix image downloads in censorship regimes (by @WillyJL)
- Drastically improved stutters during AVIF image loading, most noticeable with 4K images (by @WillyJL)
- Drastically improved stutters during image compression, most noticeable in (what used to be) catastrophic cases with 5-10MB+ GIFs (by @WillyJL)
- Pending image loads are cancelled if Settings > Images > Unload off-screen is enabled and image is no longer visible, so visible images can load sooner (by @WillyJL)
- Fix missing icon on Wayland (#297 by @phubhunter)
- Handle Cloudflare capcthas as 'F95zone unavailable' warnings (by @WillyJL)
- Fix RPDL token expiry detection (by @WillyJL)
- Add link to RPDL browser register page due to captcha/verification seemingly being required now (by @WillyJL)
- Fix scrollbar not being clickable in multiline text fields (by @WillyJL)
- Cache API errors and missing thread errors are now bunched together at end of refresh and are non-fatal (by @WillyJL)
  - Refresh can complete even if some games have cache API errors
  - Last available cached data is used in those cases
  - The errors are bunched into a single warning popup at end of refresh, summarizing what games had what API errors and explaining that their data might be slightly out of date
  - Missing threads are bunched into their own popup, and you can decide what to do to all of them at once (the usual remove, archive or convert to custom)
- Also use preview images from game thread, fix newline in game title (#298 by @xev-c & @WillyJL)
- Compatibility with F95zone XenForo 2.3 and new Watched Games system (by @WillyJL)

### Removed:
- Collection and SiteRip thread types are gone, these are now detected as the appropriate animation/comic/game type

## 11.1.3

### Fixed:
- Fix launching ELF binaries on Linux (by @WillyJL)
- Fix notification daemon spinning when main process dies (by @WillyJL)
- Fix images with 0ms durations freezing the program (by @WillyJL)

## 11.1.2

### Fixed:
- Don't draw continuously while focused unless necessary (by @WillyJL)
- Fix symbolic links in auto update (by @WillyJL)
- Pick correct macOS update file if on x64 (by @WillyJL)

### Removed:
- Removed "Interface > Render if unfocused" setting:
  - Doesn't make sense anymore
  - Previously it would always draw when focused, and always draw when unfocused if this setting was on
  - Now, both when focused and unfocused, it will draw only if necessary, eg mouse moved, GIF is playing...

### Known Issues:
- The new notification-daemon process on Linux can sometimes get stuck spinning and cause the app to crash

## 11.1.1

### Added:
- Right click option on Refresh button to manually check app updates (by @WillyJL)
- Add Cmd+W shortcut to close window on macOS (#268 by @cantunborn)

### Updated:
- Show download size and speed in Donor DDL progress bar (#271 by @FaceCrap & @WillyJL)

### Fixed:
- Fix updating on Windows when the app closes faster than Powershell starts (by @WillyJL)
- Detect unsupported configurations with app data and app install locations overlapping (by @WillyJL)
- Fix horizontal scrolling in more info popup (by @WillyJL)
- Fix webview blank page on macOS (#269 by @cantunborn)
- Fix bundled compressonator on Linux (by @WillyJL)
- Improve responsiveness when resuming drawing (by @cantunborn)
- Fix tray icon and menu theming on macOS (by @cantunborn & @WillyJL)

### Known Issues:
- The new notification-daemon process on Linux can sometimes get stuck spinning and cause the app to crash

## 11.1

### Added:
- Reviews Tab in More Info Popup (#224 by @WillyJL)
  - Labels moved next to executables
- Image Texture Compression (`(ASTC or BC7) + ZSTD`) option (#212 by @WillyJL):
  - Compresses images for instantaneous load times (after first compression which is slower)
  - Less VRAM usage, and potentially less disk usage, depending on configuration and GPU support
  - Check the hover info in settings section for details on trade-offs
- Unload Images Off-screen option (#212 by @WillyJL):
  - Saves a lot of VRAM usage by unloading images not currently shown
  - Works best together with Tex Compress, so image load times are less noticeable
- Preload Nearby Images option (by @WillyJL):
  - Starts loading images that aren't visible yet but are less than a window width/height scroll away
  - Works best together with Tex Compress, so image load times are completely unnoticeable
- Play GIFs and Play GIFs Unfocused options (#212 by @WillyJL):
  - Saves a lot of VRAM if completely disabled, no GIFs play and only first frame is loaded
  - Saves CPU/GPU usage by redrawing less if disabled when unfocused, but still uses same VRAM
- Tabs can now be reordered by dragging (by @WillyJL)
- macOS arm64 (Apple Silicon) binary builds (#258 by @rakleed)

### Updated:
- New notification system with buttons and better platform support, option to include banner image in update notifs (#220 by @WillyJL)
- Updates popup is now cumulative, new updates get grouped with any previous popups and moved to top (#220 by @WillyJL)
- Executable paths in More Info popup wrap after `/` and `\` characters for easier readability (by @WillyJL)

### Fixed:
- Fix switching view modes with "Table header outside list" disabled (by @WillyJL)
- Fix flashbang while interface is loading (#221 by @sodamouse)
- Fix GUI redraws not pausing when unfocused, hovered and not moving mouse (by @WillyJL)
- Fix missing `libbz2.so` on linux binary bundles (#222 by @WillyJL)
- Apply images more efficiently, eliminate stutters while scrolling, start showing GIFs before all frames are loaded (by @WillyJL)
- Improve images error handling and display (#212 by @WillyJL)
- Tags now sort alphabetically as expected (by @WillyJL)
- UTF-8 encoding is now forced (#230 by @WillyJL)
- Fix adding executables focusing the wrong folder if the game type is in only one of the folders (by @WillyJL)
- Fix marking as executable on Linux/MacOS with RenPy games including a dot in their name (by @WillyJL)
- Fix readability on some framed text with dark text (by @WillyJL)
- RPDL token is regenerated once it expires (by @WillyJL)
- Make Godot a recognizable engine type (#266 by @FaceCrap)
- Fix macOS .app bundle support for game launch (#259 by @cantunborn)
- Popup warning when Max Labels is reached (#231 by @FaceCrap)
- Fix crash when RPC proxy fails (by @WillyJL)
- Only import QtWebEngine when we use it, users can choose to delete QtWebEngine .dll/.so/.dylib if they don't want the integrated browser for login/downloads/browsing (by @WillyJL)
- Add unknown type/tag/status so API updates don't create errors (by @WillyJL)

### Removed:
- Excluded `libEGL.so` on linux binary bundles, fixes "Cannot find EGLConfig, returning null config" (by @WillyJL)

## 11.0.3

### Added:
- Table header visible in all view modes setting, allows changing sorting and shown elements in grid/kanban view(by @Willy-JL)

### Updated:
- DDL can extract 7zip and RAR archives too (by @Willy-JL)
- App icons are now rounded, and MacOS icon has an empty border to fit design guidelines (by @rakleed & @Willy-JL)

### Fixed:
- Added support for AVIF images, supports new F95zone attachment server conversion (by @Willy-JL)
- DDL files are deleted asynchronously now, avoids stutters on slow drives (by @Willy-JL)
- Simplify some error handling, correctly handles connection issues in some edge cases (by @Willy-JL)
- Fix some link icons not being recognized by the extension and missing the library icon (by @Willy-JL)
- Detect system SSL certificates on more Linux distros, include certifi as fallback (by @kalvisbuls & @Willy-JL)

### Known Issues:
- MacOS webview in frozen binaries remains blank, run from source instead

## 11.0.2

### Updated:
- More info popup has constant size, easier to read when cycling games as it no longer shifts based on scroll bar being visible or vertical content length (by @Willy-JL)
- Extension > Add in Background now enabled by default for new users (by @Willy-JL)

### Fixed:
- Fixed sorting corruption bug (#211 by @Willy-JL & @FaceCrap)
- Fixed incorrect tab for first frame that caused images from default tab to load (by @Willy-JL)
- Fixed GIF animation speed (by @Willy-JL)
- Shift+Scroll and Shift+Alt+Scroll when zooming banner images scales correctly with FPS and uses smooth scrolling (by @Willy-JL)
- Save new zoom area and times settings after Shift+Scroll and Shift+Alt+Scroll on banner images (by @Willy-JL)
- Optimize some text drawing by using ImGui wrapping instead of slow `wrap_text()` which is now fully gone (by @Willy-JL)
- Slightly improve some hover tooltips, fixed weighted score missing on hover in grid/kanban view (by @Willy-JL)
- Fix flicker when clicking arrows in more info popup (by @Willy-JL)
- Mitigate ratelimits on DDL file list check (by @Willy-JL)
- Fixed thread not found errors, better handling of F95zone database and DDoS-Guard errors (by @Willy-JL)
- Fix weird wrapping at edge of grid/kanban cells in some edge cases (by @Willy-JL)

### Known Issues:
- MacOS webview in frozen binaries remains blank, run from source instead

## 11.0.1

### Added:
- Insecure SSL option (by @Willy-JL)
- Archive/Unarchive button to more info popup (by @Willy-JL)
- Allow removing personal rating for selected games in context menu (by @Willy-JL)
- Show full note when hovering notes icon (#198 by @FaceCrap)

### Updated:
- Rename "Last Played" to "Last Launched" and add timeline event when manually setting launched date (by @Willy-JL)
- Save URIs and relative exe path correctly in Launched timeline event (by @Willy-JL)
- Add executable fuzzy matches subdirs in Default Exe Dir for game type, developer, name (by @Willy-JL)
- Add executable checks best partial match to account for versions/mods/other things in dir names (#163 by @MayhemSixx)
- Themed integrated browser right click menu (by @Willy-JL)

### Fixed:
- More efficient grid/kanban cell cluster text (#200 by @Willy-JL)
- Fix Windows start with system setting and quotes usage (#156 by @oneshoekid & @Willy-JL)
- Fix Extension mdi-webfont not loading from RPC (#205 by @FaceCrap)
- Fix Extension context menu missing after browser restart (#206 by @TheOnlyRealKat)
- Redraw screen when DDL is extracting to show when complete (by @Willy-JL)
- Improved Developer name sanitization for some characters like `()[]{}\` (by @Willy-JL)
- Catch font texture exceptions, set texture faster (by @Willy-JL)
- Respect scaling for rounded corners (by @Willy-JL)
- Detect new 502 error code format (by @Willy-JL)
- Fix latest updates search issues with dots around spaces (by @Willy-JL)
- Fix RPC private network CORS preflight (by @Willy-JL)
- Make sure GLFW logic happens in main thread (by @Willy-JL)

### Removed:
- Removed obsolete DDOS-GUARD bypass, no longer needed and never really worked

### Known Issues:
- Sorting can be sporadically break/change with some actions, seems to be memory corruption inside (py)imgui, re-launch to fix it or change sorting manually
- MacOS webview in frozen binaries remains blank, run from source instead

## 11.0

### Added:
- Tabs system, more ways to organize your library (by @Willy-JL)
- Tab customization and colored icons in extension (#112 #117 #118 #126 by @r37r05p3C7 & @Willy-JL)
- F95zone Donor DDL integration, download and extract in-app (#190 by @Willy-JL, #192 by @FaceCrap)
- Tag highlighting and extension settings (#115 by @r37r05p3C7)
- Timeline events system, keep track of what happened and when (#138 #152 by @r37r05p3C7)
- Show some game details above RPDL and Donor DDL downloads as reminder (#185 by @FaceCrap & @Willy-JL)
- Number of votes after forum score and weighted score option (#140 by @r37r05p3C7)
- Gracefully handle unrecognized tags (#148 by @r37r05p3C7)
- Support proxy for network calls (#171 by @disaster2395 & @Willy-JL)
- Filters persist between app restarts (#86 by @littleraisins)
- Option to not focus the app when adding games from extension (#116 by @r37r05p3C7)
- Extension icons on all thread links (#90 by @littleraisins, #134 by @r37r05p3C7)
- Notes in extension icons tooltips (#160 by @FaceCrap)
- Extension install instructions in settings sidebar (by @Willy-JL)
- Show last refresh time on refresh button when hovered (#159 by @FaceCrap)
- Downloads dir option for F95zone Donor DDL and RPDL torrent files (by @Willy-JL)
- Skip/force refresh for completed/archived games (#170 by @disaster2395)
- Middle click bottom right text to open F95zone (by @Willy-JL)
- Middle click game name to copy it (by @Willy-JL)
- Middle click open folder to copy exe path (by @Willy-JL)
- Press Ctrl+A to select all currently shown games (by @Willy-JL)
- Show async tasks count in refresh settings (by @Willy-JL)
- Filter by custom game flag (by @Willy-JL)
- Software webview option for integrated browser (by @Willy-JL)
- Style loading from `styles.toml` file (#130 by @r37r05p3C7)

### Updated:
- Refresh process with F95Checker Cache API (#180 #184 #187 #188 by @Willy-JL):
  - Due to strain this tool was causing on F95zone servers they now have many ratelimits which make it unfeasible to continue as before
  - From now on F95Checker will not get game info directly from F95zone, but from a middleman F95Checker Cache API
  - Check the README/OP for more info, but basically:
    - No longer required to login with an F95zone account to use F95Checker, except for:
      - Regular, Masked and Donor DDL downloads
      - Notification checking
      - Importing bookmarked/watched threads
      - Opening webpages if you enabled Browser > Download pages
    - Refreshing is MUCH faster, semantics of "fast/full refresh" changed (check README/OP)
    - Regular download links are not publicly available, thus they now work similarly to masked download links
    - In rare occasions some updates/changes may be slightly slower to be detected and this is out of your control
  - Workers setting renamed to Connections, has different meaning, and max is now 10
  - Bunch of other things tweaked slightly to fit this new paradigm
- Finished/Played checkbox behavior (by @Willy-JL):
  - Renamed from Played to Finished as its semantics changed
  - Now remembers what version you marked as finished
  - Finished checkbox is relative to Installed checkbox:
    - Marking as finished saves the currently installed version as the one you finished
    - If you mark as finished when you don't have the latest version installed, Finished checkbox will be half-set when you mark a new version as installed
  - Basically reflects the previous behavior of Installed checkbox, but now for Finished checkbox too
  - Check README/OP FAQ for more info
- Redesigned grid/kanban cells, more compact data and nicer to look at (by @Willy-JL)
- More efficient image loading, prioritizes newly shown images (by @Willy-JL)
- Option to open RPDL torrents as temporary files (by @Willy-JL)
- Adding game executable auto-navigates to closest named folder in default exe dir (by @Willy-JL, #129 by @r37r05p3C7)
- Quick search now uses latest updates search, more search options and no login required (by @Willy-JL)
- More info popup organized in 2 columns (by @Willy-JL)
- Dates shown in monospace font for consistent spacing (by @Willy-JL)
- Enabled smooth scrolling for integrated browser (by @Willy-JL)
- Default exe dir is OS dependent, useful if you dual-boot (by @Willy-JL)
- Default datestamp format changed to more readable `%b %d, %Y` (by @Willy-JL)
- Notification checking disabled by default to use F95Checker without logging in (by @Willy-JL)
- Animated tray icon during refresh (#114 by @FaceCrap)
- Mark installed after adding executable (#172 by @FaceCrap)
- Clicking masked download links will process the captcha then open in chosen browser (by @Willy-JL)
- Regular download links now grabbed from thread in small integrated browser (#187 by @Willy-JL)
- Integrated browser now supports private mode (by @Willy-JL)
- Custom game flag separate from status, can now set status for custom games (by @Willy-JL)
- Allow setting last updated for custom games (by @Willy-JL)
- Adding a custom game now opens a more info popup for it (by @Willy-JL)
- Open button in file picker as alternative to double click (by @Willy-JL)
- Bumped OS targets and dependencies, Python 3.11 minimum (by @Willy-JL)

### Fixed:
- F95zone ratelimits properly handled (by @Willy-JL)
- Improve detection of many game details and add fallbacks (by @Willy-JL)
- SSL certificates verified, and SSL trusted CA loaded from system store (by @Willy-JL)
- Many memory usage optimizations (by @Willy-JL)
- Fix refresh cancel leaving many background tasks (by @Willy-JL)
- Fetch images with alternative hosts when main domain is blocked (by @Willy-JL)
- Custom images won't reset after threads change images (by @Willy-JL)
- Imgur images caught and marked as blocked as imgur does not allow fetching them (by @Willy-JL)
- Fix image loading issues due to file size and truncated data (#93 by @littleraisins)
- Choose font color with enough contrast for labels, types and tabs (#109 #131 by @r37r05p3C7)
- Notification popup removed if next check finds no more notifs (by @Willy-JL)
- Temporary connection errors ignored while in background mode (by @Willy-JL)
- Fixed issues on Wayland Linux (#182 by @Willy-JL)
- Detect all browsers on Linux according to `XDG_DATA_DIRS` (by @Willy-JL)
- Detect shebang and exe/msi magic numbers to correctly launch games on Linux/MacOS (by @Willy-JL)
- Open HTML files in chosen browser when clicking play (by @Willy-JL)
- Quickly reverse direction when smooth scrolling (#139 by @harikattar)
- Bookmarks import correctly with more than 99 pages (#99 by @initialseed)
- Improve RPDL search query generation with special characters (by @Willy-JL)
- Fix integrated browser extension connection errors (by @Willy-JL)
- Improved error handling for RPDL torrents downtime (by @Willy-JL)
- Fix latest updates extension icons conflicting with forum watched icon (#113 by @FaceCrap)
- Fix visual clipping due to rounding errors in interface scaling (#128 by @r37r05p3C7)
- Fix MacOS PyQt segfault (#87 by @batblue)
- Fix integrated browser on Linux (#96 by @littleraisins)
- Fix integrated browser race condition hanging at 100% CPU usage (by @Willy-JL)
- Fix BG mode refresh/notifs race condition causing runtime warning (by @Willy-JL)
- Fix many old typos or weird wording (#194 by @Willy-JL)
- Fixed running without stdout or stderr (by @Willy-JL)

### Removed:
- MacOS binaries no longer codesigned as Apple broke it and made it pointless
- Main process doesn't re-launch itself to make a `log.txt` anymore, use the Debug binaries in console to get log output
- Parser processes option and multiprocessing logic are gone, as parsing is no longer done clientside

### Known Issues:
- Sorting can sporadically break/change with some actions, seems to be memory corruption inside (py)imgui, re-launch to fix it or change sorting manually
- MacOS webview in frozen binaries remains blank, run from source instead

## 10.2

- FIXED: game name parsing (again)
- FIXED: binaries on macOS

## 10.1.2

- FIXED: `ai-cg` tag missing
- FIXED: prefixes in game names bug (breaking forum change)
- NEW: multi- select games in list with ctrl and shift click
- NEW: customize RPDL.net search prompt
- NEW: count of matching games in kanban column headers
- FIXED: Login window issues on unix-like when running from binaries
- FIXED: building on macos (hopefully for good)
- FIXED: issues with new refresh process
- FIXED: handle more forum errors
- NEW: option to copy links as bbcode (forum format)
- FIXED: more filepicker crashes

## 10.1.1

- NEW: Switched to a new refresh system (thanks Sam) which is more reliable, MUCH  faster, and causes less problems to the forum

WARNING: This means versions are detected differently, I tried to make it auto-adjust but you might encounter some slight annoyances; I suggest you refresh right after you update to the new version

- NEW: Custom games, manually add games from other platforms
- FIXED: Update marker for not installed games
- NEW: Archive games to mute updates
- FIXED: Removed RPDL magnet links (they were removed from the website)
- FIXED: Filepicker permission errors
- NEW: Select custom images for games (if you were using "keep game image" you need to reselect the custom images!)
- NEW: URI as game executable option
- FIXED: Update script console output
- FIXED: RPDL date timestamps

## 10.0

- NEW: download links! open / copy download inks from info popups
- NEW: rpdl.net integration! download tab in info popup has quick access to RPDL
- NEW: integrated browser, replaces default "unselected" browser
- NEW: more compact and friendlier filters
- NEW: recheck button in game info popup
- NEW: improved version and developer text detection
- NEW: improved description and changelog text detection
- NEW: attempt to bypass DDOS-Guard challenges
- FIXED: better login window
- FIXED: MacOS builds not opening
- FIXED: smarter quicksearch popup
- FIXED: problems with daily backups
- FIXED: improved parser process handling
- FIXED: removing executables saves properly
- FIXED: retry count applies to timeout errors
- FIXED: rpc error "address in use" after tool restart
- FIXED: keep refreshing if a thread was not found / deleted, show msgbox instead
- and more performance and stability improvements

## 9.6.2

- FIXED: crash on grid columns = 1

## 9.6.1

- NEW: quick filters (click on types, labels, statuses, tags, updates to add a filter)
- FIXED: all known "UnboundLocal" crashes
- FIXED: bottombar quicksearch error
- FIXED: extension issues on chrome
- FIXED: extension library icons missing on default F95Zone theme
- FIXED: extension library icons clipping on latest updates page
- FIXED: extension library icons are more visible
- FIXED: developer column sortable again
- FIXED: weird kanban view wrapping issues
- NEW: update script shows status messages
- FIXED: added note about user data on update prompt

## 9.6

- NEW: create your custom labels and assign them to games how you want
- NEW: kanban board style view based on your custom labels
- NEW: browser extension shows icons for games inside your library
- NEW: game forum score value (stars / 5), separate from personal rating
- NEW: insert icon selector for most textboxes
- FIXED: some combo boxes show tags and widgets properly

## 9.5.1

- NEW: faster OpenGL, should be a little smoother and use a little less CPU/GPU
- NEW: improved image zoom functionality, should feel more intuitive
- NEW: user customizable timestamp formats
- NEW: smaller bundle size for Linux and MacOS by zipping some Qt6 dependencies
- FIXED: dropping files and folder in filepicker popups
- FIXED: added back thread and link buttons to update popups, along with the info popup button
- FIXED: duplicated popups for updates and notifications
- FIXED: info popup closes after removing game
- FIXED: some self updater bugs

## 9.5

- NEW: better handling of game updates:
  - difference between installed and latest version is clearer
  - "installed" checkbox can have 3 states: on, off and half (installed but new version available)
  - "update available" marker next to game's names
  - check the FAQ for more info
- NEW: games can have multiple executables selected
- FIXED: many login window issues, mainly on macOS
- NEW: interface refreshes only when needed for less cpu/gpu usage
- NEW: updates popup allows to open the game info screens and scroll through them
- NEW: play button shows executable status (selected, not set, invalid/missing)
- NEW: type labels now show in the image corner for grid mode
- FIXED: better detection for developer names
- NEW: option to not check notifications
- NEW: separate timer for BG notifs and game update checks
- NEW: last successful refresh timestamp in settings > refresh
- NEW: clicking the "last played" timestamp changes it to right now
- FIXED: less lag when doing full rechecks
- FIXED: scrolling is synced between list and grid mode
- FIXED: when closing in grid mode, ui settings are not reset
- FIXED: easier to clear the bottombar, by pressing ESC or right click > clear
- NEW: dedicated column for status value, allows sorting by it
- FIXED: crash at start on some debian linux distros (glGetUniformLocation invalid operation)
- NEW: debug mode (F95Checker-Debug.exe) - keeps the console and logs more errors
- FIXED: console screen hanging around on Windows (when not using debug mode)
- FIXED: large amounts of unread alerts (1000+) are handled correctly
- FIXED: clearing cookies actually clears them, also fixes error 400 header too long
- FIXED: Windows "semaphore expired" error, check the refresh settings
- FIXED: database and ui settings should save properly on unexpected exits
- FIXED: "more details" text now uses a monospace font for cleaner error messages
and a bunch more fixes and improvements...

## 9.4

While adjusting some widget IDs the main table configuration got messed up, so you might lose your layout (column order, visibility, sorting and size). No other data will be lost. Sorry for the inconvenience.
- FIXED: weird input box behavior when deleting text
- FIXED: removing filters takes out the correct one
- FIXED: crash when pasting with non-text payloads
- FIXED: split Media type into CG, Collection, Comics, GIF, Manga, Pinup, SiteRip and Video types
- NEW: added a filter box for the file picker widget
- NEW: added loading bar and refresh button to login window
- NEW: toggle to disable RPC
- NEW: added open folder button and middle click functionality to open webpage (copies link)
- FIXED: improvements to database, thread parsing, breaking change detection
- FIXED: uploaded old releases to virustotal

## 9.3.1

- FIXED: crash when removing games in the info pane
- FIXED: updates popup only shows important info
- FIXED: bottom bar filtering improvements
- FIXED: better text inputs, less lag and unlimited text input
- NEW: added paste to right click menu on most text boxes
- NEW: smooth refresh progress bar
and more small fixes

## 9.3

I would like to apologize for the absolute train wreck that 9.2.x was, every single fix introduced another bug, and it was all due to distraction. Even though this release in particular has very little change in it, I feel like its stable enough (only 3 bugs left on my bug tracker are niche errors each experienced by 1 single user) and it is how 9.0 should have been, so I bumped to 9.3 to dissociate it from the disaster that 9.2.x was.

- FIXED: update check error for no apparent reason (reason is im stupid)

## 9.2.3

- WARNING: moved linux data folder from ~/.f95checker to ~/.config/f95checker, your data should be transferred automatically
- FIXED: many issues with interface scaling
- FIXED: better warning for github garbage in update check

## 9.2.2

- FIXED: error on first check for 8.5 or newly added games
- FIXED: auto update now tells you to NOT reopen manually

## 9.2.1

- FIXED: crash with x button on info popups

## 9.2

- NEW: cycle through info popups with arrows
- NEW: middle click on play buttons to open folders
- NEW: themed tray icon menu
- FIXED: auto update system (9.0 and 9.1 are still broken so you might need to update manually to 9.2, but this means that from 9.2 it should be fine going forwards)
- FIXED: window coordinates and sizing weirdness
- FIXED: too many redirects error
- FIXED: subprocesses are now async, interface wont lag while launching games
- FIXED: occasional crash with manual sort inconsistency
- FIXED: some weird browser list behavior

## 9.1

- FIXED: config migration is much more reliable
- FIXED: dead image links are skipped
- FIXED: dead browsers are not considered anymore
- FIXED: rpc port errors now have a more useful popup
- FIXED: uvloop import errors are skipped
- FIXED: cmd window no longer lingers on windows
- FIXED: ssl import errors on linux

## 9.0

Guess what, I rewrote this AGAIN, for the fourth time now!
Everything is new, better and fresh. Here I'll just mention the main differences.

- FIXED: switched from json to a real database system, no more corrupted configs!
- FIXED: you folks on linux should have no more issues with the login window.
- FIXED: prebuilt binaries are now available also for linux and macos.
- NEW: completely new interface!
- NEW: list mode has WAY more columns, and you can choose which ones are shown.
- NEW: you can sort and filter by many more information, also multisort, multifilter and manual sorting.
- NEW: added a comfy grid mode with game images.
- NEW: way more game information is supported, like engines, post types, descriptions, tags and more.
- FIXED: all your installed browsers are detected now, and you can configure a custom one if you want.
- NEW: way more settings and options, and the sidebar has been reorganized to be tidier.
- NEW: new ways to import games, such as F95Zone bookmarks and watched threads, browser bookmarks, multiple links and URL (shortcut) files.
- NEW: browser extension to add games easier! check out the F95Zone thread for more information.
- FIXED: it now remembers what version you had installed when an update comes, so you can still hit play.
- FIXED: you can now mark as played without marking the latest version as installed, for example if the update was just a small hotfix.
- And many more small fixes and improvements!

## 8.5

- NEW: MacOS support (experimental, let me know your experience); thanks @batblue!
- NEW: custom app icons made by yours truly
- NEW: keep old exe path and old image upon update toggles
- NEW: switch to aiofiles, interface might lag a bit less while refreshing
- NEW: use system theme styler option
- FIXED: backup broken config when reading fails
- FIXED: many issues with the tray icon
- FIXED: F95zone error / maintenance detection
- FIXED: crashes with big image popouts
- FIXED: browser detection on linux
- FIXED: rounded corners around refresh button image overlays
- FIXED: tweaked bg mode, now waits instead of refreshing immediately
- FIXED: many issues with the play button, now also allows non executables (like .html)
- FIXED: better console output logger

## 8.3h3

- FIXED: after updating the tool it should now relaunch properly

## 8.3h2

- NEW: checkbox to disable checking of completed games, this will speed up refreshing if you keep completed games in your list. Thanks @GR3ee3N!
- FIXED: .sh launch script for linux
- FIXED: new build routine for windows .exe, should not flag antiviruses as much now hopefully. Thanks @GR3ee3N!

## 8.3h1

- FIXED: The tool's own update checker runs after refreshing, so you see the game updates popup now
- FIXED: The tool's own update prompt now shows the changelog in a bigger textbox, easier to read
- NEW: When checking updates for the tool itself you will see it in the status text (bottom right corner)

## 8.3

- NEW: big image viewer: click on an image inside the changelog screen to open it bigger
- FIXED: login crash when clicking Save / Ok buttons on the login popups
- FIXED: cursor now shows as pointer over interactable elements
- NEW: "debug" option in the config file allows to log errors to file

## 8.2

- NEW: images support
  - Show game image inside refresh button on game hover
  - Show image header in changelog screen
  - Downloading images goes on in the background
- FIXED: smoother progress bar, not as noticeable when refreshing very fast / using the EXE version though
- FIXED: changelog screen more reliable
- FIXED: smaller code improvements

## 8.1

- NEW: filter / search game list by typing in the add box
- NEW: add games by searching for the name in the add box; will take first result from website's quicksearch
- FIXED: alphabetical and first added sortings work now
- FIXED: status badges on alternate rows now have correct background color
- FIXED: pasting an incomplete / bad link will not add the game

## 8.0h1

- FIXED: an issue with enabling 2FA while the tool is open

## 8.0

- Switched to HEAD requests (thanks ploper26!):
  - MUCH faster
  - No more issues with games not being found
  - Support any kind of thread (non game threads wont have accurate versions / changelogs, you'll just get notified when the link changes)
  - Restructured the config file, will auto adapt (7.x compatible saved as "pre8.0.json")
  - Max threads are now 999, default 100, will auto adjust to game count (just leave it at 100 if youre unsure)
- Added 2FA account support
- Added a notes section to the changelog screen
- Persistent cookies + login, tool won't need to login every time, 2FA login should last 30 days
- Added proper window geometry persistency, will remember size and position
- When opening the GUI it will now appear on top even if you clicked something else while it was loading
- Added some placeholder text in a few places to clear some things up
- Changed styling for the tray icon right click menu, now has a gradient and better margins
- More reliable overall
- Many other minor refinements and fixes

## 7.1h2

- NEW: singleton, now only one instance of the tool can run simultaneously, preventing config issues

## 7.1h1

- FIXED: bad import (QtWinExtras) on Linux

## 7.1

- NEW: custom thread count, default is 5 threads, should refresh at same speed as before but smoother, I suggest putting it higher only if you have more than 50 games
- NEW: BG mode aka background mode, hide F95Checker in system tray and have it refresh periodically (every 15 minutes by default)
- NEW: while refreshing in gui mode, the progress bar shows on the app icon
- FIXED: added some exceptions for games not being found
- FIXED: disabled adding and removing games while refreshing
- FIXED: removed winreg import on linux
- FIXED: minor bugfixes

## 7.0

- Completely rewrote the script ANOTHER time, switched from TkInter to PyQt and from requests to aiohttp
- The refresh process is A LOT faster (multithreaded), and much more reliable
- Whole new GUI, a lot more stable and much more beautiful, also featuring a theme editor
- NEW: if some games were updated, you will now get a messagebox telling you
- NEW: play button, you can now launch games straight from the tool
- NEW: played checkboxes, very similar to installed checkboxes, you can guess yourself what they do
- NEW: game statuses, now games will show an icon indicating if they are completed, on hold or abandoned
- NEW: standalone exe, you dont need to install Python anymore
- FIXED: connection errors and F95Zone server issues get handled properly
- FIXED: switched to json config (your previous config will transfer automatically), no more broken configs and angry users
- FIXED: Opera and OperaGX now get detected properly
- FIXED: when opening a webpage you wont see the cmd window anymore
- FIXED: auto updating from now on will be much smoother
- FIXED: the add text box and button are now pinned
