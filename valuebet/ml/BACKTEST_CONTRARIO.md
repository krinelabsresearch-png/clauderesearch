# Quando Pinnacle va contro il modello: Pinnacle sa qualcosa?

Script: `ml/backtest_contrario.py`; tabelle complete: `ml/backtest_report/tabelle_contrario.md`.
Modello: stacking v2. Regole e universo del motore. Parametri scelti solo su 2016/17–2017/18, verifica su
2018/19–2026/27.

## Le strategie

- **X(x)**: le scommesse del motore (quota soft con EV ≥ 1% contro Pinnacle di apertura senza margine) solo dove
  Pinnacle dà all'esito almeno x punti in più del modello (x = 0, 1, 2, 3, 5).
- **N(λ)**: probabilità = Pinnacle + λ·(Pinnacle − modello), cioè ci si spinge oltre Pinnacle nella direzione
  opposta al modello (λ = 0,05 … 0,5).

## Chi aveva ragione (verifica, esito scommesso)

| portafoglio | gruppo | modello | Pinnacle apertura | Pinnacle chiusura | frequenza osservata |
|---|---|---|---|---|---|
| adm | Pinnacle > modello (X) | 30,97% | 33,95% | 33,45% | 33,88% |
| adm | modello > Pinnacle (K) | 32,55% | 29,98% | 29,93% | 29,16% |
| ampio | Pinnacle > modello (X) | 34,25% | 37,72% | 37,23% | 38,51% |
| ampio | modello > Pinnacle (K) | 35,80% | 33,14% | 33,19% | 32,27% |

Quando i due sono in disaccordo ha ragione Pinnacle di apertura, non il modello; la chiusura si sposta di circa
mezzo punto verso il modello e così sbaglia un po' di più dell'apertura. Questo spiega perché il CLV premia le
scommesse confermate dal modello mentre il ROI premia quelle contrarie.

## Risultati (verifica 2018/19–2026/27)

| strategia | adm: n | adm: ROI flat | adm: conto Kelly | ampio: n | ampio: ROI flat | ampio: conto Kelly |
|---|---|---|---|---|---|---|
| P · solo Pinnacle | 3.211 | +0,9% (±2,8%) | 12.264 € | 6.284 | +1,9% (±1,9%) | 28.267 € |
| K · modello concorda | 1.335 | −1,2% (±4,5%) | 9.870 € | 2.635 | −1,3% (±3,1%) | 12.623 € |
| X · Pinnacle > modello | 1.889 | +2,4% (±3,5%) | 12.493 € | 3.735 | +5,6% (±2,4%) | 25.285 € |
| X · Pinnacle − modello ≥ 1 pp | 1.400 | +5,9% (±4,1%) | 13.541 € | 2.896 | +7,4% (±2,7%) | 24.121 € |
| X · Pinnacle − modello ≥ 2 pp | 1.003 | +7,0% (±4,7%) | 13.344 € | 2.183 | +6,9% (±3,0%) | 20.710 € |
| N · λ = 0,05 | 3.697 | +2,8% (±2,5%) | 14.914 € | 7.112 | +4,0% (±1,8%) | 49.205 € |

- Nel portafoglio ampio X batte P: +3,7 punti di ROI (bootstrap a blocchi, IC 95% da +0,5 a +6,9; 99% dei
  ricampionamenti). Nell'adm la direzione è la stessa ma non è significativa (74%).
- L'effetto è concentrato su quote ≥ 3,5 e sulle vittorie in trasferta: lì le scommesse contro il modello guadagnano
  e quelle confermate dal modello perdono.

## Perché non è ancora una strategia confermata

- Nelle stagioni di taratura 2016/17–2017/18 X **non** batteva P (adm −3,0% contro −2,7%; ampio +1,9% contro
  +2,5%), e il ROI non cresceva con l'intensità del disaccordo.
- I parametri scelti in taratura non reggono: adm X ≥ 5 pp (+6,2% ma ±7,6%), N λ = 0,2–0,3 (≈ 0% o negativo in
  verifica). λ = 0,05, che in verifica va bene, in taratura non era il migliore.
- Paesi con ROI positivo: 5/11 (adm), 7/11 (ampio). Stagioni positive: 7/9, come P.
- Con il Kelly il conto finale di X non supera quello di P (meno scommesse); lo supera N con λ = 0,05.
- L'idea è nata guardando questi dati: l'unica verifica pulita è su dati nuovi (simulazione in tempo reale).

## Conclusione

Il segnale è coerente con l'ipotesi (quando Pinnacle di apertura e il modello non sono d'accordo, i risultati danno
ragione a Pinnacle) ed è il primo uso del modello che migliora il ROI invece del solo CLV. Però non è abbastanza
stabile tra i periodi per sostituire la strategia P: va provato in avanti, in parallelo a P.
