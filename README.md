# CrAcK75.github.io

Il sito <https://crack75.github.io>, pubblicato da GitHub Pages dal ramo `main`. Contiene la home, la presentazione di XPlayer e i due repository da cui Kodi installa e aggiorna l'add-on.

## Struttura

| Percorso | Contenuto | Chi lo scrive |
|---|---|---|
| `index.html` | home del sito | a mano |
| `addon/` | presentazione di XPlayer (`xplayer.html`), le sue immagini (`images/`) e il modello delle pagine dei due repository (`index.template`) | a mano |
| `repo/` | canale stabile | pacchetti e `addons.xml`: lo strumento di pubblicazione di XPlayer; `index.html` e `xplayer.html`: la Action |
| `repo_dev/` | canale beta | pacchetti e `addons.xml`: lo strumento di pubblicazione di XPlayer; `index.html`: la Action |
| `tools/render_indexes.py` | crea le pagine dei due repository dal modello (Python 3.8 o successivo, nessun pacchetto da installare) | a mano |
| `tests/` | test dello script e della presentazione | a mano |

## Presentazione di XPlayer

`addon/xplayer.html` è una sola per i due canali e si aggiorna quando cambia una funzione che mostra. `xplayer-icon.png` e `xplayer-screen1.png`, `2` e `3` sono copie delle immagini in `src/resources/images` di `plugin.video.xplayer`; tutte le schermate mostrano solo dati inventati. Per un nuovo add-on si aggiungono la sua pagina in `addon/` e la sua voce nel menu di `index.template`.

`repo/xplayer.html`, il vecchio indirizzo, porta alla pagina nuova (`MOVED_PAGES` in `tools/render_indexes.py`).

## Pagine dei repository

`repo/index.html`, `repo_dev/index.html` e `repo/xplayer.html` **non si modificano a mano**. La Action **Render the index pages** (`.github/workflows/render-indexes.yml`) le scrive, ne fa il commit su `main` e chiede a GitHub Pages di pubblicarle. Parte:

- al push su `main` di `addon/`, dello script o dell'`addons.xml` di un canale;
- a mano, da *Actions > Render the index pages > Run workflow*. In questo caso chiede sempre la pubblicazione, anche se le pagine non sono cambiate.

I dati vengono dall'`addons.xml` di ogni canale, nell'ultimo commit. Se manca, o manca lo zip che indica, la Action si ferma e le pagine restano quelle di prima.

| Segnaposto | Valore | Esempio |
|---|---|---|
| `@REPOSITORY_ZIP@` | zip del repository del canale (obbligatorio) | `repository.crack75.dev-1.0.0.zip` |
| `@REPOSITORY_NAME@` | nome del repository in Kodi | `CrAcK75 Repository (beta)` |
| `@CHANNEL@` | cartella del canale | `repo_dev` |

Le parti del modello fra `<!-- only X -->` e `<!-- end X -->` restano solo quando vale la condizione: `repo` e `repo_dev` per il canale, `published` e `unpublished` se il canale ha XPlayer oppure no.

Kodi legge le due index come elenco di file. I link allo zip, ad `addons.xml` e ad `addons.xml.md5` devono restare in una riga di tabella, con il solo attributo `href`, relativo e uguale al testo: dopo aver aperto la pagina, Kodi considera inesistenti i file che non vi trova. Nei commenti non si scrive mai un tag di link: Kodi legge anche quelli.

### Anteprima e test

```powershell
py tools\render_indexes.py --preview
```

Il comando crea la cartella `preview/`, ignorata da git: si apre `preview\repo_dev\index.html`. Usa il modello presente sul PC, anche senza commit, e i dati dell'ultimo commit.

```powershell
py -m unittest discover -s tests
```

## Due copie locali

| Copia | Uso | `repo/` e `repo_dev/` |
|---|---|---|
| `CrAcK75.github.io` | modificare il sito | escluse con lo sparse checkout |
| `CrAcK75.github.io.publish` | solo pubblicare XPlayer, con Plugin Publisher | presenti: lo strumento legge i file già pubblicati |

La copia per pubblicare si crea una volta sola, accanto a questa:

```powershell
git clone https://github.com/CrAcK75/CrAcK75.github.io ..\CrAcK75.github.io.publish
```

Lo sparse checkout si attiva in questa copia, in PowerShell: Git Bash altera i percorsi e non esclude nulla. `git sparse-checkout disable` riporta le due cartelle.

```powershell
git sparse-checkout set --no-cone '/*' '!/repo/' '!/repo_dev/'
```

**Prima di ogni pubblicazione** va eseguito `git pull` nella copia per pubblicare: la Action e le modifiche al sito aggiungono commit che lì mancano. Dopo la pubblicazione, commit e push si fanno da quella copia.
