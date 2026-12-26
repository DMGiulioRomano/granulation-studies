# CLAUDE.md — granulation-studies

**Lingua:** rispondi sempre in italiano.

## Stato reale del progetto (leggi prima di toccare qualunque cosa)

L'utente ha curato a mano **solo**: il submodule `engine/`, il proprio
`study.yml`, lo `sweep` e l'`sv export`. È fermo a livello **render**: il suo
ciclo di lavoro attuale è `study.yml → audio → ascolto → modifica study.yml →
rigenera`. Niente oltre.

Tutto il resto — `states.yml`, `composition.yml`, `methodology.md`, e i moduli
`states.py` / `kinship.py` / `walk.py` / `compose.py` / `descriptors.py` /
`curation.py` / `bounds.py` — è stato **generato da un comando Claude e NON è
ancora stato studiato, validato né usato** dall'utente. Trattalo come
scaffolding non vagliato, non come design consolidato: lo schema di `states.yml`
e la semantica della kinship/walk vanno discussi e decisi con l'utente, non dati
per buoni. Conferma di questo: in `make/studies.mk` il target `all-study` è
`sweep render #describe matrix compose render-final` — le fasi describe/matrix/
compose/render-final sono **commentate**, quindi fuori dalla pipeline viva.

Non proporre di "continuare" su quei moduli come se fossero scelte dell'utente.

## Struttura di `studies/`

Il repository **è** lo studio (study01). In futuro diventerà un template da
clonare e rendere agnostico per un nuovo parametro. Le cartelle sotto `studies/`
sono le **scale/varianti** dello stesso studio, più i brani; il diario di
ascolto è unico per tutto lo studio, in `studies/ascolto/`. `STUDY` è il nome
della cartella-scala.

