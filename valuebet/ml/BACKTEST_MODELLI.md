# Backtest della strategia con i nuovi modelli (C+ al posto del Dixon-Coles del motore)

Script: `ml/backtest_modelli.py`. Tutte le tabelle di questo documento sono generate dallo script (file
`tabelle.md` nella cartella di cache) e copiate qui senza ritocchi. Simulazione su carta: nessuna scommessa
reale, nessun contatto con i bookmaker; dati football-data.co.uk già in `cache/`.

## In breve

1. **Il CLV migliora con C+, ma di poco.** Fuori campione (1819–2627) il filtro di accordo con C+ porta il CLV
   medio da +1,45% a +1,97% (portafoglio adm) e da +1,60% a +2,07% (ampio), con un numero di scommesse
   simile (−10%). Sulle scommesse che i due filtri **non** hanno in comune la differenza è +1,1/+1,3 punti con
   z = 2,5–3,0. È però **concentrata nelle stagioni COVID** 2019/20 e 2020/21: senza queste due la differenza
   scende a +0,3 punti (adm, z 0,6) e +0,7 punti (ampio, z 1,9). Nelle stagioni di taratura 1617–1718 i due
   filtri erano pari (adm +1,54% contro +1,53%).
2. **Il CLV in più non diventa guadagno.** Con tutti i filtri basati sui modelli nuovi (A, B, C, C+) il ROI
   resta sotto il CLV di 4–9 punti; con C+ (ampio) −4,5% di ROI contro +2,1% di CLV (z della differenza −2,1).
   Senza filtro, invece, ROI e CLV coincidono (+1,9% e +1,6%).
3. **Perché: la chiusura Pinnacle non è imparziale rispetto ai modelli.** Su tutte le 51.000 partite con
   Pinnacle, quando C o C+ si discostano dall'apertura la chiusura si sposta verso di loro (β = +0,02/+0,04,
   come già visto in `ml/RISULTATI_MODELLI.md`). Ma per tutti i modelli gli esiti vanno nella direzione
   **opposta**, anche rispetto alla chiusura (β tra −0,09 e −0,17, t tra −1,7 e −5,0). In pratica il mercato
   tende a muoversi verso informazioni "da modello" che non sono informative. Filtrare con il modello fa quindi guadagnare CLV, ma quel CLV
   sovrastima il vantaggio vero. **Il CLV contro la chiusura Pinnacle non è un metro affidabile per questo
   tipo di filtro.**
4. **Le strategie nuove non battono la strategia semplice.** I parametri sono stati scelti solo su 1617–1718.
   Le fusioni mercato/modello sono state scelte con il peso più piccolo provato (w = 0,05) e danno lo stesso
   risultato del "nessun filtro". Pesi ≥ 0,15 portano il CLV a zero o sotto (−2,3% con w = 0,3). Alzare la
   soglia di disaccordo C+ − mercato fa salire il CLV medio (fino a +2,5/+4,5% con 5 punti) ma riduce molto le
   scommesse; il profitto atteso complessivo cala e il ROI resta negativo.
5. **Raccomandazione.** Non sostituire il Dixon-Coles con C+ come filtro sulla base del solo CLV. Le due
   versioni senza modello ("nessun filtro" e fusione con w = 0,05) hanno il CLV più solido (z 9–15, positivo in
   9 stagioni su 9) e sono le uniche con ROI coerente con il CLV. Da valutare: togliere il filtro del modello,
   oppure tenerlo solo dopo una verifica sugli esiti su nuove stagioni.

## Tabella principale: fuori campione 1819–2627 (9 stagioni, 22 campionati)

CLV = quota presa × probabilità di chiusura Pinnacle senza margine − 1 (Betfair Exchange dove Pinnacle manca,
cioè nel 2026/27). z e IC 95% usano errori standard raggruppati per blocco (lun-mer / gio-dom). ROI flat =
1 unità per scommessa (± errore standard). Kelly = puntate del motore (Kelly 1/4, limiti 2% / 3% / 30%), conto
continuo da 10.000 € per tutte le 9 stagioni. Le righe S1–S4 sono le strategie nuove (punto 5 della richiesta)
con i parametri scelti su 1617–1718. La riga S3 coincide con il filtro C+ perché la taratura ha scelto soglia 0.

| strategia | adm: n | adm: CLV (z) | adm: ROI flat | adm: ROI Kelly | ampio: n | ampio: CLV (z) | ampio: ROI flat | ampio: ROI Kelly |
|---|---|---|---|---|---|---|---|---|
| Motore attuale (filtro DC del motore) | 1355 | +1,45% (5,8) | −1,6% ±4,4 | −4,3% | 2591 | +1,60% (8,3) | +2,3% ±3,2 | +1,3% |
| Filtro A · Dixon-Coles dinamico | 1343 | +1,69% (6,2) | −2,7% ±4,7 | −4,4% | 2349 | +1,57% (7,4) | −2,4% ±3,5 | −4,1% |
| Filtro B · Rating | 977 | +1,28% (3,7) | −7,7% ±5,4 | −11,3% | 1777 | +1,07% (4,2) | −5,1% ±4,0 | −5,4% |
| Filtro C · XGBoost | 1370 | +1,94% (7,5) | −3,9% ±4,3 | −2,0% | 2588 | +2,04% (10,8) | −3,2% ±3,1 | +1,3% |
| **Filtro C+ · XGBoost con rating** | 1210 | **+1,97% (7,1)** | −4,8% ±4,7 | −2,5% | 2340 | **+2,07% (10,3)** | −4,5% ±3,2 | +1,6% |
| Nessun filtro (sharp contro soft) | 3211 | +1,36% (9,3) | +0,9% ±2,8 | +2,1% | 6284 | +1,64% (14,8) | +1,9% ±1,9 | +4,6% |
| S1 fusione lineare w = 0,05 | 3251 | +1,30% (8,8) | +1,3% ±2,8 | +0,3% | 6324 | +1,73% (14,6) | +1,7% ±2,0 | +3,0% |
| S2 pool log-lineare w = 0,05 | 3249 | +1,28% (8,7) | +1,6% ±2,8 | +0,5% | 6352 | +1,74% (14,7) | +1,9% ±1,9 | +3,0% |
| S3 disaccordo C+ ≥ 0 punti (= filtro C+) | 1210 | +1,97% (7,1) | −4,8% ±4,7 | −2,5% | 2340 | +2,07% (10,3) | −4,5% ±3,2 | +1,6% |
| S4 fusione w = 0,10 + disaccordo ≥ 1 punto | 2435 | +0,45% (2,2) | −0,2% ±3,3 | −3,3% | 4397 | +0,74% (4,5) | −4,1% ±2,4 | −2,3% |

Tabelle complete (IC, % di scommesse con CLV positivo, EV medio, P/L, drawdown, conto finale):

### Portafoglio adm (solo bet365 e bwin)

| strategia | scommesse | CLV medio | IC 95% | z | CLV>0 | EV medio | ROI flat (±ES) | P/L flat (u) | maxDD flat (u) | Kelly: n | ROI Kelly | conto finale | maxDD Kelly |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | 1355 | +1,45% | [+0,95%; +1,94%] | 5,8 | 58% | +2,61% | -1,6% (±4,4%) | -21,3 | 103,2 | 1353 | -4,3% | 8.570 € | 22,1% |
| DC del motore (file ml/preds) | 1355 | +1,45% | [+0,95%; +1,94%] | 5,8 | 58% | +2,61% | -1,6% (±4,4%) | -21,3 | 103,2 | 1353 | -4,3% | 8.570 € | 22,1% |
| A · Dixon-Coles dinamico | 1343 | +1,69% | [+1,16%; +2,22%] | 6,2 | 57% | +2,68% | -2,7% (±4,7%) | -36,3 | 98,0 | 1338 | -4,4% | 8.667 € | 19,5% |
| B · Rating | 977 | +1,28% | [+0,60%; +1,95%] | 3,7 | 54% | +2,74% | -7,7% (±5,4%) | -75,7 | 115,1 | 970 | -11,3% | 7.606 € | 29,9% |
| C · XGBoost | 1370 | +1,94% | [+1,43%; +2,44%] | 7,5 | 60% | +2,60% | -3,9% (±4,3%) | -53,7 | 127,1 | 1369 | -2,0% | 9.298 € | 15,6% |
| C+ · XGBoost con rating | 1210 | +1,97% | [+1,43%; +2,52%] | 7,1 | 59% | +2,64% | -4,8% (±4,7%) | -58,4 | 88,7 | 1209 | -2,5% | 9.266 € | 18,3% |
| Nessun filtro (solo sharp vs soft) | 3211 | +1,36% | [+1,07%; +1,65%] | 9,3 | 59% | +2,58% | +0,9% (±2,8%) | 29,4 | 112,5 | 3211 | +2,1% | 12.264 € | 14,2% |
| S1 fusione lineare: lineare w=0.05 EV≥1% | 3251 | +1,30% | [+1,01%; +1,58%] | 8,8 | 58% | +2,64% | +1,3% (±2,8%) | 42,6 | 73,9 | 3249 | +0,3% | 10.263 € | 16,2% |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | 3249 | +1,28% | [+0,99%; +1,57%] | 8,7 | 58% | +2,63% | +1,6% (±2,8%) | 51,8 | 79,0 | 3246 | +0,5% | 10.493 € | 15,6% |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | 1210 | +1,97% | [+1,43%; +2,52%] | 7,1 | 59% | +2,64% | -4,8% (±4,7%) | -58,4 | 88,7 | 1209 | -2,5% | 9.266 € | 18,3% |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | 2435 | +0,45% | [+0,05%; +0,86%] | 2,2 | 51% | +2,87% | -0,2% (±3,3%) | -5,5 | 73,2 | 2418 | -3,3% | 7.839 € | 31,5% |

### Portafoglio ampio (tutti i bookmaker dei dati)

