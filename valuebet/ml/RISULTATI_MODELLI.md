# Risultati dei modelli statistici (calcio)

Partite valutate: 79698 (stagioni 1617–2627, 22 campionati), di cui 71264 con quote Pinnacle di apertura e chiusura.
Tutte le metriche: più basso è meglio. Le previsioni sono walk-forward (mai dati futuri).

## 1. Confronto generale (partite con Pinnacle)

| modello | log-loss 1X2 | RPS | Brier | log-loss over 2,5 | log-loss risultato esatto | calibrazione (ECE) | KL da Pinnacle chiusura |
|---|---|---|---|---|---|---|---|
| 0 · Dixon-Coles del motore (precedente) | 1.0233 | 0.2106 | 0.6136 | 0.6931 | 2.9001 | 0.0135 | 0.0215 |
| A · Dixon-Coles dinamico | 1.0175 | 0.2090 | 0.6098 | 0.6850 | 2.8792 | 0.0124 | 0.0172 |
| B · Rating + logit ordinato | 1.0159 | 0.2085 | 0.6087 | 0.6847 | 2.8779 | 0.0076 | 0.0151 |
| C · XGBoost | 1.0142 | 0.2080 | 0.6075 | 0.6808 | 2.8706 | 0.0040 | 0.0151 |
| C+ · XGBoost con rating | 1.0119 | 0.2072 | 0.6059 | 0.6808 | 2.8675 | 0.0041 | 0.0125 |
| Media A+B+C | 1.0128 | 0.2076 | 0.6065 | 0.6808 | 2.8683 | 0.0105 | 0.0127 |
| Pinnacle apertura | 1.0005 | 0.2037 | 0.5982 | 0.6769* | – | 0.0042 | 0.0034 |
| Pinnacle chiusura | 0.9973 | 0.2027 | 0.5960 | 0.6745* | – | 0.0045 | 0.0000 |
| Frequenze medie (riferimento) | 1.0752 | 0.2286 | 0.6506 | – | – | – | 0.0738 |

\* over 2,5 di Pinnacle solo sulle partite dove la quota esiste.

## 2. Log-loss 1X2 per stagione (tutte le partite; Pinnacle e Betfair dove presenti)

| stagione | partite | 0 · Dixon-Coles del motore (precedente) | A · Dixon-Coles dinamico | B · Rating + logit ordinato | C · XGBoost | C+ · XGBoost con rating | Media A+B+C | Pinnacle ch | Betfair ch |
|---|---|---|---|---|---|---|---|---|---|
| 1617 | 7810 | 1.0177 | 1.0137 | 1.0109 | 1.0109 | 1.0080 | 1.0088 | 0.9943 | – |
| 1718 | 7810 | 1.0162 | 1.0112 | 1.0077 | 1.0089 | 1.0059 | 1.0059 | 0.9924 | – |
| 1819 | 7689 | 1.0179 | 1.0140 | 1.0132 | 1.0115 | 1.0090 | 1.0098 | 0.9977 | – |
| 1920 | 6904 | 1.0316 | 1.0244 | 1.0251 | 1.0232 | 1.0202 | 1.0210 | 1.0097 | – |
| 2021 | 7648 | 1.0361 | 1.0285 | 1.0289 | 1.0294 | 1.0257 | 1.0259 | 1.0063 | – |
| 2122 | 7822 | 1.0201 | 1.0162 | 1.0148 | 1.0121 | 1.0104 | 1.0113 | 0.9948 | – |
| 2223 | 7830 | 1.0139 | 1.0114 | 1.0071 | 1.0036 | 1.0021 | 1.0044 | 0.9917 | – |
| 2324 | 7799 | 1.0192 | 1.0121 | 1.0089 | 1.0063 | 1.0038 | 1.0059 | 0.9908 | – |
| 2425 | 7681 | 1.0241 | 1.0183 | 1.0176 | 1.0137 | 1.0135 | 1.0135 | 0.9967 | 0.9971 |
| 2526 | 7646 | 1.0267 | 1.0209 | 1.0190 | 1.0163 | 1.0142 | 1.0156 | 1.0046 | 0.9988 |
| 2627 | 3059 | 1.0120 | 1.0107 | 1.0076 | 1.0017 | 0.9978 | 1.0032 | – | 0.9832 |

## 3. Log-loss 1X2 per paese (partite con Pinnacle)

| paese | partite | 0 · Dixon-Coles del motore (precedente) | A · Dixon-Coles dinamico | B · Rating + logit ordinato | C · XGBoost | C+ · XGBoost con rating | Media A+B+C | Pinnacle ch |
|---|---|---|---|---|---|---|---|---|
| BEL | 2573 | 1.0113 | 1.0023 | 1.0016 | 1.0018 | 0.9989 | 0.9984 | 0.9817 |
| ENG | 23676 | 1.0401 | 1.0371 | 1.0351 | 1.0346 | 1.0327 | 1.0327 | 1.0185 |
| ESP | 7912 | 1.0314 | 1.0233 | 1.0206 | 1.0190 | 1.0165 | 1.0182 | 1.0035 |
| FRA | 6642 | 1.0385 | 1.0307 | 1.0287 | 1.0274 | 1.0248 | 1.0258 | 1.0104 |
| GER | 5738 | 1.0375 | 1.0279 | 1.0277 | 1.0242 | 1.0225 | 1.0236 | 1.0136 |
| GRE | 2028 | 0.9592 | 0.9545 | 0.9554 | 0.9519 | 0.9456 | 0.9508 | 0.9285 |
| ITA | 7181 | 1.0216 | 1.0173 | 1.0172 | 1.0152 | 1.0118 | 1.0131 | 0.9940 |
| NED | 2799 | 0.9590 | 0.9468 | 0.9475 | 0.9504 | 0.9470 | 0.9449 | 0.9253 |
| POR | 2888 | 0.9441 | 0.9392 | 0.9339 | 0.9303 | 0.9268 | 0.9316 | 0.9153 |
| SCO | 6660 | 1.0224 | 1.0150 | 1.0139 | 1.0094 | 1.0089 | 1.0090 | 0.9940 |
| TUR | 3167 | 1.0062 | 1.0031 | 0.9988 | 0.9942 | 0.9925 | 0.9954 | 0.9751 |

