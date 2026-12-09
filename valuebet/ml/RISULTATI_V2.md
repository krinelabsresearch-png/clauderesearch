# Risultati dei modelli statistici (calcio)

Partite valutate: 64078 (stagioni 1819–2627, 22 campionati), di cui 55939 con quote Pinnacle di apertura e chiusura.
Tutte le metriche: più basso è meglio. Le previsioni sono walk-forward (mai dati futuri).

## 1. Confronto generale (partite con Pinnacle)

| modello | log-loss 1X2 | RPS | Brier | log-loss over 2,5 | log-loss risultato esatto | calibrazione (ECE) | KL da Pinnacle chiusura |
|---|---|---|---|---|---|---|---|
| 0 · Dixon-Coles del motore (precedente) | 1.0246 | 0.2109 | 0.6144 | 0.6931 | 2.9022 | 0.0142 | 0.0216 |
| A · Dixon-Coles dinamico | 1.0185 | 0.2093 | 0.6104 | 0.6847 | 2.8811 | 0.0117 | 0.0174 |
| B · Rating + logit ordinato | 1.0172 | 0.2088 | 0.6095 | 0.6843 | 2.8801 | 0.0081 | 0.0155 |
| C · XGBoost | 1.0149 | 0.2081 | 0.6079 | 0.6800 | 2.8718 | 0.0047 | 0.0148 |
| C+ · XGBoost con rating | 1.0127 | 0.2074 | 0.6063 | 0.6800 | 2.8688 | 0.0050 | 0.0125 |
| Media A+B+C | 1.0137 | 0.2078 | 0.6071 | 0.6804 | 2.8701 | 0.0100 | 0.0128 |
| catboost | 1.0119 | 0.2072 | 0.6059 | 0.6801 | 2.8680 | 0.0043 | 0.0124 |
| catboost_v2 | 1.0113 | 0.2070 | 0.6054 | 0.6795 | 2.8665 | 0.0037 | 0.0114 |
| dixon_coles_v2 | 1.0179 | 0.2091 | 0.6100 | 0.6851 | 2.8813 | 0.0098 | 0.0169 |
| glm | 1.0117 | 0.2070 | 0.6057 | 0.6801 | 2.8677 | 0.0087 | 0.0113 |
| glm_v2 | 1.0107 | 0.2069 | 0.6051 | 0.6797 | 2.8655 | 0.0039 | 0.0108 |
| lgbm | 1.0110 | 0.2070 | 0.6052 | 0.6794 | 2.8659 | 0.0035 | 0.0115 |
| ratings_v2 | 1.0171 | 0.2088 | 0.6094 | 0.6843 | 2.8800 | 0.0082 | 0.0154 |
| rf | 1.0128 | 0.2075 | 0.6064 | 0.6811 | 2.8705 | 0.0044 | 0.0125 |
| rf_v2 | 1.0125 | 0.2074 | 0.6063 | 0.6811 | 2.8700 | 0.0039 | 0.0123 |
| stack_v2 | 1.0103 | 0.2068 | 0.6049 | 0.6796 | 2.8647 | 0.0028 | 0.0106 |
| xgb_v2 | 1.0110 | 0.2069 | 0.6052 | 0.6794 | 2.8657 | 0.0033 | 0.0114 |
| Pinnacle apertura | 1.0017 | 0.2040 | 0.5989 | 0.6769* | – | 0.0047 | 0.0035 |
| Pinnacle chiusura | 0.9983 | 0.2030 | 0.5967 | 0.6745* | – | 0.0051 | 0.0000 |
| Frequenze medie (riferimento) | 1.0764 | 0.2289 | 0.6515 | – | – | – | 0.0746 |

\* over 2,5 di Pinnacle solo sulle partite dove la quota esiste.

## 2. Log-loss 1X2 per stagione (tutte le partite; Pinnacle e Betfair dove presenti)

