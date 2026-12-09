# Backtest: solo Pinnacle contro Pinnacle + conferma di stack_v2

Tabelle generate da `ml/backtest_conferma.py`. ROI flat = profitto medio per scommessa da 1 unità; ± ES = errore standard semplice; Kelly = conto continuo da 10.000 € (Kelly 1/4, max 2% a scommessa).

## Portafoglio adm (B365, BW)

### adm: verifica 2018/19–2026/27

| strategia | scommesse | CLV medio | z CLV | ROI flat | ± ES | P/L flat (u) | maxDD flat (u) | ROI Kelly | conto finale | maxDD Kelly |
|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 3211 | +1,36% | 9,3 | +0,9% | 2,8% | 29,4 | 112,5 | +2,1% | 12.264 € | 14,2% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | 1335 | +2,09% | 8,5 | -1,2% | 4,5% | -15,7 | 100,8 | -0,4% | 9.870 € | 17,5% |
| K2 · conferma forte: modello ≥ Pinnacle + 1 pp | 904 | +2,67% | 8,7 | -3,2% | 5,5% | -29,3 | 89,4 | +0,7% | 10.177 € | 13,8% |
| K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp | 610 | +2,87% | 7,1 | -2,6% | 6,7% | -15,7 | 41,5 | +3,4% | 10.575 € | 7,8% |
| K4 · doppio valore: EV ≥ 1% anche col modello | 1551 | +2,15% | 9,4 | -1,5% | 4,1% | -23,0 | 101,2 | +2,1% | 10.973 € | 17,9% |
| F1 · probabilità 95% Pinnacle + 5% modello | 3281 | +1,41% | 10,1 | -1,2% | 2,8% | -39,9 | 145,0 | -0,2% | 9.833 € | 20,1% |
| F2 · probabilità 90% Pinnacle + 10% modello | 3873 | +1,21% | 8,1 | +0,7% | 2,6% | 27,9 | 121,7 | -0,6% | 9.345 € | 23,4% |
| X · controllo: solo scommesse dove il modello NON concorda | 1889 | +0,82% | 4,4 | +2,4% | 3,5% | 46,0 | 43,7 | +3,4% | 12.493 € | 17,4% |

### adm: tutto 2016/17–2026/27

| strategia | scommesse | CLV medio | z CLV | ROI flat | ± ES | P/L flat (u) | maxDD flat (u) | ROI Kelly | conto finale | maxDD Kelly |
|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 5166 | +1,22% | 10,4 | -0,4% | 2,2% | -23,2 | 183,1 | +0,9% | 11.536 € | 25,2% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | 2163 | +1,94% | 10,0 | -1,6% | 3,6% | -34,4 | 111,7 | +0,4% | 10.234 € | 19,6% |
| K2 · conferma forte: modello ≥ Pinnacle + 1 pp | 1509 | +2,23% | 9,3 | -6,0% | 4,3% | -90,0 | 119,0 | -1,8% | 9.315 € | 20,9% |
| K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp | 1056 | +2,59% | 8,2 | -5,2% | 5,2% | -55,1 | 89,0 | +0,5% | 10.155 € | 19,4% |
| K4 · doppio valore: EV ≥ 1% anche col modello | 2461 | +2,02% | 11,1 | -0,9% | 3,3% | -21,3 | 110,8 | +2,7% | 12.066 € | 17,9% |
| F1 · probabilità 95% Pinnacle + 5% modello | 5227 | +1,37% | 11,8 | -2,2% | 2,2% | -113,0 | 204,0 | -0,5% | 9.253 € | 26,9% |
| F2 · probabilità 90% Pinnacle + 10% modello | 6113 | +1,13% | 9,3 | -0,6% | 2,1% | -37,9 | 168,2 | -0,5% | 9.132 € | 27,9% |
| X · controllo: solo scommesse dove il modello NON concorda | 3020 | +0,69% | 4,7 | +0,4% | 2,7% | 12,2 | 98,9 | +1,2% | 11.255 € | 20,6% |

### adm: le scommesse di P divise in confermate / non confermate dal modello (verifica)

| gruppo | scommesse | quota media | EV medio | CLV medio | ROI flat | ± ES (blocchi) |
|---|---|---|---|---|---|---|
| confermate | 1331 | 3,74 | +2,58% | +2,11% | -1,2% | 4,4% |
| non confermate | 1880 | 3,32 | +2,58% | +0,83% | +2,4% | 3,8% |

