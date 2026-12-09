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

{{adm: verifica fuori campione}}

### Portafoglio ampio (tutti i bookmaker dei dati)

{{ampio: verifica fuori campione}}

## C+ contro il Dixon-Coles del motore, a parità di partite

I due filtri scelgono spesso le stesse scommesse. Il confronto più pulito riguarda le scommesse che sceglie uno
solo dei due filtri.

### adm

{{adm: scommesse in comune}}

### ampio

{{ampio: scommesse in comune}}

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

{{La chiusura Pinnacle è imparziale}}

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

{{adm: scommesse in comune|ROI}}

### ampio: ROI − CLV

{{ampio: scommesse in comune|ROI}}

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

{{adm: CLV per stagione}}

### ampio: CLV per stagione

{{ampio: CLV per stagione}}

Il CLV è positivo in quasi tutte le stagioni per tutte le strategie (tranne S4 e qualche stagione di B/C).
Dal 2024/25 adm ha 30–70 scommesse per stagione, quindi i valori stagionali sono molto incerti. Nel 2025/26
Pinnacle manca in molti campionati (Betfair lo sostituisce); nel 2026/27 il riferimento è solo Betfair Exchange, sia per la
scelta sia per il CLV, e la stagione è parziale.

### adm: ROI a puntata fissa per stagione

{{adm: ROI a puntata fissa}}

### ampio: ROI a puntata fissa per stagione

{{ampio: ROI a puntata fissa}}

Il ROI per stagione oscilla di ±20–40 punti: è dominato dal caso. Il 2020/21 (senza pubblico) è la stagione
peggiore per quasi tutti i filtri dei modelli (−19%/−35%).

## Per mercato (1X2 e over/under 2,5)

### adm

{{adm: per mercato}}

### ampio

{{ampio: per mercato}}

L'over/under 2,5 dà pochissime scommesse (30–90 in 9 stagioni). Nei dati c'è solo bet365, con un margine
alto rispetto a Pinnacle, e non ci sono quote Pinnacle over/under prima del 2019/20. Le stesse scommesse
compaiono in entrambi i portafogli. Il CLV più alto con C/C+ (+3,6/+4,0%) si basa su ~30 scommesse.

## Stagioni di taratura 1617–1718 (per completezza)

### adm

{{adm: stagioni di taratura}}

### ampio

{{ampio: stagioni di taratura}}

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

{{adm: griglia delle strategie nuove}}

### ampio

{{ampio: griglia delle strategie nuove}}

## Appendice B — verifica contro il backtest del motore

{{Verifica: stesse scommesse}}

## Appendice C — partite e righe di mercato per stagione

{{Partite}}
