# Protocollo comune dei modelli (calcio)

Tre modelli indipendenti, stesso protocollo, stesso formato di uscita, così si confrontano alla pari tra loro
e con Pinnacle.

| | modello | file |
|---|---|---|
| A | Dixon-Coles dinamico / bayesiano gerarchico | `ml/models/dixon_coles.py` |
| B | Rating (Elo, pi-rating, Glicko) + logit ordinato + Poisson sui rating | `ml/models/ratings.py` |
| C | Gradient boosting (XGBoost) | `ml/models/gbm.py` |

## Dati

- `ml/data/dataset.parquet`, una riga per partita, ordinato per data. Si costruisce con `python3 -m ml.dataset`
  (eseguito da `valuebet/`). Significato delle colonne: `ml/data/DIZIONARIO.md`.
- **Feature consentite**: `casa_*`, `trasf_*`, `diff_*`, `h2h_*`, `arbitro_*`, `lega_*`, `cal_*`, `geo_*`,
  `livello_lega`, `lega`, `paese` (come categorie). I modelli A e B possono usare solo i risultati passati
  (squadre, data, gol, eventualmente `post_*` delle partite **già giocate**, per esempio i tiri per gli xG).
- **Vietate come input**: `target_*` della partita da prevedere, `post_*` della partita da prevedere, e
  **qualsiasi colonna `mkt_*`**. Il mercato serve solo per la valutazione: il modello deve restare indipendente.
- Target: si addestra sul **risultato esatto** (gol casa, gol trasferta, `target_gol_casa`, `target_gol_trasf`).
  Ogni modello produce una distribuzione dei punteggi, da cui si ricavano 1X2 e over/under 2,5.

## Validazione walk-forward (nessuna informazione dal futuro)

- Stagioni `1213`–`1516`: solo riscaldamento e addestramento iniziale (mai valutate).
- Stagioni di verifica: `1617` … `2526` (e `2627`, parziale, dove Pinnacle manca e si confronta con Betfair).
- Per ogni partita si possono usare solo partite con `data` **strettamente precedente**.
  - Modelli che si aggiornano partita per partita (rating, Dixon-Coles dinamico): aggiornamento dopo ogni giornata
    (le partite dello stesso giorno non si vedono tra loro).
  - Modelli che si riaddestrano (XGBoost, bayesiano): riaddestramento almeno a inizio di ogni stagione
    di verifica e, se il costo lo consente, a metà stagione (per esempio il 1° gennaio), sempre e solo su dati precedenti.
- Iperparametri (decadimento temporale, K, profondità degli alberi, ...): scelti **solo** sulle stagioni
  `1415`–`1516` (validazione), poi congelati per tutta la verifica.

## Uscita

`ml/preds/<modello>.parquet` con una riga per partita di verifica (`stagione` ≥ `1617`) e le colonne:

| colonna | significato |
|---|---|
| `match_id` | come nel dataset |
| `p_casa`, `p_pari`, `p_trasf` | probabilità 1X2 (somma 1) |
| `p_over25` | probabilità di più di 2,5 gol |
| `lam_casa`, `lam_trasf` | gol attesi |
| `p_s_{h}_{a}` per h, a = 0…6 | probabilità del risultato esatto (49 colonne; oltre 6 gol si accorpa nella cella 6 di quel lato) |

Le probabilità dei punteggi sommano a 1 e sono coerenti con 1X2 e over 2,5.

## Valutazione (`python3 -m ml.evaluate`)

Per stagione e in totale: log-loss 1X2, RPS, Brier, log-loss over 2,5, log-loss del risultato esatto,
calibrazione, distanza (KL) da Pinnacle in apertura e chiusura, test di combinazione con Pinnacle
(il modello aggiunge informazione?), Diebold-Mariano tra modelli, capacità di prevedere il movimento
della quota Pinnacle dall'apertura alla chiusura.

## Risorse

La macchina ha 4 CPU e 15 GB di RAM, condivisi tra i tre modelli: ogni modello usa al massimo 1-2 thread
(`OMP_NUM_THREADS`, `n_jobs`, `cores`) e deve finire in tempi ragionevoli (indicativamente meno di un'ora).
