# valuebet — motore di value betting con simulazione su conto fittizio

Sistema quasi interamente in codice (Python, solo libreria standard): raccoglie quote e risultati, calcola la quota
giusta, sceglie le value bet, dimensiona le puntate, registra le scommesse fittizie, le regola con i risultati
reali e misura il CLV. Un LLM serve solo a lanciare i comandi e programmare i cicli: vedi
[`ORCHESTRAZIONE.md`](ORCHESTRAZIONE.md) per il prompt da dare a Claude Code.

## Come funziona

```
football-data.co.uk ──► quote (bet365, bwin, altri) + Betfair Exchange/Pinnacle + risultati, xG, chiusure
        │
        ├─► Mercato: quota giusta = riferimento sharp senza margine (metodo "power")
        ├─► Modello: Dixon-Coles con decadimento temporale, 50% gol + 50% xG, regressione verso la media,
        │            prior per le neopromosse  →  probabilità 1X2 e Over/Under 2.5
        ├─► Filtri:  ≥3 bookmaker · riferimento sharp liquido (margine ≤ 4%) · quota 1,30–7,00 ·
        │            quota non fuori linea (>20% sopra la mediana = possibile errore palese) ·
        │            il modello deve essere d'accordo (prob. modello ≥ prob. mercato) · EV ≥ 1%
        ├─► Puntate: Kelly 1/4, max 2% del conto per scommessa, 3% per partita, 30% in gioco
        └─► Registro, regolamento, CLV contro la chiusura sharp, report
```

Due portafogli simulati in parallelo, 10.000 € ciascuno:
- **adm**: solo bet365 e bwin, marchi presenti in Italia come concessionari ADM;
- **ampio**: tutti i bookmaker presenti nei dati (anche non ADM), per misurare quanto conta avere più conti.

## Cosa dice il backtest (walk-forward, 22 campionati europei)

Parametri tarati sulla stagione 2024/25 e poi verificati sulla 2025/26 senza ritoccarli.

| Portafoglio | Stagione | Scommesse | ROI | CLV medio |
|---|---|---|---|---|
| adm | 2024/25 (taratura) | 64 | −14,1% | +0,85% |
| adm | 2025/26 (verifica) | 66 | +27,6% | +0,88% |
| ampio | 2024/25 | 451 | +3,0% | +2,65% |
| ampio | 2025/26 | 221 | +20,3% | +1,41% |

Cosa abbiamo imparato:
1. **Il CLV è positivo e stabile in entrambe le stagioni, il ROI no.** Lo stesso metodo passa da −14% a +28% di
   ROI: è varianza. Il CLV è l'indicatore da guardare.