Differenza confermate − non confermate: ROI -3,5% (z = -0,6), CLV +1,27% (z = 4,1).

### adm: differenza K1 − P, bootstrap a blocchi (2000 ricampionamenti, verifica)

| misura | media | IC 95% | P(K1 meglio di P) |
|---|---|---|---|
| ROI flat | -2,1% | [-8,9%; +4,5%] | 27% |
| P/L flat (u) | -45,5 | [-190,8; 90,3] | 26% |
| CLV medio | +0,74% | [+0,36%; +1,11%] | 100% |

### adm: per stagione (ROI flat, tra parentesi le scommesse; tutto il periodo)

| strategia | 16/17 | 17/18 | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | +4% (995) | -10% (960) | +6% (645) | -6% (612) | -13% (430) | +9% (419) | +3% (357) | +0% (350) | +6% (168) | +11% (152) | +9% (78) |
| K1 · conferma: modello ≥ Pinnacle sull'esito | +3% (398) | -8% (430) | +9% (252) | -15% (281) | -26% (148) | +15% (170) | -0% (165) | +13% (158) | -2% (63) | +10% (64) | -24% (34) |
| K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp | +0% (212) | -17% (234) | +7% (135) | -10% (141) | -18% (71) | +28% (69) | -19% (76) | +1% (64) | -7% (26) | -10% (18) | -7% (10) |
| F1 · probabilità 95% Pinnacle + 5% modello | +0% (971) | -8% (975) | +2% (639) | -4% (634) | -16% (431) | +2% (418) | +3% (370) | +2% (376) | +2% (172) | +9% (161) | -3% (80) |

### adm: per stagione (CLV medio; tutto il periodo)

| strategia | 16/17 | 17/18 | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | +0,7% | +1,3% | +1,1% | +1,8% | +1,7% | +1,0% | +1,9% | +1,6% | +0,1% | +0,6% | +1,1% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | +1,3% | +2,0% | +1,7% | +2,3% | +2,7% | +2,1% | +2,5% | +2,3% | +0,9% | +0,5% | +2,6% |
| K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp | +2,0% | +2,4% | +2,3% | +3,9% | +4,1% | +3,0% | +1,9% | +2,8% | +0,4% | +1,0% | +3,8% |
| F1 · probabilità 95% Pinnacle + 5% modello | +0,9% | +1,7% | +1,1% | +1,8% | +1,8% | +1,1% | +1,7% | +1,4% | +0,6% | +0,9% | +1,9% |

### adm: per mercato e fascia di quota (verifica)

| strategia | gruppo | scommesse | CLV medio | ROI flat | ± ES |
|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 1X2 | 3120 | +1,34% | +1,4% | 2,8% |
| P · solo distanza da Pinnacle | over/under 2,5 | 91 | +1,91% | -16,2% | 10,1% |
| P · solo distanza da Pinnacle | quota < 2,0 | 266 | +2,22% | -2,5% | 5,1% |
| P · solo distanza da Pinnacle | quota 2,0–3,5 | 1493 | +1,41% | +4,3% | 3,7% |
| P · solo distanza da Pinnacle | quota ≥ 3,5 | 1452 | +1,15% | -1,9% | 4,7% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | 1X2 | 1299 | +2,05% | -0,8% | 4,6% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | over/under 2,5 | 36 | +3,49% | -13,4% | 16,4% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | quota < 2,0 | 65 | +3,30% | -10,2% | 10,5% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | quota 2,0–3,5 | 524 | +2,44% | +8,3% | 6,4% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | quota ≥ 3,5 | 746 | +1,74% | -7,0% | 6,6% |

### adm: per bookmaker con almeno 100 scommesse (verifica)

| strategia | bookmaker | scommesse | CLV medio | ROI flat | ± ES |
|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | B365 | 2534 | +1,10% | +0,3% | 3,2% |
| P · solo distanza da Pinnacle | BW | 677 | +2,35% | +3,2% | 5,2% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | B365 | 1109 | +1,89% | -1,1% | 5,0% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | BW | 226 | +3,10% | -1,4% | 9,4% |

## Portafoglio ampio (*)

### ampio: verifica 2018/19–2026/27