| stagione | partite | 0 · Dixon-Coles del motore (precedente) | A · Dixon-Coles dinamico | B · Rating + logit ordinato | C · XGBoost | C+ · XGBoost con rating | Media A+B+C | catboost | catboost_v2 | dixon_coles_v2 | glm | glm_v2 | lgbm | ratings_v2 | rf | rf_v2 | stack_v2 | xgb_v2 | Pinnacle ch | Betfair ch |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1819 | 7689 | 1.0179 | 1.0140 | 1.0132 | 1.0115 | 1.0090 | 1.0098 | 1.0099 | 1.0081 | 1.0133 | 1.0091 | 1.0069 | 1.0068 | 1.0131 | 1.0098 | 1.0089 | 1.0064 | 1.0073 | 0.9977 | – |
| 1920 | 6904 | 1.0316 | 1.0244 | 1.0251 | 1.0232 | 1.0202 | 1.0210 | 1.0194 | 1.0195 | 1.0240 | 1.0196 | 1.0187 | 1.0186 | 1.0249 | 1.0208 | 1.0201 | 1.0179 | 1.0187 | 1.0097 | – |
| 2021 | 7648 | 1.0361 | 1.0285 | 1.0289 | 1.0294 | 1.0257 | 1.0259 | 1.0251 | 1.0238 | 1.0279 | 1.0236 | 1.0238 | 1.0233 | 1.0289 | 1.0257 | 1.0255 | 1.0231 | 1.0235 | 1.0063 | – |
| 2122 | 7822 | 1.0201 | 1.0162 | 1.0148 | 1.0121 | 1.0104 | 1.0113 | 1.0096 | 1.0085 | 1.0154 | 1.0074 | 1.0064 | 1.0093 | 1.0147 | 1.0100 | 1.0104 | 1.0072 | 1.0086 | 0.9948 | – |
| 2223 | 7830 | 1.0139 | 1.0114 | 1.0071 | 1.0036 | 1.0021 | 1.0044 | 1.0014 | 1.0015 | 1.0110 | 1.0017 | 1.0003 | 1.0011 | 1.0071 | 1.0023 | 1.0022 | 1.0004 | 1.0009 | 0.9917 | – |
| 2324 | 7799 | 1.0192 | 1.0121 | 1.0089 | 1.0063 | 1.0038 | 1.0059 | 1.0028 | 1.0031 | 1.0115 | 1.0047 | 1.0035 | 1.0026 | 1.0089 | 1.0035 | 1.0041 | 1.0026 | 1.0026 | 0.9908 | – |
| 2425 | 7681 | 1.0241 | 1.0183 | 1.0176 | 1.0137 | 1.0135 | 1.0135 | 1.0119 | 1.0103 | 1.0178 | 1.0112 | 1.0105 | 1.0111 | 1.0177 | 1.0133 | 1.0126 | 1.0102 | 1.0109 | 0.9967 | 0.9971 |
| 2526 | 7646 | 1.0267 | 1.0209 | 1.0190 | 1.0163 | 1.0142 | 1.0156 | 1.0140 | 1.0126 | 1.0204 | 1.0129 | 1.0123 | 1.0125 | 1.0190 | 1.0141 | 1.0129 | 1.0118 | 1.0124 | 1.0046 | 0.9988 |
| 2627 | 3059 | 1.0120 | 1.0107 | 1.0076 | 1.0017 | 0.9978 | 1.0032 | 0.9974 | 0.9970 | 1.0101 | 0.9984 | 0.9976 | 0.9970 | 1.0075 | 0.9973 | 0.9986 | 0.9968 | 0.9970 | – | 0.9832 |

## 3. Log-loss 1X2 per paese (partite con Pinnacle)

