"""Coordinate (città) di ogni squadra, per la feature `geo_distanza_km` del dataset.

Geocodifica con l'API gratuita di Open-Meteo (geocoding-api.open-meteo.com), filtrando per paese.
Per i nomi abbreviati di football-data si usa la città indicata in CITTA; altrimenti il nome ripulito
("Crawley Town" → "Crawley", "Bursaspor" → "Bursa").

Uso:  cd valuebet && python3 -m ml.geo      (scrive ml/data/squadre_coordinate.csv; poi rilanciare ml.dataset)
"""
from __future__ import annotations

import json
import os
import re
import time
import urllib.parse
import urllib.request

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "ml", "data", "squadre_coordinate.csv")
CC = {"ENG": "GB", "SCO": "GB", "GER": "DE", "ITA": "IT", "ESP": "ES", "FRA": "FR", "NED": "NL", "BEL": "BE",
      "POR": "PT", "TUR": "TR", "GRE": "GR"}

CITTA = {  # (paese, squadra) -> città da cercare
    # Inghilterra
    ("ENG", "AFC Wimbledon"): "Wimbledon", ("ENG", "Arsenal"): "London", ("ENG", "Aston Villa"): "Birmingham",
    ("ENG", "Bristol Rvs"): "Bristol", ("ENG", "Bristol City"): "Bristol", ("ENG", "Chelsea"): "London",
    ("ENG", "Crystal Palace"): "Croydon", ("ENG", "Dag and Red"): "Dagenham", ("ENG", "Everton"): "Liverpool",
    ("ENG", "Forest Green"): "Nailsworth", ("ENG", "Fulham"): "Fulham", ("ENG", "Fylde"): "Kirkham",
    ("ENG", "Havant & Waterlooville"): "Havant", ("ENG", "Leyton Orient"): "Leyton", ("ENG", "Man City"): "Manchester",
    ("ENG", "Man United"): "Manchester", ("ENG", "Milton Keynes Dons"): "Milton Keynes",
    ("ENG", "North Ferriby"): "North Ferriby", ("ENG", "Nott'm Forest"): "Nottingham", ("ENG", "Notts County"): "Nottingham",
    ("ENG", "Peterboro"): "Peterborough", ("ENG", "QPR"): "Shepherd's Bush", ("ENG", "Sheffield Weds"): "Sheffield",
    ("ENG", "Sheffield United"): "Sheffield", ("ENG", "Tottenham"): "Tottenham", ("ENG", "Wolves"): "Wolverhampton",
    ("ENG", "West Brom"): "West Bromwich", ("ENG", "West Ham"): "Stratford", ("ENG", "Millwall"): "Bermondsey",
    ("ENG", "Charlton"): "Charlton", ("ENG", "Brentford"): "Brentford", ("ENG", "Boreham Wood"): "Borehamwood",
    ("ENG", "Kings Lynn"): "King's Lynn", ("ENG", "Wealdstone"): "Ruislip", ("ENG", "Welling United"): "Welling",
    ("ENG", "Telford United"): "Telford", ("ENG", "Hyde United"): "Hyde", ("ENG", "Salford"): "Salford",
    ("ENG", "Dover Athletic"): "Dover", ("ENG", "Ebbsfleet"): "Northfleet", ("ENG", "Newport County"): "Newport",
    ("ENG", "Cardiff"): "Cardiff", ("ENG", "Swansea"): "Swansea", ("ENG", "Wrexham"): "Wrexham",
    ("ENG", "Hull"): "Kingston upon Hull", ("ENG", "Stoke"): "Stoke-on-Trent", ("ENG", "Sutton"): "Sutton",
    ("ENG", "Bromley"): "Bromley", ("ENG", "Barnet"): "Barnet", ("ENG", "Hornchurch"): "Hornchurch",
    ("ENG", "Oxford City"): "Oxford", ("ENG", "Halifax"): "Halifax", ("ENG", "Truro"): "Truro",
    ("ENG", "Port Vale"): "Burslem", ("ENG", "Tranmere"): "Birkenhead", ("ENG", "Burton"): "Burton upon Trent",
    ("ENG", "Bury"): "Bury", ("ENG", "Southend"): "Southend-on-Sea", ("ENG", "Wycombe"): "High Wycombe",
    ("ENG", "Accrington"): "Accrington", ("ENG", "Brighton"): "Brighton", ("ENG", "Newcastle"): "Newcastle upon Tyne",
    ("ENG", "Dorking"): "Dorking", ("ENG", "Chester"): "Chester", ("ENG", "Guiseley"): "Guiseley",
    # Scozia
    ("SCO", "Airdrie Utd"): "Airdrie", ("SCO", "Albion Rvs"): "Coatbridge", ("SCO", "Annan Athletic"): "Annan",
    ("SCO", "Berwick"): "Berwick-upon-Tweed", ("SCO", "Bonnyrigg Rose"): "Bonnyrigg", ("SCO", "Celtic"): "Glasgow",
    ("SCO", "Rangers"): "Glasgow", ("SCO", "Partick"): "Glasgow", ("SCO", "Queens Park"): "Glasgow",
    ("SCO", "Clyde"): "Cumbernauld", ("SCO", "Cove Rangers"): "Aberdeen", ("SCO", "Dundee United"): "Dundee",
    ("SCO", "East Fife"): "Methil", ("SCO", "East Stirling"): "Falkirk", ("SCO", "Edinburgh City"): "Edinburgh",
    ("SCO", "FC Edinburgh"): "Edinburgh", ("SCO", "Hearts"): "Edinburgh", ("SCO", "Hibernian"): "Edinburgh",
    ("SCO", "Spartans"): "Edinburgh", ("SCO", "Inverness C"): "Inverness", ("SCO", "Kelty Hearts"): "Kelty",
    ("SCO", "Morton"): "Greenock", ("SCO", "Queen of Sth"): "Dumfries", ("SCO", "Raith Rvs"): "Kirkcaldy",
    ("SCO", "Ross County"): "Dingwall", ("SCO", "St Johnstone"): "Perth", ("SCO", "St Mirren"): "Paisley",
    ("SCO", "Stenhousemuir"): "Larbert", ("SCO", "Livingston"): "Livingston", ("SCO", "Hamilton"): "Hamilton",
    ("SCO", "Elgin"): "Elgin", ("SCO", "Stirling"): "Stirling", ("SCO", "Dunfermline"): "Dunfermline",
    # Germania
    ("GER", "Bayern Munich"): "Munich", ("GER", "Munich 1860"): "Munich", ("GER", "Ein Frankfurt"): "Frankfurt am Main",
    ("GER", "Frankfurt FSV"): "Frankfurt am Main", ("GER", "Erzgebirge Aue"): "Aue", ("GER", "FC Koln"): "Cologne",
    ("GER", "Fortuna Dusseldorf"): "Düsseldorf", ("GER", "Greuther Furth"): "Fürth", ("GER", "Hertha"): "Berlin",
    ("GER", "Union Berlin"): "Berlin", ("GER", "Hoffenheim"): "Sinsheim", ("GER", "Holstein Kiel"): "Kiel",
    ("GER", "Hansa Rostock"): "Rostock", ("GER", "M'gladbach"): "Mönchengladbach", ("GER", "Nurnberg"): "Nuremberg",
    ("GER", "Osnabruck"): "Osnabrück", ("GER", "Preußen Münster"): "Münster", ("GER", "RB Leipzig"): "Leipzig",
    ("GER", "Schalke 04"): "Gelsenkirchen", ("GER", "St Pauli"): "Hamburg", ("GER", "Wehen"): "Wiesbaden",
    ("GER", "Werder Bremen"): "Bremen", ("GER", "Wurzburger Kickers"): "Würzburg", ("GER", "Elversberg"): "Spiesen-Elversberg",
    ("GER", "Leverkusen"): "Leverkusen", ("GER", "Dortmund"): "Dortmund", ("GER", "Ulm"): "Ulm",
    # Italia
    ("ITA", "Chievo"): "Verona", ("ITA", "Verona"): "Verona", ("ITA", "FeralpiSalo"): "Salò", ("ITA", "Inter"): "Milan",
    ("ITA", "Milan"): "Milan", ("ITA", "Juventus"): "Turin", ("ITA", "Torino"): "Turin", ("ITA", "Lazio"): "Rome",
    ("ITA", "Roma"): "Rome", ("ITA", "Atalanta"): "Bergamo", ("ITA", "Fiorentina"): "Florence", ("ITA", "Genoa"): "Genoa",
    ("ITA", "Sampdoria"): "Genoa", ("ITA", "Juve Stabia"): "Castellammare di Stabia", ("ITA", "Napoli"): "Naples",
    ("ITA", "Salernitana"): "Salerno", ("ITA", "Spal"): "Ferrara", ("ITA", "Sudtirol"): "Bolzano",
    ("ITA", "Virtus Entella"): "Chiavari", ("ITA", "Virtus Lanciano"): "Lanciano", ("ITA", "Reggiana"): "Reggio Emilia",
    ("ITA", "Reggina"): "Reggio Calabria", ("ITA", "Carrarese"): "Carrara", ("ITA", "Pro Vercelli"): "Vercelli",
    ("ITA", "Cittadella"): "Cittadella", ("ITA", "Udinese"): "Udine", ("ITA", "Sassuolo"): "Sassuolo",
    ("ITA", "Cremonese"): "Cremona", ("ITA", "Venezia"): "Venice", ("ITA", "Padova"): "Padua",
    # Spagna
    ("ESP", "Ath Bilbao"): "Bilbao", ("ESP", "Ath Bilbao B"): "Bilbao", ("ESP", "Ath Madrid"): "Madrid",
    ("ESP", "Real Madrid"): "Madrid", ("ESP", "Real Madrid B"): "Madrid", ("ESP", "Vallecano"): "Madrid",
    ("ESP", "Barcelona B"): "Barcelona", ("ESP", "Espanol"): "Barcelona", ("ESP", "Betis"): "Seville",
    ("ESP", "Sevilla"): "Seville", ("ESP", "Sevilla B"): "Seville", ("ESP", "Celta"): "Vigo", ("ESP", "Celta B"): "Vigo",
    ("ESP", "Sociedad"): "San Sebastián", ("ESP", "Sociedad B"): "San Sebastián", ("ESP", "Sp Gijon"): "Gijón",
    ("ESP", "La Coruna"): "A Coruña", ("ESP", "Alaves"): "Vitoria-Gasteiz", ("ESP", "Osasuna"): "Pamplona",
    ("ESP", "Espanyol"): "Barcelona", ("ESP", "Gimnastic"): "Tarragona", ("ESP", "Hercules"): "Alicante",
    ("ESP", "Recreativo"): "Huelva", ("ESP", "Reus Deportiu"): "Reus", ("ESP", "Santander"): "Santander",
    ("ESP", "Cultural Leonesa"): "León", ("ESP", "Leonesa"): "León", ("ESP", "Extremadura UD"): "Almendralejo",
    ("ESP", "Rayo Majadahonda"): "Majadahonda", ("ESP", "UCAM Murcia"): "Murcia", ("ESP", "Villarreal B"): "Villarreal",
    ("ESP", "Eldense"): "Elda", ("ESP", "Amorebieta"): "Amorebieta-Etxano", ("ESP", "Ibiza"): "Ibiza",
    ("ESP", "Mallorca"): "Palma", ("ESP", "Las Palmas"): "Las Palmas de Gran Canaria", ("ESP", "Tenerife"): "Santa Cruz de Tenerife",
    ("ESP", "Andorra"): "Andorra la Vella", ("ESP", "Mirandes"): "Miranda de Ebro", ("ESP", "Numancia"): "Soria",
    ("ESP", "Llagostera"): "Llagostera", ("ESP", "Ferrol"): "Ferrol", ("ESP", "Guadalajara"): "Guadalajara",
    ("ESP", "Leganes"): "Leganés", ("ESP", "Alcorcon"): "Alcorcón", ("ESP", "Logrones"): "Logroño",
    ("ESP", "Cadiz"): "Cádiz", ("ESP", "Malaga"): "Málaga", ("ESP", "Cordoba"): "Córdoba", ("ESP", "Jaen"): "Jaén",
    ("ESP", "Almeria"): "Almería", ("ESP", "Castellon"): "Castellón de la Plana",
    # Francia
    ("FRA", "Ajaccio GFCO"): "Ajaccio", ("FRA", "CA Bastia"): "Bastia", ("FRA", "Bourg Peronnas"): "Bourg-en-Bresse",
    ("FRA", "Evian Thonon Gaillard"): "Thonon-les-Bains", ("FRA", "Paris FC"): "Paris", ("FRA", "Paris SG"): "Paris",
    ("FRA", "Red Star"): "Saint-Ouen-sur-Seine", ("FRA", "Quevilly Rouen"): "Rouen", ("FRA", "St Etienne"): "Saint-Étienne",
    ("FRA", "Clermont"): "Clermont-Ferrand", ("FRA", "Pau FC"): "Pau", ("FRA", "Chambly"): "Chambly",
    ("FRA", "Creteil"): "Créteil", ("FRA", "Nimes"): "Nîmes", ("FRA", "Beziers"): "Béziers",
    ("FRA", "Chateauroux"): "Châteauroux", ("FRA", "Boulogne"): "Boulogne-sur-Mer", ("FRA", "Sochaux"): "Montbéliard",
    ("FRA", "Monaco"): "Monaco", ("FRA", "Martigues"): "Martigues", ("FRA", "Lens"): "Lens",
    # Olanda
    ("NED", "AZ Alkmaar"): "Alkmaar", ("NED", "Ajax"): "Amsterdam", ("NED", "Cambuur"): "Leeuwarden",
    ("NED", "Den Haag"): "The Hague", ("NED", "Excelsior"): "Rotterdam", ("NED", "Feyenoord"): "Rotterdam",
    ("NED", "Sparta Rotterdam"): "Rotterdam", ("NED", "FC Emmen"): "Emmen", ("NED", "For Sittard"): "Sittard",
    ("NED", "Go Ahead Eagles"): "Deventer", ("NED", "Graafschap"): "Doetinchem", ("NED", "Heracles"): "Almelo",
    ("NED", "NAC Breda"): "Breda", ("NED", "PSV Eindhoven"): "Eindhoven", ("NED", "Roda"): "Kerkrade",
    ("NED", "Telstar"): "Velsen", ("NED", "Twente"): "Enschede", ("NED", "VVV Venlo"): "Venlo", ("NED", "Vitesse"): "Arnhem",
    ("NED", "Waalwijk"): "Waalwijk", ("NED", "Willem II"): "Tilburg", ("NED", "Almere City"): "Almere",
    ("NED", "Heerenveen"): "Heerenveen", ("NED", "Zwolle"): "Zwolle",
    # Belgio
    ("BEL", "Anderlecht"): "Anderlecht", ("BEL", "Antwerp"): "Antwerp", ("BEL", "Beerschot VA"): "Antwerp",
    ("BEL", "Bergen"): "Mons", ("BEL", "Cercle Brugge"): "Bruges", ("BEL", "Club Brugge"): "Bruges",
    ("BEL", "Germinal"): "Antwerp", ("BEL", "Lommel SK"): "Lommel", ("BEL", "Mouscron-Peruwelz"): "Mouscron",
    ("BEL", "Oud-Heverlee Leuven"): "Leuven", ("BEL", "RAAL La Louviere"): "La Louvière", ("BEL", "RWD Molenbeek"): "Molenbeek-Saint-Jean",
    ("BEL", "St Truiden"): "Sint-Truiden", ("BEL", "St. Gilloise"): "Saint-Gilles", ("BEL", "Standard"): "Liège",
    ("BEL", "Waasland-Beveren"): "Beveren", ("BEL", "Waregem"): "Waregem", ("BEL", "Dender"): "Denderleeuw",
    ("BEL", "Lierse"): "Lier", ("BEL", "Oostende"): "Ostend",
    # Portogallo
    ("POR", "AVS"): "Vila das Aves", ("POR", "Aves"): "Vila das Aves", ("POR", "Academica"): "Coimbra",
    ("POR", "Academico Viseu"): "Viseu", ("POR", "Beira Mar"): "Aveiro", ("POR", "Belenenses"): "Lisbon",
    ("POR", "Benfica"): "Lisbon", ("POR", "Sp Lisbon"): "Lisbon", ("POR", "Casa Pia"): "Lisbon",
    ("POR", "Estrela"): "Amadora", ("POR", "Boavista"): "Porto", ("POR", "Porto"): "Porto", ("POR", "Famalicao"): "Vila Nova de Famalicão",
    ("POR", "Farense"): "Faro", ("POR", "Feirense"): "Santa Maria da Feira", ("POR", "Gil Vicente"): "Barcelos",
    ("POR", "Guimaraes"): "Guimarães", ("POR", "Maritimo"): "Funchal", ("POR", "Nacional"): "Funchal",
    ("POR", "Uniao Madeira"): "Funchal", ("POR", "Moreirense"): "Moreira de Cónegos", ("POR", "Olhanense"): "Olhão",
    ("POR", "Pacos Ferreira"): "Paços de Ferreira", ("POR", "Portimonense"): "Portimão", ("POR", "Rio Ave"): "Vila do Conde",
    ("POR", "Santa Clara"): "Ponta Delgada", ("POR", "Setubal"): "Setúbal", ("POR", "Sp Braga"): "Braga",
    ("POR", "Alverca"): "Alverca do Ribatejo", ("POR", "Estoril"): "Estoril", ("POR", "Chaves"): "Chaves",
    # Turchia
    ("TUR", "Ad. Demirspor"): "Adana", ("TUR", "Adanaspor"): "Adana", ("TUR", "Akhisar Belediyespor"): "Akhisar",
    ("TUR", "Altay"): "Izmir", ("TUR", "Goztep"): "Izmir", ("TUR", "Amedspor"): "Diyarbakır", ("TUR", "Ankaragucu"): "Ankara",
    ("TUR", "Genclerbirligi"): "Ankara", ("TUR", "Osmanlispor"): "Ankara", ("TUR", "Besiktas"): "Istanbul",
    ("TUR", "Fenerbahce"): "Istanbul", ("TUR", "Galatasaray"): "Istanbul", ("TUR", "Buyuksehyr"): "Istanbul",
    ("TUR", "Eyupspor"): "Istanbul", ("TUR", "Istanbulspor"): "Istanbul", ("TUR", "Karagumruk"): "Istanbul",
    ("TUR", "Kasimpasa"): "Istanbul", ("TUR", "Pendikspor"): "Istanbul", ("TUR", "Umraniyespor"): "Istanbul",
    ("TUR", "Erciyesspor"): "Kayseri", ("TUR", "Erzurum BB"): "Erzurum", ("TUR", "Gaziantep"): "Gaziantep",
    ("TUR", "Mersin Idman Yurdu"): "Mersin", ("TUR", "Yeni Malatyaspor"): "Malatya", ("TUR", "Hatayspor"): "Antakya",
    ("TUR", "Rizespor"): "Rize", ("TUR", "Corum"): "Çorum", ("TUR", "Bodrumspor"): "Bodrum",
    # Grecia
    ("GRE", "AEK"): "Athens", ("GRE", "Panathinaikos"): "Athens", ("GRE", "Apollon"): "Athens",
    ("GRE", "Athens Kallithea"): "Kallithea", ("GRE", "Atromitos"): "Peristeri", ("GRE", "Ionikos"): "Nikaia",
    ("GRE", "Kifisia"): "Kifisia", ("GRE", "Panionios"): "Nea Smyrni", ("GRE", "Olympiakos"): "Piraeus",
    ("GRE", "Aris"): "Thessaloniki", ("GRE", "PAOK"): "Thessaloniki", ("GRE", "Iraklis"): "Thessaloniki",
    ("GRE", "Asteras Tripolis"): "Tripoli", ("GRE", "Ergotelis"): "Heraklion", ("GRE", "OFI"): "Heraklion",
    ("GRE", "OFI Crete"): "Heraklion", ("GRE", "Giannina"): "Ioannina", ("GRE", "Kallonis"): "Kalloni",
    ("GRE", "Kerkyra"): "Corfu", ("GRE", "Levadeiakos"): "Livadeia", ("GRE", "Niki Volos"): "Volos",
    ("GRE", "Volos NFC"): "Volos", ("GRE", "Panetolikos"): "Agrinio", ("GRE", "Panserraikos"): "Serres",
    ("GRE", "Panthrakikos"): "Komotini", ("GRE", "Platanias"): "Chania", ("GRE", "Larisa"): "Larissa",
    ("GRE", "Lamia"): "Lamia", ("GRE", "Veria"): "Veria", ("GRE", "Xanthi"): "Xanthi", ("GRE", "Kalamata"): "Kalamata",
}


