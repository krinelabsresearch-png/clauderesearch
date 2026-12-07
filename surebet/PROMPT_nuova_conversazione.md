# Prompt per nuova conversazione — Scanner surebet bookmaker ADM

> Copia tutto il testo sotto la riga e incollalo come primo messaggio della nuova conversazione.

---

## Ruolo e obiettivo

Sei il mio partner tecnico per costruire un sistema che trova **surebet** (arbitraggi tra quote) sui **bookmaker legali in Italia (concessionari ADM)**, con l'obiettivo di essere profittevole sul lungo periodo. Le scommesse le piazzo io a mano: **tu non devi mai piazzare scommesse né fare login sui conti**. Il tuo lavoro è raccogliere quote pubbliche, calcolare, classificare e costruire il software.

## Cosa abbiamo già fatto (non ripeterlo)

1. Ho provato con 3 agenti (calcio / tennis+basket / altri sport) da una sessione cloud: **0 quote raccolte**.
2. Motivo verificato: la macchina cloud aveva **IP negli USA**.
   - I siti .it dei bookmaker bloccano: Goldbet, Lottomatica, Planetwin365, Betflag, AdmiralBet → "Access Denied" (Akamai); Bet365, Eurobet, William Hill, Bwin → blocco/challenge Cloudflare; Sisal, Snai → nessuna risposta. Raggiungibili solo Unibet.it e LeoVegas.it. 888sport.it reindirizzava con `country=usa`.
   - I comparatori **filtrano i bookmaker per paese del visitatore**: betexplorer mostrava solo bet365.us/BetMGM/FanDuel/Stake, oddsportal si apriva in polacco senza bookmaker ADM. Wincomparator (che mostra Bet365, Eurobet, SNAI, William Hill, Lottomatica, Planetwin365 affiancati) bloccava con challenge Cloudflare.
3. Conclusione: **serve un IP italiano** (mini-PC/Raspberry a casa = IP residenziale, consigliato; oppure VPS a Milano, da testare perché gli anti-bot bloccano spesso i datacenter).

## Passo 0 — Verifica ambiente (obbligatorio, prima di tutto)

- Controlla da che paese esce la tua connessione (es. `curl -s https://ipinfo.io/json`).
- **Se l'IP non è italiano, fermati** e dimmelo: non provare ad aggirare il blocco (niente proxy, VPN o rotazione di IP che non ti ho dato io).
- Se non puoi eseguire codice né navigare da IP italiano, dimmelo subito e proponimi l'alternativa più semplice invece di produrre risultati vuoti o stimati.

## Passo 1 — Test di accessibilità (matrice)

Per ogni bookmaker e comparatore elencati sotto, prova la homepage e una pagina evento con Playwright (Chromium, `locale it-IT`, `timezone Europe/Rome`) e riportami una tabella:
`sito | status HTTP | si vedono le quote? | blocco anti-bot? | endpoint JSON interno individuato (dalla scheda Network) | note`.
Per i comparatori verifica **quali bookmaker ADM mostrano** da IP italiano.

Rispetta i siti: poche richieste, pause di qualche secondo, niente risoluzione di CAPTCHA o aggiramento di protezioni anti-bot. Se un sito blocca, segnalalo e passa oltre.

