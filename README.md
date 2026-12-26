# granulation-studies

Ciclo di studi compositivi sui parametri dell'elaborazione granulare.

Framework di **ricerca compositiva** sopra
[PythonGranularEngine](https://github.com/DMGiulioRomano/PythonGranularEngine)
(incluso come git submodule in `engine/`). Permette di esplorare metodicamente
lo spazio dei parametri del motore granulare, curare i risultati interessanti,
organizzarli in *stati* con una loro dinamica, e comporre brani come percorsi tra
quegli stati — il tutto producendo YAML che l'engine compila in audio.

## Pipeline

```
study.yml ──sweep────▶ yaml/sweep/*.yml ───────────┬─render──▶ audio + partitura
          ──stack────▶ yaml/stack/stack.yml ───────┤       │
          ──versions─▶ yaml/versions/versions__*.yml┤       │
          ──percorso─▶ yaml/percorso/percorso.yml ─┘       │
                              (ascolto + tag manuali)
                                          ▼
                                     results.yml ──┐
                                                   ▼
                                     states.yml ──matrix──▶ kinship.json
                                          │
                  composition.yml ──compose──▶ final.yml ──render──▶ brano
```

Vedi `docs/methodology.md` per il modello concettuale completo e i formati file.

## Avvio rapido

```bash
make setup                              # venv + submodule + dipendenze
make samples                            # symlink in samples/ al corpus di PythonGranularEngine
# lo studio chiede un sample per nome (es. corpus.wav): se nel corpus non c'e',
# mettilo in samples/ a mano (vedi samples/README.md)
make sweep   STUDY=1-10ms
make stack   STUDY=1-10ms
make render  STUDY=1-10ms
make describe STUDY=1-10ms
# cura generated/base/results.yml (kept/tags), poi compila states.yml
make matrix  STUDY=1-10ms
make compose STUDY=1-10ms
make render-final STUDY=1-10ms
```

## `for_each:` — n valori del parametro, n file

Gli `axes:` di uno studio scorrono **dentro** il file: ogni valore è un plateau
dello sweep, e ogni asse in più moltiplica la durata. Un terzo asse
triplicherebbe il file, e il confronto fra `distribution: 0` e
`distribution: 1` finirebbe a minuti di distanza dentro lo stesso ascolto.

`for_each:` è l'asse **esterno**: non allunga il file, ne fa uno per valore.

```yaml
for_each:
  base.distribution: {values: [0, 0.5, 1]}   # 3 render dello stesso sweep
```

```bash
study 1-10ms                                # genera e apre tutte le combinazioni
COMBO=distribution=1 study 1-10ms           # solo la fetta a distribution 1
make where STUDY=1-10ms                     # dove si sta scrivendo, una riga per combinazione
```

Ogni combinazione ha il suo albero completo sotto
`generated/<studio>/distribution=0.5/`, con dentro anche lo snapshot dello
`study.yml` patchato che l'ha prodotta e i suoi `.sv` (la label è nel basename:
Sonic Visualiser identifica la sessione dal nome, e con due `.sv` omonimi la
seconda non si apre — proprio il confronto per cui gli assi esterni esistono).
Senza `for_each:` l'albero resta quello piatto di sempre,
`generated/<studio>/`.

`COMBO` taglia una **fetta**: i vincoli sono segmenti di label separati da
`__`, in and fra loro (`COMBO=griglia=rada__distribution=0.5`), e il match è
per segmento intero (`distribution=0` non prende `distribution=0.5`). Con più
assi esterni le combinazioni sono decine e generarle tutte non ha senso: il
documento dichiara lo spazio, `COMBO` sceglie cosa materializzare oggi.

Le chiavi sono path su tutto il documento, non solo su `base:` — quindi
funziona anche dove un asse interno non potrebbe esistere: `stack.seed` (cinque
realizzazioni della stessa camminata stocastica), `percorso.arco` (la stessa
legge distesa su tre durate), `axes.*.values` (due griglie diverse dello stesso
studio, anche su un asse dotted come `grain.duration`). Per gli override non
scalari serve un nome:

```yaml
for_each:
  griglia:
    fitta: {axes.grain.duration.values: [0.001, 0.002, 0.005, 0.01]}
    rada:  {axes.grain.duration.values: [0.001, 0.01]}
```

Dettagli, guardie e forme in `docs/study-yml-reference.md`. Togliere un valore
dal blocco non cancella la sua cartella: resta lì con l'audio già ascoltato,
segnalata come orfana dal render (e da `make prune`, che non ci entra).

