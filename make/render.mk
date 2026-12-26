# Stadi della pipeline che producono audio/partiture (usano l'engine).

# STEM/CACHE sono attivi di default lato CLI (granstudies render): oltre al
# mix, viene fatta anche una pass STEMS con caching incrementale dell'engine.
# Disattiva esplicitamente con STEM=false / CACHE=false.
STEM  ?= true
CACHE ?= true

.PHONY: render
render: _require-study $(MARKER)
	$(PY) -m granstudies render $(STUDY) --no-score $(if $(FORCE),--force,) $(if $(JOBS),--jobs $(JOBS),) \
		$(if $(filter false,$(STEM)),--no-stem,) $(if $(filter false,$(CACHE)),--no-cache,) $(if $(CACHE_DIR),--cache-dir $(CACHE_DIR),)

.PHONY: render-final
render-final: _require-study $(MARKER)
	$(PY) -m granstudies render-final $(STUDY)

# --- Il brano ---
# Un documento engine puro, fuori dal dominio `studies/`: lo si rende chiamando
# direttamente la CLI dell'engine, senza passare da granstudies. Tutto cio' che
# produce sta sotto generated/brano/, accanto (non dentro) alle cartelle degli
# studi, che seguono generated/<study>/.
#
# Il documento e' brano.yml in radice; un altro si indica col nome
# (BRANO=risacca -> risacca.yml) o col percorso (BRANO_YML=configs/risacca.yml).
# L'audio prende il nome del documento, non quello di BRANO: la cache
# dell'engine tiene un manifest per nome di documento, e due documenti che
# scrivessero gli stessi stem si crederebbero a vicenda gia' resi.
BRANO     ?= brano
BRANO_YML ?= $(BRANO).yml
BRANO_DIR ?= generated/brano
BRANO_EXT := $(if $(filter wav,$(FORMAT)),.wav,$(if $(filter flac,$(FORMAT)),.flac,.aif))
BRANO_OUT ?= $(BRANO_DIR)/$(basename $(notdir $(BRANO_YML)))$(BRANO_EXT)

# La cache incrementale per stream esiste solo in --per-stream, ed e' la
# modalita' utile su un brano lungo che si ritocca uno stream per volta: esce
# uno stem per stream, non il mix. --export-sv vuole invece il mix (l'engine lo
# ignora sotto --per-stream), quindi SV=1 rende in mix.
#
# Una cache per formato: il manifest non sa in che formato sono gli stem, e con
# una sola, dopo un render in wav, gli .aif di prima passerebbero per aggiornati.
BRANO_CACHE = $(BRANO_DIR)/cache/$(patsubst .%,%,$(BRANO_EXT))
BRANO_MODE = $(if $(SV),--export-sv,--per-stream --cache --cache-dir "$(BRANO_CACHE)")

# Tutti i core: l'`auto` dell'engine ne lascia uno libero. getconf e' POSIX,
# funziona su macOS e Linux; se manca si ricade su 'auto'.
BRANO_JOBS ?= $(shell getconf _NPROCESSORS_ONLN 2>/dev/null || echo auto)

.PHONY: _require-brano
_require-brano:
	@if [ ! -f "$(BRANO_YML)" ]; then \
		echo "Errore: il documento del brano '$(BRANO_YML)' non c'e'."; \
		echo "Il default e' brano.yml in radice; un altro si indica con BRANO=<nome> (<nome>.yml) o BRANO_YML=<percorso>."; \
		exit 1; \
	fi

# FORCE=1 butta la cache e rifa' ogni stem. Serve quando cambia qualcosa che il
# fingerprint per stream non vede, come un sample sostituito a parita' di nome.
#
# --orc-path e --incdir valgono solo per RENDERER=csound: i default dell'engine
# sono relativi alla sua radice, e qui si gira da quella del lavoro.
.PHONY: brano
brano: _require-brano $(MARKER)
	$(if $(FORCE),rm -rf "$(BRANO_DIR)/cache")
	@mkdir -p "$(BRANO_DIR)/logs"
	$(PY) engine/src/main.py "$(BRANO_YML)" "$(BRANO_OUT)" \
		--renderer $(if $(RENDERER),$(RENDERER),numpy) \
		--orc-path engine/csound/main.orc --incdir engine/src \
		--samples-dir samples \
		--log-dir "$(BRANO_DIR)/logs" \
		$(BRANO_MODE) \
		--jobs $(if $(JOBS),$(JOBS),$(BRANO_JOBS)) \
		$(if $(FORMAT),--format $(FORMAT),) \
		$(if $(VISUALIZE),--visualize,)