| strategia | scommesse | CLV medio | IC 95% | z | CLV>0 | EV medio | ROI flat (±ES) | P/L flat (u) | maxDD flat (u) | Kelly: n | ROI Kelly | conto finale | maxDD Kelly |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | 2591 | +1,60% | [+1,22%; +1,98%] | 8,3 | 60% | +2,65% | +2,3% (±3,2%) | 60,0 | 80,3 | 2588 | +1,3% | 11.058 € | 23,1% |
| DC del motore (file ml/preds) | 2591 | +1,60% | [+1,22%; +1,98%] | 8,3 | 60% | +2,65% | +2,3% (±3,2%) | 60,0 | 80,3 | 2588 | +1,3% | 11.058 € | 23,1% |
| A · Dixon-Coles dinamico | 2349 | +1,57% | [+1,16%; +1,99%] | 7,4 | 58% | +2,71% | -2,4% (±3,5%) | -57,1 | 98,0 | 2322 | -4,1% | 7.927 € | 29,9% |
| B · Rating | 1777 | +1,07% | [+0,57%; +1,56%] | 4,2 | 54% | +2,73% | -5,1% (±4,0%) | -91,5 | 130,4 | 1748 | -5,4% | 7.575 € | 34,0% |
| C · XGBoost | 2588 | +2,04% | [+1,67%; +2,41%] | 10,8 | 62% | +2,62% | -3,2% (±3,1%) | -83,4 | 154,3 | 2586 | +1,3% | 11.138 € | 25,4% |
| C+ · XGBoost con rating | 2340 | +2,07% | [+1,68%; +2,46%] | 10,3 | 62% | +2,61% | -4,5% (±3,2%) | -105,7 | 136,0 | 2338 | +1,6% | 11.299 € | 18,6% |
| Nessun filtro (solo sharp vs soft) | 6284 | +1,64% | [+1,42%; +1,85%] | 14,8 | 61% | +2,69% | +1,9% (±1,9%) | 119,8 | 138,9 | 6284 | +4,6% | 28.267 € | 21,4% |
| S1 fusione lineare: lineare w=0.05 EV≥1% | 6324 | +1,73% | [+1,50%; +1,96%] | 14,6 | 61% | +2,72% | +1,7% (±2,0%) | 106,4 | 82,4 | 6323 | +3,0% | 20.081 € | 22,1% |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | 6352 | +1,74% | [+1,51%; +1,97%] | 14,7 | 61% | +2,70% | +1,9% (±1,9%) | 119,2 | 91,5 | 6350 | +3,0% | 20.438 € | 23,2% |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | 2340 | +2,07% | [+1,68%; +2,46%] | 10,3 | 62% | +2,61% | -4,5% (±3,2%) | -105,7 | 136,0 | 2338 | +1,6% | 11.299 € | 18,6% |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | 4397 | +0,74% | [+0,42%; +1,07%] | 4,5 | 53% | +2,87% | -4,1% (±2,4%) | -180,2 | 224,1 | 4359 | -2,3% | 6.808 € | 36,7% |

## C+ contro il Dixon-Coles del motore, a parità di partite

I due filtri scelgono spesso le stesse scommesse. Il confronto più pulito riguarda le scommesse che sceglie uno
solo dei due filtri.

### adm

| gruppo | scommesse | CLV medio | IC 95% | z | ROI flat |
|---|---|---|---|---|---|
| in entrambe | 743 | +1,76% | [+1,02%; +2,50%] | 4,7 | -12,2% |
| solo DC motore | 612 | +1,07% | [+0,50%; +1,64%] | 3,7 | +11,3% |
| solo C+ | 467 | +2,31% | [+1,54%; +3,09%] | 5,8 | +6,9% |

Differenza di CLV medio tra le scommesse scelte solo da C+ e quelle scelte solo dal DC del motore:
- tutte le stagioni 1819–2627: +1,25%, z = 2,5 (solo DC 612 scommesse, solo C+ 467).
- escluse 1920 e 2021 (stagioni COVID): +0,33%, z = 0,6 (solo DC 441 scommesse, solo C+ 316).

CLV medio filtro C+ − filtro DC del motore, per stagione:

| 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 | C+ meglio |
|---|---|---|---|---|---|---|---|---|---|
| +0,4% | +0,9% | +1,9% | +0,3% | -0,1% | -0,5% | -0,1% | +0,4% | -0,2% | 5/9 |

Scommesse senza filtro tenute o scartate dal filtro C+ (e, sotto, dal filtro DC del motore):

| gruppo | scommesse | CLV medio | IC 95% | z | ROI flat |
|---|---|---|---|---|---|
| tenute da C+ | 1205 | +1,98% | [+1,44%; +2,53%] | 7,1 | -5,1% |
| scartate da C+ | 2006 | +0,99% | [+0,64%; +1,33%] | 5,6 | +4,5% |
| tenute dal DC motore | 1352 | +1,46% | [+0,97%; +1,95%] | 5,8 | -1,6% |
| scartate dal DC motore | 1859 | +1,29% | [+0,93%; +1,65%] | 7,0 | +2,8% |

ROI flat per stagione delle scommesse senza filtro tenute / scartate da C+ (tra parentesi il numero):

| gruppo | 16/17 (tar.) | 17/18 (tar.) | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ROI flat tenute da C+ | +6% (370) | -4% (408) | +4% (242) | -12% (269) | -30% (143) | +8% (147) | -0% (153) | -2% (137) | -4% (48) | -9% (36) | +4% (30) |
| ROI flat scartate da C+ | +3% (625) | -14% (552) | +7% (403) | -1% (343) | -4% (287) | +9% (272) | +5% (204) | +2% (213) | +10% (120) | +18% (116) | +11% (48) |

CLV del motore attuale con la metrica di vbengine (media chiusura PS+BFE): +1,48%.

### ampio

| gruppo | scommesse | CLV medio | IC 95% | z | ROI flat |
|---|---|---|---|---|---|
| in entrambe | 1413 | +1,94% | [+1,41%; +2,46%] | 7,2 | -7,9% |
| solo DC motore | 1178 | +1,20% | [+0,72%; +1,67%] | 4,9 | +14,6% |
| solo C+ | 927 | +2,28% | [+1,76%; +2,79%] | 8,6 | +0,7% |

Differenza di CLV medio tra le scommesse scelte solo da C+ e quelle scelte solo dal DC del motore:
- tutte le stagioni 1819–2627: +1,08%, z = 3,0 (solo DC 1178 scommesse, solo C+ 927).
- escluse 1920 e 2021 (stagioni COVID): +0,72%, z = 1,9 (solo DC 912 scommesse, solo C+ 699).

CLV medio filtro C+ − filtro DC del motore, per stagione:

| 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 | C+ meglio |
|---|---|---|---|---|---|---|---|---|---|
| +0,7% | +0,7% | +1,2% | +0,4% | +0,4% | -0,1% | +0,2% | +0,2% | -0,4% | 7/9 |

Scommesse senza filtro tenute o scartate dal filtro C+ (e, sotto, dal filtro DC del motore):

| gruppo | scommesse | CLV medio | IC 95% | z | ROI flat |
|---|---|---|---|---|---|
| tenute da C+ | 2296 | +2,09% | [+1,69%; +2,49%] | 10,3 | -6,4% |
| scartate da C+ | 3988 | +1,37% | [+1,13%; +1,62%] | 10,9 | +6,7% |
| tenute dal DC motore | 2549 | +1,61% | [+1,23%; +1,99%] | 8,3 | +1,0% |
| scartate dal DC motore | 3735 | +1,65% | [+1,41%; +1,89%] | 13,5 | +2,5% |

ROI flat per stagione delle scommesse senza filtro tenute / scartate da C+ (tra parentesi il numero):

| gruppo | 16/17 (tar.) | 17/18 (tar.) | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ROI flat tenute da C+ | +9% (793) | -2% (811) | +2% (388) | -13% (354) | -30% (232) | +5% (264) | -2% (230) | +3% (191) | -12% (405) | -4% (176) | +1% (56) |
| ROI flat scartate da C+ | +7% (1549) | -4% (1342) | +11% (708) | +3% (491) | -1% (525) | +11% (480) | +3% (349) | +5% (323) | +10% (674) | +7% (362) | +13% (76) |

CLV del motore attuale con la metrica di vbengine (media chiusura PS+BFE): +1,66%.

Come leggere queste tabelle:
- **Le scommesse "solo C+" hanno un CLV più alto di quelle "solo DC"** (+1,1/+1,3 punti, z 2,5–3,0). C+ fa
  meglio del DC in 5 stagioni su 9 (adm) e in 7 su 9 (ampio). Il vantaggio però viene soprattutto da 2019/20 e
  2020/21: nelle altre 7 stagioni la differenza non è significativa. Nel 2020/21 si è giocato senza pubblico e
  il vantaggio del campo è quasi sparito. Un'ipotesi da verificare: il DC del motore si è adattato più lentamente
  dei modelli con i rating.
- **Come separatore, il filtro C+ seleziona bene sul CLV ma male sugli esiti.** Le scommesse "tenute da C+"
  hanno un CLV più alto di quelle scartate, ma un ROI più basso (ampio: −6,4% contro +6,7%). In entrambi
  i portafogli le scommesse tenute rendono meno di quelle scartate in tutte le 9 stagioni fuori campione, ma non nelle
  due stagioni di taratura (vedi la tabella per stagione). È un'osservazione fatta a posteriori.
- Il filtro DC del motore quasi non separa: CLV +1,61% per le tenute e +1,65% per le scartate (ampio).
  Fuori campione il suo contributo al CLV è circa nullo. Nel 1617–1718 sembrava utile (+2,32% contro +2,10%
  senza filtro).

## Perché il CLV in più non si vede nei risultati

Regressione su tutte le partite 1X2 con apertura e chiusura Pinnacle (esiti casa e trasferta, x = probabilità
del modello − apertura, errori standard raggruppati per blocco):

