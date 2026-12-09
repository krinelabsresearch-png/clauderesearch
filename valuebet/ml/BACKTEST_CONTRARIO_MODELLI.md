# Strategia "al contrario" con tutti i modelli

Script: `ml/backtest_contrario_modelli.py`; tabelle complete: `ml/backtest_report/tabelle_contrario_modelli.md`.
Stesse regole e stesse partite per tutti i 17 modelli, più un controllo ingenuo ("frequenze di lega": solo le
frequenze storiche 1/X/2 e over 2,5 del campionato, nessuna squadra).

- X0: scommesse del motore solo dove Pinnacle > modello sull'esito; X1/X2: Pinnacle − modello ≥ 1/2 punti.
- N05/N10: probabilità = Pinnacle + λ·(Pinnacle − modello), λ = 0,05/0,10.

## Risultati principali (ROI a puntata fissa; tra parentesi le scommesse)

| modello | log-loss 1X2 | adm ver. X0 | adm ver. X1 | ampio ver. X0 | ampio ver. X1 | ampio X1: conto Kelly | adm tar. X0 | ampio tar. X0 |
|---|---|---|---|---|---|---|---|---|
| P · nessun filtro (riferimento) | – | +0,9% (3.211) | | +1,9% (6.284) | | 28.267 € | −2,7% (1.955) | +2,5% (4.495) |
| frequenze di lega (ingenuo) | 1,0800 | +1,6% | +1,5% | +3,4% | +4,2% | 27.117 € | −4,9% | +2,3% |
| Dixon-Coles del motore | 1,0348 | +2,6% | +5,2% | +2,6% | +4,1% | 27.526 € | −4,7% | +0,8% |
| **B · Rating (Elo, pi, Glicko)** | 1,0272 | **+4,8% (2.242)** | **+7,5% (1.968)** | **+5,5% (4.591)** | **+7,5% (4.053)** | **42.298 €** | **−2,3%** | **+4,0%** |
| C+ · XGBoost con rating | 1,0226 | +4,4% | +7,2% | +6,5% | +7,2% | 23.909 € | −4,9% | +2,3% |
| GLM v2 | 1,0212 | +4,4% | +5,6% | +6,2% | +7,0% | 25.887 € | −1,9% | +2,1% |
| stacking v2 | 1,0207 | +2,4% | +5,9% | +5,6% | +7,4% | 24.121 € | −3,0% | +1,9% |

ver. = verifica 2018/19–2026/27; tar. = taratura 2016/17–2017/18.

- **La strategia contraria funziona con quasi tutti i modelli** nel periodo di verifica: X1 batte P con 15
  modelli su 17 nell'80% o più dei ricampionamenti (portafoglio adm) e con tutti nel 90% o più (ampio).
- **Un modello sofisticato non serve.** Il più preciso (stacking v2) non è il migliore. Con X0 solo tre modelli
  fanno meglio di P in entrambi i portafogli e in entrambi i periodi, taratura compresa: B (il sistema di rating
  semplice: Elo + pi-rating + Glicko con logit ordinato), Random Forest v2 e CatBoost. Tra i tre B è il più
  semplice e quello con il conto Kelly più alto in verifica.
- Anche il controllo ingenuo (frequenze di lega) migliora un po' P: parte dell'effetto è un semplice schema dei
  prezzi (si scommette dove Pinnacle è più ottimista della media storica, cioè soprattutto sulle favorite), ma
  un modello di forza delle squadre lo raddoppia.
- Sull'esito scommesso la frequenza osservata è pari o superiore alla probabilità di apertura di Pinnacle con
  tutti i modelli (portafoglio ampio: da +0,2 a +1,2 punti), mentre la chiusura si sposta verso il modello.

## Cautele

- Su 17 modelli × 5 varianti scegliere il migliore a posteriori è ottimistico: B con X0 è indicato perché coerente
  in tutti e quattro i casi (2 portafogli × 2 periodi), non solo per il risultato più alto. Con X1 B rende di più in
  verifica, ma in taratura adm faceva peggio di P (−3,3% contro −2,7%).
- In taratura 2016/17–2017/18 nel portafoglio adm quasi tutte le varianti perdevano (come P); il vantaggio della
  strategia contraria si vede soprattutto dal 2018/19.
- N (estrapolazione) è più stabile tra i modelli ma rende meno di X.

## Proposta

Provare in avanti, in parallelo a P, la strategia contraria con il modello B (rating): **X0** (scommesse del
motore solo dove Pinnacle di apertura dà all'esito più probabilità del modello di rating) e, come variante più
selettiva, **X1** (almeno 1 punto in più).
