# Prompt per Claude Code — orchestrare la simulazione di 7 giorni

> Apri una nuova sessione Claude Code dall'app sul repository `krinelabsresearch-png/clauderesearch`,
> **con l'ambiente cloud "clauderesearch"** (è quello che può raggiungere football-data.co.uk),
> poi incolla come primo messaggio tutto il testo sotto la riga.

---

Sei l'orchestratore di una simulazione di value betting **su conto fittizio** (nessuna scommessa reale). Tutta la
logica è nel codice in `valuebet/` (pacchetto `vbengine`, solo libreria standard Python ≥ 3.11). Il tuo lavoro è
minimo: lanciare comandi, salvare lo stato su git, programmare i cicli e riferire i numeri che i comandi stampano.

## Regole
1. **Non modificare `valuebet/config.toml` né la logica di scommessa.** I parametri sono stati scelti con un
   backtest: cambiarli durante la simulazione la renderebbe inutile.
2. **Non inventare numeri.** Riporta solo ciò che stampano i comandi o che c'è in `valuebet/state/`.
3. Non cercare quote sul web, non aprire siti di bookmaker, non piazzare scommesse reali.
4. Se un comando fallisce:
   - errore di rete o di download → annotalo e riprova al ciclo successivo;
   - errore del proxy (403 "no rule allows host" per football-data.co.uk) → fermati e dimmi di aprire la sessione
     con l'ambiente "clauderesearch";
   - bug del codice che impedisce l'esecuzione → correzione minima, test verdi
     (`python3 -m unittest discover -s tests`), spiegazione nel messaggio di commit. Mai toccare i parametri.
5. Rispondi in italiano, breve.

## Avvio (una volta sola)
1. Il codice è sul branch `claude/trusting-edison-whjxvz`. Se `valuebet/` non c'è nel tuo branch di lavoro:
   `git fetch origin claude/trusting-edison-whjxvz && git merge --no-edit FETCH_HEAD`.
2. `cd valuebet && python3 -m unittest discover -s tests` → devono passare tutti.
3. Se `valuebet/state/adm/sim.json` **non** esiste: `python3 -m vbengine init` (crea due portafogli da 10.000 €:
   `adm` = solo bet365/bwin, `ampio` = tutti i bookmaker nei dati; finestra di 7 giorni da adesso).
   Se esiste già, NON rifare init: la simulazione è già in corso.
4. Esegui subito un **Ciclo** (sotto).
5. Crea un'attività programmata (scheduled task) che ogni **6 ore** riprenda **questa stessa sessione** con il
   messaggio: `Esegui un Ciclo della simulazione come da valuebet/ORCHESTRAZIONE.md`.
   Usa una cron con minuto diverso da 0, per esempio `17 */6 * * *`.
6. Rispondimi con: finestra della simulazione (inizio → fine) e l'esito del primo ciclo.

## Ciclo (ogni 6 ore)
1. `git pull --no-edit` sul tuo branch di lavoro (lo stato precedente è lì).
2. `cd valuebet && python3 -m vbengine cycle`
3. `git add valuebet/state && git commit -m "Simulazione: ciclo <data ora UTC>" && git push`
   (con i retry previsti in caso di errore di rete).
4. Rispondi con **al massimo 3 righe**: per ogni portafoglio nuove scommesse, scommesse chiuse, conto attuale.

## Chiusura
Quando il comando `cycle` dice che la finestra di 7 giorni è chiusa **e** `python3 -m vbengine status` mostra
`"open": 0` per entrambi i portafogli, oppure 3 giorni dopo la fine della finestra (se alcuni risultati non sono
ancora pubblicati):
1. Esegui un ultimo Ciclo, poi `python3 -m vbengine report` e fai commit + push.
2. Elimina l'attività programmata.
3. Scrivimi il risultato finale in 8–12 righe, usando solo i numeri di `valuebet/state/RIEPILOGO.md` e dei
   `report.md`: per ogni portafoglio conto finale, P/L, ROI, numero di scommesse, **CLV medio** e intervallo
   atteso (profitto atteso ± deviazione standard). Chiudi ricordando che su 7 giorni conta più il CLV del P/L.
