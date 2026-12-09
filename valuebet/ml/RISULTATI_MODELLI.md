# Risultati dei modelli statistici (calcio)

Partite valutate: 79698 (stagioni 1617–2627, 22 campionati), di cui 71264 con quote Pinnacle di apertura e chiusura.
Tutte le metriche: più basso è meglio. Le previsioni sono walk-forward (mai dati futuri).

## 1. Confronto generale (partite con Pinnacle)

| modello | log-loss 1X2 | RPS | Brier | log-loss over 2,5 | log-loss risultato esatto | calibrazione (ECE) | KL da Pinnacle chiusura |
|---|---|---|---|---|---|---|---|
| A · Dixon-Coles dinamico | 1.0175 | 0.2090 | 0.6098 | 0.6850 | 2.8792 | 0.0124 | 0.0172 |
| B · Rating + logit ordinato | 1.0159 | 0.2085 | 0.6087 | 0.6847 | 2.8779 | 0.0076 | 0.0151 |
| Pinnacle apertura | 1.0005 | 0.2037 | 0.5982 | 0.6769* | – | 0.0042 | 0.0034 |
| Pinnacle chiusura | 0.9973 | 0.2027 | 0.5960 | 0.6745* | – | 0.0045 | 0.0000 |
| Frequenze medie (riferimento) | 1.0752 | 0.2286 | 0.6506 | – | – | – | 0.0738 |

\* over 2,5 di Pinnacle solo sulle partite dove la quota esiste.

## 2. Log-loss 1X2 per stagione (tutte le partite; Pinnacle e Betfair dove presenti)

| stagione | partite | A · Dixon-Coles dinamico | B · Rating + logit ordinato | Pinnacle ch | Betfair ch |
|---|---|---|---|---|---|
| 1617 | 7810 | 1.0137 | 1.0109 | 0.9943 | – |
| 1718 | 7810 | 1.0112 | 1.0077 | 0.9924 | – |
| 1819 | 7689 | 1.0140 | 1.0132 | 0.9977 | – |
| 1920 | 6904 | 1.0244 | 1.0251 | 1.0097 | – |
| 2021 | 7648 | 1.0285 | 1.0289 | 1.0063 | – |
| 2122 | 7822 | 1.0162 | 1.0148 | 0.9948 | – |
| 2223 | 7830 | 1.0114 | 1.0071 | 0.9917 | – |
| 2324 | 7799 | 1.0121 | 1.0089 | 0.9908 | – |
| 2425 | 7681 | 1.0183 | 1.0176 | 0.9967 | 0.9971 |
| 2526 | 7646 | 1.0209 | 1.0190 | 1.0046 | 0.9988 |
| 2627 | 3059 | 1.0107 | 1.0076 | – | 0.9832 |

## 3. Log-loss 1X2 per paese (partite con Pinnacle)

| paese | partite | A · Dixon-Coles dinamico | B · Rating + logit ordinato | Pinnacle ch |
|---|---|---|---|---|
| BEL | 2573 | 1.0023 | 1.0016 | 0.9817 |
| ENG | 23676 | 1.0371 | 1.0351 | 1.0185 |
| ESP | 7912 | 1.0233 | 1.0206 | 1.0035 |
| FRA | 6642 | 1.0307 | 1.0287 | 1.0104 |
| GER | 5738 | 1.0279 | 1.0277 | 1.0136 |
| GRE | 2028 | 0.9545 | 0.9554 | 0.9285 |
| ITA | 7181 | 1.0173 | 1.0172 | 0.9940 |
| NED | 2799 | 0.9468 | 0.9475 | 0.9253 |
| POR | 2888 | 0.9392 | 0.9339 | 0.9153 |
| SCO | 6660 | 1.0150 | 1.0139 | 0.9940 |
| TUR | 3167 | 1.0031 | 0.9988 | 0.9751 |

## 4. Il modello aggiunge informazione a Pinnacle?

Pool log-lineare p ∝ Pinnacle^a · modello^b: pesi stimati sulle stagioni precedenti e applicati alla successiva (dalla terza stagione in poi). Il confronto è con lo stesso pool fatto col solo Pinnacle, che ne corregge la calibrazione. Δ < 0 con |z| > 2 = il modello migliora Pinnacle.

| riferimento | modello | Δ log-loss ×1000 | z | peso Pinnacle | peso modello |
|---|---|---|---|---|---|
| Pinnacle apertura | A · Dixon-Coles dinamico | -0.08 | -1.7 | 1.08 | -0.08 |
| Pinnacle apertura | B · Rating + logit ordinato | -0.21 | -2.7 | 1.13 | -0.14 |
| Pinnacle chiusura | A · Dixon-Coles dinamico | -0.10 | -1.6 | 1.10 | -0.11 |
| Pinnacle chiusura | B · Rating + logit ordinato | -0.16 | -2.1 | 1.13 | -0.12 |

## 5. Confronto tra modelli (Diebold-Mariano, log-loss 1X2, tutte le partite)

Δ = log-loss del primo − log-loss del secondo (×1000): negativo = vince il primo; |z| > 2 = differenza significativa.

| primo | secondo | Δ ×1000 | z |
|---|---|---|---|
| A · Dixon-Coles dinamico | B · Rating + logit ordinato | +1.83 | +5.1 |

## 6. Il modello anticipa il movimento di Pinnacle (apertura → chiusura)?

Regressione (chiusura − apertura) = β · (modello − apertura) sulle probabilità di vittoria casa e trasferta. β > 0 significativo = quando il modello si discosta dall'apertura, la quota si muove nella sua direzione.

| modello | β | t | correlazione |
|---|---|---|---|
| A · Dixon-Coles dinamico | 0.020 | 16.2 | 0.042 |
| B · Rating + logit ordinato | 0.008 | 6.0 | 0.016 |