| Cartella | Cos'è | `STUDY=` |
|----------|-------|----------|
| `1-10ms` | scala di riferimento, curata a mano (density + grain.duration 1-10 ms) | `1-10ms` |
| `1-50smp` | grani corti, grain.duration in `samples` (1-50 campioni) | `1-50smp` |
| `10-50ms` | grani corti, grain.duration 10-50 ms | `10-50ms` |
| `50-300ms` | grani medio-lunghi, grain.duration 50-300 ms (step 5 ms) | `50-300ms` |
| `300-1000ms` | grani lunghi, grain.duration 300-1000 ms (step 25 ms) | `300-1000ms` |
| `stack` | stream non-cartesiani (ascolto verticale) | `stack` |
| `stack_1-50smp` | stack: 7 punti di lettura insieme, grain.duration 1-50 campioni; `versions` su density e grana | `stack_1-50smp` |
| `stack_1-10ms` | come `stack_1-50smp`, scala 1-10 ms (`duration_unit: milliseconds`) | `stack_1-10ms` |
| `stack_10-50ms` | come `stack_1-50smp`, scala 10-50 ms (ms) | `stack_10-50ms` |
| `stack_50-300ms` | come `stack_1-50smp`, scala 50-300 ms (ms) | `stack_50-300ms` |
| `stack_100-300ms` | come `stack_1-50smp` ma grana lunga: grain.duration 100-300 ms (secondi, niente `duration_unit`) | `stack_100-300ms` |
| `stack_300-1000ms` | come `stack_1-50smp`, scala 300-1000 ms (ms) | `stack_300-1000ms` |
| `brano01` | brano musicale (ex `study_stack_test_5`) | `brano01` |
| `brano01_v2` | versione a 10 min di brano01 (ex `study_stack_test_5_10min`) | `brano01_v2` |
| `caos_logistica` | mappa logistica sulle attese fra i grani (`grain.iot`), a tre `r` fermi (#103) | `caos_logistica` |
| `caos_logistica_rimescolata` | le stesse attese in ordine sorteggiato; `study.yml` scritto da `coppie.py scrivi`, non a mano | `caos_logistica_rimescolata` |
| `ascolto` | diario di ascolto dello studio — non è uno `STUDY` | — |

**Naming.** Il nome della cartella è il **range di grain.duration** e basta
(`1-10ms`, `1-50smp`): il prefisso `grain_` era ridondante — è sempre
grain.duration. Le varianti di **stack** (più stream ascoltati insieme)
prendono il prefisso `stack_` seguito dallo stesso range: `stack_1-50smp`.
La cartella `stack` senza suffisso resta quella storica delle curve non
cartesiane, non legata a un range.

## Assi esterni (`for_each:`)

Il blocco `for_each:` nello `study.yml` dichiara assi le cui combinazioni sono
patch sul documento: ognuna produce un render intero in
`generated/<scala>/<label>/`, con dentro anche lo snapshot dello `study.yml`
patchato. Serve quando il confronto sta nel **riascolto** e non nella
giustapposizione — `distribution` a 0 / 0.5 / 1 sullo stesso sweep, cinque
`stack.seed` diversi — o quando la chiave definisce il file stesso. Senza il
blocco l'albero resta piatto, `generated/<scala>/`.
`COMBO=<vincoli>` restringe generazione e apertura a una fetta delle
combinazioni (segmenti di label in and: `COMBO=distribution=1`);
`make where STUDY=<scala>` stampa le cartelle, una per combinazione, ed e' cio'
che la funzione zsh `study` legge per sapere cosa aprire. Portato da
mare-nostrum: vedi `docs/plans/done/for-each.md`.

## I target del lavoro: `make brano` e `make samples`

Vengono da mare-nostrum (#78) e non riguardano gli studi. `make brano` rende
`brano.yml` in radice (`BRANO=<nome>` o `BRANO_YML=<percorso>` per un altro
documento) con la CLI dell'engine, in `generated/brano/`: uno stem per stream
con la cache, il mix solo con `SV=1`. Il file non c'e' finche' il lavoro non
ha un brano, e il target lo dice. `make samples` fa in `samples/` i symlink al
corpus di PythonGranularEngine (`REFS=`).

Deviazioni da mare-nostrum, verificate in `tests/test_make_lavoro.py` e
`tests/e2e/test_brano_e2e.py`:

- **l'audio prende il nome del documento**, non di `BRANO`, e **la cache e' una
  per formato** (`cache/aif`, `cache/wav`...): il manifest dell'engine e' per
  nome di documento e non sa il formato, quindi stem vecchi passavano per
  `clean`;
- **`RENDERER=csound` riceve `--orc-path` e `--incdir`**: i default
  dell'engine sono relativi alla sua radice, e da qui il render falliva;
- **`make samples` non sostituisce un file vero** con un symlink omonimo: in
  `samples/` git non versiona l'audio, e il file andrebbe perso.

## Il laboratorio (`make serve`)

`make serve` chiude da solo il server di prima. Chiusa la pagina, il processo
resta: se la porta e' tenuta da un altro `granstudies serve` lo si termina
(SIGTERM, poi SIGKILL se non molla) e si riparte — e' il proprio lavoro di
prima, non quello di qualcun altro. Se la porta e' di un processo estraneo non
si tocca niente e si dice chi e' (`libera_porta` in `serve.py`, verificata in
`tests/test_serve.py`).

`make serve STUDY=<scala>` non e' `http.server`: e' `granstudies serve`, che
serve la pagina scritta da `make graph` (una per studio, anche con
`for_each:`: le tacche sono quelle di tutto il documento, `streams:` e assi
esterni compresi) e accetta `POST /render`. La pagina **è** il laboratorio: si
compone UN solo stream e lo si sente subito. Ogni `+ breakpoint` salva uno
snapshot di tutti i parametri a un tempo; i punti si trascinano sulla linea, e
cliccarne uno riporta i select ai suoi valori. Il documento esce in
`generated/<study>/live/<nome>.yml` e viene reso accanto in `.aif`. Un
parametro diventa una lista `[[t, v], ...]` **solo dove cambia davvero**; se
non si muove mai resta scalare.

**Da dove viene.** Il laboratorio e' nato in mare-nostrum ed e' stato
portato qui per stato finale (#76), a DMGiulioRomano/mare-nostrum@f7fdb58:
`graph_page.html` e' quella di mare-nostrum, per poterne riportare le
modifiche successive con un diff. La sola deviazione di allora (i tempi nella
convenzione del documento, sotto) mare-nostrum l'ha ripresa da qui
(DMGiulioRomano/mare-nostrum#9), e da li' le sue modifiche si riportano una
issue alla volta: la prima e' lo stream aperto che si conserva (#87, da
DMGiulioRomano/mare-nostrum#3). Con la #87 sono arrivate anche le due
correzioni che mare-nostrum ha fatto dopo sullo stesso `carica` (un master non
si apre, un documento con piu' stream non si riscrive: mare-nostrum@c971ef9 e
@49a9b2f), senza le righe che dipendono dalle issue dopo nello stack — l'id
dal nome del file (#89) e la firma (#90), arrivate poi con le loro —
e senza la terza correzione di c971ef9, l'estensione maiuscola (`risacca.YML`)
in `idDa` e in `render_doc`, che non riguarda `carica`. La seconda e' la
lettura degli inviluppi `{type, points}` (#88, da DMGiulioRomano/mare-nostrum#4,
071683c, e la sua parte del merge e3c02f5 coi tempi in secondi): il codice e'
quello di mare-nostrum alla lettera, e `curva` prende il posto di
`leggibile`, che la #87 aveva scritto qui per le forme che la pagina non
leggeva. La terza e' l'identita' dello stream (#89, da
DMGiulioRomano/mare-nostrum#5, 5dbaece e e1e5e49), con le righe di c971ef9 e
49a9b2f che la #87 aveva lasciato fuori per lei e l'estensione maiuscola di
c971ef9, che riguarda `idDa`. Con la #89 sono arrivate anche due righe che in
mare-nostrum stanno nei commit della #6 (74a8290, 5c8f1ea), senza la firma: la
bozza riscritta a fine `carica` e dopo ogni scrittura, perche' dalla #89
`FILE` e' anche l'id, e un refresh che riprende il file di prima riprende un
altro stream.
La quarta e' la guardia sul file cambiato su disco (#90, da
DMGiulioRomano/mare-nostrum#6: la sua PR #15, piu' d777ca5 e b53cb60, venute
dopo), e con lei la domanda sui valori a schermo prima di un render. Non sono
stati portati, perche' non sono della guardia, `make serve FILES=`/`DIR=`
(2a82e17) e il messaggio della pagina su un 404 dell'audio (cef88c9: l'audio
fuori dallo studio qui lo serve gia' `_AUDIO_FUORI`). Per la stessa ragione
`tests/test_serve.py` e' quello di mare-nostrum meno i tre test di quei due
commit.
Con la #88 la pagina ha corretto un difetto che c'era anche in mare-nostrum:
`curva` legge i punti `{t, v}` e una
`curve` della finestra scritta `{type, points}`, ma la conversione dei tempi in
secondi (`scalaTempi`, `tempiFrazione`) non scendeva in nessuno dei due, e su
uno stream senza `time_mode: normalized` i loro secondi si leggevano come
frazioni (sotto, «I tempi sul documento seguono il suo `time_mode`»).
mare-nostrum ha riportato la correzione (DMGiulioRomano/mare-nostrum#22), e le
due funzioni sono di nuovo uguali nei due repository.
Non e' stata portata la griglia delle
varianti discrete (la pagina si chiama `graph` per lei), che mare-nostrum
aveva gia' tolto, ne' `make explore`, che serviva a lei.

**Solo macOS.** `make serve` apre Safari (`open -a Safari`) e i pannelli
Apri/Salva passano da `osascript`. L'audio del laboratorio e' `.aif`, che
Safari decodifica e Chromium no.

### Il file di progetto

Non c'e' un formato di sessione a parte: **il progetto e' lo YAML stesso**.
E' un documento engine puro — si riapre nel laboratorio, si incolla nel brano,
si apre in PGE-ui — e sta dove vuoi tu sul disco, non per forza nello studio.

La barra file e' quella di sempre: **nuovo · apri… · salva · salva con nome…**,
col nome del file e un `•  modificato` quando ci sono modifiche non salvate.
`nuovo` e `apri` chiedono conferma se c'e' del lavoro non salvato.

Accanto ad `apri…` c'e' **`apri recente…`**, gli ultimi tre file passati da un
pannello. La lista sta sul **server** (`.recenti.json` nella cartella servita),
non nella pagina, perche' e' anche l'autorizzazione: un file gia' scelto una
volta in un pannello resta apribile al prossimo avvio, mentre un path inventato
dalla pagina no. Chi sparisce dal disco esce dalla lista.

**Il laboratorio si apre su un foglio bianco**, chiamato `nuovo stream`, con i
`DEFAULTS`. La bozza in localStorage porta l'id della sessione del server
(`POST /stato`) e torna solo se coincide: un **refresh** riprende il lavoro non
salvato, un `make serve` nuovo no — riaprendo il laboratorio si vuole un banco
pulito, non l'ultima cosa rimasta a meta'.

I pannelli Apri/Salva sono **quelli nativi di macOS**: li apre il server con
`osascript` (`POST /pick`), perche' la pagina da sola non sa dove sta un file
sul disco — Safari non ha le File System Access API, e un `<input type=file>`
darebbe il contenuto ma non il percorso su cui risalvare. Solo i percorsi
usciti da un pannello di quella sessione si possono leggere e scrivere: il
dialogo **e'** l'autorizzazione dell'utente. L'audio nasce accanto allo YAML,
stesso nome: due file che si spostano insieme.

Tre deviazioni di `serve.py` da mare-nostrum, emerse in review (#94) e
verificate in `tests/test_serve_deviazioni.py`, che sta a parte perche'
`tests/test_serve.py` resta quello di mare-nostrum (sopra, «Da dove viene»):

- **le rotte POST rispondono solo alla pagina**: `Content-Type:
  application/json` obbligatorio (da un'altra origine richiede un preflight
  che il server non concede, mentre un `text/plain` arrivava fino a
  `osascript`) e `Host` che sia `localhost`/`127.0.0.1` (DNS rebinding);
  nome e cartella entrano nello script di `osascript` come letterali
  AppleScript escapati, non interpolati;
- **l'audio di uno stream salvato fuori dallo studio si sente**: la pagina lo
  chiede col path assoluto, e il server serve quello che ha appena reso
  (`_AUDIO_FUORI`) — solo quello, non il disco;
- **`salva con nome` senza estensione** torna gia' come `<nome>.yml`, cosi'
  il path autorizzato e' quello che si scrive e i salvataggi dopo passano.

I breakpoint non si salvano a parte perche' **non sono un'informazione in
piu'**: sono i tempi che compaiono negli inviluppi. Riaprendo si prende
l'unione di quei tempi, e ogni parametro vale li' quanto vale il suo
inviluppo — **interpolato**, non il punto a sinistra, altrimenti risalvando
una rampa ripartirebbe piu' tardi e il file suonerebbe diverso da quello
aperto. Round-trip verificato. Un preset che non cambiava nulla rispetto al
precedente non torna: non cambiava il suono.

**Aperto e risalvato, e' lo stesso stream** (#87, da
DMGiulioRomano/mare-nostrum#3). Il laboratorio non ricostruisce piu' lo
stream dal `base:` dello studio: parte da quello del documento aperto
(`APERTO`) e ci scrive sopra **solo cio' che conosce e che e' stato toccato**.
"Toccato" e' una differenza fra due scritture dello stesso stream: `labView()`
e' lo stream come lo scriverebbe il laboratorio per intero, `VISTA0` e' quella
scrittura presa appena aperto il file, e `labDoc()` mette sullo stream aperto
le sole chiavi in cui la `labView()` di adesso differisce da `VISTA0`
(`toccati`). Il confronto scende nei blocchi (`grain`, `pointer`,
`voices.pitch`...) ma non nei valori: un inviluppo cambia o resta tutto
intero. Cosi' restano com'erano le chiavi che il laboratorio non ha
(`grain.read_direction`, che nel brano di mare-nostrum hanno 8 stream su 10),
`onset`, e i parametri che il documento lascia al default dell'engine anche se
il laboratorio ha un campo per loro. Lo `stream_id` no: dalla #89 e' il nome
del file, e l'identita' non passa dal "toccato" (sotto). Prima ne usciva uno
stream ricostruito sul `base:` dello studio servito, che qui e' quello di uno
sweep: aperto su `1-10ms`, uno stream del brano perdeva `fill_factor`, `pitch`
e `distribution`, prendeva una `density` dallo schermo e si fermava
(`pointer.speed_ratio: 0`). Il loop e' un gruppo (`GRUPPO_LOOP`): se una
delle sue chiavi cambia, si scrivono tutte come `scriviLoop` le vuole.

Anche la **testa** del documento si conserva (`TESTA`): `seed`, `bpm`, la
`duration` del tutto, le chiavi di PGE-ui come `ui_tracks` restano com'erano,
e del laboratorio c'e' solo la durata, che si scrive in testa solo se
`durata (s)` e' stata toccata. Un parametro che il documento non dichiara si
mostra al valore che l'engine usa al suo posto (`assente`: il default dello
schema dei parametri, che `graph` passa alla pagina con
`engine_bridge.parameter_path_defaults`), non a quello rimasto a schermo dal
documento aperto prima ne' ai `DEFAULTS` del foglio bianco — che per
`grain.duration` e `grain.envelope` sono 0.064 e gaussian contro 0.05 e
hanning: lo schermo direbbe un suono che l'ascolto non ha, e scegliere a mano
quel valore non scriverebbe niente. Dove l'engine non ha un default si ricade
su `iniziale`. Nel file non entra finche' non lo si tocca. `APERTO`, `VISTA0`
e `TESTA` stanno nella storia dell'undo e nella bozza, accanto ai breakpoint.
Il **foglio bianco** (`nuovo`, o la pagina appena aperta) non ha uno stream
aperto: nasce da `DEFAULTS` e `base:` e il laboratorio lo scrive per intero,
come prima.

**Gli inviluppi `{type, points}`** (#88, da DMGiulioRomano/mare-nostrum#4).
L'interpolazione globale di un inviluppo si scrive `{type: cubic, points:
[...]}`: la scrive PGE-ui da solo, appena l'interpolazione globale di una
curva di soli breakpoint non e' lineare, e nel brano di mare-nostrum (la
fixture) la portano `grain.duration` (stream6, stream8), `fill_factor`
(stream4) e `voices.pitch.pitch_range` (stream10, `step`). Il laboratorio li
legge (`curva`): `type` e' il tipo di ogni segmento che non ne dichiara uno
sul punto, e il menu di interpolazione di ogni breakpoint lo mostra. **I
valori si leggono come li legge l'engine**, non in linea: `valoreA` e'
`Envelope.evaluate` rifatto passo per passo — un segmento solo se nessun punto
dichiara un tipo, uno per coppia altrimenti, e la cubica e' la PCHIP di
Fritsch-Carlson con le tangenti calcolate su **tutti** i punti (`tangenti`,
`hermite`). Conta perche' riaprendo ogni inviluppo prende un punto anche dove
il breakpoint e' di un altro parametro: li' il valore a schermo e' quello che
l'engine suona. Sul tempo di un punto vale il punto, senza l'arrotondamento
della formula (`0.009`, non `0.009000000000000001`). La stessa lettura la
usano `segui il render` e il lucchetto (`bpFra`), sulla curva dei breakpoint.
Prima a schermo un `{type, points}` non aveva un valore, e una modifica fatta
li' non si scriveva.

Non toccato, un `{type, points}` resta com'era (#87). **Toccato, resta un
`{type: T, points}` finche' i suoi segmenti sono tutti T** (`forma`); con i
tipi mescolati diventa la lista del laboratorio, col tipo sui punti da cui
parte un segmento non lineare. Per l'engine le due forme sono lo stesso
inviluppo, bit per bit, integrale compreso: le tangenti della cubica le
calcola sempre su tutti i punti, che il tipo sia globale o scritto su ogni
punto. Non e' un'ipotesi: lo prova
`test_type_points_e_tipo_su_ogni_punto_sono_lo_stesso_inviluppo` sui quattro
inviluppi del brano. La terza forma — il dict col tipo globale e le eccezioni
sul punto — l'engine la legge uguale, ma il laboratorio non la scrive. La
ragione era PGE-ui, che non la rileggeva intatta (`wrapEnv`, appena un punto
aveva un tipo suo, scriveva la lista piatta e il `type` globale si perdeva:
la cubica degli altri segmenti diventava una retta alla prima modifica fatta
li'); da DMGiulioRomano/PGE-ui#189 la riscrive com'e', quindi scriverla e'
diventata una scelta, non ancora fatta in mare-nostrum, da cui la pagina viene
(il commento di `forma` nella pagina dice ancora la ragione di prima, come
la'). Le due forme che il laboratorio scrive PGE-ui le riapre e le riscrive
uguali. Il prezzo di un inviluppo toccato e' quello di sempre del
laboratorio: prende un punto a ogni breakpoint dove il suo valore cambia,
anche a quelli di altri parametri, e una cubica con un punto in piu' ha
tangenti diverse — fra due punti la curva puo' muoversi di poco, mentre su
ogni breakpoint l'engine vale quanto il laboratorio mostra.

I punti `{t, v, type}` sono un'altra scrittura della lista (l'`EnvelopeBuilder`
dell'engine li normalizza in `[t, v, type]`), e `curva` li legge come la
lista: fino alla #88 stavano fra le forme che la pagina non legge. Non
toccati restano come sono scritti, toccati diventano la lista del
laboratorio.

Le forme che restano non lette sono il blocco compatto `[pattern, end_time,
n_reps]` (l'"add loop" di PGE-ui), anche dentro una lista, e il gruppo di
breakpoint `[punti, interp]`: `curva` non le conosce, e non portano tempi fra
i breakpoint. Prima della #87 `carica` ci moriva a meta', dopo aver gia'
preso lo stream nuovo (`APERTO`) col file di prima ancora aperto: il `salva`
dopo scriveva lo stream nuovo dentro quel file. Verificato in
`tests/test_lab_documento.py`.

Il criterio del passo 1 del piano di mare-nostrum
(`docs/plans/stream-come-file.md`, la') e' un test: ognuno dei 10 stream della
fixture del brano, aperto e risalvato senza toccare niente, da' all'engine lo
stesso fingerprint (`StreamCacheManager.compute_fingerprint`), sulla pagina di
`001-41` e su quella di `1-10ms`
(`test_criterio_del_piano_ogni_stream_del_brano_risalvato_e_lo_stesso`).

L'**anteprima** sotto i breakpoint legge il documento (`labDoc`), non i
breakpoint: un inviluppo non toccato vi compare com'e' scritto.

**Si salva col piazzamento, si ascolta senza.** `onset`, `mute` e `solo` di uno
stream preso da un brano (un documento di PGE-ui, o di mare-nostrum) restano
nel file — sono dello stream. Ma il render del laboratorio e' l'ascolto dello
stream da solo: `labPost` manda anche un documento `ascolto` con `onset: 0` e
senza `mute`/`solo` (`perAscolto`), e il server rende quello (scritto in
`logs/<nome>.ascolto.yml`) accanto allo YAML salvato. Senza, uno stream con
onset 43 s partirebbe dopo 43 s di silenzio e uno con `mute` non suonerebbe
affatto.

**L'identita' dello stream: il nome del file e il seed** (#89, da
DMGiulioRomano/mare-nostrum#5). L'RNG dell'engine e' `(seed, rng_group o
stream_id, componente)` (`shared/seeding.py`), quindi lo stesso stream suona
uguale in due posti solo con lo stesso seed e lo stesso id. Nessuno dei due e'
una manopola del laboratorio: non si scelgono, si leggono. Prima il
laboratorio scriveva `stream_id: lab` e, sul foglio bianco, nessun seed.

- **`stream_id` = il nome del file**, senza estensione (`idDa`), che e' anche
  il modo in cui un master nomina uno stream importato (`file:`, il piano di
  mare-nostrum, regola 3). L'estensione si riconosce anche in maiuscolo, come
  la toglie il motore (`os.path.splitext`): `risacca.YML` e' lo stream
  `risacca`. Un foglio mai salvato non ha un nome di file: vale il campo
  `nome`, che e' poi quello che il pannello di salvataggio propone.
  **`salva con nome` cambia il nome, quindi l'id, quindi la realizzazione**:
  e' accettato, e la riga di stato lo dice (`notaIdentita`) — a orecchio non
  si capirebbe da dove viene.
- **`seed`**: si conserva quello del documento aperto; se il documento non ne
  ha, vale il `seed:` dello `study.yml` servito, che `lab_data` passa alla
  pagina (gli studi a scala di qui hanno `seed: 1988`, i `brano*` `5`). Se
  nemmeno lo studio ne ha uno il laboratorio **non lo inventa** — un numero
  scelto qui non e' il seed di nessuno — e lo dice nella riga di stato e nel
  chip. `seed: 0` e' un seed come gli altri (l'engine deriva su sha256),
  quindi il controllo e' su null/undefined. Il seed e' quello scritto in
  testa allo `study.yml`: la pagina e' una per studio, e un `for_each:` che
  patcha `seed` non le arriva (nessuno studio di qui lo fa).
- **Il seed si mostra e non si cambia**, in un testo accanto al nome del file
  e non in un campo: cambiarlo qui romperebbe l'identita' col brano, dove il
  master usa il proprio seed e ignora quello del file importato (regola 3).

Da qui viene che **due render dello stesso documento danno lo stesso audio**, e
che le curve realizzate e il piano dei grani sono la realizzazione che ha
suonato anche con una strategia stocastica (vedi "Gli inviluppi realizzati").
Misurato in `tests/test_engine_bridge.py` sull'engine, e in
`tests/test_lab_documento.py` sul documento che scrive la pagina, reso due
volte da `render_doc` come lo rende `make serve`.

Il corollario e' su `FILE`, il file su cui si lavora: e' quello scelto in un
pannello, non quello che il server scrive. Un `rendi e ascolta` su un foglio
mai salvato scrive in `live/` col nome ripulito (`_SAFE` in `serve.py`), e
adottarlo faceva due cose sbagliate — `salva` provava a riscrivere un percorso
che nessun pannello aveva autorizzato, e l'id cambiava fra il primo render e il
secondo, cioe' lo stesso documento dava due audio. Dopo un salvataggio invece
il campo `nome` segue il file, come fa `carica` aprendo. Per la stessa ragione
**salvato vuol dire scritto su `FILE`**: un render del foglio mai salvato
lascia il `• modificato`, il `salva` acceso e la conferma prima di `nuovo` e
`apri`. E la bozza si riscrive dopo ogni scrittura e a fine `carica`: un
refresh subito dopo riprendeva il file di prima (il suo id, e il percorso su
cui il `salva` avrebbe scritto) o lo `SALVATO` del documento di prima, cioe' un
`• modificato` su un file che nessuno aveva toccato.

E un file **aperto** il cui `stream_id` non e' il suo nome, o che non ha un
seed mentre lo studio si', non e' gia' il documento che il laboratorio
scriverebbe: `SALVATO` e' preso con l'identita' che il file aveva su disco
(`comeLetto`), quindi si apre gia' `• modificato`, e la riga di stato dice
perche' (`stream_id: risacca (era stream2)`, `seed 1441 dallo study.yml`).
Senza, il `salva` restava spento e il primo render suonava diverso dal file
aperto senza che niente l'avesse detto.

**Due editor, un file** (#90, da DMGiulioRomano/mare-nostrum#6; regola 7 del
piano di mare-nostrum). Lo stesso `streams/risacca.yml` puo' stare aperto nel
laboratorio e in PGE-ui. Il laboratorio ricorda com'era il file quando l'ha
letto (`FIRMA`, l'hash che torna da `/open`) e la manda a ogni scrittura; il
server confronta e, se su disco non e' piu' quella, non scrive e risponde
`cambiato`.

- **La firma e' l'hash del contenuto, non l'mtime** (`serve.py`: `firma`,
  `firma_di`, `cambiato_su_disco`). Un mtime dice che qualcuno ha scritto, non
  che il file sia diverso, e le due risposte portano a cose opposte: rileggere,
  oppure lasciar passare la riscrittura di un file identico. Si firmano i
  **byte**, non il documento caricato — la domanda e' "il file su disco e'
  quello che ho letto", e due editor scrivono lo stesso documento con
  formattazioni diverse. L'algoritmo sta nel prefisso (`sha256:`) perche' la
  stessa firma la calcola PGE-ui (DMGiulioRomano/PGE-ui#185): il giorno che una
  delle due convenzioni cambia si deve vedere che non e' il file a essere
  cambiato.
- **Un documento che il file ha gia' non si riscrive** (`gia_su_disco` in
  `serve.py`). `rendi e ascolta` e' anche un salvataggio: senza questa regola
  il laboratorio riscriveva il file a ogni ascolto, anche senza averlo
  toccato, e a modo suo — i byte cambiavano, la guardia dell'altro editor
  (stessa firma) avrebbe detto "cambiato su disco" su un documento che
  nessuno aveva cambiato, e la formattazione e i commenti di PGE-ui se ne
  andavano. Se il file contiene gia' il documento da scrivere il server non
  scrive, rende il file com'e' e torna la sua firma. Viene **prima** della
  guardia: se l'altro editor ha riscritto lo stesso documento a modo suo, una
  scrittura non toglierebbe niente a nessuno, e non c'e' niente da chiedere.
  "Lo stesso" e' con i tipi (`_stesso`): `4` e `4.0`, `1` e `true` per
  l'engine non sono sempre la stessa cosa, e un valore che cambia tipo si
  scrive. Il caso che conta e' la rilettura qui sotto: si rende il documento
  appena riletto, quindi il file resta dell'altro editor, byte per byte.
- **Senza modifiche proprie non c'e' niente da decidere**: si rilegge e si
  riprova, e il render prosegue sulla versione su disco — quella che l'altro
  editor ha appena scritto e' quella che si vuole sentire. La riga di stato lo
  dice (`RILETTO`), perche' il documento a schermo non e' piu' quello di prima
  e sarebbe l'unica modifica che il laboratorio fa da solo senza che si veda.
  Si riprova **una volta sola**: se il file cambia ancora fra la rilettura e
  la scrittura lo si dice, invece di rincorrerlo.
- **Con modifiche proprie decide l'utente**, e sono due bottoni accanto al nome
  del file — non un `confirm`, che ha due risposte, mentre qui le scelte sono
  tre: `ricarica`, `sovrascrivi`, e non scrivere niente, che non deve costare
  un click ne' finire sotto il tasto Annulla accanto a una che perde lavoro.
  Modifiche proprie (`daPerdere`) sono i breakpoint toccati **e i valori
  scritti a schermo e non salvati sul breakpoint**: nel documento non ci sono,
  ma la rilettura li riporterebbe al file senza undo. Un `salva` con valori a
  schermo su un file cambiato chiede, invece di rileggere.
  La scrittura resta ferma finche' non si risponde, e ogni scrittura nuova
  sostituisce la domanda in attesa (la via d'uscita piu' ovvia e' salvare le
  proprie da un'altra parte). `ricarica` e' un `apri` dello stesso file:
  `carica` azzera la storia, o un undo riporterebbe indietro una versione che
  su disco non c'e' piu' e la scrittura dopo la riscriverebbe.
- **La firma e' di `FILE` e vale solo per lui.** Un `salva con nome` scrive un
  file che il laboratorio non ha letto — li' non si manda niente, e della
  sovrascrittura ha chiesto il pannello nativo: senza firma letta non c'e'
  niente da confrontare. La guardia non vale per il `live/<nome>.yml` di un
  foglio mai salvato: e' la cartella di lavoro del server, che nessuno
  rilegge.
- **Un file che non c'e' piu' non e' un file cambiato, ma non si ricrea in
  silenzio.** Con una firma letta e il file sparito il server non scrive e
  risponde `sparito` (`serve.sparito`), e la pagina chiede **sempre**, anche
  senza modifiche proprie, con due bottoni accanto al nome del file:
  `ricrea` (la sovrascrittura, come `sovrascrivi`) e `salva con nome…`; non
  fare niente non scrive. Chi toglie il file e' quasi sempre PGE-ui, che
  rinominando uno stream sposta il suo file e cancellandolo lo toglie al
  salvataggio (DMGiulioRomano/PGE-ui#208): ricrearlo al primo `rendi e
  ascolta` rimetterebbe su disco un file che il brano non nomina piu'.
- **La firma di cio' che si e' appena scritto torna dalla risposta** e prende
  il posto di quella letta: senza, il salvataggio dopo manderebbe la firma di
  prima e si rifiuterebbe da se'. Torna anche quando e' l'engine a fallire:
  lo YAML si scrive prima di rendere, quindi il file e' gia' quello nuovo, e
  un render fallito (un valore fuori bounds) lasciava la firma vecchia — il
  render dopo, corretto il valore, si accusava da solo. Sta anche nella bozza,
  o un refresh disarmerebbe la guardia proprio sul file su cui si stava
  lavorando, e la bozza si riscrive **dopo ogni scrittura**: se no un refresh
  dopo un salvataggio riprendeva la firma letta aprendo, cioe' quella di un
  file che il laboratorio stesso aveva riscritto. Nella storia dell'undo no,
  come `FILE`: non e' lavoro, e' un fatto sul disco.
- **Una rilettura che trova piu' stream non riprende la scrittura**
  (`rileggiPerRiscrivere`). Se l'altro editor ha scritto piu' stream nel file
  aperto, `carica` lo apre come sempre, sul primo e senza file (sotto, «Un
  master non si apre»), e la scrittura che aspettava — un `salva`, un render,
  la risposta `ricarica` — non si riprova: un `salva` porta il path con se', e
  senza firma riscriverebbe il file con uno stream solo.

Verificato in `tests/test_serve.py` (il server, giro HTTP compreso) e in
`tests/test_lab_documento.py` (la pagina intera, col disco nel `fetch` finto).

**Un master non si apre, e un documento con piu' stream non si riscrive.** Il
laboratorio scrive un documento con uno stream solo, quindi riscriverlo sul
file aperto butterebbe via tutti gli altri stream di quel file: succedeva al
primo `rendi e ascolta`, senza una domanda, e con la testa conservata il
documento che ne usciva si portava dietro anche quella del documento intero.
Ora `carica` distingue due casi:

- un **master**, cioe' un documento la cui prima voce di `streams:` e' un
  `file:` (`rimando`; li scrive PGE-ui, e qui li scrivera' la #92), non si
  apre. La riga di stato dice quale file aprire al suo posto, e resta aperto
  il documento di prima;
- un documento con **piu' stream** — un brano scritto per intero, il
  documento di uno studio con `stack` o `versions` — si apre sul primo, come
  sempre, ma senza file. Nella barra c'e' `(non salvato)` con `• modificato`,
  `salva` apre il pannello e `rendi e ascolta` scrive in `live/`. Il nome
  proposto e' lo `stream_id` di quello stream (`idDelloStream`), che e' il
  nome che lo fa suonare come nel documento da cui viene. La testa e'
  quella di un documento di uno stream solo (`testaDiUnoStream`): il `seed` e
  il `bpm` del documento e la durata dello stream. Il resto della testa e' del
  documento intero — la durata di tutto,
  il titolo, le corsie di PGE-ui (`ui_tracks`), che in PGE-ui diventerebbero
  corsie vuote — e non passa. Dalla #89 la testa porta il `seed` dello
  studio se il documento non ne ha, come quella del foglio bianco, e il foglio
  resta senza file anche dopo un `rendi e ascolta`: il render va in `live/`, ma
  quel file non e' `FILE` (sopra, «L'identita' dello stream»). Prima `labPost`
  lo adottava, e da li' `salva` e il render dopo venivano rifiutati
  (`percorso non scelto da un pannello`) finche' non si faceva `salva con
  nome`. Il documento da cui lo stream viene resta comunque intatto.

Verificato in `tests/test_lab_documento.py`.

**Un master lo rende il motore.** Dalla #91 il submodule `engine/` risolve
`- file: <path>` negli stream di un master
(DMGiulioRomano/PythonGranularEngine#290): il master tiene il piazzamento
(`onset`, `mute`, `solo`, e lo `stream_id`, che di default e' il nome del
file), il file tutto lo stream. La testa del file e il piazzamento scritto
dentro il suo stream non arrivano, e il seed che conta e' quello del master:
uno diverso nel file il motore lo ignora e lo dice (`[SEED]`). La promessa che
ne viene, un documento del laboratorio importato da un master suona come lo
stesso stream scritto dentro, e' un test (`tests/test_stream_come_file.py`),
sulla fixture di mare-nostrum (`tests/fixtures/mare-nostrum/stream_come_file/`):
a seed fisso gli stessi grani, campo per campo. Il documento importato l'ha
scritto la pagina, e lo stesso test lo riapre su `001-41` e su `1-10ms` e lo
ritrova identico e gia' salvato.

I test del documento girano sulla pagina intera, non a frammenti
(`tests/test_lab_documento.py`): `tests/lab_dom.js` e' un DOM finto in node
(un `<select>` con un valore che non ha vale `""`, come nel browser), e
`graph.lab_completo` da' loro lo stesso corredo che `make serve` da' alla
pagina. Sono i test di mare-nostrum, sulle sue fixture
(`tests/fixtures/mare-nostrum/`: il brano e lo studio `001-41`), piu' gli
stessi giri sulla pagina di `1-10ms`.

Il lavoro non salvato sopravvive a un refresh (localStorage, per studio): e'
una rete di sicurezza, non un salvataggio. La verita' e' il file.

Divisione dei ruoli con PGE-ui: la GUI e' la timeline, dove gli stream si
sentono insieme; il laboratorio e' il banco del singolo stream.

### Le tacche: cosa legge il laboratorio dello `study.yml`

I valori fra cui si sceglie sono quelli gia' dichiarati nello `study.yml`
(`graph.lab_data`), e da #77 ogni **generatore di sequenza** si risolve come
lo risolve chi lo rende: gli assi dal seam del parse
(`study_spec.axis_values`), le chiavi di `for_each: base.*` da
`value_generators.resolve`, come fa `for_each:`. Quindi `ramp:` e le bande
danno tacche come `values:`, e la lista nuda (`base.distribution: [0, 1]`) e'
la forma breve che `for_each` gia' accettava. Prima di #77 contava solo
`values:`, che e' come sono scritti gli studi di mare-nostrum da cui il
laboratorio viene: qui gli assi sono quasi tutti rampe, e su `1-10ms` la
pagina non aveva **nessuna** manopola.

**Le tacche di un asse sono i valori che il render sente**, non un altro
pescaggio. Una banda senza `seed` pesca col seed che le darebbe il parse —
`axes.seed`, altrimenti `stable_seed("<id>:y")` con l'id dello stream, o
quello dello studio per il documento (il nome della cartella se lo
`study.yml` non scrive `study_id`, come in `_load_specs`: per questo `graph`
lo passa) — e i nodi annidati negli Env (`linear_env:`, un `expr` senza
`let:`) si compilano in breakpoint come al parse. Con `resolve` la banda
pescava col seed 0, valori che nessun render produce, e un nodo annidato
rendeva l'asse illeggibile. Il documento conta come una fonte a se', come se
si rendesse da solo.

Le fonti sono tre, e sono la stessa cosa dal punto di vista di uno stream
solo — valori di quel parametro che vale la pena sentire:

1. gli assi del documento (`axes:`, dove `interpolation` e `seed` sono
   vocabolario condiviso e non assi: lo decide `study_spec.axis_names`, la
   regola del parse). La manopola sta sul **path** dell'asse, non sul suo
   nome: `path:` e' un alias (`densita: {path: density}`, vedi
   `study_spec.axis_path`), e la pagina scrive la chiave nel documento
   engine, dove un nome d'asse non vuol dire niente;
2. gli assi esterni che patchano lo stream a riposo (`for_each: base.*`);
   `stack.seed` o `percorso.arco` non sono parametri di uno stream e non
   entrano;
3. gli assi scritti dentro `streams:`, col merge del parse
   (`study_spec.merge_stream_override`) — quindi anche una chiave puntata come
   `axes.density.ramp.step: 1` arriva dove deve, e un generatore dell'override
   rimpiazza quello ereditato invece di collidere con esso.

**Unione, non selettore.** Le tacche di un parametro sono l'unione di tutte le
sue fonti, documento e stream insieme. Il laboratorio compone UNO stream: una
lista per stream vorrebbe un selettore in pagina, cioe' chiedere "quale zona
stai ascoltando" a chi sta componendo un'altra cosa. Le quattro zone d'ombra
di `1-10ms` scrivono quattro rampe di `density` sullo stesso asse: insieme
sono le density che quello studio ha trovato interessanti, che e' esattamente
cio' che un menu di tacche deve offrire. In piu' cosi' la pagina non cambia, e
`graph_page.html` resta quella di mare-nostrum, senza deviazioni sue (vedi
"Da dove viene").

**L'ordine e' quello di un menu, non di una sequenza.** Nello `study.yml`
`values:` e' una sequenza da percorrere e puo' tornare sui suoi passi
(`distribution: [0, .25, 0, 1, 0, .75]`); fra le tacche un valore sta una
volta sola, e i numeri sono ordinati — senza un ordine canonico l'unione fra
documento e stream non ne avrebbe nessuno. Le tacche categoriali tengono
l'ordine in cui sono scritte: un nome non si ordina.

**Lo stream a riposo e' il `base:` del documento**, non quello delle entry.
Con piu' stream e' l'unico che tutti condividono, mentre il `base:` di una
entry differenzia quella voce dalle sorelle (il `pointer.start` di un cugino)
e fonderli darebbe uno stream che non ha scritto nessuno.

**Un asse senza generatore leggibile resta una manopola**, senza menu
(`free: true`, come volume e pan). `grain.duration` sotto osservazione in uno
stack e' il parametro dello studio anche quando le sue tacche non si
enumerano — una banda senza `n` lascia i valori alla camminata-X dello
`stack:`, e un asse che prende `base` da un `expr` dipende da un `let:` che
qui nessuno risolve. Toglierlo lascerebbe fuori dal banco proprio il parametro
che lo studio sta studiando. Parte dal `baseline` dell'asse (vedi "Da dove
parte il laboratorio"). Una chiave di `for_each:` illeggibile invece non
dichiara niente: li' il generatore *e'* la dichiarazione, e `for_each` stesso
la rifiuta.

**`lab_data` e' totale**: un generatore che non si risolve costa le sue
tacche, mai la pagina — un `make serve` che non parte su uno studio che
renderizza benissimo sarebbe il guasto peggiore. Chi sbaglia il generatore lo
sentono dire `sweep` e `render`, che su quei valori ci devono renderizzare.
L'insieme di eccezioni e' quello che `for_each._parse_axis` gia' riconosce,
piu' `RuntimeError` (espandere una chiave puntata che introduce un asse dotted
nuovo chiede il registro dell'engine, che senza il submodule non c'e') e
`ArithmeticError` (gli `expr` annidati si valutano davvero, e un `10**400`
arriva alla banda come un intero che non diventa float).
Due canarini sul corpus vero (`tests/test_studies_corpus.py`) tengono le due
meta' — il laboratorio si apre su ogni studio, e ogni asse dichiarato e' una
manopola.

L'avviso di `graph` conta le **tacche**, non i parametri: da #77 un asse senza
generatore leggibile e' una manopola, e contarla terrebbe muto l'avviso
proprio sugli studi che lo meritano. La riga finale dice quante sono
(`5 parametri, 2 con tacche`).

**`make serve` vale anche sugli studi senza sweep.** Il laboratorio non
dipende dal processo sweep: compone da zero e rende con `POST /render`, e le
tacche sono una comodita'. Su `stack_*` e `brano*` mancano (bande senza `n`,
`base` da `let:`) e le manopole no — e' il banco del singolo stream come
altrove.

Cosa **non** da' tacche, dichiarato: il blocco `spread:`, che patcha per
indice (`base.pointer.start`, `base.pan`) con una grammatica di path sua e non
dichiara assi; i `let:` di documento e di gruppo, quindi gli `expr` che li
leggono restano illeggibili qui; e `versions:`, che muove le manopole del
riposo e non i valori di un parametro.

**Interpolazione.** Tre livelli, dal piu' largo al piu' stretto:

1. `interpolazione (tutti)` — scrive su **tutti i breakpoint**, subito: e' la
   decisione che azzera le eccezioni fatte finora;
2. `interpolazione (questo bp)` — muove i menu del breakpoint corrente (si
   conferma con `salva modifica`, come i valori);
3. il menu a destra di **ogni parametro**, per l'eccezione singola.

I tipi sono `linear` | `cubic` | `step`, i tre che l'engine conosce. La
scelta e' **per breakpoint**: il tipo sta sul punto e governa il
segmento che PARTE da li', quindi l'ultimo punto non ne ha uno. `linear` e'
il default e non viene scritto nello YAML; gli altri diventano il terzo
elemento del punto, `[[0, 0.001, cubic], [1, 0.016]]`.

**I breakpoint sul suono.** Dopo un render del laboratorio i punti compaiono
anche sopra sonogramma e forma d'onda, in giallo e numerati (il cursore di
riproduzione resta rosso), e si muovono mentre trascini. Spariscono appena si
ascolta un sample: lì indicherebbero punti a caso.

**`grain.envelope` si automatizza come gli altri**, ma per un'altra strada:
l'engine non interpola fra due finestre, le **sceglie grano per grano**. Una
lista di breakpoint li' sopra la rifiuta ("Window non trovata"); quello che
conosce e' `{states, curve}` (`MultiStateWindowStrategy`), dove `states` mappa
un valore in [0,1] su un nome di finestra e `curve` e' il cammino nel tempo
dentro quello spazio.

La galleria delle finestre e' percio' scesa fra i parametri automatizzabili, col
suo menu di interpolazione come tutti gli altri, e li' i tre tipi vogliono dire
una cosa sola ma udibile:

- `step` — **cambio netto**: fino a quel tempo tutti i grani hanno la finestra
  vecchia, da li' in poi tutti la nuova;
- `linear` / `cubic` — **morphing**: nella transizione i grani si mescolano, la
  proporzione segue la curva (a meta' strada e' 50/50).

Gli stati sono le finestre nell'ordine in cui compaiono, non l'insieme: una
finestra che torna (hanning -> bartlett -> hanning) ne apre uno nuovo, perche'
l'engine pretende valori di stato crescenti. Se la finestra non cambia mai
resta la stringa scalare di prima. Il round-trip e' verificato
(`tests/test_graph_js.py`).

Gli altri categoriali restano fissi per lo stream. Tutti i parametri numerici
reggono gli inviluppi — verificati uno per uno.

**Il sample** e' un fisso come gli altri, ma le sue tacche non stanno nello
`study.yml`: sono i file audio della cartella `samples_dir` dello studio, letti
da `graph` (`campioni()`) e messi in un menu. I fissi partono dal valore di
`base:`, non dalla prima tacca della lista. Il sample **si sente prima di
sceglierlo**: cambiare il menu (o premere `▶ ascolta`) lo manda nel pannello di
destra, che e' gia' il lettore completo — sonogramma, forma d'onda,
spectroscope, stereoscope, cursore, durata. Niente popup: sarebbe lo stesso
codice due volte; `↩ stream` riporta all'ultimo render dello stream — il file
c'e' ancora e i campioni sono in cache, quindi non si rende niente. Il server
serve `/samples/` dalla cartella dei sample del repo, che sta fuori da quella
servita.

**Start e loop del pointer.** Fra i fissi ci sono `pointer.start`,
`pointer.loop` (`off`/`on`) e `pointer.loop_unit` (`normalized`/`seconds`);
fra i parametri sui breakpoint `pointer.loop_start` e `pointer.loop_end`, che
compaiono solo col loop acceso. Cosa si automatizza lo dice l'engine
(`pointer_controller.py`, `POINTER_PARAMETER_SCHEMA`): loop_start/loop_end
reggono inviluppi (loop mobile), `start` e' scalare e un envelope lo rifiuta,
`loop_unit` e' la meta-chiave che legge tutti e tre. `pointer.loop` non e'
dell'engine: e' la presenza delle chiavi, e spento le toglie (`scriviLoop`).
`start` a 0 non si scrive: col loop il pointer parte cosi' da loop_start.
Si parte sempre **senza loop** — quello di `base:` e' una scelta dello
sweep, non il punto di partenza di un ascolto. Riaprendo (`leggiLoop`), un
documento senza `loop_unit` si legge in secondi come fa l'engine, e un
`loop_dur` scalare diventa `loop_end`.

**La regione sul sample e' quella coppia di campi.** Quando la forma d'onda
mostra un sample (`▶ ascolta`), click e trascina disegna il loop e lo scrive
in loop_start/loop_end (accendendo `pointer.loop`); gli estremi si prendono
per allargarlo o stringerlo; doppio click lo spegne. Scrivere i campi sposta
la regione. Un loop fermo si sposta su tutti i breakpoint, uno che si muove
gia' cambia solo sul punto corrente. In `seconds` la regione si vede solo
ascoltando il sample, perche' serve la sua durata. Sul render dello stream
non si disegna: li' l'asse e' il tempo d'uscita, non la posizione nel sample.
Il loop suona con un `AudioBufferSourceNode` (loop nativo, preciso al
campione), non spostando `audio.currentTime`: quel seek e' asincrono e il
cursore andava fuori passo. Il campo `latenza (ms)` del trasporto ritarda il
cursore della latenza d'uscita, che Safari non dichiara: si tara a orecchio.

**Da dove parte il laboratorio.** Non da `base:` — quello e' lo stream a riposo
dello *sweep*, tarato per i render dello sweep — ma da una tabella `DEFAULTS`
nella pagina: grana media (`grain.duration` 0.064), niente dispersione
(`*_range` e `distribution` a 0), niente trasposizione (`pitch.ratio` 1),
`pointer.speed_ratio` 1, `volume` 0, `grain.envelope` gaussian. Un parametro
fuori da quella tabella parte da `base:`, e se manca anche li' dalla sua prima
tacca (`iniziale()`, verificata in `tests/test_graph_js.py`).

Prima di tutto questo viene il `def` del payload, e `lab_data` lo da' alle
manopole nate da un asse dove quella catena cadrebbe su un valore che l'engine
rifiuta: un asse **senza tacche** parte dal suo `baseline` (senza, la pagina
ripiegava su 0, e `density: 0` e' fuori bounds), e un parametro in
un'**unita' dichiarata** dal `base:` (`grain.duration_unit: samples` o
`milliseconds`) parte dal `baseline` anche con le tacche, perche' i `DEFAULTS`
sono in secondi e lo 0.064 diventava 0.064 campioni. Altrove valgono i
`DEFAULTS`: la grana media in secondi e' una scelta della pagina, e valida.
Il canarino (`tests/test_graph_js.py`) esegue la `iniziale()` vera sul payload
di ogni studio del corpus e chiede all'engine (`bounds.violation`) se il
valore di partenza e' ammesso: prima di questo, il primo render moriva su
`1-50smp`, `brano01*` e tutti gli `stack_*`.

**Undo/redo.** `cmd+Z` annulla, `cmd+shift+Z` rifa (`ctrl` fuori da macOS).
Lo stato che si annulla e' tutto il lavoro: i breakpoint, il loop, il punto
selezionato e **i valori a schermo non ancora salvati sul breakpoint** — sono
lavoro come gli altri. Si registra in `labInfo`, dove ogni modifica va a
finire, tranne durante un gesto (`GESTO`): un trascinamento e' un passo solo,
non cento. Dentro un campo di testo `cmd+Z` resta l'undo del testo. Aprire un
file o fare `nuovo` azzera la storia.

**Il render suona i breakpoint, non lo schermo.** Un valore scritto nel campo
e non confermato — `salva modifica`, `applica a tutti` o `+ breakpoint` — nel
documento non c'e' (la riga di stato lo dice: `non salvati sul breakpoint N`),
e rendere senza dirlo faceva sentire un'altra cosa da quella a schermo.
`rendi e ascolta` percio' chiede prima se scartarlo (`primaDelRender`): «si'» lo
scarta — lo schermo torna al breakpoint, ed e' un passo dell'undo — e rende;
«no» non rende e lascia i valori nei campi, da mettere nel documento nel modo
che si vuole: le tre strade danno documenti diversi, e il laboratorio non
sceglie al posto di chi compone. Accanto al render c'e' **`scarto
automatico`**: acceso, la risposta e' «si'» senza chiedere; spento a ogni
apertura della pagina. In tutti e due i casi la riga di stato dice cosa e'
stato scartato. Vale per `rendi e ascolta`, e per il `sovrascrivi` di un
render rimasto in attesa sulla domanda del file cambiato: quella domanda non
ferma la tastiera, e un valore scritto nel frattempo nel render non ci sarebbe
come in qualunque altro — con «no» il render non parte e la domanda resta
aperta. `salva` scrive i breakpoint come prima, senza chiedere, e i valori
restano nei campi; il suo `sovrascrivi` pure. La rilettura di un file
cambiato su disco (sopra, «Due editor, un file»), che azzera la storia, non
li butta in silenzio in nessuno dei due casi: dopo la domanda del render non
ce ne sono piu', e su `salva` contano come lavoro proprio, quindi si chiede.
Con `segui il render` acceso lo schermo e' la lettura al cursore, non un
valore scritto: li' non si chiede niente (`aSchermo`, sotto).

**I tempi sul documento seguono il suo `time_mode`.** Nella pagina i tempi
dei breakpoint sono frazioni dello stream, ma l'engine li legge cosi' solo con
`time_mode: normalized`; senza, sono secondi. Decide lo stream: quello
aperto (#87), o il `base:` dello studio sul foglio bianco. Con `normalized` i
tempi escono frazioni, altrimenti `labView` li scrive in secondi
(`scalaTempi`, `inSecondi`), e riaprendo `carica` legge da una copia dello
stream coi tempi in frazioni (`tempiFrazione`) — lo stream aperto (`APERTO`)
resta com'e' scritto, e un inviluppo non toccato esce nei suoi secondi di
prima. Cosi' gli inviluppi che lo stream ha gia' restano nella loro
convenzione: forzare `time_mode: normalized` sarebbe stato piu' semplice, ma
li avrebbe riletti in frazioni. Vale per tutto cio' che sta sui breakpoint:
numerici, voci, loop, la `curve` di `grain.envelope`, la progressione, e ogni
forma che `curva` legge (#88): i punti di un `{type, points}`, i punti
`{t, v}` e una `curve` scritta `{type, points}`, che l'engine scala come gli
altri. Prima
la pagina contava sul `time_mode: normalized` del `base:`, che oggi tutti gli
studi dichiarano: su uno studio senza, una rampa di 30 s si schiacciava nel
primo secondo. Nata qui come deviazione da mare-nostrum, che poi l'ha ripresa
(DMGiulioRomano/mare-nostrum#9); verificata in `tests/test_graph_js.py`
(foglio bianco) e in `tests/test_lab_documento.py` (uno stream aperto in
secondi, anche col suo `{type: cubic}`, coi punti `{t, v}` e con la `curve`
della finestra a dict).

**Il tempo di un breakpoint si scrive.** La riga `tempo (0-1)` in cima ai
parametri mostra la x normalizzata del punto selezionato e la accetta digitata:
vale subito, come il trascinamento, e riordina i punti (non passa da `salva
modifica`, che riguarda i valori).

**Dove si scrive, la tastiera è di chi scrive.** Con il focus in un campo
(o in un menu) gli scorciatoi della pagina si fanno da parte: frecce per
muovere il cursore, shift+frecce per selezionare, barra spaziatrice per lo
spazio, backspace per una cifra, `cmd+Z` per l'undo del testo. Fuori dai campi
tornano a valere trasporto (spazio), undo e `delete`. La guardia è una sola,
`inCampo()`, chiamata da tutti i gestori.

**Il lucchetto della durata.** Le x dei breakpoint sono normalizzate, quindi
cambiare `durata (s)` cambia il significato di ognuna: lo stesso 0.5 è 15 s in
uno stream di 30 e 5 s in uno di 10. Il bottone sulla riga della durata sceglie
cosa deve succedere.

- **aperto** (default) — i punti restano dove sono e si stirano con lo stream.
  È quello che il laboratorio ha sempre fatto.
- **chiuso** — i punti tengono il loro tempo **in secondi** e si ridispongono:
  `t' = t * durVecchia / durNuova`. È il `freezeEnvOnResize` di PGE-ui
  (`rescaleStreamEnvelopes` in `src/lib/envelope-utils.js`), stessa formula.

Accorciando, i punti che finiscono oltre la nuova fine escono, ma lasciano il
punto in cui l'inviluppo **tagliava** il bordo, interpolato (`bpFra`) — se no
la coda resterebbe piatta sull'ultimo valore rimasto; è la stessa cura del
`truncateEnvArray` di PGE-ui. Il valore del punto di chiusura e' quello della
curva dei breakpoint letta come l'engine (`valoreA`): un `step` sul punto di
partenza tiene il suo valore, una `cubic` resta la cubica. Quanti ne sono
usciti lo dice la riga di stato.

La durata entra nella storia dell'undo: riportare indietro i breakpoint senza
di lei lascerebbe i tempi in secondi diversi da quelli ripristinati. Verificato
in `tests/test_graph_js.py`.

**Limite dichiarato: il lucchetto muove solo i breakpoint.** Quindi solo gli
inviluppi che il laboratorio riscrive da li'. Quelli che uno stream aperto
conserva senza leggerli (#87) — `grain.read_direction`, un parametro che su
quella pagina non e' una manopola (il `fill_factor` del brano aperto su
`1-10ms`), le forme che `curva` non legge — restano com'erano scritti, nei
tempi del loro `time_mode`, e in due casi su quattro non vanno piu' d'accordo con gli altri:
con `time_mode: normalized` e il lucchetto chiuso si stirano con lo stream
mentre gli altri tengono i secondi; senza `time_mode` (tempi in secondi) e il
lucchetto aperto tengono i secondi mentre gli altri si stirano. E' lo stesso
in mare-nostrum: la correzione va decisa li' e poi riportata, come il resto
della pagina.

**Seguire il render.** Sotto il lucchetto c'e' `segui il render`: acceso,
mentre suona i parametri smettono di mostrare il breakpoint selezionato e
mostrano **dove sono adesso** — gli inviluppi letti al tempo del cursore, con
la stessa interpolazione dei breakpoint (`bpFra`, via `bpA`: la curva dei
breakpoint letta come l'engine, cubica compresa), l'estremo fuori
dagli estremi. E' una lettura: non tocca i breakpoint, non entra nell'undo, e
spegnendolo si torna al punto selezionato (`mostraBp`). Vale solo sul render
dello stream, non sull'ascolto di un sample. Verificato in
`tests/test_graph_js.py`. Per la stessa ragione la lettura non e' un valore
a schermo non salvato: `cambiati()` la vedrebbe diversa dal breakpoint
(`mostraSegui` la riscrive a ogni frame, anche in pausa), e chi chiede se
scartare i valori o li conta come lavoro da perdere passa da `aSchermo`, che
col render seguito non ne ha. La condizione e' una sola, `segue()`, per chi
scrive la lettura e per chi la riconosce.

**Selezione multipla.** Trascinando sul **vuoto** della linea dei breakpoint
si disegna una banda, come su una scrivania, e i punti che ci cadono dentro
(estremi compresi) restano selezionati — anello attorno, e il conto nella riga
di stato. Un click a vuoto la scioglie. Sul punto no: lì il trascinamento è
già il suo, lo sposta nel tempo.

`delete` (o `backspace`) toglie: i selezionati se c'è una banda, altrimenti il
punto corrente — cioè quello che `togli` ha sempre fatto. Dentro un campo di
testo resta la cancellazione del testo. La selezione non entra nell'undo
(selezionare non modifica il documento) e si azzera su undo, `nuovo` e `apri`,
dove i breakpoint che tornano sono altri oggetti. Verificata in
`tests/test_graph_js.py`.

**Generare breakpoint a mucchio.** Il blocco `genera breakpoint` (chiuso
finché non serve, sotto i bottoni) prende un tratto dell'asse — `da`, `a`,
`quanti` — e ci mette n punti disposti in uno di tre modi.

- `regolare` + **`ratio`**: la ragione con cui ogni passo sta al precedente.
  A **1** i passi sono uguali (equidistanti); **>1** crescono e i punti si
  addensano in principio; **<1** calano e si addensano alla fine. La
  geometrica non è un modo a parte, è il valore `ratio = (b/a)^(1/(n-1))` —
  quello per cui resta costante il rapporto fra un *valore* e il successivo.
  Gli estremi ci cadono sempre sopra per costruzione, e lo zero non è più un
  caso vietato.
- `random (uniforme)` — pescati, tutti i valori ugualmente probabili.
- `random (gaussiana)` — pescati, centro dell'intervallo come media e tre
  sigma sugli estremi, code tagliate sulla maschera.

Dopo la generazione il punto corrente è l'ultimo generato e **i valori a
schermo lo seguono** (`mostraBp`), come quando si clicca un punto: se restassero
quelli di prima, `cambiati()` li segnerebbe come "non salvati" su un breakpoint
che nessuno ha toccato. Vale anche dopo `togli`, che sposta il corrente su un
altro punto.

Il campo `ratio` si spegne sui due modi che pescano: lì non vuol dire niente.
I tempi si ordinano prima che i valori vengano assegnati, così una rampa segue
il tempo anche con tempi casuali.

Con `+ parametro` si aggiunge una **regola**: parametro, `min`, `max` (la
maschera, prefillata con le tacche dello `study.yml`), lo stesso menu dei
quattro modi, e un `passo` facoltativo che quantizza a multipli — il passo
comanda, quindi con un `max` che non è multiplo l'ultimo punto resta sotto.
Nelle regole c'e' un quarto modo, **`tacche dello study.yml`**: niente passo
da indovinare, i valori sono le tacche di quel parametro, una per breakpoint
nell'ordine della lista, a partire dalla prima che non sta sotto `min`.
Dove si arriva lo dice `quanti`, non un `max`: finite le tacche, i punti che
avanzano tengono l'ultima. Il `passo` li' e' un salto sull'indice della
lista (2 = una tacca si' e una no; vuoto = 1). `max` e `ratio` si spengono, e sui
parametri senza tacche (volume, pan, e gli assi che non si enumerano) il modo
non c'e'. Verificato in
`tests/test_graph_js.py` (`tacche()`).
Un parametro senza regola prende il valore che ha a schermo, come `+ breakpoint`.
I punti generati si aggiungono a quelli che ci sono (non li sostituiscono) e
sono **un passo solo di undo**. La matematica è tutta in `riempi()`, verificata
in `tests/test_graph_js.py`.

**I numerici si scelgono E si scrivono.** Ogni parametro numerico
(`grain.duration`, `grain.duration_range`, `fill_factor`, `pitch.ratio`,
`pitch.range`, `pointer.speed_ratio`, `pointer.offset_range`, `distribution`,
`volume`, `pan`, `pan_range`) ha due controlli sulla stessa riga: il **campo** che tiene il valore
e, accanto, il **menu `▾` delle tacche** dello `study.yml`. Sceglierne una la
scrive nel campo e il menu torna al suo `▾`: il valore buono e' uno solo,
quello scritto. Nel campo si puo' digitare anche un valore che fra le tacche
non c'e'; la virgola vale il punto, e un campo vuoto o illeggibile tiene il
valore del breakpoint invece di scrivere NaN (`tests/test_graph_js.py`).
I limiti di `bounds_for` non bloccano il campo, restano come tooltip.
**Volume, pan e pan_range** sono senza menu (`free: true`): non hanno tacche,
sono aggiustamenti continui. Da #77 porta quel marcatore anche un asse il cui
generatore non si enumera (una banda senza `n`): il campo c'e', il menu no.
I categoriali (sample, finestre) restano menu chiusi.

## Le voci nel laboratorio

Il blocco `voices:` dell'engine sta sotto i parametri, un `<details>` chiuso
per asse: `voci` (num_voices, scatter) e poi pitch, onset_offset, pointer, pan.
Ogni asse ha il suo menu `strategy`, dove `off` non e' una strategia
dell'engine ma **l'assenza del blocco**, ed e' il valore di partenza. Sulla
linguetta compare la strategia accesa, cosi' si vede cosa e' in gioco senza
aprire. Le righe che la strategia scelta non usa spariscono: `base` sotto una
`linear` non e' una manopola morbida, e' la manopola di un'altra strategia.

Strategie e parametri sono quelli di PGE-ui (`src/components/VoicesSection.jsx`)
— pitch `step | range | chord | chord_progression | stochastic | spectral`,
onset `linear | geometric | stochastic`, pointer `linear | stochastic`, pan
`range | stochastic | step`. **Cosa si automatizza lo decide l'engine, non
l'estetica:** `_parse_strategy_kwarg` (`core/stream.py`) fa diventare envelope
qualunque kwarg envelope-like, quindi `step`, `pitch_range`, `max_offset`,
`base`, `pointer_range`, `spread`, piu' `num_voices` e `scatter`, stanno sui
breakpoint come tutti gli altri numerici, col loro menu di interpolazione.
`strategy`, `unit`, `chord`, `voice_leading`, `max_partial` e il flag
`normalized` sono struttura, e restano fissi per lo stream.

L'eccezione e' **`chord_progression`**, dove l'accordo E' una funzione del
tempo: si sceglie per breakpoint come `grain.envelope`, e sul documento diventa
`progression: [[t, accordo], ...]`. Un accordo ripetuto non apre un passo
nuovo — dura finche' non cambia — e il **rivolto** e' il terzo elemento del
passo, scritto solo quando non e' lo stato fondamentale e limitato alle note
che quell'accordo ha. Con `chord` invece il rivolto e' uno scalare: vale
quello del primo breakpoint. Il tipo di interpolazione del punto diventa
l'`interp` della progressione (`linear`/`cubic` glissando, `step` a blocchi).

Sul documento ci va solo quello che l'engine legge davvero (`vociDoc`): gli
assi spenti spariscono, di ogni blocco restano le chiavi della sua strategia,
`unit: edo` diventa `{edo: N}` col numero del campo accanto, `normalized`
diventa il booleano, e un `voices:` con una voce sola e nessuna strategia non
si scrive affatto. Il round-trip e' verificato (`tests/test_graph_js.py`).

## Gli inviluppi realizzati (sotto lo spectroscope)

Dopo un render del laboratorio, sotto lo spectroscope compaiono **le curve che
lo stream ha davvero percorso**, come la corsia di uno stream nella partitura
(`ScoreVisualizer._draw_envelopes`). Non sono gli inviluppi che hai scritto:
vengono dalla IR, cioe' dallo stream caricato dall'engine, quindi dentro ci
sono anche le **curve derivate** — `effective_density`, il quoziente
fill_factor/grain_duration che il motore calcola a ogni onset e non conserva —
e gli **offset per-voce** (`voice_pitch_offset__v1`, ...), che non stanno nel
documento perche' sono il risultato della strategia, non la strategia.

Le due funzioni sono quelle della partitura, non una riscrittura:
`envelope_extractor.get_stream_envelopes` dice quali curve ha lo stream,
`envelope_display` quanto sono alte. Ogni curva scala sulla **propria**
escursione (nessun range fisso: e' l'auto-zoom della partitura), il pan sul
giro. La legenda sotto dice il colore, il nome e l'escursione vera
(`10.0ms … 200ms`), che e' l'unica cosa che una curva normalizzata non puo'
mostrare da se'.

Il conto lo fa il server dopo il render (`engine_bridge.stream_analysis`,
chiamato da `_analisi` in `serve.py`) ricaricando lo YAML appena scritto, e
le curve tornano nella risposta di `POST /render` gia' campionate e
normalizzate: la pagina tira una linea e basta. Le **costanti restano fuori**
(`show_static=False`), come nella partitura: qui si guarda cio' che si muove.

**Gradini esatti, e i breakpoint.** La curva non arriva come una griglia di
campioni ma come la spezzata gia' fatta (`pts`), perche' un segmento `step`
campionato fitto resterebbe una rampa ripidissima — due pixel di pendenza
invece di una verticale. La regola e' quella della partitura
(`drawstyle='steps-post'`) ma applicata **per segmento**, perche' l'engine
tiene l'interpolazione sul segmento (`Envelope.segments`): un `step` da' due
punti, l'angolo, e il salto lo chiude il primo punto del segmento dopo; una
`linear` o una `cubic` restano campionate fitte, tante quanto la loro quota
dei 600 punti, cosi' la S di una cubica corta non diventa una spezzata.
Tutto in `_spezzata` (`engine_bridge.py`), verificata in
`tests/test_engine_bridge.py`. Arrivano anche i **breakpoint** (`bp`), che la
pagina segna con un quadratino: sulle curve che l'engine campiona da se'
(`effective_density`, gli offset per-voce) sono fitti, ed e' giusto che si
veda che sono campionate e non scritte.

Il pannello e' l'asse del tempo del file, quindi si clicca per cercare come
sonogramma e forma d'onda, e il cursore corre anche li'. Sparisce appena si
ascolta un sample: li' non sarebbero le curve di niente.
Le curve occupano la frazione di larghezza che lo stream occupa nel file
(la coda dell'ultimo grano puo' allungarlo), verificata in
`tests/test_graph_js.py`.

Sono la realizzazione **che ha suonato**, non un'altra estrazione, anche con
una strategia stocastica: il documento porta un `seed` e lo `stream_id` del
file (#89) e l'analisi ricarica quello stesso YAML, quindi l'RNG
`(seed, stream_id, componente)` ripesca le stesse sequenze. L'unico caso in cui
non torna e' un documento senza seed su uno studio senza seed, dove il
laboratorio non ne inventa uno: li' lo dice la riga di stato, e il chip accanto
al nome del file legge `senza seed`.

**L'altezza dei pannelli di analisi** e' quella dell'attributo `height` del
canvas e basta: `width:100%` da solo la lascerebbe al rapporto fra gli
attributi della bitmap (`height:auto` su un elemento rimpiazzato), e con la
bitmap ancora larga 300 — nessun audio caricato — una colonna larga stirava il
sonogramma per mezzo schermo. La riga che la fissa sta nel JS, non nel CSS,
cosi' i numeri restano scritti una volta sola (nell'HTML).

## I grani (sotto gli inviluppi)

Sotto le curve, l'altro pannello della partitura: il **piano dei grani**
(`ScoreVisualizer._draw_grains_full`). x e' il tempo d'uscita, y la posizione
di lettura nel sample — l'asse su cui la partitura mette la forma d'onda del
file — l'altezza di un grano e' la porzione di buffer che percorre davvero
(`read_span`, durata per |pitch_ratio|, verso il basso se legge all'indietro),
il colore la sua altezza sulla stessa colormap divergente auto-zoomata, e
l'opacita' il volume. Tutto da `grain_visuals`, che e' dove quella mappa vive:
qui non si riscrive.

Il conto lo fa il server dopo il render, nello **stesso caricamento** delle
curve (`engine_bridge.stream_analysis`, che ha preso il posto di
`stream_envelopes`): materializzare gli stream e' la parte cara, e chiederlo
due volte raddoppierebbe l'attesa di ogni ascolto.

Sono decine di migliaia di grani, e per questo:

- non arrivano come oggetti ma come **colonne parallele** di numeri (`x`, `w`,
  `y`, `h`) piu' un indice `k`; il colore non viaggia per grano, e' una
  `palette` di 128 tinte (32 tacche di pitch x 4 di volume) mandata una volta;
- sopra `GRANI_MAX` (40000) si **decima** — uno ogni N, e la legenda dice
  quanti erano: un canvas largo mille pixel non ha dove mettere il
  centomillesimo grano;
- il grano e' una **colonna**, non la freccia ne' la silhouette della finestra:
  a questa scala e' largo un paio di pixel, e la partitura stessa ripiega sulla
  freccia sotto i tre a 100 dpi (`window_shape_min_mm`, 0.762 mm sulla pagina;
  fino alla PGE #280 si contava in pixel, `window_shape_min_px`). La freccia
  tornerebbe utile solo con uno zoom sull'asse dei tempi, che il pannello non
  ha;
- si disegna **un `Path2D` per tinta**, non per grano: `fillStyle` cambia 128
  volte invece di 40000, ed e' li' che sta il costo di un canvas 2D.

A sinistra, in verticale, c'e' la **forma d'onda del sample**: senza, il piano
dice dove il pointer legge ma non cosa c'e' li'. E' la corsia `ax_wave` della
partitura (`_draw_waveform_full`) — stesso asse y dei grani, x l'ampiezza —
disegnata su un canvas suo accanto a quello dei grani, cosi' il cursore e il
seek restano in percentuale sulla sola larghezza del piano. I campioni sono
quelli veri, presi da `/samples/` e tenuti nella stessa cache degli ascolti:
sentire il sample dopo averlo visto non ridecodifica niente. Il nome del file
viaggia nel payload (`sample`), l'audio no.

**Dove si legge adesso.** Sulla forma d'onda corre una riga orizzontale,
perpendicolare al cursore rosso del tempo e dello stesso colore: e' lo stesso
istante letto sull'altro asse. Non e' un dato in piu' — sono i grani vivi in
quell'istante. Un grano percorre il suo tratto di buffer mentre dura, quindi
al tempo t legge `y + h * (t - onset) / durata`, non il pointer d'attacco;
fra i grani vivi c'e' un'escursione (offset_range, voci, dispersione del
pointer) e quella diventa la **banda**, con la riga sul centro — cento righe
separate sarebbero cento righe attaccate. Niente grani vivi, niente banda.
Il conto sta in `letturaA`, verificato in `tests/test_graph_js.py`; la
scansione e' lineare su tutti i grani a ogni frame, che su quarantamila
valori tipizzati non si sente.

Come il pannello degli inviluppi: compare solo dopo un render del laboratorio,
si clicca per cercare, il cursore ci corre sopra, e sparisce appena si ascolta
un sample. Tutti e due si ridisegnano alla fine di `analyse`, non appena chi
rende li ha chiesti: stanno sull'asse dei tempi del file, e quella durata la
sa solo l'analisi — che e' asincrona. Disegnati prima, restavano vuoti finche'
un click su un breakpoint non li ridisegnava.

## Diario di ascolto

Il diario è unico per lo studio e vive in `studies/ascolto/`:

```
studies/ascolto/
├── YYYY-MM-DD.md   ← log della giornata, diario di bordo in prosa
├── index.md        ← sintesi cronologica, aggiornata su richiesta
└── riepilogo.md    ← tabella consolidata regioni/transizioni, aggiornata su richiesta
```

Un solo file per giorno: `YYYY-MM-DD.md`. Se in una giornata ci sono più
sessioni di ascolto, non si creano file separati né suffissi — si aggiungono
come sezioni `## Sessione N — <tema> (scala: 1-10ms, sample: ...)` dentro lo
stesso file, in ordine cronologico. La **scala** (il nome della cartella, es. `1-10ms`/`1-50smp`/`stack_1-50smp`)
e il `sample` stanno nell'heading di sessione, non nel frontmatter.

Il log è **prosa libera**. Nel descrivere un oggetto in ascolto, il filo
ricorrente è: **cosa** si ascolta → **range dove il percetto resta uguale**
(plateau) → **range dove cambia** (transizione) → **plateau successivo**. Così
scrivendo si mappano da sé regioni e transizioni.

### Creare il log di oggi

Quando l'utente dice "crea il log di oggi" o simile:

1. Recupera l'hash con `git rev-parse --short HEAD`
2. Crea `studies/ascolto/YYYY-MM-DD.md` con frontmatter minimo:

```yaml
---
data: YYYY-MM-DD
studio: study01
study_yml_commit: {hash}
---
```

3. Corpo vuoto — lo scrive l'utente in prosa, in sezioni `## Sessione N — <tema>
   (sample: ...)` se la giornata ha più sessioni.

### Rispondere a "dove eravamo"

Quando l'utente chiede "dove eravamo" o simile: leggi `promemoria.md`
(sezione "Da fare"), gli ultimi 2-3 log in `studies/ascolto/` e l'ultimo
commit. Riporta cosa è stato fatto di recente, cosa è rimasto aperto
(sessioni di log vuote o a una riga) e le voci non fatte del promemoria.

### Aggiornare index e riepilogo

Quando l'utente lo chiede, leggi tutti i log `YYYY-MM-DD.md` e rigenera:
- `index.md` — cronologia + temi emergenti;
- `riepilogo.md` — tabella `sample | tipo | density | grain.dur | percetto`, dove
  `tipo` è `plateau` (range dove resta uguale) o `transizione` (bracket `a→b`
  sull'asse mosso).