| strategia | scommesse | CLV medio | z CLV | ROI flat | ± ES | P/L flat (u) | maxDD flat (u) | ROI Kelly | conto finale | maxDD Kelly |
|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 6284 | +1,64% | 14,8 | +1,9% | 1,9% | 119,8 | 138,9 | +4,6% | 28.267 € | 21,4% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | 2635 | +2,40% | 13,2 | -1,3% | 3,1% | -35,5 | 99,8 | +2,8% | 12.623 € | 23,1% |
| K2 · conferma forte: modello ≥ Pinnacle + 1 pp | 1829 | +2,76% | 12,8 | -2,8% | 3,7% | -51,0 | 99,5 | +1,3% | 10.837 € | 19,6% |
| K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp | 1221 | +2,91% | 10,2 | -4,9% | 4,5% | -59,3 | 79,1 | -0,0% | 9.998 € | 10,1% |
| K4 · doppio valore: EV ≥ 1% anche col modello | 3041 | +2,44% | 14,2 | -1,2% | 2,8% | -36,5 | 103,0 | +4,6% | 16.496 € | 20,2% |
| F1 · probabilità 95% Pinnacle + 5% modello | 6340 | +1,84% | 16,0 | +1,0% | 1,9% | 66,3 | 105,8 | +3,1% | 20.718 € | 20,9% |
| F2 · probabilità 90% Pinnacle + 10% modello | 7266 | +1,64% | 13,7 | -0,0% | 1,8% | -2,6 | 131,8 | +1,4% | 14.386 € | 25,2% |
| X · controllo: solo scommesse dove il modello NON concorda | 3735 | +1,07% | 8,2 | +5,6% | 2,4% | 207,9 | 49,4 | +5,9% | 25.285 € | 14,2% |

### ampio: tutto 2016/17–2026/27

| strategia | scommesse | CLV medio | z CLV | ROI flat | ± ES | P/L flat (u) | maxDD flat (u) | ROI Kelly | conto finale | maxDD Kelly |
|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 10779 | +1,83% | 21,3 | +2,1% | 1,4% | 230,9 | 138,9 | +4,7% | 110.489 € | 26,5% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | 4354 | +2,51% | 18,0 | +0,6% | 2,4% | 25,5 | 99,8 | +5,0% | 24.959 € | 23,3% |
| K2 · conferma forte: modello ≥ Pinnacle + 1 pp | 3127 | +2,75% | 16,4 | -1,3% | 2,8% | -41,8 | 114,6 | +3,6% | 16.648 € | 22,2% |
| K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp | 2206 | +2,98% | 13,9 | -2,9% | 3,3% | -63,7 | 123,6 | +2,8% | 13.303 € | 22,9% |
| K4 · doppio valore: EV ≥ 1% anche col modello | 5068 | +2,62% | 20,5 | +1,7% | 2,2% | 83,8 | 103,0 | +6,3% | 49.018 € | 20,3% |
| F1 · probabilità 95% Pinnacle + 5% modello | 10725 | +2,01% | 22,0 | +1,3% | 1,5% | 141,4 | 105,8 | +3,8% | 82.858 € | 23,3% |
| F2 · probabilità 90% Pinnacle + 10% modello | 11854 | +1,82% | 18,9 | +0,5% | 1,4% | 53,5 | 152,9 | +2,6% | 55.850 € | 26,9% |
| X · controllo: solo scommesse dove il modello NON concorda | 6621 | +1,37% | 13,7 | +4,0% | 1,7% | 263,5 | 61,4 | +5,3% | 53.562 € | 25,1% |

### ampio: le scommesse di P divise in confermate / non confermate dal modello (verifica)

| gruppo | scommesse | quota media | EV medio | CLV medio | ROI flat | ± ES (blocchi) |
|---|---|---|---|---|---|---|
| confermate | 2589 | 3,53 | +2,64% | +2,43% | -3,1% | 3,0% |
| non confermate | 3695 | 3,10 | +2,72% | +1,08% | +5,4% | 2,6% |

Differenza confermate − non confermate: ROI -8,5% (z = -2,1), CLV +1,35% (z = 6,0).

### ampio: differenza K1 − P, bootstrap a blocchi (2000 ricampionamenti, verifica)

| misura | media | IC 95% | P(K1 meglio di P) |
|---|---|---|---|
| ROI flat | -3,3% | [-7,8%; +1,5%] | 8% |
| P/L flat (u) | -159,7 | [-348,5; 37,9] | 5% |
| CLV medio | +0,77% | [+0,53%; +1,02%] | 100% |

### ampio: per stagione (ROI flat, tra parentesi le scommesse; tutto il periodo)