2. **Il modello statistico non batte il mercato** (log-loss 1X2: modello 1,017–1,023 contro mercato sharp
   0,992–0,996). Usarlo per stimare le probabilità (anche al 25%) portava il CLV a −3/−6%: il modello trova
   "value" proprio dove sbaglia. **Usato come filtro** (scommetti solo se è d'accordo) migliora invece il CLV in
   entrambe le stagioni.
3. **Senza un riferimento sharp non si scommette**: usare la media dei bookmaker al suo posto faceva perdere.
4. **Più bookmaker = molte più occasioni e migliori**: 3–7 volte le scommesse e CLV più alto.
5. Con soli bet365 e bwin le occasioni sono poche: circa **1–2 a settimana** su 22 campionati.

## Polymarket come riferimento (backtest `--polymarket`)

Analisi complete, spiegate passo per passo: [`ANALISI_POLYMARKET.md`](ANALISI_POLYMARKET.md).

Prezzi pubblici di Polymarket (solo lettura) abbinati alle partite di football-data: 2.763/2.813 partite nel
2026/27, 2.719/7.106 nel 2025/26 (Polymarket copre il calcio da dicembre 2025; nessuna partita per B1 e G1).
CLV sempre misurato contro la chiusura PS+BFE, tra parentesi il numero di scommesse.
"−4h" = prezzo PM letto 4 ore prima dello snapshot delle quote (verifica di robustezza).

| Riferimento | 26/27 ampio | 25/26 ampio | 26/27 adm | 25/26 adm | con PM −4h |
|---|---|---|---|---|---|
| PS+BFE (attuale) | +1,52% (52) | +0,94% (71) | +0,93% (32) | +2,85% (19) | invariato |
| PS+BFE+PM (media) | +3,44% (66) | +1,54% (80) | +3,12% (40) | +2,79% (22) | sparisce nel 25/26 |
| solo PM | +1,90% (85) | +1,48% (99) | +1,65% (54) | +0,02% (37) | ~0 o negativo |
| PS+BFE, PM conferma | +3,73% (40) | +2,18% (39) | +3,47% (24) | +5,58% (12) | +2,97 / +1,53 / +2,05 / +4,79% |

Cosa abbiamo imparato:
1. **Da solo Polymarket non è migliore di Pinnacle/Betfair** (log-loss 1X2 uguale all'apertura, peggiore alla
   chiusura).
2. Il suo "anticipo" sui movimenti di Pinnacle/Betfair dipende dall'orario: leggendo il prezzo 4 ore prima
   l'effetto si riduce di 3–10 volte. Una parte del miglioramento è quindi dovuta a un prezzo PM più recente delle quote.
3. **Come conferma** (scommetti solo se l'EV è ≥ 0 anche contro Polymarket) migliora il CLV in tutti e 4 i casi,
   anche con il prezzo spostato di 4 ore, ma riduce le scommesse del 25–50%: campioni piccoli (9–40), da riverificare.
   Disponibile con `confirm = ["PM"]` nella sezione `[books]`; **non attivo** nella configurazione.

## Tennis ATP/WTA 2023-2026 (`python3 -m vbengine tennis [--polymarket]`)

File di tennis-data.co.uk in `data/tennis/` (20.671 partite). Quote solo di chiusura (niente CLV); nel 2026 manca
Pinnacle, sostituita da Betfair Exchange. Risultati principali (ROI a puntata fissa, EV minimo 1%, senza filtro Elo):

| Prova | Scommesse | ROI | Nota |
|---|---|---|---|
| bet365 vs Pinnacle 2023-24 | 790 | +0,9% | z 0,2: non significativo |
| bet365 vs Pinnacle 2025 | 224 | +2,5% | z 0,3 |
| bet365 vs Betfair 2026 | 222 | −4,1% | Betfair non regge come riferimento |
| quota massima di mercato vs Pinnacle 2023-25 | 4.832 | ~0% | linea migliore tra molti bookmaker (non ADM) |
| bet365, riferimento sharp+Polymarket (ott 2025-nov 2026) | 169 | +14,2% | z 1,5; tutto il guadagno viene da ~60 partite con prezzi PM molto diversi |
| idem, escluse le partite con disaccordo PM > 5 punti | 112 | +1,5% | z 0,1 |

1. Il mercato del tennis alla chiusura è efficiente: bet365, media e Pinnacle prevedono allo stesso modo
   (log-loss 0,57–0,60). L'Elo è molto peggiore (0,61–0,64) e come filtro non aiuta.
2. Forte distorsione favorito/sfavorito: puntando su tutti i giocatori con meno del 15% di probabilità si perde il
   35% con bet365 (27% con Pinnacle); sui grandi favoriti (>85%) si va in pari.
3. Polymarket prevede come Betfair/Pinnacle (stessa log-loss) e non migliora vicino all'inizio (nessun segnale di
   prezzi a partita iniziata); i grandi disaccordi (>15 punti) li vince solo metà delle volte.
4. Conclusione: con quote di chiusura il tennis non mostra un vantaggio sfruttabile su bet365; servirebbero quote di
   apertura e un riferimento Pinnacle in tempo reale.

## Modelli statistici indipendenti (`ml/`)

Obiettivo: una probabilità indipendente dal mercato, il più vicina possibile a Pinnacle senza margine, da usare
insieme a Pinnacle per trovare value bet. Protocollo comune in `ml/PROTOCOLLO.md`, risultati completi in
`ml/RISULTATI_MODELLI.md`.

- **Dataset** (`ml/dataset.py`): 110.937 partite, 22 campionati, 2012/13–2026/27, circa 250 feature calcolate solo con
  informazioni precedenti al calcio d'inizio. Le feature coprono forma, xG stimati dai tiri, classifica e obiettivi, riposo,
  scontri diretti, arbitro (solo UK), livello del campionato, distanza della trasferta (`ml/geo.py`) e calendario.
  Colonne spiegate in `ml/data/DIZIONARIO.md`.
- **Modelli**, tutti sul risultato esatto (matrice dei punteggi 0–6, da cui 1X2 e over 2,5), walk-forward
  2016/17–2026/27 con parametri tarati solo su 2014/15–2015/16:
  - A `ml/models/dixon_coles.py`: Dixon-Coles dinamico (MAP gerarchico, una scala per paese, xG nei target)
  - B `ml/models/ratings.py`: Elo + pi-rating + Glicko, logit ordinato e Poisson sui rating
  - C `ml/models/gbm.py`: XGBoost (Poisson sui gol + classificatore 1X2) sulle feature del dataset
  - riferimento `ml/models/motore_dc.py`: il Dixon-Coles usato finora dal motore, con lo stesso protocollo
- **Valutazione** (`ml/evaluate.py`): log-loss, RPS, Brier, calibrazione, distanza da Pinnacle, combinazione con
  Pinnacle, Diebold-Mariano, previsione del movimento apertura → chiusura.

Risultati (71.264 partite 2016/17–2025/26 con Pinnacle, log-loss 1X2, più basso è meglio): motore 1,0233 ·
A 1,0175 · B 1,0159 · C 1,0142 · **C+ (XGBoost con i rating di B) 1,0119** · Pinnacle apertura 1,0005 · chiusura 0,9973.
C+ dimezza quasi la distanza dal mercato rispetto al modello del motore. Nessun modello batte Pinnacle e la
combinazione col mercato non migliora la log-loss. Però la chiusura si muove verso XGBoost quando questo
si discosta dall'apertura (t = 6–10 con errori raggruppati per giornata): è il segnale provato nel backtest
(`ml/BACKTEST_MODELLI.md`), dove alza il CLV ma non il ROI reale.

**Fase di miglioramento (protocollo v2, sintesi in `ml/RISULTATI_V2_SINTESI.md`).** Scelte fatte solo su
2014/15–2017/18, test 2018/19–2026/27 guardato una volta sola. 107 feature nuove (`ml/features_v2.py`) e selezione
(`ml/feature_selection.py`, insieme `selezione_v2`); riaddestrati con taratura leggera A/B v2, LightGBM, XGBoost v2,
CatBoost, GLM regolarizzato, Random Forest; stacking log-lineare (`ml/stacking.py`). Log-loss 1X2 sul test:
C+ 1,0127 → **stacking v2 1,0103** (z = 8,5; meglio in tutte le 9 stagioni) · Pinnacle apertura 1,0017. Nel
backtest di tutti i modelli (`ml/backtest_report/tabelle_v2.md`) i filtri v2 portano il CLV a +2,1–2,5%, ma nessuno
migliora il ROI reale rispetto alla strategia senza filtro.
Confronto diretto "solo distanza da Pinnacle" contro "Pinnacle + conferma dello stacking v2"
(`ml/backtest_conferma.py`, sintesi in `ml/BACKTEST_CONFERMA.md`): la conferma alza il CLV ma abbassa il ROI
(portafoglio ampio +1,9% contro −1,3%); meglio non filtrare.
Curva di apprendimento (`ml/curva_apprendimento.py`, sintesi in `ml/CURVA_APPRENDIMENTO.md`): passare da 7 a
tutte le stagioni toglie solo 0,1‰ di distanza da Pinnacle (circa 9‰); circa il 90% del divario non dipende dalla quantità di dati.

```bash
python3 -m ml.dataset && python3 -m ml.geo && python3 -m ml.dataset   # dataset (geo serve per le distanze)
python3 -m ml.models.dixon_coles ; python3 -m ml.models.ratings ; python3 -m ml.models.gbm [--rating]
python3 -m ml.models.motore_dc ; python3 -m ml.evaluate
# protocollo v2
python3 -m ml.features_v2 ; python3 -m ml.feature_selection
python3 -m ml.models.dixon_coles_v2 --final ; python3 -m ml.models.ratings_v2 --final
python3 -m ml.tuning --lib lgbm ; python3 -m ml.models.lgbm ; python3 -m ml.tuning --lib xgb ; python3 -m ml.models.xgb_v2
python3 -m ml.models.catboost_model --feature-set selezione_v2 --extra features_v2.parquet --name catboost_v2   # idem glm_model, rf_model
python3 -m ml.stacking --modelli dixon_coles_v2 ratings_v2 lgbm xgb_v2 catboost_v2 glm_v2 rf_v2 --nome stack_v2
python3 -m ml.confronto_selezione                      # confronto sulle sole stagioni di selezione
python3 -m ml.evaluate --dal 1819 --out ml/RISULTATI_V2.md
OMP_NUM_THREADS=1 python3 -m ml.backtest_modelli --modello-griglia stack_v2 --out ml/backtest_report/tabelle_v2.md \
    --modelli-extra dixon_coles_v2 ratings_v2 catboost catboost_v2 glm glm_v2 rf rf_v2 lgbm xgb_v2 stack_v2
```

## Comandi (dalla cartella `valuebet/`)

```bash
python3 -m unittest discover -s tests          # test
python3 -m vbengine init                       # nuova simulazione (2 portafogli, 7 giorni da adesso)
python3 -m vbengine cycle                      # un ciclo: regola, scommette, aggiorna i report
python3 -m vbengine status                     # riepilogo JSON
python3 -m vbengine report                     # rigenera i report
python3 -m vbengine scan                       # prova a secco sulle quote attuali
python3 -m vbengine --profile ampio backtest --season 2526 --grid
python3 -m vbengine --profile ampio backtest --season 2627 --polymarket [--pm-shift 4]
python3 -m vbengine tennis --polymarket            # analisi tennis completa
```

## File

| Percorso | Contenuto |
|---|---|
| `config.toml` | tutti i parametri (non modificarli durante una simulazione) |
| `vbengine/data.py` | configurazione, download con cache, lettura dei CSV di football-data |
| `vbengine/model.py` | rimozione del margine (power, Shin, proporzionale), modello Dixon-Coles |
| `vbengine/engine.py` | value bet, puntate, registro, regolamento, CLV, report |
| `vbengine/backtest.py` | backtest walk-forward, griglia di parametri, confronto con Polymarket |
| `vbengine/tennis.py` | tennis: lettura xlsx, Elo, analisi del mercato, backtest, Polymarket |
| `data/tennis/` | file ATP/WTA 2023-2026 di tennis-data.co.uk |
| `vbengine/polymarket.py` | prezzi pubblici Polymarket (solo lettura) e abbinamento delle partite |
| `state/RIEPILOGO.md` | confronto tra i portafogli |
| `state/<portafoglio>/` | `sim.json`, `ledger.csv` (registro), `runs.csv` (log dei cicli), `report.md`, `last_scan.csv` (ogni esito valutato), `snapshots/` (copie delle quote usate) |
| `cache/` | CSV scaricati (non versionati) |

## Limiti (da tenere presenti leggendo i risultati)

- **Quote**: snapshot di football-data.co.uk aggiornati circa due volte a settimana (martedì e venerdì
  pomeriggio). Le scommesse sono simulate a quelle quote, solo se lo snapshot ha meno di 12 ore e la partita non è
  iniziata. bet365 e bwin sono le versioni internazionali: le quote dei siti .it possono differire.
- **Mercati**: solo 1X2 e Over/Under 2.5 del calcio europeo. Calci d'angolo, cartellini e giocatori richiedono una
  fonte di quote per quei mercati (fase successiva).
- **7 giorni sono pochissimi**: aspettati poche scommesse e un P/L dominato dal caso. Il report mostra l'intervallo
  atteso e il CLV.
- Per l'uso reale servono quote in tempo reale dei bookmaker .it (macchina con IP italiano) e più conti.