| stagioni | modello | partite | (a) chiusura − apertura: β (t) | (b) esito − chiusura: β (t) | (c) esito − apertura: β (t) |
|---|---|---|---|---|---|
| 1617–1718 | Dixon-Coles del motore (stima diretta) | 15135 | 0,016 (4,0) | -0,116 (-2,7) | -0,099 (-2,4) |
| 1617–1718 | A · Dixon-Coles dinamico | 15135 | 0,036 (7,6) | -0,150 (-3,0) | -0,114 (-2,3) |
| 1617–1718 | B · Rating | 15135 | 0,025 (4,6) | -0,148 (-2,6) | -0,123 (-2,2) |
| 1617–1718 | C · XGBoost | 15135 | 0,034 (7,0) | -0,085 (-1,7) | -0,051 (-1,0) |
| 1617–1718 | C+ · XGBoost con rating | 15135 | 0,040 (6,9) | -0,142 (-2,5) | -0,102 (-1,8) |
| 1819–2627 | Dixon-Coles del motore (stima diretta) | 35836 | 0,000 (0,1) | -0,126 (-4,6) | -0,126 (-4,6) |
| 1819–2627 | A · Dixon-Coles dinamico | 35836 | 0,004 (1,3) | -0,158 (-5,0) | -0,154 (-4,8) |
| 1819–2627 | B · Rating | 35836 | -0,017 (-5,1) | -0,169 (-4,9) | -0,185 (-5,3) |
| 1819–2627 | C · XGBoost | 35836 | 0,034 (9,7) | -0,107 (-3,2) | -0,074 (-2,2) |
| 1819–2627 | C+ · XGBoost con rating | 35836 | 0,024 (6,3) | -0,144 (-3,8) | -0,120 (-3,2) |

- (a) > 0: **la chiusura si muove verso il modello.** Con errori raggruppati per blocco il t di C/C+ è 6–10.
  Il t ≈ 28–34 di `RISULTATI_MODELLI.md` (`ml/evaluate.py`, funzione `movement`) tratta ogni
  partita come indipendente e sovrastima la precisione. Il DC del motore,
  invece, fuori campione non anticipa più nulla (β = 0,000).
- (b) < 0 per tutti i modelli e in entrambi i periodi: **dove il modello è più ottimista del mercato, l'esito
  arriva meno spesso di quanto dica anche la chiusura.** La chiusura è quindi spostata troppo verso il modello.
  Lo confermava già il test di combinazione di `RISULTATI_MODELLI.md` (sezione 4): il peso del modello nel pool
  con Pinnacle è negativo per tutti i modelli.
- Conseguenza: **una strategia che sceglie le scommesse in base all'accordo con il modello ottiene un CLV che
  sovrastima il vantaggio reale.** Il test più semplice è confrontare ROI e CLV, che a lungo andare dovrebbero
  coincidere:

### adm: ROI − CLV

Controllo: ROI flat − CLV (se il CLV misura il vantaggio vero, la differenza è ~0):

| strategia | scommesse | ROI − CLV | z (ES semplice) |
|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | 1354 | -3,1% | -0,7 |
| DC del motore (file ml/preds) | 1354 | -3,1% | -0,7 |
| A · Dixon-Coles dinamico | 1342 | -4,5% | -1,0 |
| B · Rating | 976 | -9,2% | -1,7 |
| C · XGBoost | 1370 | -5,9% | -1,4 |
| C+ · XGBoost con rating | 1209 | -6,9% | -1,5 |
| Nessun filtro (solo sharp vs soft) | 3210 | -0,5% | -0,2 |
| S1 fusione lineare: lineare w=0.05 EV≥1% | 3250 | -0,0% | -0,0 |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | 3248 | +0,3% | 0,1 |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | 1209 | -6,9% | -1,5 |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | 2434 | -0,7% | -0,2 |

### ampio: ROI − CLV

Controllo: ROI flat − CLV (se il CLV misura il vantaggio vero, la differenza è ~0):

| strategia | scommesse | ROI − CLV | z (ES semplice) |
|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | 2590 | +0,7% | 0,2 |
| DC del motore (file ml/preds) | 2590 | +0,7% | 0,2 |
| A · Dixon-Coles dinamico | 2348 | -4,1% | -1,1 |
| B · Rating | 1776 | -6,3% | -1,6 |
| C · XGBoost | 2588 | -5,3% | -1,7 |
| C+ · XGBoost con rating | 2339 | -6,6% | -2,1 |
| Nessun filtro (solo sharp vs soft) | 6282 | +0,3% | 0,1 |
| S1 fusione lineare: lineare w=0.05 EV≥1% | 6322 | -0,1% | -0,0 |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | 6350 | +0,1% | 0,1 |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | 2339 | -6,6% | -2,1 |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | 4395 | -4,9% | -2,0 |

Con i filtri dei modelli nuovi la differenza è sempre negativa (−4/−9 punti; con C+ z −1,5 per adm e −2,1 per
ampio). Senza filtro e con le fusioni a peso piccolo è circa zero. Il DC del motore sta in mezzo (−3,1% adm,
+0,7% ampio). Presa da sola, ogni differenza è al limite della significatività. Però il segno è coerente tra
modelli, tra portafogli e con la regressione su tutte le partite.

## Strategie nuove: taratura su 1617–1718, verifica su 1819–2627

Griglia (sempre con C+; 65 combinazioni per portafoglio):
- **S1 fusione lineare** p = (1−w)·sharp + w·C+, con w = 0,05/0,10/0,15/0,20/0,30, con e senza filtro di
  accordo, EV minimo 1% o 2%;
- **S2 pool log-lineare** p ∝ sharp^(1−w)·C+^w (come `engine.blend`), stessa griglia;
- **S3 disaccordo minimo**: probabilità = sharp, ma si scommette solo se C+ − sharp ≥ X sull'esito
  (X = 0; 0,5; 1; 2; 3; 4; 5; 7,5 punti), EV minimo 1% o 2%;
- **S4 fusione + disaccordo**: S1 con w = 0,1/0,2/0,3 e X = 1/2/3 punti.

Criterio di scelta, fissato prima di guardare il periodo di verifica: per ogni famiglia, la combinazione con la
**somma del CLV più alta** (cioè il profitto atteso a puntata fissa) su 1617–1718, con almeno 30 scommesse.
Nel 1617–1718 c'è solo l'1X2, perché football-data non ha quote Pinnacle over/under prima del 2019/20.
Le combinazioni scelte sono uguali nei due portafogli: S1 e S2 con w = 0,05 senza filtro, S3 con X = 0
(coincide con il filtro C+), S4 con w = 0,1 e X = 1 punto.

Cosa mostra la griglia (completa in appendice, con la verifica affiancata solo per controllo):
- **La fusione aiuta solo con un peso minimo.** Con w = 0,05 il risultato è quasi uguale al "nessun filtro";
  già con w = 0,15 il CLV va a ~0 e con w = 0,3 a −2,3% (adm). Usare il modello come stima rovina il CLV, come
  già osservato nel README per il DC del motore.
- **Soglia di disaccordo (S3):** la taratura e la verifica concordano. Più alta è la soglia, più alto è il CLV
  medio: adm da +1,97% (X = 0) a +3,10% (X = 5 punti, 257 scommesse); ampio da +2,07% a +2,53% (504
  scommesse). Però le scommesse calano più in fretta del CLV, quindi la somma del CLV scende. Il ROI resta
  negativo quasi ovunque (da −5% a −20% per adm con X = 1–5). È lo stesso fenomeno descritto sopra: più il modello
  si discosta, più la chiusura gli va dietro, ma gli esiti no.
- **S4** (fusione + soglia) è peggiore di tutte le altre, già in taratura.

## Per stagione

### adm: CLV per stagione (tra parentesi le scommesse)

| strategia | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 | stagioni CLV>0 |
|---|---|---|---|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | +1,5% (300) | +1,1% (272) | +0,8% (163) | +1,8% (179) | +2,6% (129) | +2,1% (150) | +0,8% (64) | +0,4% (66) | +0,9% (32) | 9/9 |
| DC del motore (file ml/preds) | +1,5% (300) | +1,1% (272) | +0,8% (163) | +1,8% (179) | +2,6% (129) | +2,1% (150) | +0,8% (64) | +0,4% (66) | +0,9% (32) | 9/9 |
| A · Dixon-Coles dinamico | +1,6% (303) | +2,1% (266) | +2,3% (165) | +1,3% (170) | +1,9% (146) | +1,9% (152) | +0,2% (54) | +0,7% (58) | +1,2% (29) | 9/9 |
| B · Rating | +1,2% (241) | +1,2% (210) | +2,4% (123) | +1,1% (114) | +1,8% (100) | +1,0% (109) | -2,7% (33) | +1,1% (26) | +1,5% (21) | 8/9 |
| C · XGBoost | +2,3% (283) | +1,5% (298) | +2,3% (163) | +2,3% (182) | +2,8% (171) | +1,7% (143) | -0,4% (59) | +1,3% (39) | +1,1% (32) | 8/9 |
| C+ · XGBoost con rating | +1,9% (243) | +2,0% (271) | +2,7% (144) | +2,1% (148) | +2,5% (153) | +1,6% (137) | +0,7% (48) | +0,9% (36) | +0,7% (30) | 9/9 |
| Nessun filtro (solo sharp vs soft) | +1,1% (645) | +1,8% (612) | +1,7% (430) | +1,0% (419) | +1,9% (357) | +1,6% (350) | +0,1% (168) | +0,6% (152) | +1,1% (78) | 9/9 |
| S1 fusione lineare: lineare w=0.05 EV≥1% | +1,1% (657) | +1,9% (624) | +1,3% (450) | +0,9% (416) | +1,9% (352) | +1,2% (366) | +0,4% (162) | +0,9% (148) | +1,1% (76) | 9/9 |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | +1,1% (658) | +1,9% (628) | +1,2% (448) | +0,9% (414) | +1,9% (352) | +1,3% (358) | +0,4% (163) | +0,6% (153) | +1,1% (75) | 9/9 |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | +1,9% (243) | +2,0% (271) | +2,7% (144) | +2,1% (148) | +2,5% (153) | +1,6% (137) | +0,7% (48) | +0,9% (36) | +0,7% (30) | 9/9 |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | +0,4% (525) | +0,9% (464) | +0,1% (343) | +1,3% (294) | +1,1% (273) | -0,1% (251) | -0,2% (113) | -0,9% (110) | -1,6% (62) | 5/9 |

### ampio: CLV per stagione