| paese | partite | 0 · Dixon-Coles del motore (precedente) | A · Dixon-Coles dinamico | B · Rating + logit ordinato | C · XGBoost | C+ · XGBoost con rating | Media A+B+C | catboost | catboost_v2 | dixon_coles_v2 | glm | glm_v2 | lgbm | ratings_v2 | rf | rf_v2 | stack_v2 | xgb_v2 | Pinnacle ch |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| BEL | 2104 | 1.0086 | 1.0002 | 0.9997 | 0.9985 | 0.9964 | 0.9959 | 0.9957 | 0.9937 | 0.9999 | 0.9943 | 0.9921 | 0.9941 | 0.9997 | 0.9978 | 0.9972 | 0.9928 | 0.9946 | 0.9777 |
| ENG | 18539 | 1.0401 | 1.0370 | 1.0355 | 1.0346 | 1.0329 | 1.0329 | 1.0330 | 1.0318 | 1.0365 | 1.0311 | 1.0304 | 1.0312 | 1.0355 | 1.0330 | 1.0327 | 1.0304 | 1.0314 | 1.0192 |
| ESP | 6246 | 1.0390 | 1.0297 | 1.0274 | 1.0245 | 1.0221 | 1.0245 | 1.0202 | 1.0209 | 1.0293 | 1.0230 | 1.0218 | 1.0207 | 1.0274 | 1.0222 | 1.0217 | 1.0209 | 1.0207 | 1.0097 |
| FRA | 5132 | 1.0428 | 1.0348 | 1.0337 | 1.0319 | 1.0296 | 1.0304 | 1.0292 | 1.0281 | 1.0345 | 1.0260 | 1.0270 | 1.0278 | 1.0335 | 1.0299 | 1.0297 | 1.0271 | 1.0276 | 1.0152 |
| GER | 4515 | 1.0344 | 1.0236 | 1.0235 | 1.0210 | 1.0180 | 1.0197 | 1.0165 | 1.0183 | 1.0233 | 1.0192 | 1.0180 | 1.0176 | 1.0235 | 1.0189 | 1.0198 | 1.0174 | 1.0181 | 1.0100 |
| GRE | 1657 | 0.9564 | 0.9497 | 0.9500 | 0.9453 | 0.9391 | 0.9451 | 0.9402 | 0.9374 | 0.9479 | 0.9430 | 0.9374 | 0.9376 | 0.9501 | 0.9374 | 0.9375 | 0.9358 | 0.9360 | 0.9230 |
| ITA | 5527 | 1.0273 | 1.0230 | 1.0232 | 1.0216 | 1.0171 | 1.0192 | 1.0174 | 1.0160 | 1.0224 | 1.0208 | 1.0164 | 1.0149 | 1.0231 | 1.0189 | 1.0168 | 1.0149 | 1.0148 | 1.0007 |
| NED | 2206 | 0.9542 | 0.9422 | 0.9437 | 0.9469 | 0.9437 | 0.9409 | 0.9415 | 0.9408 | 0.9421 | 0.9402 | 0.9388 | 0.9406 | 0.9437 | 0.9398 | 0.9393 | 0.9381 | 0.9406 | 0.9187 |
| POR | 2284 | 0.9455 | 0.9415 | 0.9355 | 0.9314 | 0.9282 | 0.9331 | 0.9254 | 0.9250 | 0.9399 | 0.9282 | 0.9261 | 0.9248 | 0.9358 | 0.9256 | 0.9251 | 0.9246 | 0.9242 | 0.9166 |
| SCO | 5158 | 1.0219 | 1.0139 | 1.0134 | 1.0071 | 1.0077 | 1.0077 | 1.0065 | 1.0058 | 1.0131 | 1.0032 | 1.0048 | 1.0062 | 1.0132 | 1.0077 | 1.0084 | 1.0047 | 1.0055 | 0.9926 |
| TUR | 2571 | 1.0106 | 1.0085 | 1.0038 | 0.9962 | 0.9964 | 0.9994 | 0.9941 | 0.9948 | 1.0086 | 0.9939 | 0.9960 | 0.9967 | 1.0036 | 0.9965 | 0.9976 | 0.9958 | 0.9966 | 0.9791 |

## 4. Il modello aggiunge informazione a Pinnacle?

Pool log-lineare p ∝ Pinnacle^a · modello^b: pesi stimati sulle stagioni precedenti e applicati alla successiva (dalla terza stagione in poi). Il confronto è con lo stesso pool fatto col solo Pinnacle, che ne corregge la calibrazione. Δ < 0 con |z| > 2 = il modello migliora Pinnacle.

