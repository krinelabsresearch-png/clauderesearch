# Backtest: quando Pinnacle va contro il modello (stack_v2)

Tabelle generate da `ml/backtest_contrario.py`. ROI flat = profitto medio per scommessa da 1 unità; Kelly = conto da 10.000 € (Kelly 1/4, max 2%). Parametri scelti solo su 2016/17–2017/18.

## Portafoglio adm (B365, BW)

### adm: taratura 2016/17–2017/18 (tutta la griglia)

| strategia | scommesse | CLV medio | ROI flat | ± ES | P/L flat (u) | ROI Kelly | conto finale |
|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 1955 | +0,99% | -2,7% | 3,5% | -52,6 | -0,9% | 9.410 € |
| K · solo dove il modello concorda | 828 | +1,71% | -2,3% | 5,9% | -18,7 | +1,8% | 10.390 € |
| X · Pinnacle > modello | 1131 | +0,46% | -3,0% | 4,3% | -33,8 | -2,6% | 9.002 € |
| X · Pinnacle − modello ≥ 1 pp | 911 | +0,17% | -7,9% | 4,6% | -72,3 | -6,2% | 8.108 € |
| X · Pinnacle − modello ≥ 2 pp | 691 | +0,05% | -8,5% | 5,1% | -59,1 | -6,7% | 8.354 € |
| X · Pinnacle − modello ≥ 3 pp | 512 | -0,16% | -9,2% | 5,7% | -46,9 | -7,0% | 8.597 € |
| X · Pinnacle − modello ≥ 5 pp | 252 | -0,45% | -2,9% | 7,7% | -7,3 | -4,7% | 9.427 € |
| N · Pinnacle + 0.05·(Pinnacle − modello) | 2239 | +0,44% | +0,8% | 3,2% | 17,5 | -0,7% | 9.417 € |
| N · Pinnacle + 0.1·(Pinnacle − modello) | 2776 | -0,18% | +0,5% | 2,8% | 14,2 | -0,6% | 9.282 € |
| N · Pinnacle + 0.2·(Pinnacle − modello) | 4226 | -1,10% | +2,6% | 2,1% | 109,0 | +0,9% | 12.500 € |
| N · Pinnacle + 0.3·(Pinnacle − modello) | 5839 | -1,74% | +1,1% | 1,8% | 64,5 | -0,2% | 9.394 € |
| N · Pinnacle + 0.5·(Pinnacle − modello) | 8468 | -2,48% | -0,6% | 1,4% | -48,9 | -1,1% | 5.977 € |

### adm: verifica 2018/19–2026/27 (tutta la griglia)

| strategia | scommesse | CLV medio | ROI flat | ± ES | P/L flat (u) | ROI Kelly | conto finale |
|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 3211 | +1,36% | +0,9% | 2,8% | 29,4 | +2,1% | 12.264 € |
| K · solo dove il modello concorda | 1335 | +2,09% | -1,2% | 4,5% | -15,7 | -0,4% | 9.870 € |
| X · Pinnacle > modello | 1889 | +0,82% | +2,4% | 3,5% | 46,0 | +3,4% | 12.493 € |
| X · Pinnacle − modello ≥ 1 pp | 1400 | +0,68% | +5,9% | 4,1% | 82,7 | +6,0% | 13.541 € |
| X · Pinnacle − modello ≥ 2 pp | 1003 | +0,55% | +7,0% | 4,7% | 70,5 | +7,6% | 13.344 € |
| X · Pinnacle − modello ≥ 3 pp | 693 | +0,59% | +9,2% | 5,6% | 63,7 | +6,4% | 12.043 € |
| X · Pinnacle − modello ≥ 5 pp | 345 | +0,57% | +6,2% | 7,6% | 21,4 | +7,7% | 11.339 € |
| N · Pinnacle + 0.05·(Pinnacle − modello) | 3697 | +0,78% | +2,8% | 2,5% | 104,7 | +3,4% | 14.914 € |
| N · Pinnacle + 0.1·(Pinnacle − modello) | 4867 | +0,01% | +0,5% | 2,1% | 24,1 | +2,5% | 15.017 € |
| N · Pinnacle + 0.2·(Pinnacle − modello) | 9097 | -1,46% | -0,0% | 1,4% | -4,0 | +1,0% | 14.692 € |
| N · Pinnacle + 0.3·(Pinnacle − modello) | 15034 | -2,41% | -2,0% | 1,0% | -294,2 | -0,4% | 7.644 € |
| N · Pinnacle + 0.5·(Pinnacle − modello) | 28112 | -3,54% | -3,4% | 0,7% | -947,2 | -4,5% | 286 € |

