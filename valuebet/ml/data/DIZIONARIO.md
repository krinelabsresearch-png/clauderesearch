# Dizionario del dataset

110937 partite, 312 colonne, 27/07/2012 → 07/12/2026.
xG stimati = 0.266 × tiri in porta + 0.006 × tiri fuori.

## Regole

- Feature = colonne `casa_*`, `trasf_*`, `diff_*`, `h2h_*`, `arbitro_*`, `lega_*`, `cal_*`, `geo_*`, più `livello_lega` (e `lega`/`paese` come categorie).
- Mai come feature: `target_*` (risultato), `post_*` (statistiche della partita), `mkt_*` (mercato).
- Tutte le feature usano solo partite precedenti (nessuna informazione dal futuro).

## Significato dei gruppi e dei suffissi

- `match_id`: identificativo partita: lega_stagione_data_casa_trasferta
- `lega`: codice campionato football-data (E0 Premier, I1 Serie A, ...)
- `paese`: paese
- `livello_lega`: 1 = massima serie, 2 = seconda serie, ...
- `stagione`: es. 2324 = 2023/24
- `data`: data della partita
- `ora`: ora di inizio UK (dal 2019/20)
- `arbitro`: nome arbitro (solo Inghilterra e Scozia)
- `target_`: RISULTATO della partita (da prevedere): gol casa/trasferta, primo tempo, esito H/D/A, over 2,5
- `post_`: statistiche DELLA partita (tiri, tiri in porta, angoli, falli, cartellini): NON usare come feature
- `mkt_`: mercato senza margine (power): pin = Pinnacle, bfe = Betfair Exchange, media = media bookmaker, b365 = bet365; ap = apertura, ch = chiusura. SOLO valutazione, MAI feature
- `_ult5 / _ult10 / _ult20`: media sulle ultime 5 / 10 / 20 partite precedenti (anche stagioni precedenti e altre divisioni)
- `_esp`: media esponenziale delle partite precedenti (peso dimezzato ogni 8 partite)
- `_stessoruolo_ult10`: media delle ultime 10 partite giocate nello stesso ruolo (casa per chi gioca in casa)
- `_stagione`: media nella stagione in corso, partite precedenti
- `xg_stimati`: gol attesi stimati dai tiri: a·tiri in porta + b·tiri fuori (coefficienti dal 2012-15)
- `fortuna_attacco`: gol fatti meno xG stimati (positivo = ha segnato più del previsto: tende a calare)
- `fortuna_difesa`: gol subiti meno xG stimati subiti (positivo = ha subito più del previsto)
- `precisione_tiro`: tiri in porta / tiri
- `conversione_tiri_porta`: gol / tiri in porta
- `parate_avversari`: 1 - gol subiti / tiri in porta subiti (rendimento del portiere)
- `senza_subire`: quota di partite senza subire gol
- `over25`: quota di partite con più di 2,5 gol
- `giorni_riposo`: giorni dalla partita di campionato precedente (max 60)
- `partite_ult14g / partite_ult30g`: partite di campionato negli ultimi 14 / 30 giorni
- `posizione`: posizione in classifica prima della partita (relativa: 0 primo, 1 ultimo)
- `punti_dal_primo`: punti di distacco dalla capolista
- `punti_dalla_zona_obiettivo`: punti di distacco dall'ultimo posto 'obiettivo' (Europa o promozione)
- `punti_sopra_retrocessione`: punti di vantaggio sul primo posto in zona retrocessione (negativo = dentro)
- `lotta_titolo`: 1 se il primo posto è ancora matematicamente raggiungibile
- `lotta_obiettivo`: 1 se la zona obiettivo è ancora raggiungibile (e la squadra non c'è già)
- `rischio_retrocessione`: 1 se è a 3 punti o meno dalla zona retrocessione
- `nulla_in_palio`: 1 se non può più raggiungere l'obiettivo né retrocedere
- `_stagione_prec`: stagione precedente: livello della lega, posizione relativa finale, punti medi
- `neopromossa / retrocessa`: 1 se la stagione precedente giocava in una divisione inferiore / superiore
- `assente_stagione_prec`: 1 se la stagione precedente non era in nessun campionato dei dati
- `partite_totali_nei_dati`: partite precedenti della squadra nei dati
- `diff_`: valore casa meno valore trasferta
- `h2h_`: ultimi 6 scontri diretti (qualsiasi campo), dal punto di vista della squadra di casa
- `arbitro_`: medie dell'arbitro nelle partite precedenti, regolarizzate verso la media del paese (10 partite di peso); _vs_media_paese = differenza dalla media
- `lega_`: valori medi del campionato negli ultimi 365 giorni
- `cal_`: calendario: giorno della settimana (0 = lunedì), mese, ora di inizio, frazione di stagione
- `geo_`: distanza in km tra le città delle due squadre; derby = meno di 30 km

## Colonne (copertura = quota di righe non vuote)

| colonna | copertura |
|---|---|
| `match_id` | 100% |
| `lega` | 100% |
| `paese` | 100% |
| `livello_lega` | 100% |
| `stagione` | 100% |
| `data` | 100% |
| `ora` | 51% |
| `squadra_casa` | 100% |
| `squadra_trasf` | 100% |
| `arbitro` | 38% |
| `post_casa_tiri` | 79% |
| `post_trasf_tiri` | 79% |
| `post_casa_tiri_porta` | 79% |
| `post_trasf_tiri_porta` | 79% |
| `post_casa_angoli` | 79% |
| `post_trasf_angoli` | 79% |
| `post_casa_falli` | 78% |
| `post_trasf_falli` | 78% |
| `post_casa_gialli` | 84% |
| `post_trasf_gialli` | 84% |
| `post_casa_rossi` | 84% |
| `post_trasf_rossi` | 84% |
| `target_gol_casa` | 100% |
| `target_gol_trasf` | 100% |
| `target_gol_casa_1t` | 100% |
| `target_gol_trasf_1t` | 100% |
| `target_esito` | 100% |
| `target_gol_totali` | 100% |
| `target_over25` | 100% |
| `mkt_pin_ap_casa` | 92% |
| `mkt_pin_ap_pari` | 92% |
| `mkt_pin_ap_trasf` | 92% |
| `mkt_pin_ap_margine` | 92% |
| `mkt_pin_ch_casa` | 91% |
| `mkt_pin_ch_pari` | 91% |
| `mkt_pin_ch_trasf` | 91% |
| `mkt_pin_ch_margine` | 91% |
| `mkt_bfe_ap_casa` | 16% |
| `mkt_bfe_ap_pari` | 16% |
| `mkt_bfe_ap_trasf` | 16% |
| `mkt_bfe_ap_margine` | 16% |
| `mkt_bfe_ch_casa` | 16% |
| `mkt_bfe_ch_pari` | 16% |
| `mkt_bfe_ch_trasf` | 16% |
| `mkt_bfe_ch_margine` | 16% |
| `mkt_media_ap_casa` | 100% |
| `mkt_media_ap_pari` | 100% |
| `mkt_media_ap_trasf` | 100% |
| `mkt_media_ap_margine` | 100% |
| `mkt_media_ch_casa` | 51% |
| `mkt_media_ch_pari` | 51% |
| `mkt_media_ch_trasf` | 51% |
| `mkt_media_ch_margine` | 51% |
| `mkt_b365_ap_casa` | 100% |
| `mkt_b365_ap_pari` | 100% |
| `mkt_b365_ap_trasf` | 100% |
| `mkt_b365_ap_margine` | 100% |
| `mkt_b365_ch_casa` | 51% |
| `mkt_b365_ch_pari` | 51% |
| `mkt_b365_ch_trasf` | 51% |
| `mkt_b365_ch_margine` | 51% |
| `mkt_pin_ap_over25` | 44% |
| `mkt_pin_ch_over25` | 44% |
| `mkt_media_ch_over25` | 51% |
| `mkt_ah_linea_ap` | 51% |
| `mkt_ah_linea_ch` | 51% |
| `casa_gol_fatti_ult5` | 100% |
| `casa_gol_fatti_ult10` | 100% |
| `casa_gol_fatti_ult20` | 100% |
| `casa_gol_fatti_esp` | 100% |
| `casa_gol_subiti_ult5` | 100% |
| `casa_gol_subiti_ult10` | 100% |
| `casa_gol_subiti_ult20` | 100% |
| `casa_gol_subiti_esp` | 100% |
| `casa_xg_stimati_fatti_ult5` | 79% |
| `casa_xg_stimati_fatti_ult10` | 79% |
| `casa_xg_stimati_fatti_ult20` | 80% |
| `casa_xg_stimati_fatti_esp` | 84% |
| `casa_xg_stimati_subiti_ult5` | 79% |
| `casa_xg_stimati_subiti_ult10` | 79% |
| `casa_xg_stimati_subiti_ult20` | 80% |
| `casa_xg_stimati_subiti_esp` | 84% |
| `casa_tiri_fatti_ult5` | 79% |
| `casa_tiri_fatti_ult10` | 79% |
| `casa_tiri_fatti_ult20` | 80% |
| `casa_tiri_subiti_ult5` | 79% |
| `casa_tiri_subiti_ult10` | 79% |
| `casa_tiri_subiti_ult20` | 80% |
| `casa_tiri_porta_fatti_ult5` | 79% |
| `casa_tiri_porta_fatti_ult10` | 79% |
| `casa_tiri_porta_fatti_ult20` | 80% |
| `casa_tiri_porta_fatti_esp` | 84% |
| `casa_tiri_porta_subiti_ult5` | 79% |
| `casa_tiri_porta_subiti_ult10` | 79% |
| `casa_tiri_porta_subiti_ult20` | 80% |
| `casa_tiri_porta_subiti_esp` | 84% |
| `casa_angoli_fatti_ult5` | 79% |
| `casa_angoli_fatti_ult10` | 79% |
| `casa_angoli_fatti_ult20` | 80% |
| `casa_angoli_subiti_ult5` | 79% |
| `casa_angoli_subiti_ult10` | 79% |
| `casa_angoli_subiti_ult20` | 80% |
| `casa_falli_commessi_ult5` | 78% |
| `casa_falli_commessi_ult10` | 78% |
| `casa_falli_commessi_ult20` | 79% |
| `casa_falli_subiti_ult10` | 78% |
| `casa_gialli_commessi_ult5` | 84% |
| `casa_gialli_commessi_ult10` | 84% |
| `casa_gialli_commessi_ult20` | 84% |
| `casa_gialli_subiti_ult10` | 84% |
| `casa_rossi_commessi_ult10` | 84% |
| `casa_punti_ult5` | 100% |
| `casa_punti_ult10` | 100% |
| `casa_punti_ult20` | 100% |
| `casa_punti_esp` | 100% |
| `casa_vittoria_ult10` | 100% |
| `casa_pareggio_ult10` | 100% |
| `casa_senza_subire_ult10` | 100% |
| `casa_over25_ult10` | 100% |
| `casa_gol_1t_fatti_ult10` | 100% |
| `casa_gol_1t_subiti_ult10` | 100% |
| `casa_gol_fatti_stessoruolo_ult10` | 99% |
| `casa_gol_subiti_stessoruolo_ult10` | 99% |
| `casa_xg_stimati_fatti_stessoruolo_ult10` | 79% |
| `casa_xg_stimati_subiti_stessoruolo_ult10` | 79% |
| `casa_tiri_porta_fatti_stessoruolo_ult10` | 79% |
| `casa_tiri_porta_subiti_stessoruolo_ult10` | 79% |
| `casa_punti_stessoruolo_ult10` | 99% |
| `casa_punti_stagione` | 97% |
| `casa_gol_fatti_stagione` | 97% |
| `casa_gol_subiti_stagione` | 97% |
| `casa_xg_stimati_fatti_stagione` | 77% |
| `casa_xg_stimati_subiti_stagione` | 77% |
| `casa_partite_stagione` | 100% |
| `casa_precisione_tiro_ult20` | 78% |
| `casa_conversione_tiri_porta_ult20` | 78% |
| `casa_parate_avversari_ult20` | 78% |
| `casa_fortuna_attacco_ult20` | 78% |
| `casa_fortuna_difesa_ult20` | 78% |
| `casa_giorni_riposo` | 100% |
| `casa_partite_ult14g` | 100% |
| `casa_partite_ult30g` | 100% |
| `casa_partite_totali_nei_dati` | 100% |
| `trasf_gol_fatti_ult5` | 100% |
| `trasf_gol_fatti_ult10` | 100% |
| `trasf_gol_fatti_ult20` | 100% |
| `trasf_gol_fatti_esp` | 100% |
| `trasf_gol_subiti_ult5` | 100% |
| `trasf_gol_subiti_ult10` | 100% |
| `trasf_gol_subiti_ult20` | 100% |
| `trasf_gol_subiti_esp` | 100% |
| `trasf_xg_stimati_fatti_ult5` | 79% |
| `trasf_xg_stimati_fatti_ult10` | 79% |
| `trasf_xg_stimati_fatti_ult20` | 80% |
| `trasf_xg_stimati_fatti_esp` | 84% |
| `trasf_xg_stimati_subiti_ult5` | 79% |
| `trasf_xg_stimati_subiti_ult10` | 79% |
| `trasf_xg_stimati_subiti_ult20` | 80% |
| `trasf_xg_stimati_subiti_esp` | 84% |
| `trasf_tiri_fatti_ult5` | 79% |
| `trasf_tiri_fatti_ult10` | 79% |
| `trasf_tiri_fatti_ult20` | 80% |
| `trasf_tiri_subiti_ult5` | 79% |
| `trasf_tiri_subiti_ult10` | 79% |
| `trasf_tiri_subiti_ult20` | 80% |
| `trasf_tiri_porta_fatti_ult5` | 79% |
| `trasf_tiri_porta_fatti_ult10` | 79% |
| `trasf_tiri_porta_fatti_ult20` | 80% |
| `trasf_tiri_porta_fatti_esp` | 84% |
| `trasf_tiri_porta_subiti_ult5` | 79% |
| `trasf_tiri_porta_subiti_ult10` | 79% |
| `trasf_tiri_porta_subiti_ult20` | 80% |
| `trasf_tiri_porta_subiti_esp` | 84% |
| `trasf_angoli_fatti_ult5` | 79% |
| `trasf_angoli_fatti_ult10` | 79% |
| `trasf_angoli_fatti_ult20` | 80% |
| `trasf_angoli_subiti_ult5` | 79% |
| `trasf_angoli_subiti_ult10` | 79% |
| `trasf_angoli_subiti_ult20` | 80% |
| `trasf_falli_commessi_ult5` | 78% |
| `trasf_falli_commessi_ult10` | 78% |
| `trasf_falli_commessi_ult20` | 79% |
| `trasf_falli_subiti_ult10` | 78% |
| `trasf_gialli_commessi_ult5` | 84% |
| `trasf_gialli_commessi_ult10` | 84% |
| `trasf_gialli_commessi_ult20` | 84% |
| `trasf_gialli_subiti_ult10` | 84% |
| `trasf_rossi_commessi_ult10` | 84% |
| `trasf_punti_ult5` | 100% |
| `trasf_punti_ult10` | 100% |
| `trasf_punti_ult20` | 100% |
| `trasf_punti_esp` | 100% |
| `trasf_vittoria_ult10` | 100% |
| `trasf_pareggio_ult10` | 100% |
| `trasf_senza_subire_ult10` | 100% |
| `trasf_over25_ult10` | 100% |
| `trasf_gol_1t_fatti_ult10` | 100% |
| `trasf_gol_1t_subiti_ult10` | 100% |
| `trasf_gol_fatti_stessoruolo_ult10` | 99% |
| `trasf_gol_subiti_stessoruolo_ult10` | 99% |
| `trasf_xg_stimati_fatti_stessoruolo_ult10` | 79% |
| `trasf_xg_stimati_subiti_stessoruolo_ult10` | 79% |
| `trasf_tiri_porta_fatti_stessoruolo_ult10` | 79% |
| `trasf_tiri_porta_subiti_stessoruolo_ult10` | 79% |
| `trasf_punti_stessoruolo_ult10` | 99% |
| `trasf_punti_stagione` | 97% |
| `trasf_gol_fatti_stagione` | 97% |
| `trasf_gol_subiti_stagione` | 97% |
| `trasf_xg_stimati_fatti_stagione` | 77% |
| `trasf_xg_stimati_subiti_stagione` | 77% |
| `trasf_partite_stagione` | 100% |
| `trasf_precisione_tiro_ult20` | 78% |
| `trasf_conversione_tiri_porta_ult20` | 78% |
| `trasf_parate_avversari_ult20` | 78% |
| `trasf_fortuna_attacco_ult20` | 78% |
| `trasf_fortuna_difesa_ult20` | 78% |
| `trasf_giorni_riposo` | 100% |
| `trasf_partite_ult14g` | 100% |
| `trasf_partite_ult30g` | 100% |
| `trasf_partite_totali_nei_dati` | 100% |
| `casa_posizione` | 97% |
| `casa_posizione_relativa` | 97% |
| `casa_punti_classifica` | 100% |
| `casa_partite_giocate` | 100% |
| `casa_media_punti_classifica` | 97% |
| `casa_diff_reti_classifica` | 100% |
| `casa_punti_dal_primo` | 100% |
| `casa_punti_dalla_zona_obiettivo` | 100% |
| `casa_punti_sopra_retrocessione` | 100% |
| `casa_partite_rimanenti` | 100% |
| `casa_lotta_titolo` | 100% |
| `casa_lotta_obiettivo` | 100% |
| `casa_rischio_retrocessione` | 100% |
| `casa_nulla_in_palio` | 100% |
| `casa_livello_stagione_prec` | 86% |
| `casa_posizione_rel_stagione_prec` | 86% |
| `casa_media_punti_stagione_prec` | 86% |
| `casa_neopromossa` | 100% |
| `casa_retrocessa` | 100% |
| `casa_assente_stagione_prec` | 100% |
| `trasf_posizione` | 97% |
| `trasf_posizione_relativa` | 97% |
| `trasf_punti_classifica` | 100% |
| `trasf_partite_giocate` | 100% |
| `trasf_media_punti_classifica` | 97% |
| `trasf_diff_reti_classifica` | 100% |
| `trasf_punti_dal_primo` | 100% |
| `trasf_punti_dalla_zona_obiettivo` | 100% |
| `trasf_punti_sopra_retrocessione` | 100% |
| `trasf_partite_rimanenti` | 100% |
| `trasf_lotta_titolo` | 100% |
| `trasf_lotta_obiettivo` | 100% |
| `trasf_rischio_retrocessione` | 100% |
| `trasf_nulla_in_palio` | 100% |
| `trasf_livello_stagione_prec` | 86% |
| `trasf_posizione_rel_stagione_prec` | 86% |
| `trasf_media_punti_stagione_prec` | 86% |
| `trasf_neopromossa` | 100% |
| `trasf_retrocessa` | 100% |
| `trasf_assente_stagione_prec` | 100% |
| `h2h_partite` | 100% |
| `h2h_diff_gol_media_casa` | 88% |
| `h2h_media_punti_casa` | 88% |
| `h2h_gol_totali_media` | 88% |
| `h2h_diff_gol_media_stesso_campo` | 77% |
| `arbitro_partite_precedenti` | 38% |
| `arbitro_gialli_media` | 38% |
| `arbitro_gialli_vs_media_paese` | 38% |
| `arbitro_rossi_media` | 38% |
| `arbitro_rossi_vs_media_paese` | 38% |
| `arbitro_falli_media` | 38% |
| `arbitro_falli_vs_media_paese` | 38% |
| `arbitro_gol_media` | 38% |
| `arbitro_gol_vs_media_paese` | 38% |
| `arbitro_perc_vittorie_casa` | 38% |
| `arbitro_perc_vittorie_casa_vs_media_paese` | 38% |
| `arbitro_perc_pareggi` | 38% |
| `arbitro_perc_pareggi_vs_media_paese` | 38% |
| `arbitro_diff_gialli_casa_trasf_media` | 38% |
| `arbitro_diff_gialli_casa_trasf_vs_media_paese` | 38% |
| `lega_perc_vittorie_casa` | 100% |
| `lega_perc_pareggi` | 100% |
| `lega_media_gol` | 100% |
| `lega_vantaggio_casa_gol` | 100% |
| `lega_perc_over25` | 100% |
| `lega_partite_ultimo_anno` | 100% |
| `geo_distanza_km` | 100% |
| `geo_derby` | 100% |
| `diff_gol_fatti_ult10` | 100% |
| `diff_gol_subiti_ult10` | 100% |
| `diff_xg_stimati_fatti_ult10` | 79% |
| `diff_xg_stimati_subiti_ult10` | 79% |
| `diff_tiri_porta_fatti_ult10` | 79% |
| `diff_tiri_porta_subiti_ult10` | 79% |
| `diff_punti_ult10` | 100% |
| `diff_punti_esp` | 100% |
| `diff_gol_fatti_esp` | 100% |
| `diff_gol_subiti_esp` | 100% |
| `diff_xg_stimati_fatti_esp` | 82% |
| `diff_xg_stimati_subiti_esp` | 82% |
| `diff_punti_stagione` | 97% |
| `diff_posizione_relativa` | 97% |
| `diff_media_punti_classifica` | 97% |
| `diff_media_punti_stagione_prec` | 81% |
| `diff_giorni_riposo` | 100% |
| `diff_fortuna_attacco_ult20` | 77% |
| `diff_fortuna_difesa_ult20` | 77% |
| `diff_angoli_fatti_ult10` | 79% |
| `cal_giorno_settimana` | 100% |
| `cal_mese` | 100% |
| `cal_ora_inizio` | 51% |
| `cal_frazione_stagione` | 100% |
