# Stato dei lavori: miglioramento dei modelli del calcio

File di ripartenza: chi riprende il lavoro (anche dopo un'interruzione per limiti di utilizzo o un riavvio del
container) legge questo file, controlla cosa esiste già su disco e prosegue dal primo punto non completato.
Aggiornarlo a ogni passo completato e fare commit + push sul branch `claude/trusting-edison-whjxvz`.

Richiesta dell'utente (sintesi): migliorare il modello prima del backtest con (1) feature engineering e selezione,
(2) validazione degli iperparametri, (3) altri modelli (LightGBM, CatBoost, Random Forest, regressione regolarizzata,
uscita bivariata; NO rete neurale), usando subagenti in parallelo (Sonnet per compiti ben definiti, Opus per i
delicati); **fare il backtest di tutti i modelli sviluppati**; riportare i risultati in italiano.

Regole: protocollo v2 in `ml/PROTOCOLLO.md` (scelte solo su 1415–1718, test 1819+ guardato una sola volta alla fine);
funzioni comuni in `ml/common.py`; mai `mkt_*` come feature; niente scommesse reali.

## Passi

- [x] Dataset, modelli A/B/C/C+, valutazione v1 (`ml/RISULTATI_MODELLI.md`)
- [x] Backtest C+ vs motore (`ml/BACKTEST_MODELLI.md`): C+ alza il CLV ma non il ROI; la chiusura Pinnacle si muove
      verso i modelli più di quanto giustifichino gli esiti → giudicare i modelli anche sul ROI reale
- [x] Protocollo v2, `ml/common.py`, `ml/stacking.py`, `ml/evaluate.py --dal --modelli`,
      `ml/backtest_modelli.py --modelli-extra`
- [x] Feature engineering + selezione (subagente Opus; FATTO 12:50, consigliato selezione_v2 = 185 feature, niente pesi temporali): `ml/features_v2.py` → `ml/data/features_v2.parquet`,
      `ml/feature_selection.py` → `ml/data/feature_sets.json` (chiavi base_v1, tutte_v2, selezione_v2, compatto_v2)
- [x] Modelli alternativi (subagente Sonnet): `ml/models/catboost_model.py`, `glm_model.py`, `rf_model.py`,
      `bivariate.py` (+ `bivariate_params.json`) → `ml/preds/{catboost,glm,rf}.parquet`
- [x] (FATTO 18:30: lgbm, xgb_v2; selezione −2,4/−2,7‰ vs C+) Ottimizzazione iperparametri con Optuna (DOPO feature_sets.json): LightGBM e XGBoost,
      pesi temporali, finestra; script `ml/models/lgbm.py` e `ml/tuning.py` → `ml/preds/{lgbm,xgb_v2}.parquet`
- [x] SUBITO DOPO la feature engineering (richiesta utente, in parallelo al resto): riaddestrare tutti i modelli in modo
      intelligente con un minimo di validazione degli iperparametri sulle stagioni di selezione:
      A (Dixon-Coles) e B (rating) con previsioni dal 1415 e ritaratura leggera; C+/XGBoost e LightGBM sui nuovi
      feature set (Optuna leggero, pesi temporali); CatBoost/GLM/RF rilanciati con `--feature-set selezione_v2`
- [x] Stacking (stack_v2; `python3 -m ml.stacking --modelli ...`), pesi stimati solo sul passato
- [x] Test finale una sola volta: `python3 -m ml.evaluate --dal 1819 --out ml/RISULTATI_V2.md`
- [x] Backtest di TUTTI i modelli: `OMP_NUM_THREADS=1 python3 -m ml.backtest_modelli --modelli-extra <tutti i nuovi>`
      e report in italiano (CLV e ROI reale)
- [x] Report finale all'utente in italiano; aggiornare README; cancellare il promemoria orario
      (scheduled task "Ripresa automatica lavori modelli calcio") quando tutto è finito

## Note di avanzamento

- 2026-12-09: curva di apprendimento (ml/CURVA_APPRENDIMENTO.md): plateau, la distanza da Pinnacle non dipende dai dati.
- 2026-12-09 19:10 UTC: TUTTO COMPLETATO. Sintesi in ml/RISULTATI_V2_SINTESI.md; tabelle in ml/RISULTATI_V2.md e
  ml/backtest_report/tabelle_v2.md. Promemoria orario cancellato.

- 2026-12-09 18:30 UTC: FATTI preds lgbm e xgb_v2 (selezione_v2, niente pesi temporali, rho ~0). In corso
  catboost_v2 e poi rf_v2 (glm_v2 fatto). Poi: stacking, test finale, backtest di tutti i modelli.

- 2026-12-09 17:25 UTC: terzo limite (reset 17:20) e riavvio alle ~15:06. Fatti: preds lgbm (14:19), rf base (14:56).
  Rilanciata la catena XGBoost v2 (scratchpad/run_xgb_v2.sh, riprende da sqlite); ripresi i subagenti GBM e modelli
  (catboost_v2/glm_v2/rf_v2 su selezione_v2 ancora da fare).

- 2026-12-09 13:05 UTC: feature_sets.json pronto; corretto doppione lega_cat in common.feature_list; rigenerato
  features_v2.parquet. Avviati: subagente Opus XGBoost v2 + LightGBM con Optuna (preds xgb_v2, lgbm); il subagente
  modelli rilancerà CatBoost/GLM/RF su selezione_v2 (preds catboost_v2, glm_v2, rf_v2) dopo l'RF base.

- 2026-12-09 ~12:40 UTC: FATTO riaddestramento A/B v2 (commit 0c998f6): preds/dixon_coles_v2 e ratings_v2 (1415-2627),
  data/ratings_features_v2.parquet; hp quasi invariati (A: k 6->4; B: solo Elo ritoccato), guadagno ~1e-3.

- 2026-12-09 12:25 UTC: secondo limite (reset 12:20) e riavvio container alle ~10:20 (uccisi ablazione e RF).
  Ripresi i subagenti feature (ablazione passo 3 finita) e modelli (RF da rilanciare). Avviato in parallelo il
  subagente Sonnet di riaddestramento A/B v2 (uscite dixon_coles_v2 / ratings_v2, hp in *_v2_hp.json).

- 2026-12-09 07:21 UTC: limite di 5 ore raggiunto alle ~05:30 e container riavviato; subagenti feature e modelli
  ripresi (SendMessage). Su disco: features_v2.parquet, script di selezione, catboost/glm/rf/bivariate (parziali).
- 2026-12-09: lanciati in parallelo i subagenti feature (Opus) e modelli alternativi (Sonnet); backtest C+ completato.