| strategia | 16/17 | 17/18 | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | +8% (2342) | -3% (2153) | +8% (1096) | -4% (845) | -10% (757) | +9% (744) | +1% (579) | +5% (514) | +2% (1079) | +4% (538) | +8% (132) |
| K1 · conferma: modello ≥ Pinnacle sull'esito | +8% (863) | -1% (856) | +6% (407) | -5% (375) | -22% (255) | +8% (316) | -6% (246) | +10% (220) | -1% (524) | -5% (223) | -3% (69) |
| K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp | +6% (490) | -7% (495) | +3% (227) | -6% (193) | -20% (141) | +8% (144) | -16% (121) | +10% (94) | -8% (196) | -12% (82) | -12% (23) |
| F1 · probabilità 95% Pinnacle + 5% modello | +6% (2254) | -3% (2131) | +5% (1078) | +3% (869) | -8% (759) | +5% (746) | +3% (581) | +1% (531) | -2% (1098) | +4% (536) | -2% (142) |

### ampio: per stagione (CLV medio; tutto il periodo)

| strategia | 16/17 | 17/18 | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | +1,9% | +2,3% | +1,3% | +1,7% | +1,0% | +2,2% | +1,8% | +1,9% | +2,1% | +1,0% | +1,2% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | +2,6% | +2,7% | +1,7% | +2,2% | +2,2% | +3,2% | +2,2% | +2,6% | +3,2% | +1,6% | +1,7% |
| K3 · conferma molto forte: modello ≥ Pinnacle + 2 pp | +3,2% | +2,9% | +2,3% | +2,8% | +3,3% | +4,6% | +1,8% | +3,5% | +3,1% | +1,8% | +2,2% |
| F1 · probabilità 95% Pinnacle + 5% modello | +2,1% | +2,4% | +1,5% | +1,9% | +1,1% | +2,4% | +2,0% | +1,8% | +2,5% | +1,1% | +1,6% |

### ampio: per mercato e fascia di quota (verifica)

| strategia | gruppo | scommesse | CLV medio | ROI flat | ± ES |
|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 1X2 | 6193 | +1,63% | +2,2% | 1,9% |
| P · solo distanza da Pinnacle | over/under 2,5 | 91 | +1,91% | -16,2% | 10,1% |
| P · solo distanza da Pinnacle | quota < 2,0 | 1014 | +2,45% | +3,0% | 2,5% |
| P · solo distanza da Pinnacle | quota 2,0–3,5 | 2746 | +1,89% | +5,3% | 2,7% |
| P · solo distanza da Pinnacle | quota ≥ 3,5 | 2524 | +1,03% | -2,3% | 3,6% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | 1X2 | 2599 | +2,39% | -1,2% | 3,1% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | over/under 2,5 | 36 | +3,49% | -13,4% | 16,4% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | quota < 2,0 | 300 | +2,96% | +3,9% | 4,6% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | quota 2,0–3,5 | 994 | +3,38% | +6,5% | 4,5% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | quota ≥ 3,5 | 1341 | +1,55% | -8,3% | 4,9% |

### ampio: per bookmaker con almeno 100 scommesse (verifica)

| strategia | bookmaker | scommesse | CLV medio | ROI flat | ± ES |
|---|---|---|---|---|---|
| P · solo distanza da Pinnacle | 1XB | 807 | +2,51% | +3,4% | 5,2% |
| P · solo distanza da Pinnacle | B365 | 2430 | +1,20% | -0,5% | 3,3% |
| P · solo distanza da Pinnacle | BMGM | 312 | +0,99% | +0,4% | 8,5% |
| P · solo distanza da Pinnacle | BW | 584 | +2,86% | -1,4% | 5,4% |
| P · solo distanza da Pinnacle | IW | 770 | +2,58% | +8,1% | 4,2% |
| P · solo distanza da Pinnacle | VC | 589 | -0,45% | -0,6% | 7,0% |
| P · solo distanza da Pinnacle | WH | 571 | +2,46% | +3,1% | 6,0% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | 1XB | 424 | +3,15% | +3,8% | 7,5% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | B365 | 1078 | +1,90% | -1,1% | 5,1% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | BMGM | 124 | +1,78% | -19,1% | 13,1% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | BW | 197 | +3,87% | -2,7% | 9,9% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | IW | 282 | +3,07% | -1,1% | 7,5% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | VC | 233 | +0,65% | -3,7% | 11,7% |
| K1 · conferma: modello ≥ Pinnacle sull'esito | WH | 193 | +3,95% | -7,7% | 10,0% |