### adm: parametri scelti sulla taratura e loro verifica

| strategia | tar.: n | tar.: ROI | ver.: n | ver.: CLV | ver.: ROI | ver.: ± ES | ver.: conto finale |
|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 1955 | -2,7% | 3211 | +1,36% | +0,9% | 2,8% | 12.264 € |
| K · solo dove il modello concorda | 828 | -2,3% | 1335 | +2,09% | -1,2% | 4,5% | 9.870 € |
| X · Pinnacle − modello ≥ 5 pp | 252 | -2,9% | 345 | +0,57% | +6,2% | 7,6% | 11.339 € |
| N · Pinnacle + 0.2·(Pinnacle − modello) | 4226 | +2,6% | 9097 | -1,46% | -0,0% | 1,4% | 14.692 € |

### adm: differenza X (Pinnacle > modello) − P, bootstrap a blocchi (verifica)

| misura | media | IC 95% | P(X meglio) |
|---|---|---|---|
| ROI flat | +1,6% | [-3,1%; +6,2%] | 74% |
| P/L flat (u) | 17,6 | [-104,8; 132,7] | 62% |

### adm: differenza X (Pinnacle > modello) − K, bootstrap a blocchi (verifica)

| misura | media | IC 95% | P(X meglio) |
|---|---|---|---|
| ROI flat | +3,7% | [-7,6%; +15,0%] | 74% |
| P/L flat (u) | 63,1 | [-116,3; 245,8] | 75% |

### adm: ROI flat per stagione (tra parentesi le scommesse; 16/17 e 17/18 = taratura)

| strategia | 16/17 | 17/18 | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 | verifica: stagioni > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | +4% (995) | -10% (960) | +6% (645) | -6% (612) | -13% (430) | +9% (419) | +3% (357) | +0% (350) | +6% (168) | +11% (152) | +9% (78) | 7/9 |
| K · solo dove il modello concorda | +3% (398) | -8% (430) | +9% (252) | -15% (281) | -26% (148) | +15% (170) | -0% (165) | +13% (158) | -2% (63) | +10% (64) | -24% (34) | 4/9 |
| X · Pinnacle > modello | +5% (601) | -12% (530) | +3% (396) | +2% (337) | -5% (283) | +6% (250) | +6% (192) | -10% (192) | +11% (105) | +11% (89) | +30% (45) | 7/9 |
| X · Pinnacle − modello ≥ 5 pp | -5% (137) | -1% (115) | +9% (61) | +22% (69) | +0% (66) | -21% (49) | -35% (25) | +35% (31) | -27% (15) | -6% (13) | +84% (16) | 5/9 |
| N · Pinnacle + 0.2·(Pinnacle − modello) | +8% (2208) | -3% (2018) | -0% (1457) | -3% (1431) | -4% (1382) | +6% (1150) | -2% (956) | -3% (1069) | +4% (652) | +5% (648) | +2% (352) | 4/9 |

### adm: X (Pinnacle > modello) contro K (modello concorda) a parità di quota e di esito (verifica)

