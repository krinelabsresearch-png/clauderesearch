# Solo distanza da Pinnacle contro conferma del modello combinato v2

Domanda: una strategia che scommette solo quando la quota del bookmaker supera la probabilità Pinnacle di apertura
senza margine dà gli stessi risultati di una che chiede anche la conferma del modello combinato v2 (stacking)?

Script: `ml/backtest_conferma.py` (stesse regole del motore e stesso universo di `ml/backtest_modelli.py`).
Tabelle complete: `ml/backtest_report/tabelle_conferma.md`; grafico: `ml/backtest_report/conferma_pl.png`.

## Le strategie

- **P · solo Pinnacle**: probabilità = Pinnacle di apertura senza margine; si scommette se EV ≥ 1%.
- **K1 · con conferma**: come P, ma solo sugli esiti dove il modello dà una probabilità ≥ Pinnacle.
- Varianti fissate a priori (nessuna taratura): conferma ≥ 1 pp (K2) e ≥ 2 pp (K3), EV ≥ 1% anche col modello
  (K4), probabilità fusa 95/5 e 90/10 Pinnacle/modello (F1, F2); controllo X = solo le scommesse dove il modello
  **non** concorda.

## Risultati (verifica 2018/19–2026/27)

| | adm: scommesse | adm: CLV | adm: ROI flat | adm: conto Kelly | ampio: scommesse | ampio: CLV | ampio: ROI flat | ampio: conto Kelly |
|---|---|---|---|---|---|---|---|---|
| P · solo Pinnacle | 3.211 | +1,36% | +0,9% (±2,8%) | 12.264 € | 6.284 | +1,64% | +1,9% (±1,9%) | 28.267 € |
| K1 · con conferma | 1.335 | +2,09% | −1,2% (±4,5%) | 9.870 € | 2.635 | +2,40% | −1,3% (±3,1%) | 12.623 € |
| K3 · conferma ≥ 2 pp | 610 | +2,87% | −2,6% (±6,7%) | 10.575 € | 1.221 | +2,91% | −4,9% (±4,5%) | 9.998 € |
| F1 · fusione 5% | 3.281 | +1,41% | −1,2% (±2,8%) | 9.833 € | 6.340 | +1,84% | +1,0% (±1,9%) | 20.718 € |
| X · modello contrario | 1.889 | +0,82% | +2,4% (±3,5%) | 12.493 € | 3.735 | +1,07% | +5,6% (±2,4%) | 25.285 € |

Conto Kelly: partenza 10.000 €, Kelly 1/4, massimo 2% a scommessa.

- **No, non danno gli stessi risultati.** La conferma del modello alza il CLV (+0,7–0,8 punti, sempre
  significativo) ma abbassa il ROI reale: −2,1 punti nell'adm e −3,3 nell'ampio rispetto a P (bootstrap a blocchi:
  probabilità che K1 faccia meglio di P 27% nell'adm, 8% nell'ampio). Con conferme più severe il CLV sale ancora,
  ma il ROI resta negativo.
- Dividendo le scommesse di P: quelle confermate dal modello hanno CLV +2,4% ma ROI −3,1%, quelle non confermate
  CLV +1,1% ma ROI +5,4% (ampio; differenza di ROI −8,5 punti, z = −2,1). Nell'adm la direzione è la stessa ma non
  significativa (z = −0,6).
- La perdita si concentra sulle quote ≥ 3,5 (sfavoriti e pareggi): lì K1 perde il 7–8% contro il 2% di P, mentre
  tra 2,0 e 3,5 le due strategie sono simili.
- Su tutto il periodo 2016/17–2026/27 il quadro è lo stesso: ampio P +2,1% di ROI (10.779 scommesse), K1 +0,6%.

## Interpretazione

Il modello usa informazioni pubbliche (forma, classifica, xG, rating). Quando concorda con la scommessa, la
chiusura Pinnacle si sposta verso di lui (CLV più alto), ma gli esiti non lo seguono: il mercato in chiusura
sopravvaluta proprio queste informazioni. Il vantaggio della strategia viene dalla differenza tra bookmaker soft
e Pinnacle, non dal modello: filtrare con il modello toglie proprio la parte di scommesse che rende di più.

Attenzione: il controllo X (solo scommesse contro il modello) va bene nell'ampio, ma è un risultato trovato
guardando i dati; prima di usarlo come strategia andrebbe verificato su dati nuovi (per esempio nella simulazione
in tempo reale).

## Raccomandazione

Per il motore: **strategia P** (solo distanza da Pinnacle senza margine), senza filtro del modello. Il CLV resta
utile come controllo, ma con i modelli non va usato da solo: va sempre letto insieme al ROI reale.