| strategia | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 | stagioni CLV>0 |
|---|---|---|---|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | +0,8% (472) | +0,9% (363) | +1,0% (280) | +2,6% (316) | +1,7% (221) | +2,2% (212) | +2,5% (451) | +1,2% (222) | +1,6% (54) | 9/9 |
| DC del motore (file ml/preds) | +0,8% (472) | +0,9% (363) | +1,0% (280) | +2,6% (316) | +1,7% (221) | +2,2% (212) | +2,5% (451) | +1,2% (222) | +1,6% (54) | 9/9 |
| A · Dixon-Coles dinamico | +0,7% (445) | +1,6% (347) | +1,4% (257) | +1,9% (280) | +1,2% (211) | +2,1% (194) | +2,5% (381) | +1,1% (178) | +2,0% (56) | 9/9 |
| B · Rating | +0,6% (374) | +0,8% (270) | +1,6% (210) | +1,9% (220) | +0,7% (174) | +1,2% (142) | +1,0% (214) | +0,9% (135) | +2,2% (38) | 9/9 |
| C · XGBoost | +1,7% (450) | +1,3% (399) | +2,1% (271) | +3,1% (309) | +2,6% (258) | +2,6% (214) | +2,4% (427) | +1,0% (202) | +1,1% (58) | 9/9 |
| C+ · XGBoost con rating | +1,5% (397) | +1,6% (363) | +2,2% (242) | +3,1% (271) | +2,2% (232) | +2,1% (192) | +2,7% (409) | +1,4% (178) | +1,2% (56) | 9/9 |
| Nessun filtro (solo sharp vs soft) | +1,3% (1096) | +1,7% (845) | +1,0% (757) | +2,2% (744) | +1,8% (579) | +1,9% (514) | +2,1% (1079) | +1,0% (538) | +1,2% (132) | 9/9 |
| S1 fusione lineare: lineare w=0.05 EV≥1% | +1,4% (1096) | +1,9% (863) | +0,9% (783) | +2,4% (735) | +2,0% (566) | +1,7% (531) | +2,2% (1075) | +1,1% (538) | +1,3% (137) | 9/9 |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | +1,5% (1094) | +1,9% (866) | +0,8% (781) | +2,4% (739) | +2,0% (568) | +1,8% (526) | +2,3% (1094) | +1,1% (547) | +1,4% (137) | 9/9 |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | +1,5% (397) | +1,6% (363) | +2,2% (242) | +3,1% (271) | +2,2% (232) | +2,1% (192) | +2,7% (409) | +1,4% (178) | +1,2% (56) | 9/9 |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | +0,2% (782) | +1,0% (646) | +0,1% (569) | +2,0% (495) | +1,3% (428) | +0,1% (354) | +1,5% (641) | -0,1% (376) | +0,3% (106) | 8/9 |

Il CLV è positivo in quasi tutte le stagioni per tutte le strategie (tranne S4 e qualche stagione di B/C).
Dal 2024/25 adm ha 30–70 scommesse per stagione, quindi i valori stagionali sono molto incerti. Nel 2025/26
Pinnacle manca in molti campionati (Betfair lo sostituisce); nel 2026/27 il riferimento è solo Betfair Exchange, sia per la
scelta sia per il CLV, e la stagione è parziale.

### adm: ROI a puntata fissa per stagione

| strategia | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 |
|---|---|---|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | -4% | -17% | -20% | +16% | -1% | +8% | +41% | +20% | -21% |
| DC del motore (file ml/preds) | -4% | -17% | -20% | +16% | -1% | +8% | +41% | +20% | -21% |
| A · Dixon-Coles dinamico | +7% | -9% | -33% | +17% | -12% | +1% | +33% | -3% | -34% |
| B · Rating | -1% | -29% | -22% | +13% | -3% | +7% | +2% | -5% | -17% |
| C · XGBoost | +9% | -11% | -35% | -1% | -14% | +15% | +19% | +11% | -1% |
| C+ · XGBoost con rating | +3% | -13% | -28% | +10% | -0% | -2% | -4% | -9% | +4% |
| Nessun filtro (solo sharp vs soft) | +6% | -6% | -13% | +9% | +3% | +0% | +6% | +11% | +9% |
| S1 fusione lineare: lineare w=0.05 EV≥1% | +4% | -2% | -8% | +5% | +2% | +3% | +3% | +9% | +12% |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | +5% | -1% | -8% | +3% | +3% | +2% | +5% | +10% | +13% |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | +3% | -13% | -28% | +10% | -0% | -2% | -4% | -9% | +4% |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | -5% | +1% | +1% | +7% | -4% | +8% | -21% | +7% | -5% |

### ampio: ROI a puntata fissa per stagione

| strategia | 18/19 | 19/20 | 20/21 | 21/22 | 22/23 | 23/24 | 24/25 | 25/26 | 26/27 |
|---|---|---|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | +3% | -4% | -19% | +17% | +1% | +4% | +6% | +11% | -11% |
| DC del motore (file ml/preds) | +3% | -4% | -19% | +17% | +1% | +4% | +6% | +11% | -11% |
| A · Dixon-Coles dinamico | +3% | +1% | -28% | +15% | -12% | +9% | -2% | -12% | -19% |
| B · Rating | -2% | -16% | -23% | +8% | -4% | +8% | -9% | +9% | -12% |
| C · XGBoost | +10% | -8% | -34% | +2% | -10% | +16% | -4% | +2% | -5% |
| C+ · XGBoost con rating | +3% | -10% | -23% | +6% | -1% | +3% | -10% | -3% | +1% |
| Nessun filtro (solo sharp vs soft) | +8% | -4% | -10% | +9% | +1% | +5% | +2% | +4% | +8% |
| S1 fusione lineare: lineare w=0.05 EV≥1% | +5% | +2% | -6% | +6% | +3% | +3% | -3% | +5% | +12% |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | +6% | +3% | -6% | +5% | +4% | +3% | -3% | +5% | +12% |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | +3% | -10% | -23% | +6% | -1% | +3% | -10% | -3% | +1% |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | -5% | +4% | -6% | +0% | -2% | +7% | -19% | -9% | +8% |

Il ROI per stagione oscilla di ±20–40 punti: è dominato dal caso. Il 2020/21 (senza pubblico) è la stagione
peggiore per quasi tutti i filtri dei modelli (−19%/−35%).

## Per mercato (1X2 e over/under 2,5)

### adm

| strategia | 1X2: n | 1X2: CLV (z) | 1X2: ROI flat | OU2,5: n | OU2,5: CLV (z) | OU2,5: ROI flat |
|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | 1312 | +1,45% (5,6) | -0,9% | 43 | +1,38% (1,6) | -20,9% |
| DC del motore (file ml/preds) | 1312 | +1,45% (5,6) | -0,9% | 43 | +1,38% (1,6) | -20,9% |
| A · Dixon-Coles dinamico | 1309 | +1,65% (6,0) | -2,3% | 34 | +3,26% (3,1) | -16,9% |
| B · Rating | 951 | +1,25% (3,5) | -7,6% | 26 | +2,02% (2,2) | -14,4% |
| C · XGBoost | 1336 | +1,88% (7,2) | -4,3% | 34 | +3,97% (4,3) | +10,7% |
| C+ · XGBoost con rating | 1179 | +1,93% (6,8) | -5,1% | 31 | +3,63% (3,5) | +4,0% |
| Nessun filtro (solo sharp vs soft) | 3120 | +1,34% (9,1) | +1,4% | 91 | +1,91% (3,3) | -16,2% |
| S1 fusione lineare: lineare w=0.05 EV≥1% | 3171 | +1,28% (8,7) | +1,7% | 80 | +1,87% (3,0) | -16,1% |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | 3171 | +1,27% (8,5) | +2,1% | 78 | +1,96% (3,1) | -17,4% |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | 1179 | +1,93% (6,8) | -5,1% | 31 | +3,63% (3,5) | +4,0% |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | 2349 | +0,49% (2,3) | -0,5% | 86 | -0,42% (-0,5) | +7,3% |

### ampio

| strategia | 1X2: n | 1X2: CLV (z) | 1X2: ROI flat | OU2,5: n | OU2,5: CLV (z) | OU2,5: ROI flat |
|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | 2548 | +1,60% (8,2) | +2,7% | 43 | +1,38% (1,6) | -20,9% |
| DC del motore (file ml/preds) | 2548 | +1,60% (8,2) | +2,7% | 43 | +1,38% (1,6) | -20,9% |
| A · Dixon-Coles dinamico | 2315 | +1,55% (7,2) | -2,2% | 34 | +3,26% (3,1) | -16,9% |
| B · Rating | 1751 | +1,05% (4,1) | -5,0% | 26 | +2,02% (2,2) | -14,4% |
| C · XGBoost | 2554 | +2,02% (10,6) | -3,4% | 34 | +3,97% (4,3) | +10,7% |
| C+ · XGBoost con rating | 2309 | +2,05% (10,2) | -4,6% | 31 | +3,63% (3,5) | +4,0% |
| Nessun filtro (solo sharp vs soft) | 6193 | +1,63% (14,7) | +2,2% | 91 | +1,91% (3,3) | -16,2% |
| S1 fusione lineare: lineare w=0.05 EV≥1% | 6244 | +1,73% (14,6) | +1,9% | 80 | +1,87% (3,0) | -16,1% |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | 6274 | +1,74% (14,6) | +2,1% | 78 | +1,96% (3,1) | -17,4% |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | 2309 | +2,05% (10,2) | -4,6% | 31 | +3,63% (3,5) | +4,0% |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | 4311 | +0,77% (4,6) | -4,3% | 86 | -0,42% (-0,5) | +7,3% |

L'over/under 2,5 dà pochissime scommesse (30–90 in 9 stagioni). Nei dati c'è solo bet365, con un margine
alto rispetto a Pinnacle, e non ci sono quote Pinnacle over/under prima del 2019/20. Le stesse scommesse
compaiono in entrambi i portafogli. Il CLV più alto con C/C+ (+3,6/+4,0%) si basa su ~30 scommesse.

## Stagioni di taratura 1617–1718 (per completezza)

### adm