| gruppo | X: n | X: ROI | X: ± ES | K: n | K: ROI | K: ± ES |
|---|---|---|---|---|---|---|
| quota < 2,0 | 202 | -0,5% | 5,8% | 65 | -10,2% | 10,5% |
| quota 2,0–3,5 | 974 | +2,2% | 4,6% | 524 | +8,3% | 6,4% |
| quota ≥ 3,5 | 713 | +3,6% | 6,7% | 746 | -7,0% | 6,6% |
| 1X2: casa | 349 | +6,5% | 7,0% | 335 | -2,1% | 8,5% |
| 1X2: pareggio | 918 | +2,9% | 5,2% | 571 | +9,9% | 6,9% |
| 1X2: trasferta | 567 | +1,2% | 6,8% | 393 | -15,3% | 8,6% |
| over/under 2,5 | 55 | -18,1% | 12,8% | 36 | -13,4% | 16,4% |

### adm: X (Pinnacle > modello) per paese (verifica): ROI positivo in 5/11 paesi

| paese | scommesse | CLV medio | ROI flat | ± ES |
|---|---|---|---|---|
| Belgio | 90 | +1,09% | -8,5% | 15,5% |
| Francia | 217 | +0,80% | +7,8% | 10,8% |
| Germania | 146 | +1,20% | -13,3% | 12,3% |
| Grecia | 11 | -2,57% | -30,4% | 39,1% |
| Inghilterra | 603 | +0,76% | -2,2% | 6,1% |
| Italia | 203 | +1,28% | +8,3% | 11,1% |
| Olanda | 97 | +1,28% | +30,5% | 18,5% |
| Portogallo | 96 | +1,40% | -10,5% | 14,2% |
| Scozia | 88 | +0,78% | +11,3% | 16,7% |
| Spagna | 233 | -0,50% | -0,0% | 9,8% |
| Turchia | 105 | +2,00% | +25,4% | 15,7% |

### adm: chi aveva ragione? probabilità medie sull'esito scommesso (verifica)

Se Pinnacle sa qualcosa, la frequenza osservata deve essere vicina (o superiore) alla probabilità di apertura di Pinnacle e lontana da quella del modello.

| gruppo | scommesse | modello | Pinnacle apertura | Pinnacle chiusura | frequenza osservata | osservata − apertura | osservata − chiusura |
|---|---|---|---|---|---|---|---|
| X · Pinnacle > modello | 1889 | 30,97% | 33,95% | 33,45% | 33,88% | -0,07% | +0,43% |
| K · modello concorda | 1334 | 32,55% | 29,98% | 29,93% | 29,16% | -0,82% | -0,77% |
| P · tutte | 3210 | 31,62% | 32,30% | 31,99% | 31,93% | -0,37% | -0,06% |

## Portafoglio ampio (*)

### ampio: taratura 2016/17–2017/18 (tutta la griglia)

| strategia | scommesse | CLV medio | ROI flat | ± ES | P/L flat (u) | ROI Kelly | conto finale |
|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 4495 | +2,10% | +2,5% | 2,1% | 111,1 | +5,2% | 39.099 € |
| K · solo dove il modello concorda | 1719 | +2,67% | +3,6% | 3,7% | 61,1 | +8,6% | 19.766 € |
| X · Pinnacle > modello | 2886 | +1,76% | +1,9% | 2,5% | 55,6 | +4,1% | 21.068 € |
| X · Pinnacle − modello ≥ 1 pp | 2434 | +1,63% | +0,4% | 2,6% | 8,6 | +3,1% | 16.533 € |
| X · Pinnacle − modello ≥ 2 pp | 1944 | +1,64% | -0,0% | 2,8% | -0,8 | +2,4% | 13.868 € |
| X · Pinnacle − modello ≥ 3 pp | 1544 | +1,57% | -0,8% | 3,0% | -12,7 | +1,5% | 11.843 € |
| X · Pinnacle − modello ≥ 5 pp | 929 | +1,53% | +0,2% | 3,6% | 2,1 | +1,8% | 11.549 € |
| N · Pinnacle + 0.05·(Pinnacle − modello) | 4937 | +1,71% | +2,7% | 2,0% | 133,0 | +4,4% | 36.428 € |
| N · Pinnacle + 0.1·(Pinnacle − modello) | 5600 | +1,19% | +2,3% | 1,8% | 126,9 | +3,6% | 30.149 € |
| N · Pinnacle + 0.2·(Pinnacle − modello) | 7117 | +0,31% | +3,1% | 1,6% | 219,0 | +3,2% | 29.360 € |
| N · Pinnacle + 0.3·(Pinnacle − modello) | 8537 | -0,34% | +3,1% | 1,4% | 266,2 | +2,0% | 22.742 € |
| N · Pinnacle + 0.5·(Pinnacle − modello) | 10714 | -1,12% | +0,8% | 1,3% | 85,0 | +0,6% | 13.552 € |