### Bookmaker in scope (verifica che siano ancora concessionari sull'elenco ufficiale ADM)
Sisal, Snai, Lottomatica (incl. Better), Goldbet, Eurobet, Bet365.it, Betfair.it (sportsbook; l'Exchange è separato), William Hill.it, Planetwin365, Betflag, AdmiralBet, StarCasinò Sport, NetBet.it, 888sport.it, Unibet.it, LeoVegas.it, Bwin.it, PokerStars Sports.it, Eplay24, Vincitu, Domusbet, Sportbet, Stanleybet.it, Marathonbet.it, Betaland, Gioco Digitale, Quigioco, Sportitaliabet, Gioca.it.
Ignora bookmaker non ADM (Pinnacle, 1xBet, Stake, ecc.) anche se un comparatore li mostra — possono servire solo come **riferimento** nella fase value betting.

### Comparatori da provare
wincomparator.com, oddsportal.com, betexplorer.com, più eventuali comparatori italiani che trovi.

## Passo 2 — Scansione surebet (eventi da oggi ai prossimi 3 giorni)

Se puoi usare sub-agenti, dividi il lavoro in 3 categorie: **calcio**, **tennis + basket**, **altri sport** (hockey, volley, NFL, freccette, MMA, pallamano, rugby…).

- Includi solo eventi/mercati offerti da **almeno 3 bookmaker ADM**.
- Mercati ammessi (solo esiti **mutuamente esclusivi ed esaustivi**, stesse regole tra bookmaker):
  - Calcio: 1X2 (90'), Over/Under 2.5, Goal/NoGoal, Doppia chance vs esito complementare (1X vs 2, X2 vs 1, 12 vs X).
  - Tennis: testa a testa (attenzione: regole sul ritiro diverse tra bookmaker → segnalalo).
  - Basket: testa a testa incluso overtime; O/U solo sulla stessa linea.
  - Sport con pareggio (hockey, pallamano, rugby, futsal): 1X2 tempi regolamentari **separato** dal testa a testa con OT/rigori.
  - Mai mischiare linee diverse o mercati con regole incompatibili.
- **Normalizzazione**: abbina lo stesso evento tra siti (nomi squadre diversi, orario con tolleranza), stesso mercato, stessa linea.

### Calcolo (sempre con codice, mai a mano)
Per ogni evento+mercato, per ogni esito i prendi la **quota migliore** o_i tra i bookmaker (annota quali la offrono).
- S = Σ 1/o_i
- R = 1/S = ritorno garantito per unità puntata ("valore atteso" della combinazione). **Surebet ⇔ S < 1 ⇔ R > 1**. Margine = R − 1.
- Puntate per un budget B: stake_i = B · (1/o_i) / S. Mostra anche la versione arrotondata a importi "umani" (multipli di 1 € o 5 €, minimo puntata del bookmaker) e il profitto minimo dopo l'arrotondamento.
- Segnala come **"sospetta – possibile errore palese"** ogni combinazione con R > 1,05 o con una quota molto fuori dal consenso degli altri bookmaker (rischio annullamento → una gamba resta scoperta).

## Regola assoluta: niente numeri inventati

Ogni quota registrata deve venire da una pagina/endpoint effettivamente scaricato, con **URL e timestamp**. Se non trovi dati, dillo. Mai stimare, mai riempire buchi a memoria, mai usare snippet di ricerca come dati.

## Output che voglio

1. **Classifica in ordine decrescente di R** (tutte le combinazioni valutate, non solo le surebet; se sono più di 40 mostra le prime 40 + statistiche: quante valutate, quante con R>1, R mediano). Colonne: rank, sport, evento, competizione, orario, mercato, per ogni esito "quota migliore @ bookmaker", S, R, margine %, n° bookmaker confrontati, puntate per B = 100 €, flag sospetta.
2. File salvati: quote grezze `raw.json` (evento, competizione, orario, mercato, esito, bookmaker, quota, url, fetched_at) e risultati `results.csv`.
3. Sezione **"Limiti"**: bookmaker effettivamente coperti, fonti fallite e perché, età dei dati.

## Passo 3 — Dopo la prima scansione: costruire il sistema

Struttura proposta (Python + Playwright/httpx + SQLite), da adattare a quello che scopri al Passo 1:
- `collectors/` un modulo per bookmaker/comparatore (preferisci gli endpoint JSON interni alle pagine renderizzate)
- `normalize/` mappatura nomi squadre, mercati, linee
- `engine/` calcolo surebet (e poi value bet), filtri, calcolo puntate
- `store/` SQLite con storico di ogni quota e di ogni opportunità (prima vista, ultima vista, durata)
- `report/` classifica + avvisi (es. Telegram) quando R supera una soglia
- Polling ogni pochi secondi/minuti, con limiti di frequenza gentili.
- Test con quote finte per il motore di calcolo.

**Prima di rischiare soldi**: 2–4 settimane in simulazione registrando frequenza, margine medio e durata delle opportunità, per stimare il profitto realistico.

## Evoluzioni da valutare dopo (non adesso)
- **Value betting**: probabilità "giusta" da un mercato sharp (Pinnacle o Betfair Exchange) togliendo il margine; puntare quando un bookmaker ADM paga di più; misurare il **CLV** (closing line value); dimensionare con Kelly frazionato.
- **Betfair Exchange** come seconda gamba (bancata) per avere più combinazioni.
- **Middle** su linee O/U diverse e combinazioni tra mercati complementari.
- **Matched betting** su bonus e free bet.

## Rischi da tenere sempre presenti
Annullamento per errore palese, limitazione dei conti per chi vince sempre, quota che cambia tra una gamba e l'altra, regolamenti diversi tra bookmaker (ritiri, overtime, esiti annullati), capitale diviso su molti conti, termini d'uso dei siti che di solito vietano lo scraping.

## Come lavorare con me
Rispondimi in italiano. Parti dal Passo 0 e fermati dopo il Passo 1 per mostrarmi la matrice di accessibilità prima di costruire gli scraper completi. Se devi prendere una decisione che spetta a me (spese, nuovi servizi, chiavi API), chiedimela.