| riferimento | modello | Δ log-loss ×1000 | z | peso Pinnacle | peso modello |
|---|---|---|---|---|---|
| Pinnacle apertura | 0 · Dixon-Coles del motore (precedente) | -0.20 | -2.8 | 1.06 | -0.08 |
| Pinnacle apertura | A · Dixon-Coles dinamico | -0.09 | -1.7 | 1.06 | -0.08 |
| Pinnacle apertura | B · Rating + logit ordinato | -0.26 | -2.4 | 1.13 | -0.16 |
| Pinnacle apertura | C · XGBoost | +0.08 | +3.3 | 1.00 | -0.00 |
| Pinnacle apertura | C+ · XGBoost con rating | +0.04 | +1.4 | 1.02 | -0.03 |
| Pinnacle apertura | Media A+B+C | -0.09 | -1.4 | 1.08 | -0.11 |
| Pinnacle apertura | catboost | +0.07 | +2.9 | 1.00 | -0.01 |
| Pinnacle apertura | catboost_v2 | +0.05 | +2.4 | 1.01 | -0.01 |
| Pinnacle apertura | dixon_coles_v2 | -0.09 | -1.7 | 1.05 | -0.07 |
| Pinnacle apertura | glm | +0.04 | +1.8 | 1.01 | -0.02 |
| Pinnacle apertura | glm_v2 | +0.10 | +3.6 | 0.98 | 0.02 |
| Pinnacle apertura | lgbm | +0.13 | +3.1 | 0.96 | 0.04 |
| Pinnacle apertura | ratings_v2 | -0.26 | -2.5 | 1.13 | -0.16 |
| Pinnacle apertura | rf | +0.02 | +0.6 | 1.04 | -0.04 |
| Pinnacle apertura | rf_v2 | +0.03 | +0.8 | 1.04 | -0.05 |
| Pinnacle apertura | stack_v2 | +0.11 | +3.4 | 0.98 | 0.03 |
| Pinnacle apertura | xgb_v2 | +0.10 | +3.1 | 0.97 | 0.03 |
| Pinnacle chiusura | 0 · Dixon-Coles del motore (precedente) | -0.26 | -3.3 | 1.07 | -0.08 |
| Pinnacle chiusura | A · Dixon-Coles dinamico | -0.13 | -2.1 | 1.07 | -0.09 |
| Pinnacle chiusura | B · Rating + logit ordinato | -0.19 | -2.0 | 1.10 | -0.13 |
| Pinnacle chiusura | C · XGBoost | -0.01 | -0.3 | 1.04 | -0.04 |
| Pinnacle chiusura | C+ · XGBoost con rating | -0.04 | -1.0 | 1.05 | -0.06 |
| Pinnacle chiusura | Media A+B+C | -0.15 | -2.1 | 1.09 | -0.11 |
| Pinnacle chiusura | catboost | +0.01 | +0.2 | 1.04 | -0.04 |
| Pinnacle chiusura | catboost_v2 | -0.03 | -0.7 | 1.06 | -0.06 |
| Pinnacle chiusura | dixon_coles_v2 | -0.13 | -2.1 | 1.07 | -0.09 |
| Pinnacle chiusura | glm | -0.07 | -1.3 | 1.08 | -0.09 |
| Pinnacle chiusura | glm_v2 | -0.02 | -0.6 | 1.05 | -0.06 |
| Pinnacle chiusura | lgbm | +0.03 | +1.1 | 1.02 | -0.02 |
| Pinnacle chiusura | ratings_v2 | -0.20 | -2.1 | 1.10 | -0.13 |
| Pinnacle chiusura | rf | -0.05 | -1.1 | 1.06 | -0.06 |
| Pinnacle chiusura | rf_v2 | -0.04 | -0.8 | 1.06 | -0.06 |
| Pinnacle chiusura | stack_v2 | -0.00 | -0.1 | 1.04 | -0.04 |
| Pinnacle chiusura | xgb_v2 | +0.01 | +0.4 | 1.03 | -0.03 |

## 5. Confronto tra modelli (Diebold-Mariano, log-loss 1X2, tutte le partite)

Δ = log-loss del primo − log-loss del secondo (×1000): negativo = vince il primo; |z| > 2 = differenza significativa.