## 4. Il modello aggiunge informazione a Pinnacle?

Pool log-lineare p ∝ Pinnacle^a · modello^b: pesi stimati sulle stagioni precedenti e applicati alla successiva (dalla terza stagione in poi). Il confronto è con lo stesso pool fatto col solo Pinnacle, che ne corregge la calibrazione. Δ < 0 con |z| > 2 = il modello migliora Pinnacle.

| riferimento | modello | Δ log-loss ×1000 | z | peso Pinnacle | peso modello |
|---|---|---|---|---|---|
| Pinnacle apertura | 0 · Dixon-Coles del motore (precedente) | -0.16 | -2.8 | 1.09 | -0.08 |
| Pinnacle apertura | A · Dixon-Coles dinamico | -0.08 | -1.7 | 1.08 | -0.08 |
| Pinnacle apertura | B · Rating + logit ordinato | -0.21 | -2.7 | 1.13 | -0.14 |
| Pinnacle apertura | C · XGBoost | +0.03 | +3.0 | 1.02 | -0.00 |
| Pinnacle apertura | C+ · XGBoost con rating | +0.01 | +0.4 | 1.06 | -0.04 |
| Pinnacle apertura | Media A+B+C | -0.08 | -1.7 | 1.10 | -0.10 |
| Pinnacle chiusura | 0 · Dixon-Coles del motore (precedente) | -0.21 | -3.1 | 1.10 | -0.08 |
| Pinnacle chiusura | A · Dixon-Coles dinamico | -0.10 | -1.6 | 1.10 | -0.11 |
| Pinnacle chiusura | B · Rating + logit ordinato | -0.16 | -2.1 | 1.13 | -0.12 |
| Pinnacle chiusura | C · XGBoost | -0.02 | -0.9 | 1.06 | -0.04 |
| Pinnacle chiusura | C+ · XGBoost con rating | -0.04 | -1.0 | 1.09 | -0.07 |
| Pinnacle chiusura | Media A+B+C | -0.12 | -2.0 | 1.12 | -0.11 |

## 5. Confronto tra modelli (Diebold-Mariano, log-loss 1X2, tutte le partite)

Δ = log-loss del primo − log-loss del secondo (×1000): negativo = vince il primo; |z| > 2 = differenza significativa.

| primo | secondo | Δ ×1000 | z |
|---|---|---|---|
| 0 · Dixon-Coles del motore (precedente) | A · Dixon-Coles dinamico | +5.12 | +8.8 |
| 0 · Dixon-Coles del motore (precedente) | B · Rating + logit ordinato | +6.95 | +12.1 |
| 0 · Dixon-Coles del motore (precedente) | C · XGBoost | +8.83 | +13.6 |
| 0 · Dixon-Coles del motore (precedente) | C+ · XGBoost con rating | +11.20 | +17.8 |
| 0 · Dixon-Coles del motore (precedente) | Media A+B+C | +10.08 | +18.2 |
| A · Dixon-Coles dinamico | B · Rating + logit ordinato | +1.83 | +5.1 |
| A · Dixon-Coles dinamico | C · XGBoost | +3.71 | +6.3 |
| A · Dixon-Coles dinamico | C+ · XGBoost con rating | +6.09 | +12.9 |
| A · Dixon-Coles dinamico | Media A+B+C | +4.96 | +17.4 |
| B · Rating + logit ordinato | C · XGBoost | +1.88 | +3.5 |
| B · Rating + logit ordinato | C+ · XGBoost con rating | +4.25 | +12.0 |
| B · Rating + logit ordinato | Media A+B+C | +3.13 | +13.0 |
| C · XGBoost | C+ · XGBoost con rating | +2.38 | +7.0 |
| C · XGBoost | Media A+B+C | +1.25 | +3.5 |
| C+ · XGBoost con rating | Media A+B+C | -1.13 | -4.4 |

## 6. Il modello anticipa il movimento di Pinnacle (apertura → chiusura)?

Regressione (chiusura − apertura) = β · (modello − apertura) sulle probabilità di vittoria casa e trasferta. β > 0 significativo = quando il modello si discosta dall'apertura, la quota si muove nella sua direzione.

| modello | β | t | correlazione |
|---|---|---|---|
| 0 · Dixon-Coles del motore (precedente) | 0.017 | 15.3 | 0.041 |
| A · Dixon-Coles dinamico | 0.020 | 16.2 | 0.042 |
| B · Rating + logit ordinato | 0.008 | 6.0 | 0.016 |
| C · XGBoost | 0.045 | 33.7 | 0.089 |
| C+ · XGBoost con rating | 0.042 | 27.8 | 0.074 |
| Media A+B+C | 0.032 | 21.2 | 0.056 |