COORD = {  # coordinate fissate a mano dove la geocodifica sbaglia o non trova la città
    ("ENG", "West Ham"): (51.539, -0.017, "London Stratford"), ("ENG", "King's Lynn"): (52.754, 0.398, "King's Lynn"),
    ("ITA", "Mantova"): (45.157, 10.791, "Mantova"), ("ITA", "Ternana"): (42.563, 12.643, "Terni"),
    ("TUR", "Kocaelispor"): (40.766, 29.917, "Izmit"), ("GRE", "Veria"): (40.524, 22.202, "Veria"),
    ("ESP", "Levante"): (39.470, -0.376, "Valencia"), ("ESP", "Ponferradina"): (42.546, -6.598, "Ponferrada"),
    ("ESP", "Xerez"): (36.686, -6.137, "Jerez de la Frontera"), ("FRA", "Monaco"): (43.738, 7.425, "Monaco"),
    ("POR", "AVS"): (41.370, -8.410, "Vila das Aves"), ("POR", "Aves"): (41.370, -8.410, "Vila das Aves"),
}


def clean(name: str) -> str:
    n = re.sub(r"\b(Town|United|Utd|City|Rvs|Athletic|County|FC|AFC|SK|VA|BB)\b", "", name)
    n = re.sub(r"(?i)(belediye)?spor$", "", n.strip())
    return re.sub(r"\s+", " ", n).strip() or name


