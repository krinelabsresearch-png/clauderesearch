# Fase di miglioramento dei modelli (protocollo v2): sintesi

Tabelle complete: `ml/RISULTATI_V2.md` (qualità delle previsioni sul test) e `ml/backtest_report/tabelle_v2.md`
(backtest di tutti i modelli). Regole in `ml/PROTOCOLLO.md` (protocollo v2): tutte le scelte (feature,
iperparametri, modelli, pesi dello stacking) fatte solo sulle stagioni 1415–1718; il test 1819–2627 è stato guardato
**una sola volta**, alla fine, per tutti i modelli insieme.

## Cosa è stato fatto

| passo | risultato |
|---|---|
| Feature engineering (`ml/features_v2.py`) | 107 feature nuove: Dixon-Coles walk-forward come feature, forma corretta per l'avversario, rating sugli xG, vantaggio casa per squadra, rating relativi alla lega, feature per il pareggio, momentum. Controlli di leakage superati |
| Selezione (`ml/feature_selection.py`) | insieme consigliato `selezione_v2` (185 feature); pesi temporali dannosi (nessun peso) |
| Riaddestramento con taratura leggera | A e B v2 (iperparametri quasi invariati), LightGBM e XGBoost v2 (Optuna, 35 tentativi per libreria), CatBoost, GLM regolarizzato, Random Forest/ExtraTrees su base e su `selezione_v2` |
| Strato di uscita | Poisson + Dixon-Coles resta la scelta: bivariata, diagonale gonfiata e binomiale negativa non migliorano in modo misurabile |
| Stacking (`ml/stacking.py`) | pool log-lineare dei 7 modelli v2, pesi stimati ogni stagione solo sulle stagioni precedenti; il GLM v2 ha il peso maggiore (~0,5), poi XGBoost e LightGBM |

## Qualità delle previsioni sul test 1819–2627 (55.939 partite con Pinnacle)

| modello | log-loss 1X2 | log-loss risultato esatto | KL da Pinnacle chiusura |
|---|---|---|---|
| Dixon-Coles del motore (precedente) | 1,0246 | 2,9022 | 0,0216 |
| C+ (miglior modello della fase 1) | 1,0127 | 2,8688 | 0,0125 |
| A v2 · Dixon-Coles | 1,0179 | 2,8813 | 0,0169 |
| B v2 · Rating | 1,0171 | 2,8800 | 0,0154 |
| Random Forest v2 | 1,0125 | 2,8700 | 0,0123 |
| CatBoost v2 | 1,0113 | 2,8665 | 0,0114 |
| LightGBM v2 | 1,0110 | 2,8659 | 0,0115 |
| XGBoost v2 | 1,0110 | 2,8657 | 0,0114 |
| GLM v2 (regressione regolarizzata) | 1,0107 | 2,8655 | 0,0108 |
| **Stacking v2** | **1,0103** | **2,8647** | **0,0106** |
| Pinnacle apertura | 1,0017 | – | 0,0035 |
| Pinnacle chiusura | 0,9983 | – | 0 |

- Lo stacking batte C+ di 2,3 millesimi di log-loss 1X2 (Diebold-Mariano z = 8,5) e il motore di 14 millesimi.
  Migliora in tutte e 9 le stagioni di test. La distanza da Pinnacle apertura scende da 11,0 a 8,6 millesimi.
- Le feature v2 migliorano ogni famiglia di modelli (CatBoost, GLM, RF: z da 1 a 3,4).
- Nessun modello aggiunge informazione a Pinnacle: combinato con le quote Pinnacle (pesi stimati sul passato) non
  ne riduce la log-loss in modo significativo, né all'apertura né alla chiusura.

## Backtest di tutti i modelli (fuori campione 1819–2627, regole del motore)

Ogni modello è usato come "filtro di accordo" del motore (si scommette solo se il modello concorda con il vantaggio
sharp vs soft); le strategie S1–S4 sono state tarate su 1617–1718 con lo stacking v2.

| strategia | adm: scommesse | adm: CLV | adm: ROI flat (±ES) | ampio: scommesse | ampio: CLV | ampio: ROI flat (±ES) |
|---|---|---|---|---|---|---|
| Motore attuale | 1.355 | +1,45% | −1,6% (±4,4%) | 2.591 | +1,60% | +2,3% (±3,2%) |
| C+ | 1.210 | +1,97% | −4,8% (±4,7%) | 2.340 | +2,07% | −4,5% (±3,2%) |
| XGBoost v2 | 1.301 | +2,29% | −1,1% (±4,6%) | 2.549 | +2,34% | −0,5% (±3,1%) |
| LightGBM v2 | 1.293 | +2,19% | −2,5% (±4,6%) | 2.547 | +2,34% | −1,3% (±3,1%) |
| GLM v2 | 1.269 | +2,20% | −4,7% (±4,5%) | 2.530 | +2,45% | −3,1% (±3,1%) |
| CatBoost v2 | 1.192 | +2,22% | −2,5% (±4,7%) | 2.418 | +2,44% | −3,6% (±3,1%) |
| Stacking v2 | 1.335 | +2,09% | −1,2% (±4,5%) | 2.635 | +2,40% | −1,3% (±3,1%) |
| Nessun filtro (solo sharp vs soft) | 3.211 | +1,36% | +0,9% (±2,8%) | 6.284 | +1,64% | +1,9% (±1,9%) |

- **CLV:** i modelli v2 alzano il CLV medio dal +1,45–1,60% del motore al +2,1–2,5% (z fino a 13).
- **ROI reale:** nessun filtro dei modelli v2 migliora il ROI: tutti i loro ROI a puntata fissa sono entro un errore
  standard e mezzo da zero e sotto sia la strategia senza filtro sia il motore attuale. Lo scarto ROI − CLV dei filtri (portafoglio adm) è tra −3% e −10%
  (z da −0,7 a −2,0), contro −0,5% senza filtro: si conferma che la chiusura Pinnacle si muove verso i modelli più
  di quanto giustifichino gli esiti.
- La strategia S4 tarata (fusione + disaccordo ≥ 2 pp) dà +3,5% (±3,9%) nel portafoglio adm ma −1,1% nell'ampio:
  non è un risultato robusto.

## Conclusione

1. I modelli sono migliorati davvero come previsori: lo stacking v2 è il migliore su ogni metrica di
   probabilità ed è il modello da usare se serve una probabilità indipendente dal mercato.
2. Restano però meno precisi di Pinnacle e non aggiungono informazione alle sue quote; per questo, usati come filtro,
   aumentano il CLV ma non il guadagno reale.
3. Per il motore conviene quindi **non** filtrare le scommesse sharp vs soft con un modello (o al più una fusione
   leggera con w ≈ 0,05), e continuare a misurare insieme CLV e ROI reale.

Approfondimento: confronto diretto tra "solo distanza da Pinnacle" e "Pinnacle + conferma dello stacking v2"
in `ml/BACKTEST_CONFERMA.md`.