| strategia | scommesse | CLV medio | IC 95% | z | CLV>0 | EV medio | ROI flat (±ES) | P/L flat (u) | maxDD flat (u) | Kelly: n | ROI Kelly | conto finale | maxDD Kelly |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | 864 | +1,53% | [+0,91%; +2,15%] | 4,9 | 60% | +2,59% | -0,3% (±5,8%) | -2,3 | 75,7 | 863 | +0,7% | 10.182 € | 14,6% |
| DC del motore (file ml/preds) | 864 | +1,53% | [+0,91%; +2,15%] | 4,9 | 60% | +2,59% | -0,3% (±5,8%) | -2,3 | 75,7 | 863 | +0,7% | 10.182 € | 14,6% |
| A · Dixon-Coles dinamico | 887 | +1,68% | [+1,04%; +2,32%] | 5,1 | 59% | +2,68% | -1,2% (±5,9%) | -10,2 | 78,2 | 886 | +3,7% | 10.840 € | 14,7% |
| B · Rating | 690 | +1,44% | [+0,68%; +2,20%] | 3,7 | 56% | +2,72% | -4,1% (±6,7%) | -28,4 | 66,1 | 689 | -0,6% | 9.893 € | 16,2% |
| C · XGBoost | 822 | +1,60% | [+0,96%; +2,24%] | 4,9 | 58% | +2,66% | +4,8% (±6,0%) | 39,1 | 41,8 | 822 | +10,4% | 12.653 € | 7,1% |
| C+ · XGBoost con rating | 781 | +1,54% | [+0,87%; +2,21%] | 4,5 | 58% | +2,64% | +0,8% (±6,2%) | 5,9 | 40,6 | 780 | +5,1% | 11.096 € | 8,6% |
| Nessun filtro (solo sharp vs soft) | 1955 | +0,99% | [+0,61%; +1,37%] | 5,1 | 57% | +2,47% | -2,7% (±3,5%) | -52,6 | 124,1 | 1953 | -0,9% | 9.410 € | 24,1% |
| S1 fusione lineare: lineare w=0.05 EV≥1% | 1942 | +1,31% | [+0,89%; +1,72%] | 6,2 | 57% | +2,66% | -3,7% (±3,6%) | -71,0 | 131,6 | 1940 | -0,7% | 9.590 € | 24,2% |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | 1933 | +1,27% | [+0,87%; +1,66%] | 6,3 | 58% | +2,63% | -3,0% (±3,6%) | -58,4 | 121,9 | 1932 | -0,4% | 9.765 € | 23,1% |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | 781 | +1,54% | [+0,87%; +2,21%] | 4,5 | 58% | +2,64% | +0,8% (±6,2%) | 5,9 | 40,6 | 780 | +5,1% | 11.096 € | 8,6% |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | 1551 | +0,20% | [-0,30%; +0,70%] | 0,8 | 50% | +3,17% | -3,8% (±4,2%) | -59,2 | 77,7 | 1549 | -0,2% | 9.928 € | 10,6% |

### ampio

| strategia | scommesse | CLV medio | IC 95% | z | CLV>0 | EV medio | ROI flat (±ES) | P/L flat (u) | maxDD flat (u) | Kelly: n | ROI Kelly | conto finale | maxDD Kelly |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Motore attuale (DC del motore, stima diretta) | 1888 | +2,32% | [+1,91%; +2,72%] | 11,2 | 63% | +2,97% | +5,8% (±3,5%) | 110,1 | 64,7 | 1888 | +9,1% | 23.654 € | 19,2% |
| DC del motore (file ml/preds) | 1888 | +2,32% | [+1,91%; +2,72%] | 11,2 | 63% | +2,97% | +5,8% (±3,5%) | 110,1 | 64,7 | 1888 | +9,1% | 23.654 € | 19,2% |
| A · Dixon-Coles dinamico | 1621 | +2,45% | [+1,97%; +2,94%] | 10,0 | 62% | +3,04% | +5,0% (±4,2%) | 81,2 | 48,3 | 1621 | +13,0% | 21.020 € | 9,2% |
| B · Rating | 1388 | +2,27% | [+1,77%; +2,76%] | 9,0 | 60% | +2,95% | -0,3% (±4,2%) | -4,6 | 64,1 | 1388 | +4,3% | 12.815 € | 15,1% |
| C · XGBoost | 1767 | +2,61% | [+2,14%; +3,08%] | 10,9 | 64% | +3,05% | +9,8% (±3,7%) | 173,3 | 39,9 | 1767 | +14,6% | 37.696 € | 14,5% |
| C+ · XGBoost con rating | 1653 | +2,48% | [+2,01%; +2,95%] | 10,4 | 63% | +2,97% | +3,2% (±3,8%) | 52,8 | 49,2 | 1653 | +7,5% | 18.375 € | 21,1% |
| Nessun filtro (solo sharp vs soft) | 4495 | +2,10% | [+1,84%; +2,36%] | 15,9 | 63% | +3,05% | +2,5% (±2,1%) | 111,1 | 79,9 | 4054 | +5,2% | 39.099 € | 26,5% |
| S1 fusione lineare: lineare w=0.05 EV≥1% | 4373 | +2,26% | [+1,97%; +2,56%] | 15,1 | 63% | +3,12% | +2,0% (±2,2%) | 87,2 | 99,0 | 4090 | +5,7% | 40.825 € | 23,0% |
| S2 pool log-lineare: log-lineare w=0.05 EV≥1% | 4369 | +2,22% | [+1,94%; +2,49%] | 15,9 | 63% | +3,11% | +2,0% (±2,2%) | 87,0 | 104,9 | 4073 | +5,7% | 40.903 € | 24,2% |
| S3 disaccordo minimo: disaccordo ≥ 0.0 pp EV≥1% | 1653 | +2,48% | [+2,01%; +2,95%] | 10,4 | 63% | +2,97% | +3,2% (±3,8%) | 52,8 | 49,2 | 1653 | +7,5% | 18.375 € | 21,1% |
| S4 fusione + disaccordo: lineare w=0.10 + disaccordo ≥ 1 pp | 2648 | +1,14% | [+0,74%; +1,54%] | 5,6 | 55% | +3,44% | -1,7% (±3,0%) | -46,3 | 72,4 | 2648 | +2,9% | 14.414 € | 26,4% |

## Avvertenze

- **Il CLV non basta.** Questo è il risultato principale: per strategie che usano un modello per scegliere,
  la chiusura Pinnacle si sposta nella direzione del modello e il CLV risulta gonfiato. Bisogna guardare anche
  gli esiti (ROI − CLV, oppure log-loss e calibrazione sulle scommesse scelte). Il ROI però ha errori di
  3–5 punti anche con migliaia di scommesse.
- **Il vantaggio di C+ sul DC dipende da due stagioni** (2019/20–2020/21, il periodo COVID). Le scommesse non
  sono indipendenti: 1X2 e over/under della stessa partita e le partite dello stesso fine settimana sono
  correlate. Per questo z e IC usano errori raggruppati per blocco; il z della differenza tra gruppi non tiene
  conto della correlazione tra gruppi diversi.
- **Molti confronti.** 7 strategie di base, 65 combinazioni in griglia e 2 portafogli: qualche z vicino a 2
  è atteso per caso. Le scelte della griglia sono state fatte solo sulla taratura. Le osservazioni sulle
  scommesse "tenute/scartate" e sulla regressione degli esiti sono **analisi a posteriori**, da ricontrollare
  sulle stagioni future.
- **Dati.** Le quote "di apertura" sono gli snapshot di football-data (martedì/venerdì), non l'apertura vera
  del mercato. Dal 2018/19 tra un quarto e un terzo delle partite ha un margine Pinnacle superiore al 4% e viene escluso
  (riferimento poco liquido), soprattutto nelle serie minori. Nel 2025/26 Pinnacle c'è solo per il 38% delle
  partite (poi Betfair). Il CLV 2026/27 è misurato contro Betfair. Nel portafoglio ampio non si contano e non
  si scommettono le colonne aggregate Betbrain (BbMx/BbAv) delle stagioni fino al 2018/19: il motore le
  tratterebbe come bookmaker (`EXTRA_AGGREGATES` nello script).
- **Universo comune.** Tutte le 79.698 partite giocate 1617–2627 del motore sono state abbinate alle
  previsioni (100%), quindi tutte le strategie lavorano sulle stesse partite.
- **Verifica dell'implementazione.** Lo script ricalcola la selezione in forma vettoriale e usa
  `engine.allocate` per le puntate. Su 1718, 2324 e 2627 dà **esattamente le stesse scommesse, puntate e conto
  finale** di `vbengine.backtest.simulate` (24 confronti su 24; tabella in appendice). Il Dixon-Coles stimato
  direttamente dal motore e quello del file `ml/preds/motore_dc.parquet` danno scommesse identiche nelle stagioni
  verificate e gli stessi risultati aggregati su tutte le stagioni.
- I risultati Kelly usano un conto unico su 9 stagioni, quindi le puntate crescono o calano con il conto.
  Il ROI Kelly è più rumoroso del ROI flat.

## Come rifare

```bash
cd valuebet
OMP_NUM_THREADS=1 python3 -m ml.backtest_modelli --verifica      # ~10 min la prima volta (stima DC del motore), poi ~3 min
# opzioni: --profili adm,ampio  --cache DIR  --out FILE  --verifica-stagioni 2324,1718,2627
```

La cache (stagioni del motore, tabelle dei mercati, scommesse di ogni strategia in CSV) è in
`/tmp/claude-0/s/213505076758/scratchpad/bt_cache/`: la prima parte è riprendibile stagione per stagione.
Le tabelle vanno in `<cache>/tabelle.md`.

## Appendice A — griglia completa delle strategie nuove

### adm

La scelta è fatta sulla colonna "taratura" (criterio: somma del CLV = profitto atteso a puntata fissa, con almeno 30 scommesse); la colonna di verifica NON è stata usata per scegliere.