def geocode(query: str, cc: str):
    url = ("https://geocoding-api.open-meteo.com/v1/search?"
           + urllib.parse.urlencode({"name": query, "count": 10, "language": "en", "format": "json",
                                     "countryCode": cc}))
    for attempt in range(4):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "valuebet-research"}),
                                        timeout=20) as r:
                res = json.load(r).get("results") or []
            break
        except Exception:  # noqa: BLE001
            time.sleep(1.5 * (attempt + 1))
    else:
        return None
    res = [x for x in res if "latitude" in x and "longitude" in x]
    res = [x for x in res if x.get("country_code") == cc] or res
    if not res:
        return None
    best = max(res, key=lambda x: x.get("population") or 0)
    return best["latitude"], best["longitude"], best.get("name")


def main() -> None:
    ds = pd.read_parquet(os.path.join(ROOT, "ml", "data", "dataset.parquet"), columns=["paese", "squadra_casa"])
    ds["squadra_casa"] = ds["squadra_casa"].str.replace("\x92", "'")
    teams = sorted({(p, t) for p, t in zip(ds["paese"], ds["squadra_casa"])})
    from concurrent.futures import ThreadPoolExecutor

    old = {}
    if os.path.exists(OUT):   # riusa le coordinate già trovate (si rigeocodificano solo le mancanti)
        old = {(r.paese, r.squadra): r for r in pd.read_csv(OUT).dropna(subset=["lat"]).itertuples()}

    def one(pt):
        p, t = pt
        q = CITTA.get((p, t), clean(t))
        if (p, t) in old and (p, t) not in COORD:
            r = old[(p, t)]
            return {"paese": p, "squadra": t, "citta": r.citta, "lat": r.lat, "lon": r.lon, "query": q}
        if (p, t) in COORD:
            la, lo, c = COORD[(p, t)]
            return {"paese": p, "squadra": t, "citta": c, "lat": la, "lon": lo, "query": q}
        g = geocode(q, CC[p]) or (geocode(t, CC[p]) if q != t else None)
        return {"paese": p, "squadra": t, "citta": g[2] if g else None, "lat": g[0] if g else None,
                "lon": g[1] if g else None, "query": q}

    with ThreadPoolExecutor(12) as ex:
        rows = list(ex.map(one, teams))
    missing = [f"{r['paese']}|{r['squadra']} ({r.pop('query')})" if r["lat"] is None else r.pop("query") and None
               for r in rows]
    missing = [x for x in missing if x]
    pd.DataFrame(rows).to_csv(OUT, index=False)
    print(f"scritto {OUT}: {len(rows) - len(missing)}/{len(rows)} squadre geolocalizzate")
    if missing:
        print("non trovate:", ", ".join(missing))


if __name__ == "__main__":
    main()