### ampio: verifica 2018/19–2026/27 (tutta la griglia)

| strategia | scommesse | CLV medio | ROI flat | ± ES | P/L flat (u) | ROI Kelly | conto finale |
|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 6284 | +1,64% | +1,9% | 1,9% | 119,8 | +4,6% | 28.267 € |
| K · solo dove il modello concorda | 2635 | +2,40% | -1,3% | 3,1% | -35,5 | +2,8% | 12.623 € |
| X · Pinnacle > modello | 3735 | +1,07% | +5,6% | 2,4% | 207,9 | +5,9% | 25.285 € |
| X · Pinnacle − modello ≥ 1 pp | 2896 | +1,00% | +7,4% | 2,7% | 214,8 | +6,8% | 24.121 € |
| X · Pinnacle − modello ≥ 2 pp | 2183 | +0,94% | +6,9% | 3,0% | 150,2 | +6,9% | 20.710 € |
| X · Pinnacle − modello ≥ 3 pp | 1596 | +0,95% | +5,6% | 3,4% | 88,7 | +3,9% | 14.201 € |
| X · Pinnacle − modello ≥ 5 pp | 876 | +0,81% | +5,7% | 4,2% | 49,6 | +6,9% | 14.260 € |
| N · Pinnacle + 0.05·(Pinnacle − modello) | 7112 | +1,17% | +4,0% | 1,8% | 284,6 | +6,1% | 49.205 € |
| N · Pinnacle + 0.1·(Pinnacle − modello) | 8899 | +0,44% | +2,9% | 1,5% | 254,8 | +5,5% | 66.473 € |
| N · Pinnacle + 0.2·(Pinnacle − modello) | 14251 | -0,85% | +1,3% | 1,1% | 179,7 | +3,2% | 76.113 € |
| N · Pinnacle + 0.3·(Pinnacle − modello) | 20730 | -1,79% | -0,6% | 0,9% | -129,0 | +1,2% | 29.239 € |
| N · Pinnacle + 0.5·(Pinnacle − modello) | 33480 | -2,86% | -2,4% | 0,7% | -788,9 | -0,5% | 5.386 € |

### ampio: parametri scelti sulla taratura e loro verifica

| strategia | tar.: n | tar.: ROI | ver.: n | ver.: CLV | ver.: ROI | ver.: ± ES | ver.: conto finale |
|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 4495 | +2,5% | 6284 | +1,64% | +1,9% | 1,9% | 28.267 € |
| K · solo dove il modello concorda | 1719 | +3,6% | 2635 | +2,40% | -1,3% | 3,1% | 12.623 € |
| X · Pinnacle > modello | 2886 | +1,9% | 3735 | +1,07% | +5,6% | 2,4% | 25.285 € |
| N · Pinnacle + 0.3·(Pinnacle − modello) | 8537 | +3,1% | 20730 | -1,79% | -0,6% | 0,9% | 29.239 € |

### ampio: differenza X (Pinnacle > modello) − P, bootstrap a blocchi (verifica)

| misura | media | IC 95% | P(X meglio) |
|---|---|---|---|
| ROI flat | +3,7% | [+0,5%; +6,9%] | 99% |
| P/L flat (u) | 85,5 | [-73,3; 244,3] | 86% |

### ampio: differenza X (Pinnacle > modello) − K, bootstrap a blocchi (verifica)

| misura | media | IC 95% | P(X meglio) |
|---|---|---|---|
| ROI flat | +6,9% | [-0,9%; +14,7%] | 96% |
| P/L flat (u) | 245,2 | [-1,2; 491,6] | 97% |