| famiglia | strategia | tar.: n | tar.: CLV | tar.: ΣCLV (u) | ver.: n | ver.: CLV | ver.: z | ver.: ΣCLV (u) | ver.: ROI flat |
|---|---|---|---|---|---|---|---|---|---|
| S1 fusione lineare | lineare w=0.05 EV≥1% **(scelta)** | 1942 | +1,31% | 25,4 | 3251 | +1,30% | 8,8 | 42,1 | +1,3% |
| S1 fusione lineare | lineare w=0.05 EV≥2% | 1093 | +2,05% | 22,4 | 1679 | +2,10% | 9,8 | 35,2 | -4,4% |
| S1 fusione lineare | lineare w=0.05 + accordo EV≥1% | 1124 | +1,35% | 15,1 | 1757 | +1,47% | 6,5 | 25,9 | -1,7% |
| S1 fusione lineare | lineare w=0.05 + accordo EV≥2% | 675 | +2,11% | 14,2 | 932 | +2,28% | 6,8 | 21,2 | -8,0% |
| S1 fusione lineare | lineare w=0.10 EV≥1% | 2352 | +0,58% | 13,5 | 3982 | +0,83% | 5,5 | 33,1 | +0,1% |
| S1 fusione lineare | lineare w=0.10 EV≥2% | 1358 | +1,30% | 17,6 | 2140 | +1,56% | 7,2 | 33,4 | -2,7% |
| S1 fusione lineare | lineare w=0.10 + accordo EV≥1% | 1728 | +0,21% | 3,6 | 2802 | +0,60% | 3,2 | 16,9 | -0,8% |
| S1 fusione lineare | lineare w=0.10 + accordo EV≥2% | 1054 | +1,13% | 11,9 | 1530 | +1,32% | 4,8 | 20,2 | -3,8% |
| S1 fusione lineare | lineare w=0.15 EV≥1% | 2950 | +0,09% | 2,6 | 5445 | +0,03% | 0,2 | 1,4 | -1,3% |
| S1 fusione lineare | lineare w=0.15 EV≥2% | 1864 | +0,34% | 6,3 | 3114 | +0,49% | 2,6 | 15,1 | -2,5% |
| S1 fusione lineare | lineare w=0.15 + accordo EV≥1% | 2470 | -0,20% | -4,9 | 4497 | -0,32% | -2,1 | -14,3 | -1,0% |
| S1 fusione lineare | lineare w=0.15 + accordo EV≥2% | 1631 | +0,11% | 1,7 | 2609 | +0,13% | 0,6 | 3,3 | -2,9% |
| S1 fusione lineare | lineare w=0.20 EV≥1% | 3744 | -0,73% | -27,4 | 7520 | -0,92% | -7,8 | -69,4 | -3,2% |
| S1 fusione lineare | lineare w=0.20 EV≥2% | 2517 | -0,31% | -7,7 | 4597 | -0,59% | -3,6 | -27,1 | -2,7% |
| S1 fusione lineare | lineare w=0.20 + accordo EV≥1% | 3360 | -1,01% | -33,8 | 6735 | -1,26% | -9,8 | -84,8 | -3,3% |
| S1 fusione lineare | lineare w=0.20 + accordo EV≥2% | 2341 | -0,51% | -11,9 | 4189 | -0,90% | -5,2 | -37,8 | -2,8% |
| S1 fusione lineare | lineare w=0.30 EV≥1% | 5385 | -1,82% | -97,7 | 13037 | -2,33% | -23,8 | -303,1 | -5,4% |
| S1 fusione lineare | lineare w=0.30 EV≥2% | 4057 | -1,72% | -69,7 | 8821 | -2,28% | -18,1 | -201,0 | -5,8% |
| S1 fusione lineare | lineare w=0.30 + accordo EV≥1% | 5132 | -1,98% | -101,7 | 12480 | -2,53% | -25,4 | -315,6 | -5,6% |
| S1 fusione lineare | lineare w=0.30 + accordo EV≥2% | 3940 | -1,86% | -73,1 | 8533 | -2,46% | -19,2 | -209,5 | -5,9% |
| S2 pool log-lineare | log-lineare w=0.05 EV≥1% **(scelta)** | 1933 | +1,27% | 24,5 | 3249 | +1,28% | 8,7 | 41,6 | +1,6% |
| S2 pool log-lineare | log-lineare w=0.05 EV≥2% | 1073 | +2,02% | 21,7 | 1667 | +2,13% | 9,8 | 35,4 | -5,0% |
| S2 pool log-lineare | log-lineare w=0.05 + accordo EV≥1% | 1107 | +1,29% | 14,3 | 1744 | +1,46% | 6,4 | 25,4 | -1,5% |
| S2 pool log-lineare | log-lineare w=0.05 + accordo EV≥2% | 654 | +2,02% | 13,2 | 915 | +2,38% | 7,0 | 21,8 | -8,3% |
| S2 pool log-lineare | log-lineare w=0.10 EV≥1% | 2314 | +0,65% | 15,1 | 3934 | +0,81% | 5,4 | 32,0 | -0,3% |
| S2 pool log-lineare | log-lineare w=0.10 EV≥2% | 1330 | +1,43% | 19,1 | 2096 | +1,58% | 7,3 | 33,1 | -3,4% |
| S2 pool log-lineare | log-lineare w=0.10 + accordo EV≥1% | 1684 | +0,31% | 5,2 | 2743 | +0,61% | 3,2 | 16,8 | -1,1% |
| S2 pool log-lineare | log-lineare w=0.10 + accordo EV≥2% | 1024 | +1,33% | 13,6 | 1473 | +1,33% | 4,9 | 19,7 | -4,1% |
| S2 pool log-lineare | log-lineare w=0.15 EV≥1% | 2879 | +0,17% | 4,9 | 5381 | +0,11% | 0,8 | 6,0 | -0,8% |
| S2 pool log-lineare | log-lineare w=0.15 EV≥2% | 1799 | +0,43% | 7,7 | 3003 | +0,59% | 3,1 | 17,6 | -3,9% |
| S2 pool log-lineare | log-lineare w=0.15 + accordo EV≥1% | 2383 | -0,12% | -2,8 | 4420 | -0,23% | -1,5 | -10,0 | -0,6% |
| S2 pool log-lineare | log-lineare w=0.15 + accordo EV≥2% | 1563 | +0,19% | 3,0 | 2493 | +0,26% | 1,2 | 6,5 | -4,0% |
| S2 pool log-lineare | log-lineare w=0.20 EV≥1% | 3642 | -0,60% | -21,8 | 7390 | -0,74% | -6,3 | -55,0 | -2,8% |
| S2 pool log-lineare | log-lineare w=0.20 EV≥2% | 2421 | -0,08% | -2,0 | 4452 | -0,32% | -2,0 | -14,4 | -2,2% |
| S2 pool log-lineare | log-lineare w=0.20 + accordo EV≥1% | 3252 | -0,85% | -27,8 | 6581 | -1,05% | -8,3 | -69,2 | -2,7% |
| S2 pool log-lineare | log-lineare w=0.20 + accordo EV≥2% | 2241 | -0,28% | -6,2 | 4031 | -0,63% | -3,7 | -25,4 | -2,2% |
| S2 pool log-lineare | log-lineare w=0.30 EV≥1% | 5307 | -1,66% | -88,2 | 12856 | -2,19% | -22,4 | -281,0 | -5,4% |
| S2 pool log-lineare | log-lineare w=0.30 EV≥2% | 3932 | -1,48% | -58,0 | 8643 | -2,04% | -16,5 | -176,3 | -5,4% |
| S2 pool log-lineare | log-lineare w=0.30 + accordo EV≥1% | 5047 | -1,83% | -92,4 | 12279 | -2,39% | -24,0 | -293,5 | -5,6% |
| S2 pool log-lineare | log-lineare w=0.30 + accordo EV≥2% | 3812 | -1,61% | -61,5 | 8345 | -2,22% | -17,7 | -185,3 | -5,5% |
| S3 disaccordo minimo | disaccordo ≥ 0.0 pp EV≥1% **(scelta)** | 781 | +1,54% | 12,0 | 1210 | +1,97% | 7,1 | 23,9 | -4,8% |
| S3 disaccordo minimo | disaccordo ≥ 0.0 pp EV≥2% | 419 | +1,97% | 8,3 | 622 | +2,76% | 6,7 | 17,2 | -3,7% |
| S3 disaccordo minimo | disaccordo ≥ 0.5 pp EV≥1% | 688 | +1,72% | 11,8 | 1014 | +2,06% | 6,5 | 20,9 | -4,7% |
| S3 disaccordo minimo | disaccordo ≥ 0.5 pp EV≥2% | 370 | +2,18% | 8,1 | 530 | +2,88% | 6,1 | 15,2 | -6,9% |
| S3 disaccordo minimo | disaccordo ≥ 1.0 pp EV≥1% | 615 | +1,81% | 11,1 | 881 | +2,05% | 6,0 | 18,0 | -5,1% |
| S3 disaccordo minimo | disaccordo ≥ 1.0 pp EV≥2% | 331 | +2,28% | 7,5 | 463 | +2,83% | 5,6 | 13,1 | -9,1% |
| S3 disaccordo minimo | disaccordo ≥ 2.0 pp EV≥1% | 465 | +2,08% | 9,7 | 654 | +2,23% | 5,6 | 14,6 | -8,9% |
| S3 disaccordo minimo | disaccordo ≥ 2.0 pp EV≥2% | 252 | +2,51% | 6,3 | 345 | +3,46% | 5,7 | 11,9 | -7,8% |
| S3 disaccordo minimo | disaccordo ≥ 3.0 pp EV≥1% | 365 | +1,96% | 7,2 | 464 | +2,53% | 4,9 | 11,7 | -17,9% |
| S3 disaccordo minimo | disaccordo ≥ 3.0 pp EV≥2% | 204 | +2,38% | 4,9 | 253 | +3,68% | 5,1 | 9,3 | -10,9% |
| S3 disaccordo minimo | disaccordo ≥ 4.0 pp EV≥1% | 293 | +2,31% | 6,8 | 325 | +2,56% | 4,2 | 8,3 | -20,4% |
| S3 disaccordo minimo | disaccordo ≥ 4.0 pp EV≥2% | 169 | +2,59% | 4,4 | 175 | +3,55% | 3,9 | 6,2 | -13,6% |
| S3 disaccordo minimo | disaccordo ≥ 5.0 pp EV≥1% | 214 | +3,19% | 6,8 | 257 | +3,10% | 4,4 | 8,0 | -16,0% |
| S3 disaccordo minimo | disaccordo ≥ 5.0 pp EV≥2% | 125 | +3,73% | 4,7 | 142 | +4,49% | 4,5 | 6,4 | -12,8% |
| S3 disaccordo minimo | disaccordo ≥ 7.5 pp EV≥1% | 94 | +2,93% | 2,8 | 100 | +3,81% | 3,1 | 3,8 | +1,2% |
| S3 disaccordo minimo | disaccordo ≥ 7.5 pp EV≥2% | 57 | +2,27% | 1,3 | 60 | +5,15% | 3,2 | 3,1 | +11,2% |
| S4 fusione + disaccordo | lineare w=0.10 + disaccordo ≥ 1 pp **(scelta)** | 1551 | +0,20% | 3,1 | 2435 | +0,45% | 2,2 | 11,1 | -0,2% |
| S4 fusione + disaccordo | lineare w=0.10 + disaccordo ≥ 2 pp | 1348 | +0,17% | 2,3 | 2093 | +0,39% | 1,7 | 8,1 | -1,9% |
| S4 fusione + disaccordo | lineare w=0.10 + disaccordo ≥ 3 pp | 1178 | +0,09% | 1,0 | 1766 | +0,22% | 0,8 | 3,9 | -2,7% |
| S4 fusione + disaccordo | lineare w=0.20 + disaccordo ≥ 1 pp | 3161 | -1,08% | -34,0 | 6320 | -1,44% | -10,7 | -90,9 | -3,2% |
| S4 fusione + disaccordo | lineare w=0.20 + disaccordo ≥ 2 pp | 2902 | -1,19% | -34,4 | 5834 | -1,60% | -11,4 | -93,4 | -4,4% |
| S4 fusione + disaccordo | lineare w=0.20 + disaccordo ≥ 3 pp | 2635 | -1,27% | -33,5 | 5288 | -1,81% | -12,0 | -95,9 | -4,8% |
| S4 fusione + disaccordo | lineare w=0.30 + disaccordo ≥ 1 pp | 4929 | -2,07% | -101,9 | 12029 | -2,67% | -26,3 | -321,4 | -5,7% |
| S4 fusione + disaccordo | lineare w=0.30 + disaccordo ≥ 2 pp | 4604 | -2,23% | -102,4 | 11358 | -2,85% | -27,5 | -324,0 | -6,6% |
| S4 fusione + disaccordo | lineare w=0.30 + disaccordo ≥ 3 pp | 4198 | -2,33% | -97,8 | 10509 | -3,07% | -28,4 | -322,7 | -7,3% |