> Dopo un aggiornamento del repo, la funzione `study` già caricata in una shell
> aperta resta quella vecchia: il precmd di `setup.sh` ricarica
> `.zsh_completions/` solo al cambio di repo. Per prendere la nuova senza
> riaprire il terminale: `source .zsh_completions/_study`.

## `make prune` — lo sweep che lo studio non genera più

Il render è **incrementale**, ma rende tutto ciò che trova sotto `yaml/`, e lo
sweep non cancella. Quando **cambi** il valore di un asse (nelle varianti
discrete il valore è nel nome del file: `0.7` che diventa `0.75`), o togli un
asse o una stream, lo sweep scrive le varianti nuove e lascia le vecchie — le
segnala come orfane, ma non le tocca — e finché il vecchio YAML resta, il
render lo tratta come una variante viva.

```bash
make prune STUDY=1-10ms            # elenca YAML e audio dello sweep di prima, con il peso
make prune STUDY=1-10ms APPLY=1    # li cancella
```

Il confronto è con ciò che lo `study.yml` **genera oggi**, non con il disco:
uno studio a cui hai tolto il blocco `sweep:` non ne genera nessuno, quindi
tutto il suo sweep è residuo. Gli stem (`<mix>__<stream>.aif`) seguono il mix
da cui nascono: se ne vanno con lui. Per togliere anche quelli delle varianti
vive — per le varianti dello sweep, uno stream solo, sono una copia del mix —
aggiungi `STEMS=1`. Con la cache attiva il render non li rifà finché la
variante non cambia (o con `FORCE=1`). Le cartelle che restano vuote (quelle
di una stream tolta) se ne vanno con i loro file.

Senza `APPLY` non si cancella niente, e `APPLY` si accende solo con `1`,
`true` o `yes`: `APPLY=0` elenca e basta. Con `for_each:` gira su ogni
combinazione (`COMBO=` restringe, come per gli altri target) e nomina le
combinazioni che il blocco non dichiara più, senza entrarci. Restano fuori
`stack`/`versions`/`percorso`, la cache, le partiture e le sessioni `.sv`.
Quelle delle varianti tolte restano in `sv/sweep/` e aprono un audio che non
c'è più, anche dalla funzione `study`, che apre tutto `sv/sweep/`: vanno
tolte a mano.

## Il laboratorio del singolo stream (`make serve`)

Lo sweep fa sentire gli assi in fila; il laboratorio fa l'inverso: si compone
**uno** stream a breakpoint, lo si rende al volo e lo si ascolta e guarda.

```bash
make serve STUDY=10-50ms            # scrive la pagina, la serve e la apre in Safari
make serve STUDY=10-50ms PORT=8001  # su un'altra porta
```

`make serve` scrive `generated/<studio>/graph.html` (`make graph`, una pagina
per studio anche con `for_each:`) e avvia `granstudies serve` su
`http://localhost:8000`, solo su `127.0.0.1`. Un server rimasto orfano da una
sessione precedente si chiude da solo; una porta tenuta da un altro programma
non si tocca, e il messaggio dice chi la tiene.

- **Parametri.** Le tacche fra cui si sceglie sono quelle dello `study.yml`:
  gli assi del documento, quelli dentro `streams:` e gli assi esterni
  `for_each: base.*`, con i generatori risolti come li risolve il sweep
  (`values:`, `ramp:`, bande). Di un parametro sono l'**unione** delle sue
  fonti — il laboratorio compone uno stream solo, non una griglia — senza
  doppioni e, se numeriche, ordinate. Un asse i cui valori non si enumerano
  (una banda senza `n`, un `base` che viene da un `let:`) resta una manopola
  da scrivere a mano, come volume, pan e `pan_range`, e parte dal `baseline`
  dell'asse (che e' anche il punto di partenza nelle unita' diverse dai
  secondi, `samples`/`milliseconds`); i sample sono i file
  della cartella dei sample. Lo stream a riposo e' il `base:` del documento.
- **Breakpoint.** `+ breakpoint` fotografa tutti i parametri a un tempo;
  interpolazione `linear`/`cubic`/`step` per tutti, per breakpoint o per
  parametro; `genera breakpoint` ne mette n in un tratto (regolari, casuali o
  sulle tacche dello `study.yml`); undo/redo, selezione a banda, lucchetto della
  durata.
