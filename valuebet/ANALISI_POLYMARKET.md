# Polymarket nel value betting: tutte le analisi e i risultati

Documento riassuntivo delle prove fatte per capire se i prezzi di **Polymarket** migliorano il motore di value
betting (`valuebet/`), nel **calcio** (22 campionati europei, stagioni 2025/26 e 2026/27) e nel **tennis**
(ATP e WTA, ottobre 2025 – novembre 2026).

Polymarket è stato usato **solo in lettura** come fonte di prezzi (probabilità), mai come posto in cui scommettere:
in Italia non è autorizzato da ADM.

---

## In sintesi

| Domanda | Calcio | Tennis |
|---|---|---|
| Polymarket prevede meglio di Pinnacle/Betfair? | **No**, uguale prima della partita, un po' peggio alla chiusura | **No**, uguale |
| Usato **al posto** di Pinnacle/Betfair migliora? | **No** (con la verifica sugli orari va a zero o in negativo) | **No** |
| Usato **in media** con Pinnacle/Betfair migliora? | Sì nei dati grezzi, ma **non regge** alla verifica sugli orari | Sembra di sì, ma il guadagno viene da ~60 partite con prezzi Polymarket anomali |
| Usato come **conferma** (si scommette solo se c'è valore anche per Polymarket)? | **Sì: CLV più alto in 4 casi su 4**, anche nella verifica severa; profitto atteso totale più alto in 4/4 (2/4 nella verifica severa) | **No**, peggiora |
| Conclusione | **Promettente come "secondo voto"**: da provare dal vivo | Nessun miglioramento affidabile |

---

## 1. Concetti usati (glossario breve)

- **Quota giusta**: la quota senza il margine del bookmaker. Si ottiene "togliendo il margine" (metodo *power*)
  dalle quote dei riferimenti affidabili (*sharp*): **Pinnacle** e **Betfair Exchange**.
- **EV (valore atteso)**: `probabilità giusta × quota offerta − 1`. EV +3% = in media si guadagnano 3 € ogni 100 €
  puntati.
- **CLV (Closing Line Value)**: quanto la quota presa era migliore della quota giusta **al calcio d'inizio**.
  È il miglior indicatore di un metodo vincente: nel breve periodo il profitto dipende dalla fortuna, il CLV molto
  meno. Nel calcio il CLV è sempre misurato contro **la stessa chiusura** (Pinnacle+Betfair) per tutte le varianti,
  così il confronto è equo.
- **Log-loss**: misura quanto sono buone delle probabilità rispetto ai risultati reali. **Più basso = meglio.**
  Differenze di 0,001 sono minime; di 0,01 sono già importanti.
- **ROI**: profitto / totale puntato. Su poche decine di scommesse oscilla moltissimo per puro caso.
- **z**: profitto diviso per la sua oscillazione attesa. Sotto 2 in valore assoluto = non distinguibile dal caso.

---

## 2. Come sono stati raccolti e abbinati i dati Polymarket

**Fonti** (pubbliche, gratuite):
- `gamma-api.polymarket.com` → elenco delle partite (eventi) per campionato;
- `clob.polymarket.com/prices-history` → storico orario dei prezzi di ogni esito.

**Struttura dei mercati**
- Calcio: ogni partita ha 3 mercati sì/no ("vince la squadra di casa", "pareggio", "vince la squadra in
  trasferta"). I tre prezzi del "sì" sono probabilità; normalizzati a somma 1 danno la quota giusta 1X2.
- Tennis: un mercato con due esiti (i due giocatori).

**Abbinamento alle partite dei nostri dati**
- Calcio: stesso orario (±3 ore) e nomi delle squadre simili (con regole per abbreviazioni: "Inter" /
  "FC Internazionale Milano", "Man United" / "Manchester United", "M'gladbach" / "Borussia Mönchengladbach").
  Si accetta l'abbinamento solo se è nettamente il migliore tra le partite in quell'orario.
  Risultato: Serie A 140/140, Premier 140/140, Liga 151/151, Bundesliga 108/108, Ligue 1 116/117.
- Tennis: stessa data (±1 giorno) e cognomi dei due giocatori ("Auger-Aliassime F." ↔ "Auger-Aliassime").

**In quale momento si legge il prezzo** (punto delicato, vedi §3.4)
- Calcio: nello stesso momento in cui football-data raccoglie le quote dei bookmaker (circa **venerdì 15:00** per
  le partite del fine settimana, **martedì 15:00** per quelle infrasettimanali). Chiusura: ultimo prezzo prima del
  calcio d'inizio.
- Tennis: **2 ore prima** dell'orario di inizio previsto (gli orari del tennis sono indicativi: un anticipo evita di
  leggere prezzi a partita già iniziata).

**Copertura ottenuta**

| Sport | Periodo | Partite con prezzo Polymarket |
|---|---|---|
| Calcio 2026/27 (fino a dic. 2026) | ago–dic 2026 | **2.763 su 2.813** |
| Calcio 2025/26 | Polymarket copre il calcio solo da **dicembre 2025** | **2.719 su 7.106** |
| Tennis ATP | ott 2025 – nov 2026 | **2.605** |
| Tennis WTA | ott 2025 – nov 2026 | **2.515** |

Belgio e Grecia non hanno partite abbinabili nel 2025/26; le serie minori inglesi (League One, League Two,
National League) sono coperte solo in parte.

> Nota sui dati del calcio: nel 2026/27 football-data **non riporta più Pinnacle**, quindi in quella stagione il
> riferimento "Pinnacle+Betfair" è in pratica **solo Betfair Exchange**. Nel 2025/26 Pinnacle c'è solo in parte.

---

## 3. Calcio

### 3.1 Quanto sono buone le probabilità di Polymarket? (log-loss 1X2)

Stesse partite per tutte le fonti. "Apertura" = al momento delle quote dei bookmaker; "chiusura" = al calcio
d'inizio.

| Stagione | Fonte | Apertura | Chiusura |
|---|---|---|---|
| 2026/27 (n = 2.194 / 2.157) | Pinnacle+Betfair | 0,9920 | **0,9860** |
| | Pinnacle+Betfair+Polymarket | 0,9920 | 0,9868 |
| | solo Polymarket | 0,9921 | 0,9880 |
| 2025/26 (n = 2.312 / 2.058) | Pinnacle+Betfair | **0,9939** | 0,9949 |
| | Pinnacle+Betfair+Polymarket | 0,9940 | 0,9947 |
| | solo Polymarket | 0,9943 | **0,9946** |

**Lettura**: prima della partita Polymarket è **praticamente identico** a Pinnacle/Betfair (differenze di
0,0001–0,0004); alla chiusura è un po' peggiore nel 2026/27 e uguale nel 2025/26. Non è una fonte "più brava",
ma è una fonte **diversa** (altri partecipanti, altro meccanismo), e questo può servire come secondo parere.

Esempio concreto (Udinese–Como, 2026/27): Polymarket 0,196 / 0,266 / 0,538, Betfair senza margine
0,198 / 0,269 / 0,533. Di solito la differenza è di circa mezzo punto percentuale.

### 3.2 Le quattro strategie confrontate

Stesse regole del motore (EV minimo 1%, modello statistico come filtro, quote 1,30–7,00, Kelly 1/4 con limiti,
conto 10.000 €); cambia **solo** come si calcola la quota giusta:

1. **Pinnacle+Betfair** (metodo attuale);
2. **Media con Polymarket**: media delle probabilità di Pinnacle, Betfair e Polymarket;
3. **Solo Polymarket** come quota giusta;
4. **Polymarket come conferma**: quota giusta da Pinnacle+Betfair, ma si scommette **solo se c'è valore anche
   secondo Polymarket** (EV ≥ 0 anche contro i suoi prezzi).

In tutte le varianti si scommette solo sui bookmaker normali (mai su Pinnacle, Betfair o Polymarket).
Due portafogli: **adm** (solo bet365 e bwin, marchi ADM presenti nei dati) e **ampio** (tutti i bookmaker presenti).

### 3.3 Risultati (prezzo Polymarket letto insieme alle quote dei bookmaker)

CLV contro la chiusura Pinnacle+Betfair; tra parentesi il numero di scommesse.

| Strategia | Ampio 26/27 | Ampio 25/26 | ADM 26/27 | ADM 25/26 |
|---|---|---|---|---|
| 1. Pinnacle+Betfair (attuale) | +1,52% (52) | +0,94% (71) | +0,93% (32) | +2,85% (19) |
| 2. Media con Polymarket | +3,44% (66) | +1,54% (80) | +3,12% (40) | +2,79% (22) |
| 3. Solo Polymarket | +1,90% (85) | +1,48% (99) | +1,65% (54) | +0,02% (37) |
| 4. **Polymarket conferma** | **+3,73% (40)** | **+2,18% (39)** | **+3,47% (24)** | **+5,58% (12)** |

ROI (profitto/puntato) negli stessi casi, solo per completezza: è dominato dal caso.

| Strategia | Ampio 26/27 | Ampio 25/26 | ADM 26/27 | ADM 25/26 |
|---|---|---|---|---|
| 1. Pinnacle+Betfair | −31,1% | +22,0% | −45,5% | +73,3% |
| 2. Media con Polymarket | −29,6% | −7,6% | −49,8% | −1,6% |
| 3. Solo Polymarket | −22,3% | +1,3% | −44,3% | +5,8% |
| 4. Polymarket conferma | −41,2% | +41,8% | −54,2% | +74,1% |

Lo stesso metodo passa da −45% a +73% di ROI tra una stagione e l'altra: con 12–99 scommesse il ROI non dice
quasi nulla. Il CLV è molto più stabile.

### 3.4 La verifica decisiva: il problema dell'orario

Non sappiamo **esattamente** a che ora football-data salva le quote dei bookmaker. Se il prezzo Polymarket che
usiamo fosse **più recente** di quelle quote, conterrebbe notizie (formazioni, infortuni) che i bookmaker non
avevano ancora: un vantaggio finto, impossibile da sfruttare nella realtà.

**Prova A – Polymarket anticipa i movimenti di Betfair/Pinnacle?**
Per ogni esito: `d` = differenza tra Polymarket e Pinnacle/Betfair al momento delle quote; `mossa` = quanto si
muove poi Pinnacle/Betfair fino al calcio d'inizio. Se Polymarket "sa prima", `mossa` segue `d`
(pendenza 0 = nessuna informazione in più; 1 = Polymarket aveva già il prezzo finale).

| Stagione | Prezzo PM letto | Pendenza | Direzione giusta quando PM differisce ≥ 2 punti |
|---|---|---|---|
| 2026/27 | allo stesso momento | **0,655** ± 0,043 | **88%** (137 esiti) |
| | 4 ore prima | 0,045 ± 0,055 | 50% (30 esiti) |
| | 9 ore prima | 0,001 ± 0,038 | 57% (197 esiti) |
| 2025/26 | allo stesso momento | **0,583** ± 0,042 | **75%** (122 esiti) |
| | 4 ore prima | 0,208 ± 0,041 | 58% (111 esiti) |
| | 9 ore prima | 0,112 ± 0,034 | 50% (225 esiti) |

**Lettura**: letto "allo stesso momento" Polymarket sembra anticipare molto bene il mercato, ma basta leggerlo
**4 ore prima** perché l'effetto crolli. Quindi una buona parte dell'apparente vantaggio viene probabilmente dal
fatto che il prezzo Polymarket è **più recente** delle quote dei bookmaker nei nostri dati.

**Prova B – le strategie rifatte col prezzo Polymarket letto 4 ore prima** (verifica severa):

| Strategia | Ampio 26/27 | Ampio 25/26 | ADM 26/27 | ADM 25/26 |
|---|---|---|---|---|
| 1. Pinnacle+Betfair | +1,59% (51) | +0,94% (71) | +1,02% (31) | +2,85% (19) |
| 2. Media con Polymarket | +2,67% (58) | **−0,16%** (78) | +1,86% (39) | **−0,89%** (23) |
| 3. Solo Polymarket | +0,02% (70) | −0,57% (86) | −0,72% (44) | −2,37% (34) |
| 4. **Polymarket conferma** | **+2,97% (40)** | **+1,53% (36)** | **+2,05% (23)** | **+4,79% (9)** |

**Lettura**:
- *Solo Polymarket* e *media con Polymarket* **non reggono**: il vantaggio sparisce o diventa negativo.
- *Polymarket come conferma* **resta migliore del metodo attuale in tutti e 4 i casi**: è l'unico uso che
  sopravvive alla verifica.

### 3.5 Meno scommesse è un problema?

No, se il vantaggio per scommessa cresce abbastanza. Conta il **profitto atteso totale** ≈ numero di scommesse ×
CLV medio (a parità di puntata):

| Portafoglio | Senza Polymarket | Con conferma Polymarket | Con conferma, PM letto 4 h prima |
|---|---|---|---|
| Ampio 26/27 | 52 × 1,52 = 79 | 40 × 3,73 = **149** | 40 × 2,97 = **119** (vs 81) |
| Ampio 25/26 | 71 × 0,94 = 67 | 39 × 2,18 = **85** | 36 × 1,53 = 55 (vs 67) |
| ADM 26/27 | 32 × 0,93 = 30 | 24 × 3,47 = **83** | 23 × 2,05 = **47** (vs 32) |
| ADM 25/26 | 19 × 2,85 = 54 | 12 × 5,58 = **67** | 9 × 4,79 = 43 (vs 54) |

Con il prezzo letto nello stesso momento la conferma aumenta il profitto atteso in **4 casi su 4**; nella
verifica severa in **2 su 4**. Il vero limite non è il numero di scommesse in sé ma la **dimensione dei campioni**
(9–40 scommesse): il risultato è promettente, non ancora dimostrato.

### 3.6 Conclusione sul calcio

- Polymarket **non sostituisce** Betfair/Pinnacle: da solo è uguale o peggiore.
- Come **secondo voto** ("scommetti solo se anche Polymarket vede valore") migliora il CLV in modo coerente, anche
  nella verifica più severa. Questo è compatibile con l'idea che Polymarket incorpori a volte informazioni proprie
  (formazioni, notizie, partecipanti informati): non abbastanza per batterlo da solo, abbastanza per scartare le
  scommesse sbagliate.
- Il dubbio sull'orario sparisce **dal vivo**, leggendo Polymarket e i bookmaker nello stesso istante: è il test
  definitivo da fare (un portafoglio della simulazione con la conferma Polymarket attiva).
- Nel codice la conferma è disponibile con `confirm = ["PM"]` nella sezione `[books]` di `config.toml`, ma **non è
  attiva** nella simulazione.

---

## 4. Tennis

Dati: file di tennis-data.co.uk ATP e WTA 2023–2026 (20.671 partite). Le quote sono solo **di chiusura** (manca
l'apertura, quindi niente CLV) e nel 2026 Pinnacle è sostituita da **Betfair Exchange**. Polymarket copre il
tennis da ottobre 2025: ~5.100 partite abbinate, di cui 4.917 con anche un riferimento sharp.

### 4.1 Qualità delle probabilità (log-loss)

| Gruppo | Riferimento sharp | Polymarket | bet365 | Elo |
|---|---|---|---|---|
| ATP con Pinnacle (n = 247) | 0,5766 | 0,5803 | 0,5734 | 0,5878 |
| WTA con Pinnacle (n = 231) | 0,5648 | 0,5579 | 0,5619 | 0,5974 |
| ATP con Betfair (n = 2.414) | 0,5990 | 0,6004 | 0,5996 | 0,6290 |
| WTA con Betfair (n = 2.287) | 0,5755 | 0,5739 | 0,5759 | 0,6121 |

Polymarket è **allo stesso livello** di Pinnacle/Betfair (un po' meglio nella WTA, un po' peggio nell'ATP).

### 4.2 Verifica: prezzi letti a partita già iniziata?

Se leggessimo prezzi a match iniziato, Polymarket sembrerebbe tanto più bravo quanto più ci avviciniamo all'inizio.
Non succede:

| Prezzo PM letto | Partite | Differenza media PM–sharp | Disaccordi > 15 punti | Log-loss Betfair vs PM |
|---|---|---|---|---|
| 6 ore prima | 4.724 | 1,86 punti | 42 | 0,5859 vs 0,5871 |
| 2 ore prima | 4.734 | 1,49 punti | 36 | 0,5869 vs 0,5869 |
| 30 minuti prima | 4.743 | 1,37 punti | 47 | 0,5860 vs 0,5866 |

Nessun segnale di "prezzi a partita iniziata". Però ci sono alcune decine di partite con disaccordi enormi, per
esempio:

| Partita (vincitore – perdente) | Polymarket | Pinnacle/Betfair |
|---|---|---|
| Auger-Aliassime – Zverev (nov 2025) | 0,40 / 0,60 | 0,82 / 0,18 |
| Boulter – Noskova (ott 2025) | 0,53 / 0,47 | 0,26 / 0,74 |
| Baez – Shelton (gen 2026) | 0,53 / 0,47 | 0,22 / 0,78 |
| Nakashima – Medjedovic (ott 2025) | 0,84 / 0,16 | 0,53 / 0,47 |

Nei 36 grandi disaccordi Polymarket ha avuto ragione **19 volte su 36**: praticamente come una moneta. Sono con
ogni probabilità prezzi fermi o poco scambiati, non informazioni nascoste.

### 4.3 Strategie (scommesse su bet365, EV ≥ 1%)

| Strategia | Con filtro Elo | Senza filtro Elo |
|---|---|---|
| Riferimento sharp (Pinnacle/Betfair) | 90 scommesse, ROI −11,6% | 219, **−8,4%** |
| Sharp + Polymarket (media) | 68, +18,5% | 169, **+14,2%** (z 1,5) |
| Solo Polymarket | 126, −4,5% | 325, +1,4% |
| Sharp, Polymarket conferma | 30, −29,0% | 70, −9,0% |

(ROI a puntata fissa. Sulla "quota massima di mercato", che include bookmaker non ADM, i risultati sono simili:
sharp −7,1%, media con Polymarket +1,4%, solo Polymarket −0,1%, conferma −4,3%.)

La media con Polymarket sembra ottima (+14%), ma **escludendo le partite in cui Polymarket e i riferimenti
differiscono più di 5 punti** il quadro cambia:

| Strategia | Tutte le partite | Solo disaccordo ≤ 5 punti |
|---|---|---|
| Riferimento sharp | 219 scommesse, −8,4% | 198, −4,9% |
| Sharp + Polymarket | 169, +14,2% | 112, **+1,5%** (z 0,1) |

Tutto il guadagno viene da circa **60 partite con prezzi Polymarket anomali**: è fortuna, non un vantaggio.

### 4.4 Conclusione sul tennis

Polymarket nel tennis prevede come Betfair/Pinnacle, non migliora vicino all'inizio, e i suoi grandi disaccordi
sono rumore. Usato come conferma peggiora. **Nessun miglioramento affidabile.** (Più in generale, con le sole quote
di chiusura il tennis non ha mostrato un vantaggio sfruttabile su bet365 neanche senza Polymarket.)

---

## 5. Limiti di queste analisi

1. **Campioni piccoli** nel calcio: le strategie fanno 9–99 scommesse per stagione. I segnali sul CLV sono
   coerenti, ma vanno confermati.
2. **Orari incerti**: l'orario esatto delle quote di football-data non è noto (calcio); l'orario d'inizio del tennis
   è indicativo. Per questo le verifiche con il prezzo spostato.
3. **Copertura parziale**: Polymarket copre il calcio solo da dicembre 2025, non copre tutti i campionati, e alcuni
   mercati sono poco scambiati (prezzi fermi).
4. **Riferimento sharp cambiato**: Pinnacle è sparita dai dati nel 2026 (calcio e tennis); il riferimento è
   diventato Betfair Exchange internazionale.
5. **Quote .it**: bet365 e bwin nei dati sono le versioni internazionali; le quote dei siti italiani possono essere
   diverse.

---

## 6. Prossimo passo consigliato

Aggiungere alla simulazione un portafoglio **bet365+bwin con conferma Polymarket**, che legga i prezzi Polymarket
**nello stesso istante** delle quote: elimina il dubbio sull'orario e in alcune settimane mostra il confronto dal
vivo con il metodo attuale, usando come giudice il CLV.

---

## 7. Come ripetere le analisi

Dalla cartella `valuebet/`, con accesso a football-data.co.uk e alle API pubbliche di Polymarket:

```bash
# calcio: confronto delle quattro strategie (stagione e portafoglio a scelta)
python3 -m vbengine --profile ampio backtest --season 2627 --polymarket
python3 -m vbengine --profile adm   backtest --season 2526 --polymarket

# calcio: verifica severa, prezzo Polymarket letto 4 ore prima delle quote dei bookmaker
python3 -m vbengine --profile ampio backtest --season 2627 --polymarket --pm-shift 4

# tennis: analisi completa, prezzo Polymarket 2 ore prima dell'inizio previsto
python3 -m vbengine tennis --polymarket --pm-lead 2
```

Codice: `vbengine/polymarket.py` (download e abbinamento), `vbengine/backtest.py` (confronto calcio),
`vbengine/tennis.py` (tennis).