### ampio: ROI flat per stagione (tra parentesi le scommesse; 16/17 e 17/18 = taratura)

| strategia | 16/17 | 17/18 | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 | verifica: stagioni > 0 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | +8% (2342) | -3% (2153) | +8% (1096) | -4% (845) | -10% (757) | +9% (744) | +1% (579) | +5% (514) | +2% (1079) | +4% (538) | +8% (132) | 7/9 |
| K · solo dove il modello concorda | +8% (863) | -1% (856) | +6% (407) | -5% (375) | -22% (255) | +8% (316) | -6% (246) | +10% (220) | -1% (524) | -5% (223) | -3% (69) | 3/9 |
| X · Pinnacle > modello | +6% (1535) | -3% (1351) | +9% (709) | +1% (488) | -1% (513) | +10% (440) | +8% (337) | -0% (295) | +6% (566) | +10% (323) | +19% (64) | 7/9 |
| N · Pinnacle + 0.3·(Pinnacle − modello) | +5% (4460) | +1% (4077) | -0% (2608) | -4% (2645) | -1% (2879) | +0% (2458) | -4% (2271) | +1% (2202) | +4% (2711) | +0% (2106) | -4% (850) | 4/9 |

### ampio: X (Pinnacle > modello) contro K (modello concorda) a parità di quota e di esito (verifica)

| gruppo | X: n | X: ROI | X: ± ES | K: n | K: ROI | K: ± ES |
|---|---|---|---|---|---|---|
| quota < 2,0 | 725 | +2,6% | 3,0% | 300 | +3,9% | 4,6% |
| quota 2,0–3,5 | 1785 | +5,4% | 3,3% | 994 | +6,5% | 4,5% |
| quota ≥ 3,5 | 1225 | +7,6% | 5,3% | 1341 | -8,3% | 4,9% |
| 1X2: casa | 1046 | +5,6% | 3,6% | 818 | -0,2% | 5,0% |
| 1X2: pareggio | 1565 | +3,3% | 4,0% | 1098 | +7,1% | 5,0% |
| 1X2: trasferta | 1069 | +10,1% | 4,9% | 683 | -15,7% | 6,2% |
| over/under 2,5 | 55 | -18,1% | 12,8% | 36 | -13,4% | 16,4% |

### ampio: X (Pinnacle > modello) per paese (verifica): ROI positivo in 7/11 paesi

| paese | scommesse | CLV medio | ROI flat | ± ES |
|---|---|---|---|---|
| Belgio | 165 | +1,71% | -3,6% | 11,6% |
| Francia | 404 | +0,29% | +2,1% | 7,5% |
| Germania | 403 | +1,79% | +5,8% | 6,9% |
| Grecia | 13 | -3,16% | -31,1% | 33,7% |
| Inghilterra | 1027 | +0,73% | -1,0% | 4,5% |
| Italia | 523 | +1,65% | +17,6% | 7,0% |
| Olanda | 123 | +0,69% | +35,1% | 17,1% |
| Portogallo | 171 | +0,69% | -1,3% | 10,2% |
| Scozia | 142 | +0,64% | +16,7% | 13,6% |
| Spagna | 537 | +1,16% | +0,6% | 6,0% |
| Turchia | 227 | +1,61% | +16,0% | 10,0% |

### ampio: chi aveva ragione? probabilità medie sull'esito scommesso (verifica)

Se Pinnacle sa qualcosa, la frequenza osservata deve essere vicina (o superiore) alla probabilità di apertura di Pinnacle e lontana da quella del modello.

| gruppo | scommesse | modello | Pinnacle apertura | Pinnacle chiusura | frequenza osservata | osservata − apertura | osservata − chiusura |
|---|---|---|---|---|---|---|---|
| X · Pinnacle > modello | 3734 | 34,25% | 37,72% | 37,23% | 38,51% | +0,80% | +1,28% |
| K · modello concorda | 2634 | 35,80% | 33,14% | 33,19% | 32,27% | -0,87% | -0,92% |
| P · tutte | 6282 | 34,89% | 35,84% | 35,57% | 35,75% | -0,09% | +0,18% |