- **Anche:** le voci (`voices:`), `grain.envelope` automatizzato come
  `{states, curve}`, start e loop del pointer (il loop si disegna sulla forma
  d'onda del sample).
- **File.** Il progetto è lo YAML stesso, un documento engine puro: `nuovo`,
  `apri…`, `apri recente…`, `salva`, `salva con nome…` con i pannelli nativi di
  macOS, dove si vuole sul disco; l'audio (`.aif`) nasce accanto, con lo stesso
  nome. Senza un file scelto, tutto va in `generated/<studio>/live/`. Aperto e
  risalvato, uno stream resta lo stesso: il laboratorio ci scrive sopra solo
  cio' che conosce e che e' stato toccato, e il `base:` dello studio vale solo
  per il foglio bianco. Gli inviluppi si leggono come li legge l'engine, il
  `{type, points}` di PGE-ui compreso. Se intanto il file è cambiato su disco
  (lo stesso stream aperto in PGE-ui) non si sovrascrive in silenzio: senza
  modifiche proprie si rilegge, altrimenti si sceglie `ricarica` o
  `sovrascrivi`; se non c'è più, `ricrea` o `salva con nome…`.
- **Valori a schermo.** Il render suona i breakpoint: se ci sono valori scritti
  nei campi e non salvati sul breakpoint, `rendi e ascolta` chiede prima di
  scartarli (`scarto automatico` risponde sì da solo).

Dopo il render, a destra:

| vista | cosa mostra |
|---|---|
| sonogramma | x tempo, y frequenza: STFT propria, scala lin/log, finestra 256…8192 |
| forma d'onda | picchi min/max per colonna |
| spectroscope | x frequenza (log), y dinamica, in tempo reale |
| stereoscope | goniometro L/R |
| inviluppi | le curve che lo stream ha **davvero** percorso (dall'engine, derivate e offset per-voce compresi) |
| grani | x tempo, y posizione di lettura nel sample, colore = pitch, opacità = volume; accanto la forma d'onda del sample |

**Barra spaziatrice**: play/pausa (fuori dai campi di testo). Si cerca nel
file cliccando su sonogramma, forma d'onda, inviluppi o grani.

`make serve` vale anche sugli studi senza sweep (`stack_*`, `brano*`): il
laboratorio non dipende da quel processo, compone da zero e rende per conto
suo — li' mancano le tacche, non le manopole.

Vincoli: **solo macOS** (`osascript` per i pannelli, Safari che decodifica
AIFF). L'identità dello stream non è una manopola: lo `stream_id` è il nome
del file, il `seed` quello del documento aperto o, se non ne ha, quello dello
`study.yml` (mostrato accanto al nome del file, non modificabile). Così due
render dello stesso documento sono lo stesso audio, e curve e grani sono quelli
che hanno suonato. La descrizione completa, pezzo per pezzo, è in `CLAUDE.md`.

## Il brano (`make brano`)

Un documento engine puro, `brano.yml` in radice, reso dall'engine senza passare
da uno studio.

```bash
make brano                               # brano.yml -> generated/brano/
make brano BRANO=risacca                 # risacca.yml
make brano BRANO_YML=configs/risacca.yml # un percorso qualsiasi
make brano SV=1                          # il mix, con la sessione .sv
```

Di default esce **uno stem per stream** (`brano__<stream_id>.aif`), non il mix:
così la cache rifà solo gli stream ritoccati. `SV=1` rende invece il mix,
sempre per intero. Gli altri flag: `FORMAT=wav|flac`, `VISUALIZE=1` (la
partitura in PDF), `RENDERER=csound`, `JOBS=n` (default: tutti i core),
`FORCE=1` per rifare ogni stem, per esempio dopo aver sostituito un sample
tenendone il nome. Audio, `logs/` e `cache/` stanno tutti sotto
`generated/brano/`, quindi `make clean` li cancella.

## Struttura

- `src/granstudies/` — il pacchetto (uno stadio per modulo).
- `studies/<id>/` — input versionati: `study.yml`, `states.yml`, `composition.yml`.
- `generated/<id>/` — output rigenerabile (git-ignorato).
- `samples/` — corpus audio (file git-ignorati, solo manifest versionato).
- `engine/` — submodule del motore (pin su commit).
- `tests/` — suite pytest (mirror di `src/`); `tests/e2e/` — end-to-end.

## Test

```bash
make tests        # suite veloce: gate obbligatorio prima di ogni commit
make e2e-tests    # end-to-end: study.yml -> CLI -> YAML -> audio
```

Le due suite sono separate. `make tests` gira su unit e golden e non tocca
disco fuori da `tmp_path`. `make e2e-tests` (marker `e2e`, cartella
`tests/e2e/`) parte da uno `study.yml` **su disco** in un repo temporaneo,
passa dalla CLI vera — `sweep`, `stack`, `versions`, `percorso`, `render` — e
dove il submodule `engine/` è inizializzato arriva al file audio, che verifica
non vuoto e non silenzioso. Senza il submodule i test che renderizzano si
skippano da soli, quelli sulla generazione restano.