### ampio

La scelta è fatta sulla colonna "taratura" (criterio: somma del CLV = profitto atteso a puntata fissa, con almeno 30 scommesse); la colonna di verifica NON è stata usata per scegliere.

| famiglia | strategia | tar.: n | tar.: CLV | tar.: ΣCLV (u) | ver.: n | ver.: CLV | ver.: z | ver.: ΣCLV (u) | ver.: ROI flat |
|---|---|---|---|---|---|---|---|---|---|
| S1 fusione lineare | lineare w=0.05 EV≥1% **(scelta)** | 4373 | +2,26% | 99,0 | 6324 | +1,73% | 14,6 | 109,5 | +1,7% |
| S1 fusione lineare | lineare w=0.05 EV≥2% | 2730 | +3,26% | 88,8 | 3388 | +2,59% | 15,2 | 87,9 | +0,5% |
| S1 fusione lineare | lineare w=0.05 + accordo EV≥1% | 2209 | +2,04% | 45,1 | 3333 | +1,75% | 10,0 | 58,4 | -2,7% |
| S1 fusione lineare | lineare w=0.05 + accordo EV≥2% | 1386 | +2,96% | 41,0 | 1783 | +2,49% | 9,7 | 44,4 | -6,0% |
| S1 fusione lineare | lineare w=0.10 EV≥1% | 4695 | +1,88% | 88,2 | 7445 | +1,28% | 10,7 | 95,0 | -0,9% |
| S1 fusione lineare | lineare w=0.10 EV≥2% | 3014 | +2,79% | 84,1 | 4087 | +2,16% | 12,9 | 88,3 | -1,6% |
| S1 fusione lineare | lineare w=0.10 + accordo EV≥1% | 3007 | +1,19% | 35,9 | 5086 | +0,88% | 5,8 | 44,8 | -3,8% |
| S1 fusione lineare | lineare w=0.10 + accordo EV≥2% | 1953 | +2,15% | 42,0 | 2796 | +1,77% | 8,2 | 49,4 | -5,1% |
| S1 fusione lineare | lineare w=0.15 EV≥1% | 5313 | +1,24% | 66,1 | 9431 | +0,50% | 4,6 | 47,0 | -2,3% |
| S1 fusione lineare | lineare w=0.15 EV≥2% | 3569 | +1,90% | 67,8 | 5524 | +1,08% | 7,2 | 59,4 | -3,2% |
| S1 fusione lineare | lineare w=0.15 + accordo EV≥1% | 3984 | +0,54% | 21,4 | 7539 | +0,02% | 0,2 | 1,8 | -3,7% |
| S1 fusione lineare | lineare w=0.15 + accordo EV≥2% | 2723 | +1,18% | 32,1 | 4459 | +0,53% | 3,1 | 23,8 | -5,2% |
| S1 fusione lineare | lineare w=0.20 EV≥1% | 6097 | +0,49% | 29,6 | 12065 | -0,34% | -3,5 | -41,0 | -3,8% |
| S1 fusione lineare | lineare w=0.20 EV≥2% | 4291 | +1,03% | 44,3 | 7570 | +0,05% | 0,4 | 3,9 | -3,1% |
| S1 fusione lineare | lineare w=0.20 + accordo EV≥1% | 5031 | -0,23% | -11,4 | 10530 | -0,81% | -7,8 | -84,9 | -4,9% |
| S1 fusione lineare | lineare w=0.20 + accordo EV≥2% | 3615 | +0,37% | 13,5 | 6709 | -0,41% | -2,9 | -27,7 | -4,2% |
| S1 fusione lineare | lineare w=0.30 EV≥1% | 7761 | -0,65% | -50,8 | 18279 | -1,59% | -19,4 | -291,4 | -5,6% |
| S1 fusione lineare | lineare w=0.30 EV≥2% | 6003 | -0,47% | -28,0 | 12856 | -1,46% | -14,3 | -188,0 | -6,2% |
| S1 fusione lineare | lineare w=0.30 + accordo EV≥1% | 7071 | -1,13% | -79,7 | 17212 | -1,90% | -22,8 | -326,6 | -6,3% |
| S1 fusione lineare | lineare w=0.30 + accordo EV≥2% | 5568 | -0,90% | -50,3 | 12236 | -1,75% | -16,8 | -213,8 | -6,9% |
| S2 pool log-lineare | log-lineare w=0.05 EV≥1% **(scelta)** | 4369 | +2,22% | 96,8 | 6352 | +1,74% | 14,7 | 110,5 | +1,9% |
| S2 pool log-lineare | log-lineare w=0.05 EV≥2% | 2718 | +3,26% | 88,5 | 3369 | +2,58% | 15,1 | 87,0 | -0,9% |
| S2 pool log-lineare | log-lineare w=0.05 + accordo EV≥1% | 2187 | +1,98% | 43,4 | 3336 | +1,77% | 10,0 | 58,9 | -2,5% |
| S2 pool log-lineare | log-lineare w=0.05 + accordo EV≥2% | 1367 | +2,94% | 40,1 | 1762 | +2,49% | 9,6 | 43,8 | -7,7% |
| S2 pool log-lineare | log-lineare w=0.10 EV≥1% | 4684 | +1,87% | 87,5 | 7420 | +1,30% | 11,1 | 96,7 | -1,1% |
| S2 pool log-lineare | log-lineare w=0.10 EV≥2% | 2988 | +2,86% | 85,5 | 4039 | +2,21% | 13,2 | 89,1 | -1,5% |
| S2 pool log-lineare | log-lineare w=0.10 + accordo EV≥1% | 2964 | +1,20% | 35,7 | 5034 | +0,92% | 6,1 | 46,1 | -3,6% |
| S2 pool log-lineare | log-lineare w=0.10 + accordo EV≥2% | 1917 | +2,27% | 43,5 | 2722 | +1,83% | 8,6 | 49,8 | -5,1% |
| S2 pool log-lineare | log-lineare w=0.15 EV≥1% | 5256 | +1,34% | 70,2 | 9390 | +0,57% | 5,4 | 53,5 | -1,7% |
| S2 pool log-lineare | log-lineare w=0.15 EV≥2% | 3492 | +2,04% | 71,2 | 5444 | +1,20% | 8,1 | 65,1 | -3,3% |
| S2 pool log-lineare | log-lineare w=0.15 + accordo EV≥1% | 3893 | +0,64% | 24,7 | 7476 | +0,10% | 0,8 | 7,2 | -3,4% |
| S2 pool log-lineare | log-lineare w=0.15 + accordo EV≥2% | 2629 | +1,34% | 35,1 | 4355 | +0,66% | 3,8 | 28,7 | -5,1% |
| S2 pool log-lineare | log-lineare w=0.20 EV≥1% | 5998 | +0,63% | 37,8 | 11927 | -0,19% | -1,9 | -22,9 | -3,4% |
| S2 pool log-lineare | log-lineare w=0.20 EV≥2% | 4231 | +1,19% | 50,4 | 7441 | +0,25% | 1,9 | 18,7 | -3,0% |
| S2 pool log-lineare | log-lineare w=0.20 + accordo EV≥1% | 4902 | -0,07% | -3,2 | 10351 | -0,64% | -6,2 | -66,6 | -4,7% |
| S2 pool log-lineare | log-lineare w=0.20 + accordo EV≥2% | 3534 | +0,53% | 18,7 | 6561 | -0,20% | -1,4 | -13,4 | -4,1% |
| S2 pool log-lineare | log-lineare w=0.30 EV≥1% | 7684 | -0,55% | -42,0 | 18115 | -1,50% | -18,3 | -272,0 | -5,5% |
| S2 pool log-lineare | log-lineare w=0.30 EV≥2% | 5882 | -0,27% | -15,9 | 12671 | -1,29% | -12,8 | -163,0 | -5,6% |
| S2 pool log-lineare | log-lineare w=0.30 + accordo EV≥1% | 6971 | -1,03% | -71,7 | 17016 | -1,80% | -21,7 | -307,0 | -6,2% |
| S2 pool log-lineare | log-lineare w=0.30 + accordo EV≥2% | 5436 | -0,71% | -38,8 | 12029 | -1,58% | -15,5 | -189,7 | -6,4% |
| S3 disaccordo minimo | disaccordo ≥ 0.0 pp EV≥1% **(scelta)** | 1653 | +2,48% | 41,0 | 2340 | +2,07% | 10,3 | 48,4 | -4,5% |
| S3 disaccordo minimo | disaccordo ≥ 0.0 pp EV≥2% | 963 | +3,51% | 33,8 | 1209 | +2,86% | 9,3 | 34,6 | -2,4% |
| S3 disaccordo minimo | disaccordo ≥ 0.5 pp EV≥1% | 1471 | +2,53% | 37,1 | 1997 | +2,05% | 9,2 | 40,9 | -4,7% |
| S3 disaccordo minimo | disaccordo ≥ 0.5 pp EV≥2% | 851 | +3,64% | 31,0 | 1027 | +2,88% | 8,4 | 29,6 | -3,8% |
| S3 disaccordo minimo | disaccordo ≥ 1.0 pp EV≥1% | 1312 | +2,65% | 34,8 | 1716 | +2,15% | 9,1 | 36,9 | -6,0% |
| S3 disaccordo minimo | disaccordo ≥ 1.0 pp EV≥2% | 761 | +3,74% | 28,5 | 889 | +2,97% | 8,1 | 26,4 | -3,5% |
| S3 disaccordo minimo | disaccordo ≥ 2.0 pp EV≥1% | 1016 | +2,95% | 29,9 | 1266 | +2,34% | 8,3 | 29,6 | -7,5% |
| S3 disaccordo minimo | disaccordo ≥ 2.0 pp EV≥2% | 589 | +3,99% | 23,5 | 667 | +3,48% | 7,7 | 23,2 | -0,6% |
| S3 disaccordo minimo | disaccordo ≥ 3.0 pp EV≥1% | 793 | +2,98% | 23,6 | 914 | +2,40% | 6,8 | 21,9 | -10,7% |
| S3 disaccordo minimo | disaccordo ≥ 3.0 pp EV≥2% | 468 | +4,05% | 18,9 | 483 | +3,54% | 6,6 | 17,1 | -0,9% |
| S3 disaccordo minimo | disaccordo ≥ 4.0 pp EV≥1% | 622 | +3,30% | 20,5 | 660 | +2,44% | 5,8 | 16,1 | -10,9% |
| S3 disaccordo minimo | disaccordo ≥ 4.0 pp EV≥2% | 382 | +4,24% | 16,2 | 344 | +3,41% | 5,2 | 11,7 | -0,4% |
| S3 disaccordo minimo | disaccordo ≥ 5.0 pp EV≥1% | 476 | +3,90% | 18,5 | 504 | +2,53% | 5,4 | 12,8 | -3,1% |
| S3 disaccordo minimo | disaccordo ≥ 5.0 pp EV≥2% | 297 | +4,84% | 14,4 | 271 | +3,64% | 5,0 | 9,9 | +4,1% |
| S3 disaccordo minimo | disaccordo ≥ 7.5 pp EV≥1% | 231 | +4,34% | 10,0 | 218 | +3,24% | 4,1 | 7,1 | +0,5% |
| S3 disaccordo minimo | disaccordo ≥ 7.5 pp EV≥2% | 154 | +4,67% | 7,2 | 119 | +4,24% | 3,7 | 5,0 | +14,1% |
| S4 fusione + disaccordo | lineare w=0.10 + disaccordo ≥ 1 pp **(scelta)** | 2648 | +1,14% | 30,3 | 4397 | +0,74% | 4,5 | 32,6 | -4,1% |
| S4 fusione + disaccordo | lineare w=0.10 + disaccordo ≥ 2 pp | 2277 | +1,14% | 25,9 | 3743 | +0,67% | 3,6 | 25,2 | -4,6% |
| S4 fusione + disaccordo | lineare w=0.10 + disaccordo ≥ 3 pp | 1952 | +1,14% | 22,2 | 3140 | +0,58% | 2,7 | 18,1 | -3,8% |
| S4 fusione + disaccordo | lineare w=0.20 + disaccordo ≥ 1 pp | 4652 | -0,36% | -16,6 | 9773 | -1,00% | -9,2 | -98,1 | -5,2% |
| S4 fusione + disaccordo | lineare w=0.20 + disaccordo ≥ 2 pp | 4202 | -0,48% | -20,0 | 8894 | -1,18% | -10,2 | -104,8 | -6,0% |
| S4 fusione + disaccordo | lineare w=0.20 + disaccordo ≥ 3 pp | 3744 | -0,60% | -22,3 | 7941 | -1,38% | -11,0 | -109,2 | -5,8% |
| S4 fusione + disaccordo | lineare w=0.30 + disaccordo ≥ 1 pp | 6679 | -1,27% | -85,0 | 16428 | -2,07% | -24,5 | -340,4 | -6,5% |
| S4 fusione + disaccordo | lineare w=0.30 + disaccordo ≥ 2 pp | 6143 | -1,43% | -88,0 | 15303 | -2,27% | -26,0 | -346,9 | -7,2% |
| S4 fusione + disaccordo | lineare w=0.30 + disaccordo ≥ 3 pp | 5518 | -1,56% | -86,1 | 13909 | -2,50% | -26,8 | -347,4 | -7,7% |

