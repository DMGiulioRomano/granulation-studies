# samples/ — corpus audio

I file audio **non sono versionati** (vedi `.gitignore`): qui sta solo questo
manifest. Metti i tuoi sorgenti in questa cartella e referenziali per nome nello
`study.yml` (chiave `sample:` dello stream base) e negli stati.

Lo study di esempio `base` referenzia `corpus.wav`: copia qui
un file con quel nome (mono o stereo, qualunque sample rate) per renderizzarlo,
oppure cambia il nome nello studio.

Se il corpus vive in un altro repo (default `../PythonGranularEngine/refs`),
`make samples` ne fa i symlink qui, coi nomi che i file hanno la'; un altro
corpus si indica con `make samples REFS=/path/al/corpus`. I file veri che sono
gia' in questa cartella non li tocca; i symlink rotti li toglie.

## Manifest

| file | descrizione | sorgente |
|------|-------------|----------|
| corpus.wav | (esempio) sorgente granulare | — |