| primo | secondo | Δ ×1000 | z |
|---|---|---|---|
| 0 · Dixon-Coles del motore (precedente) | A · Dixon-Coles dinamico | +5.26 | +8.3 |
| 0 · Dixon-Coles del motore (precedente) | B · Rating + logit ordinato | +6.78 | +10.7 |
| 0 · Dixon-Coles del motore (precedente) | C · XGBoost | +9.26 | +12.7 |
| 0 · Dixon-Coles del motore (precedente) | C+ · XGBoost con rating | +11.50 | +16.5 |
| 0 · Dixon-Coles del motore (precedente) | Media A+B+C | +10.19 | +16.6 |
| 0 · Dixon-Coles del motore (precedente) | catboost | +12.09 | +16.6 |
| 0 · Dixon-Coles del motore (precedente) | catboost_v2 | +12.90 | +17.4 |
| 0 · Dixon-Coles del motore (precedente) | dixon_coles_v2 | +5.81 | +9.3 |
| 0 · Dixon-Coles del motore (precedente) | glm | +12.48 | +17.6 |
| 0 · Dixon-Coles del motore (precedente) | glm_v2 | +13.45 | +18.7 |
| 0 · Dixon-Coles del motore (precedente) | lgbm | +13.11 | +17.8 |
| 0 · Dixon-Coles del motore (precedente) | ratings_v2 | +6.81 | +10.8 |
| 0 · Dixon-Coles del motore (precedente) | rf | +11.43 | +16.3 |
| 0 · Dixon-Coles del motore (precedente) | rf_v2 | +11.69 | +16.5 |
| 0 · Dixon-Coles del motore (precedente) | stack_v2 | +13.83 | +19.3 |
| 0 · Dixon-Coles del motore (precedente) | xgb_v2 | +13.18 | +17.9 |
| A · Dixon-Coles dinamico | B · Rating + logit ordinato | +1.52 | +3.9 |
| A · Dixon-Coles dinamico | C · XGBoost | +4.00 | +6.2 |
| A · Dixon-Coles dinamico | C+ · XGBoost con rating | +6.24 | +11.9 |
| A · Dixon-Coles dinamico | Media A+B+C | +4.93 | +16.0 |
| A · Dixon-Coles dinamico | catboost | +6.83 | +12.4 |
| A · Dixon-Coles dinamico | catboost_v2 | +7.64 | +14.3 |
| A · Dixon-Coles dinamico | dixon_coles_v2 | +0.55 | +9.7 |
| A · Dixon-Coles dinamico | glm | +7.22 | +12.7 |
| A · Dixon-Coles dinamico | glm_v2 | +8.19 | +15.1 |
| A · Dixon-Coles dinamico | lgbm | +7.85 | +15.0 |
| A · Dixon-Coles dinamico | ratings_v2 | +1.55 | +4.0 |
| A · Dixon-Coles dinamico | rf | +6.17 | +11.7 |
| A · Dixon-Coles dinamico | rf_v2 | +6.43 | +13.5 |
| A · Dixon-Coles dinamico | stack_v2 | +8.57 | +16.9 |
| A · Dixon-Coles dinamico | xgb_v2 | +7.92 | +14.9 |
| B · Rating + logit ordinato | C · XGBoost | +2.48 | +4.2 |
| B · Rating + logit ordinato | C+ · XGBoost con rating | +4.72 | +11.9 |
| B · Rating + logit ordinato | Media A+B+C | +3.41 | +12.7 |
| B · Rating + logit ordinato | catboost | +5.31 | +12.6 |
| B · Rating + logit ordinato | catboost_v2 | +6.12 | +13.7 |
| B · Rating + logit ordinato | dixon_coles_v2 | -0.97 | -2.5 |
| B · Rating + logit ordinato | glm | +5.70 | +12.1 |
| B · Rating + logit ordinato | glm_v2 | +6.67 | +13.7 |
| B · Rating + logit ordinato | lgbm | +6.32 | +13.7 |
| B · Rating + logit ordinato | ratings_v2 | +0.03 | +1.6 |
| B · Rating + logit ordinato | rf | +4.65 | +12.4 |
| B · Rating + logit ordinato | rf_v2 | +4.91 | +13.9 |
| B · Rating + logit ordinato | stack_v2 | +7.05 | +15.0 |
| B · Rating + logit ordinato | xgb_v2 | +6.40 | +13.7 |
| C · XGBoost | C+ · XGBoost con rating | +2.24 | +6.0 |
| C · XGBoost | Media A+B+C | +0.93 | +2.3 |
| C · XGBoost | catboost | +2.83 | +6.8 |
| C · XGBoost | catboost_v2 | +3.64 | +8.1 |
| C · XGBoost | dixon_coles_v2 | -3.45 | -5.4 |
| C · XGBoost | glm | +3.22 | +7.8 |
| C · XGBoost | glm_v2 | +4.19 | +9.4 |
| C · XGBoost | lgbm | +3.84 | +8.9 |
| C · XGBoost | ratings_v2 | -2.45 | -4.2 |
| C · XGBoost | rf | +2.17 | +5.1 |
| C · XGBoost | rf_v2 | +2.43 | +4.9 |
| C · XGBoost | stack_v2 | +4.57 | +10.6 |
| C · XGBoost | xgb_v2 | +3.92 | +9.1 |
| C+ · XGBoost con rating | Media A+B+C | -1.31 | -4.6 |
| C+ · XGBoost con rating | catboost | +0.59 | +3.1 |
| C+ · XGBoost con rating | catboost_v2 | +1.40 | +5.5 |
| C+ · XGBoost con rating | dixon_coles_v2 | -5.69 | -11.1 |
| C+ · XGBoost con rating | glm | +0.98 | +2.8 |
| C+ · XGBoost con rating | glm_v2 | +1.95 | +6.0 |
| C+ · XGBoost con rating | lgbm | +1.61 | +6.5 |
| C+ · XGBoost con rating | ratings_v2 | -4.68 | -11.9 |
| C+ · XGBoost con rating | rf | -0.06 | -0.3 |
| C+ · XGBoost con rating | rf_v2 | +0.20 | +0.7 |
| C+ · XGBoost con rating | stack_v2 | +2.33 | +8.5 |
| C+ · XGBoost con rating | xgb_v2 | +1.69 | +6.8 |
| Media A+B+C | catboost | +1.90 | +5.8 |
| Media A+B+C | catboost_v2 | +2.71 | +7.9 |
| Media A+B+C | dixon_coles_v2 | -4.38 | -14.4 |
| Media A+B+C | glm | +2.29 | +6.5 |
| Media A+B+C | glm_v2 | +3.26 | +9.2 |
| Media A+B+C | lgbm | +2.92 | +8.8 |
| Media A+B+C | ratings_v2 | -3.37 | -12.7 |
| Media A+B+C | rf | +1.24 | +4.1 |
| Media A+B+C | rf_v2 | +1.50 | +4.9 |
| Media A+B+C | stack_v2 | +3.64 | +11.3 |
| Media A+B+C | xgb_v2 | +2.99 | +8.8 |
| catboost | catboost_v2 | +0.81 | +3.3 |
| catboost | dixon_coles_v2 | -6.28 | -11.7 |
| catboost | glm | +0.39 | +1.1 |
| catboost | glm_v2 | +1.36 | +4.2 |
| catboost | lgbm | +1.01 | +3.7 |
| catboost | ratings_v2 | -5.28 | -12.6 |
| catboost | rf | -0.66 | -3.0 |
| catboost | rf_v2 | -0.40 | -1.4 |
| catboost | stack_v2 | +1.74 | +6.2 |
| catboost | xgb_v2 | +1.09 | +4.0 |
| catboost_v2 | dixon_coles_v2 | -7.09 | -13.7 |
| catboost_v2 | glm | -0.42 | -1.2 |
| catboost_v2 | glm_v2 | +0.55 | +2.2 |
| catboost_v2 | lgbm | +0.21 | +1.2 |
| catboost_v2 | ratings_v2 | -6.08 | -13.7 |
| catboost_v2 | rf | -1.46 | -5.4 |
| catboost_v2 | rf_v2 | -1.20 | -5.1 |
| catboost_v2 | stack_v2 | +0.93 | +5.1 |
| catboost_v2 | xgb_v2 | +0.29 | +1.8 |
| dixon_coles_v2 | glm | +6.67 | +12.0 |
| dixon_coles_v2 | glm_v2 | +7.64 | +14.6 |
| dixon_coles_v2 | lgbm | +7.30 | +14.4 |
| dixon_coles_v2 | ratings_v2 | +1.01 | +2.6 |
| dixon_coles_v2 | rf | +5.62 | +10.9 |
| dixon_coles_v2 | rf_v2 | +5.89 | +12.9 |
| dixon_coles_v2 | stack_v2 | +8.02 | +16.5 |
| dixon_coles_v2 | xgb_v2 | +7.38 | +14.4 |
| glm | glm_v2 | +0.97 | +3.4 |
| glm | lgbm | +0.63 | +1.7 |
| glm | ratings_v2 | -5.66 | -12.0 |
| glm | rf | -1.05 | -2.9 |
| glm | rf_v2 | -0.78 | -2.0 |
| glm | stack_v2 | +1.35 | +4.4 |
| glm | xgb_v2 | +0.71 | +2.0 |
| glm_v2 | lgbm | -0.34 | -1.3 |
| glm_v2 | ratings_v2 | -6.63 | -13.7 |
| glm_v2 | rf | -2.02 | -5.8 |
| glm_v2 | rf_v2 | -1.76 | -5.4 |
| glm_v2 | stack_v2 | +0.38 | +3.1 |
| glm_v2 | xgb_v2 | -0.27 | -1.0 |
| lgbm | ratings_v2 | -6.29 | -13.6 |
| lgbm | rf | -1.67 | -6.1 |
| lgbm | rf_v2 | -1.41 | -5.7 |
| lgbm | stack_v2 | +0.73 | +4.7 |
| lgbm | xgb_v2 | +0.08 | +0.8 |
| ratings_v2 | rf | +4.62 | +12.4 |
| ratings_v2 | rf_v2 | +4.88 | +13.9 |
| ratings_v2 | stack_v2 | +7.02 | +15.0 |
| ratings_v2 | xgb_v2 | +6.37 | +13.6 |
| rf | rf_v2 | +0.26 | +1.1 |
| rf | stack_v2 | +2.40 | +8.0 |
| rf | xgb_v2 | +1.75 | +6.2 |
| rf_v2 | stack_v2 | +2.14 | +8.1 |
| rf_v2 | xgb_v2 | +1.49 | +5.8 |
| stack_v2 | xgb_v2 | -0.65 | -4.3 |