## Appendice B — verifica contro il backtest del motore

| stagione | portafoglio | filtro | scommesse motore | scommesse script | identiche | conto motore | conto script |
|---|---|---|---|---|---|---|---|
| 2324 | adm | DC motore | 149 | 149 | sì | 9.757,50 | 9.757,50 |
| 2324 | adm | nessun filtro | 349 | 349 | sì | 10.041,07 | 10.041,07 |
| 2324 | adm | C+ | 137 | 137 | sì | 9.799,83 | 9.799,83 |
| 2324 | adm | DC file | 149 | 149 | sì | 9.757,50 | 9.757,50 |
| 2324 | ampio | DC motore | 211 | 211 | sì | 9.669,66 | 9.669,66 |
| 2324 | ampio | nessun filtro | 514 | 514 | sì | 11.090,20 | 11.090,20 |
| 2324 | ampio | C+ | 192 | 192 | sì | 10.408,16 | 10.408,16 |
| 2324 | ampio | DC file | 211 | 211 | sì | 9.669,66 | 9.669,66 |
| 2324 | adm | DC stima diretta vs file | 150 | 150 | comuni 150 | | |
| 2324 | ampio | DC stima diretta vs file | 212 | 212 | comuni 212 | | |
| 1718 | adm | DC motore | 440 | 440 | sì | 9.360,66 | 9.360,66 |
| 1718 | adm | nessun filtro | 957 | 957 | sì | 8.302,44 | 8.302,44 |
| 1718 | adm | C+ | 407 | 407 | sì | 10.041,25 | 10.041,25 |
| 1718 | adm | DC file | 440 | 440 | sì | 9.360,66 | 9.360,66 |
| 1718 | ampio | DC motore | 897 | 897 | sì | 11.318,62 | 11.318,62 |
| 1718 | ampio | nessun filtro | 1958 | 1958 | sì | 12.851,92 | 12.851,92 |
| 1718 | ampio | C+ | 833 | 833 | sì | 11.317,19 | 11.317,19 |
| 1718 | ampio | DC file | 897 | 897 | sì | 11.318,62 | 11.318,62 |
| 1718 | adm | DC stima diretta vs file | 441 | 441 | comuni 441 | | |
| 1718 | ampio | DC stima diretta vs file | 900 | 900 | comuni 900 | | |
| 2627 | adm | DC motore | 32 | 32 | sì | 9.555,09 | 9.555,09 |
| 2627 | adm | nessun filtro | 78 | 78 | sì | 10.726,45 | 10.726,45 |
| 2627 | adm | C+ | 30 | 30 | sì | 10.117,21 | 10.117,21 |
| 2627 | adm | DC file | 32 | 32 | sì | 9.555,09 | 9.555,09 |
| 2627 | ampio | DC motore | 53 | 53 | sì | 9.521,99 | 9.521,99 |
| 2627 | ampio | nessun filtro | 131 | 131 | sì | 10.858,98 | 10.858,98 |
| 2627 | ampio | C+ | 55 | 55 | sì | 10.089,03 | 10.089,03 |
| 2627 | ampio | DC file | 53 | 53 | sì | 9.521,99 | 9.521,99 |
| 2627 | adm | DC stima diretta vs file | 32 | 32 | comuni 32 | | |
| 2627 | ampio | DC stima diretta vs file | 54 | 54 | comuni 54 | | |

## Appendice C — partite e righe di mercato per stagione

| stagione | partite giocate (motore) | abbinate alle previsioni | righe mercato (sharp + filtri) | di cui 1X2 | di cui OU2,5 |
|---|---|---|---|---|---|
| 1617 | 7810 | 7810 | 7627 | 7627 | 0 |
| 1718 | 7810 | 7810 | 7513 | 7513 | 0 |
| 1819 | 7689 | 7689 | 5092 | 5092 | 0 |
| 1920 | 6904 | 6904 | 9119 | 5064 | 4055 |
| 2021 | 7648 | 7648 | 11230 | 6004 | 5226 |
| 2122 | 7822 | 7822 | 9730 | 5057 | 4673 |
| 2223 | 7830 | 7830 | 11338 | 5810 | 5528 |
| 2324 | 7799 | 7799 | 10997 | 5600 | 5397 |
| 2425 | 7681 | 7681 | 9998 | 5304 | 4694 |
| 2526 | 7646 | 7646 | 9629 | 5145 | 4484 |
| 2627 | 3059 | 3059 | 4246 | 2221 | 2025 |
