# Curva di apprendimento: il problema è la quantità di dati?

**Domanda.** I modelli restano dietro a Pinnacle perché il periodo di addestramento è troppo corto?

**Esperimento** (`ml/curva_apprendimento.py`; tabelle complete in `CURVA_APPRENDIMENTO_tabelle.md`):
- due modelli v2, GLM regolarizzato e LightGBM, riaddestrati con gli stessi iperparametri e le stesse feature;
- dati di addestramento: solo le ultime K stagioni prima di ogni finestra di valutazione (più la parte già giocata della stagione in corso), con K = 1, 2, 3, 5, 7 oppure tutte (dal 2012/13);
- valutazione walk-forward su 2022/23–2025/26, circa 31.000 partite.

"Distanza da Pinnacle" è la differenza di log-loss 1X2 rispetto alle quote d'apertura di Pinnacle, in millesimi: 0 vorrebbe dire "bravo quanto Pinnacle".

## Risultati

| stagioni di addestramento | partite (media) | GLM: log-loss 1X2 | GLM: distanza da Pinnacle | LightGBM: log-loss 1X2 | LightGBM: distanza da Pinnacle |
|---|---|---|---|---|---|
| 1 | 9.663 | 1,00939 | +11,85‰ | 1,01374 | +16,00‰ |
| 2 | 17.438 | 1,00833 | +10,78‰ | 1,01005 | +12,31‰ |
| 3 | 24.989 | 1,00757 | +10,01‰ | 1,00883 | +11,30‰ |
| 5 | 40.017 | 1,00692 | +9,28‰ | 1,00750 | +9,90‰ |
| 7 | 55.350 | 1,00668 | +9,04‰ | 1,00735 | +9,62‰ |
| tutte (10–13) | 90.494 | **1,00660** | **+8,96‰** | **1,00691** | **+9,14‰** |

## Cosa dice

1. **Più dati aiutano, ma la curva è già piatta.**
   - Per il GLM, passare da 1 a 2 stagioni toglie 1,1‰ di distanza.
   - Da 5 a 7 stagioni (+15.000 partite) ne toglie 0,24‰.
   - Da 7 a tutte (+35.000 partite) ne toglie 0,08‰.
   - LightGBM, più "affamato" di dati, segue lo stesso andamento con qualche passo di ritardo.
2. **Estrapolazione** (curva a + b·n^(−c) adattata ai 6 punti):
   - raddoppiando i dati (circa 180.000 partite), la distanza scenderebbe a circa 8,5‰ (GLM) e 8,8‰ (LightGBM);
   - con dati infiniti, l'asintoto è circa 8,0‰ (GLM) e 8,5‰ (LightGBM).
   - È un'estrapolazione, quindi i numeri sono indicativi, ma l'ordine di grandezza è chiaro: **circa il 90% della distanza da Pinnacle non dipende dalla quantità di dati**.
3. **Le stagioni vecchie non danneggiano.** Aggiungere il 2012–2015 non peggiora nemmeno la stagione più recente: il calcio non è cambiato tanto da rendere inutili i dati vecchi, coerente con il risultato precedente che i pesi temporali non aiutavano.
4. **La distanza residua è informazione, non statistica.** Pinnacle incorpora ciò che i nostri dati non contengono: formazioni, infortuni, motivazioni, notizie e soldi informati. Nessuna quantità di risultati storici può insegnarlo al modello. È la stessa conclusione del backtest "contrario": quando Pinnacle e il modello non sono d'accordo, di solito ha ragione Pinnacle.

## Limiti

- **Feature calcolate sempre sull'intera storia.** Rating, forma ed Elo usano tutta la storia anche quando il modello vede poche stagioni. L'esperimento misura quanti esempi servono al modello per *imparare a usare* le feature, non quanta storia serve per *costruirle*. Un rating Elo con poca storia sarebbe peggiore, ma il dataset parte già dal 2012 e quella parte è satura.
- **Iperparametri tarati sulla finestra completa.** Con finestre corte un modello ritarato farebbe un po' meglio, soprattutto LightGBM (minimo 337 partite per foglia). Le prime righe quindi esagerano un po' il peggioramento; la conclusione sul plateau non cambia.

## Conseguenze pratiche

- Allungare lo storico (ad esempio scaricare stagioni pre-2012) varrebbe circa mezzo millesimo di log-loss: non vale lo sforzo.
- Per avvicinarsi a Pinnacle servono **dati diversi**, non più dati: formazioni ufficiali, infortuni e squalifiche, oppure le quote stesse come input.
- La strategia più promettente resta quella di usare il mercato (distanza da Pinnacle, eventualmente "contro" il modello) invece di cercare di batterlo con i soli dati storici.