## 6. Il modello anticipa il movimento di Pinnacle (apertura → chiusura)?

Regressione (chiusura − apertura) = β · (modello − apertura) sulle probabilità di vittoria casa e trasferta. β > 0 significativo = quando il modello si discosta dall'apertura, la quota si muove nella sua direzione.

| modello | β | t | correlazione |
|---|---|---|---|
| 0 · Dixon-Coles del motore (precedente) | 0.017 | 13.1 | 0.039 |
| A · Dixon-Coles dinamico | 0.015 | 10.7 | 0.030 |
| B · Rating + logit ordinato | 0.003 | 2.1 | 0.006 |
| C · XGBoost | 0.048 | 30.6 | 0.091 |
| C+ · XGBoost con rating | 0.042 | 24.0 | 0.071 |
| Media A+B+C | 0.028 | 16.3 | 0.048 |
| catboost | 0.045 | 25.6 | 0.076 |
| catboost_v2 | 0.063 | 34.6 | 0.102 |
| dixon_coles_v2 | 0.016 | 11.2 | 0.032 |
| glm | 0.075 | 41.6 | 0.125 |
| glm_v2 | 0.083 | 44.6 | 0.132 |
| lgbm | 0.063 | 34.6 | 0.103 |
| ratings_v2 | 0.003 | 2.1 | 0.006 |
| rf | 0.038 | 21.3 | 0.063 |
| rf_v2 | 0.035 | 19.5 | 0.058 |
| stack_v2 | 0.077 | 41.0 | 0.121 |
| xgb_v2 | 0.066 | 35.8 | 0.106 |

