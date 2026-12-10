"""Test dei parser su HTML sintetico, costruito sulla struttura osservata nelle pagine reali.
Eseguire con:  python -m unittest discover -s tests -v
"""
import datetime as dt
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scraper"))
import scrape  # noqa: E402
import films  # noqa: E402

MOVIEPLAYER_HTML = """
<html><body>
<nav><a>Prossimamente</a><a>Ultime uscite</a><a>Boxoffice</a></nav>
<h1>Uci Cinemas Lingotto</h1>
<ul><li><a href="/cinema/agnelli_1434/">Agnelli</a></li></ul>
<div class="film"><h2><a href="/film/2001">2001: Odissea nello spazio</a></h2>
  <p>1968 / 139 min / Uscita ITA: 16 Novembre 2026</p>
  <span>3.5</span><span>4.8</span><span>VOTA</span>
  <ul><li>19.10 originale</li><li>18.10</li><li>21.20</li></ul></div>
<div class="film"><h2>Balcanica</h2><span>N/D</span><div>21.00</div></div>
<div class="film"><h2>Scrooge e gli spiriti del Natale</h2>
  <a>19.10</a><a>22.00</a><a>16.40</a><a>14.10</a><span>originale</span></div>
<div class="film"><h2>Senza orari</h2><p>Prossimamente</p></div>
<script>var x = "23.59";</script>
<aside><h3>Boxoffice</h3><a>Trend Se domani non torno</a></aside>
</body></html>
"""

TICKETS_HTML = """
<html><body>
<ul class="carousel"><li><a href="https://x/film/1">SE DOMANI NON TORNO</a></li></ul>
<h6><a href="https://massaua.18tickets.it/film/127289">SE DOMANI NON TORNO</a></h6>
<p><b>Regia:</b> Paola Randi</p>
<div>Lunedì 16/11/2026 <a href="http://maps.google.com/?q=PIAZZA">Massaua Cityplex</a></div>
<ul><li><a href="https://massaua.18tickets.it/film/127289/aaa#theater-init">16:50</a>
<a href="https://massaua.18tickets.it/film/127289/bbb#theater-init">21:05</a></li></ul>
<div>Martedì 17/11/2026 <a href="http://maps">Massaua Cityplex</a></div>
<ul><li><a href="https://x/film/127289/ccc#theater-init">16:50</a></li></ul>
<h6><a href="https://x/film/143822">LA STORIA INFINITA (DIE UNENDLICHE GESCHICHTE)(RIED.)</a></h6>
<div>Lunedì 16/11/2026</div>
<ul><li><a href="https://x/film/143822/ddd#theater-init">19:15 CULT</a></li></ul>
<h6><a href="https://x/film/131282">AVENGERS: DOOMSDAY</a></h6>
<div>Mercoledì 16/12/2026</div>
<ul><li><a href="https://x/film/131282/e#theater-init">00:05</a><a href="https://x/film/131282/f#theater-init">10:30</a></li></ul>
<h5>CONTATTACI</h5><p>Chiama il numero 01119901196</p>
</body></html>
"""


class MovieplayerTests(unittest.TestCase):
    def setUp(self):
        self.rows = scrape.parse_movieplayer(MOVIEPLAYER_HTML, "2026-11-16")

    def test_conteggio_e_ordine(self):
        self.assertEqual(len(self.rows), 3 + 1 + 4)

    def test_orari_e_vo(self):
        odissea = [r for r in self.rows if r["film"].startswith("2001")]
        self.assertEqual({r["time"] for r in odissea}, {"19:10", "18:10", "21:20"})
        self.assertEqual([r["tag"] for r in odissea if r["time"] == "19:10"], ["VO"])
        self.assertEqual([r["tag"] for r in odissea if r["time"] == "18:10"], [""])

    def test_originale_in_nodo_separato(self):
        scrooge = {r["time"]: r["tag"] for r in self.rows if r["film"].startswith("Scrooge")}
        self.assertEqual(scrooge["14:10"], "VO")
        self.assertEqual(scrooge["22:00"], "")

    def test_ignora_script_voti_e_film_senza_orari(self):
        films = {r["film"] for r in self.rows}
        self.assertNotIn("Senza orari", films)
        self.assertNotIn("23:59", {r["time"] for r in self.rows})
        self.assertTrue(all(r["date"] == "2026-11-16" for r in self.rows))


class TicketsTests(unittest.TestCase):
    def setUp(self):
        self.rows = scrape.parse_18tickets(TICKETS_HTML, "2026-11-16")

    def test_giorni_multipli(self):
        sdnt = [(r["date"], r["time"]) for r in self.rows if r["film"] == "SE DOMANI NON TORNO"]
        self.assertEqual(sdnt, [("2026-11-16", "16:50"), ("2026-11-16", "21:05"), ("2026-11-17", "16:50")])

    def test_etichetta_nel_link(self):
        r = next(r for r in self.rows if r["film"].startswith("LA STORIA"))
        self.assertEqual((r["date"], r["time"], r["tag"]), ("2026-11-16", "19:15", "CULT"))

    def test_mezzanotte_e_date_future(self):
        av = [(r["date"], r["time"]) for r in self.rows if r["film"].startswith("AVENGERS")]
        self.assertEqual(av, [("2026-12-16", "00:05"), ("2026-12-16", "10:30")])

    def test_carosello_non_genera_orari(self):
        self.assertEqual(len(self.rows), 3 + 1 + 2)


IDEAL_HTML = """<h1>Film in Programmazione</h1>
<h3>AVENGERS - DOOMSDAY</h3><p>Regia: A. Russo</p><a>Scheda film</a>
<ul><li>Mercoledì 16/12<ul><li>SALA 1, 15:00, INFINITY VISION</li><li>SALA 1, 21:10, INFINITY VISION</li></ul></li></ul>
<h3>GODZILLA MINUS ZERO</h3>
<ul><li>Lunedì 16/11<ul><li>SALA 2, 21:30, 2D</li><li>SALA 2, 18:00, V.O.</li></ul></li></ul>"""

MASSIMO_HTML = """<h2>Sala Uno</h2>
<p><strong>Da Giovedì 19 a Domenica 22 novembre</strong></p>
<p><strong>18.00/20.45 Look Back</strong> di Kiyotaka Oshiyama, Giappone 2024 <em>doppiato</em></p>
<p><strong>Lunedì 16 e Martedì 17 novembre</strong></p>
<p><strong>21.00 Il maestro</strong> film</p><p>v.o. sott. it.</p>
<h2>Sala Tre</h2>
<p><strong>DA MERCOLEDÌ 25 NOVEMBRE A MERCOLEDÌ 2 DICEMBRE</strong></p>
<p><strong>17.30 Segreti</strong></p>
<p><em>ingresso 7,50/5,00 euro</em></p>"""

LUX_HTML = """<h1>Programmazione DAL 12 AL 18 NOVEMBRE</h1>
<h2>2001: Odissea nello spazio (4K)</h2>
<p>Lunedì: 21:00</p><p>Martedì: 21:00</p>
<h2>Godzilla Minus Zero</h2>
<p>Giovedì: 17:00 19:30</p><p>Sabato: 15:00 21:30</p>"""

ESEDRA_HTML = """<h2>Persepolis</h2><p>Martedì 17/11/2026</p><p>h. 21:15</p><p>Mercoledì 18/11/2026</p><p>h. 17:15 - 21:15</p>
<h2>Era meglio domani</h2><p>Sabato 14/11/2026 h. 16:00 e 21:15</p>"""

BARETTI_HTML = """<p>Lunedì 16 novembre 2026, ore 21.15: <span style="background:cyan">BORN TO DIE IN BERLIN</span> di Maurizio Spagliardi [ S.O.T.TO]<br>
Martedì 17 novembre 2026, ore 21: <span>CLEO</span> di Erik Schmitt (VOS) [ Portofranco ]<br />
Lunedì 14 dicembre 2026, ore 21.15: <span>DOMANI, Il viaggio di Maysoon Majidi</span> di Vincenzo Caricari [ S.O.T.TO]</p>
<p>Mercoledì 25 novembre 2026, ore 21: IN QUOTA CAMBIA TUTTO con Farmacista in Quota [ Ferrino ]</p>
<p>Solo testo ore 10.00</p>"""

AGNELLI_HTML = """<h3>PETER PAN</h3><h2>Domenica 15 novembre ore 15:30 e 21:00</h2>
<h3>NAZA</h3><h2>16-17-18 novembre ore 19:00</h2>"""

CENTRALE_HTML = """<div class="entry-content"><p><strong>CIVILTA PERDUTE</strong><br>di Mario Rossi<br>(Italia 2026, 1h 30min)</p>
<p><strong>GIOV 12 – 21:00</strong><br><strong>SAB 14 – 13:15 e 18:30</strong><br><strong>LUN 16 – 20:00</strong></p></div></article>"""


def look_rows(r):
    return [x for x in r if x["film"] == "Look Back"]


IDEAL_SPLIT = """<div class="film"><b>AVENGERS - DOOMSDAY</b>
<p>Regia: Anthony Russo</p><p>Genere: Azione</p><p>Durata: 170'</p><a>Scheda film</a>
<ul><li>Mercoledì 16/12
 <ul><li><span>SALA 1</span>, <a href="/b/1">15:00</a>, <span>INFINITY VISION</span></li>
 <li><span>SALA 4</span>, <a href="/b/2">21:10</a>, <span>V.O.</span></li></ul></li></ul></div>
<div class="film"><b>GODZILLA MINUS ZERO</b><p>Durata: 135'</p>
<ul><li>Lunedì 16/11<ul><li>SALA 1, <a>21:30</a>, <span>2D</span></li></ul></li></ul></div>"""


class OfficialSiteTests(unittest.TestCase):
    D = "2026-11-16"

    def test_ideal(self):
        r = scrape.parse_ideal(IDEAL_HTML, self.D)
        self.assertEqual(len(r), 4)
        self.assertIn(("AVENGERS - DOOMSDAY", "2026-12-16", "15:00", "INFINITY VISION"),
                      [(x["film"], x["date"], x["time"], x["tag"]) for x in r])
        g = {x["time"]: x for x in r if x["film"].startswith("GODZILLA")}
        self.assertEqual((g["21:30"]["tag"], g["18:00"]["tag"]), ("", "VO"))
        self.assertEqual({x["room"] for x in r if x["film"].startswith("GODZILLA")}, {"2"})

    def test_ideal_etichette_e_valori_separati(self):
        html = ("<div><span>AVENGERS</span><p>Regia:</p><p>A. Russo</p><p>Genere:</p><p>Azione, Avventura</p>"
                "<p>Durata:</p><p>113'</p><a>Scheda film</a><ul><li>Lunedì 16/11<ul>"
                "<li><span>SALA 4</span>, <a>15:00</a>, <span>2D</span></li></ul></li></ul></div>"
                "<div><span>DOCUMENTARIO X</span><p>Genere:</p><p>Documentario</p><p>Durata:</p><p>98'</p>"
                "<ul><li>Lunedì 16/11<ul><li>SALA 3, <a>15:35</a></li></ul></li></ul></div>")
        r = scrape.parse_ideal(html, self.D)
        self.assertEqual(sorted((x["film"], x["time"], x["room"]) for x in r),
                         [("AVENGERS", "15:00", "4"), ("DOCUMENTARIO X", "15:35", "3")])
        self.assertEqual([x.get("regia") for x in sorted(r, key=lambda x: x["film"])], ["A. Russo", None])
        one = scrape.parse_ideal(IDEAL_HTML, self.D)
        self.assertEqual({x["regia"] for x in one if x["film"].startswith("AVENGERS")}, {"A. Russo"})

    def test_ideal_nodi_separati_senza_titoli_html(self):
        r = scrape.parse_ideal(IDEAL_SPLIT, self.D)
        got = sorted((x["film"], x["date"], x["time"], x["room"], x["tag"]) for x in r)
        self.assertEqual(got, [
            ("AVENGERS - DOOMSDAY", "2026-12-16", "15:00", "1", "INFINITY VISION"),
            ("AVENGERS - DOOMSDAY", "2026-12-16", "21:10", "4", "VO"),
            ("GODZILLA MINUS ZERO", "2026-11-16", "21:30", "1", "")])

    def test_massimo(self):
        r = scrape.parse_massimo(MASSIMO_HTML, self.D)
        look = sorted((x["date"], x["time"]) for x in r if x["film"] == "Look Back")
        self.assertEqual(len(look), 8)  # 4 giorni x 2 orari
        self.assertEqual(look[0], ("2026-11-19", "18:00"))
        maestro = [x for x in r if x["film"] == "Il maestro"]
        self.assertEqual({x["date"] for x in maestro}, {"2026-11-16", "2026-11-17"})
        self.assertTrue(all(x["tag"] == "VO" for x in maestro))
        self.assertEqual({x["room"] for x in look_rows(r)}, {"1"})
        seg = [x for x in r if x["film"] == "Segreti"]
        self.assertEqual({x["room"] for x in seg}, {"3"})
        self.assertEqual((len(seg), seg[0]["date"], seg[-1]["date"]), (8, "2026-11-25", "2026-12-02"))

    def test_movieplanet(self):
        r = scrape.parse_movieplanet(LUX_HTML, self.D)
        got = sorted((x["film"][:4], x["date"], x["time"]) for x in r)
        self.assertIn(("2001", "2026-11-16", "21:00"), got)
        self.assertIn(("2001", "2026-11-17", "21:00"), got)
        self.assertIn(("Godz", "2026-11-12", "17:00"), got)
        self.assertIn(("Godz", "2026-11-14", "21:30"), got)
        self.assertEqual(len(r), 6)

    def test_esedra(self):
        r = scrape.parse_esedra(ESEDRA_HTML, self.D)
        self.assertEqual(sorted((x["film"], x["date"], x["time"]) for x in r), [
            ("Era meglio domani", "2026-11-14", "16:00"), ("Era meglio domani", "2026-11-14", "21:15"),
            ("Persepolis", "2026-11-17", "21:15"), ("Persepolis", "2026-11-18", "17:15"),
            ("Persepolis", "2026-11-18", "21:15")])

    def test_baretti(self):
        r = scrape.parse_baretti(BARETTI_HTML, self.D)
        self.assertEqual([(x["film"], x["date"], x["time"], x["tag"]) for x in r], [
            ("BORN TO DIE IN BERLIN", "2026-11-16", "21:15", ""),
            ("CLEO", "2026-11-17", "21:00", "VO"),
            ("DOMANI, Il viaggio di Maysoon Majidi", "2026-12-14", "21:15", ""),
            ("IN QUOTA CAMBIA TUTTO", "2026-11-25", "21:00", "")])

    def test_baretti_regia(self):
        r = {x["film"]: x.get("regia") for x in scrape.parse_baretti(BARETTI_HTML, self.D)}
        self.assertEqual(r["BORN TO DIE IN BERLIN"], "Maurizio Spagliardi")
        self.assertEqual(r["CLEO"], "Erik Schmitt")
        self.assertEqual(r["DOMANI, Il viaggio di Maysoon Majidi"], "Vincenzo Caricari")
        self.assertIsNone(r["IN QUOTA CAMBIA TUTTO"])  # "con ..." sono ospiti, non regia

    def test_agnelli(self):
        r = scrape.parse_agnelli(AGNELLI_HTML, self.D)
        self.assertEqual(len(r), 2 + 3)
        self.assertEqual({x["date"] for x in r if x["film"] == "NAZA"}, {"2026-11-16", "2026-11-17", "2026-11-18"})

    def test_centrale_deduce_mese_dal_giorno_settimana(self):
        r = scrape.parse_centrale(CENTRALE_HTML, self.D)
        self.assertEqual(sorted((x["date"], x["time"]) for x in r),
                         [("2026-11-12", "21:00"), ("2026-11-14", "13:15"),
                          ("2026-11-14", "18:30"), ("2026-11-16", "20:00")])

    def test_year_rollover(self):
        self.assertEqual(scrape.infer_date("2026-12-28", 3, 1), "2027-01-03")

    def test_18tickets_venue_e_follow(self):
        html = ('<h6>FILM A</h6><div>Lunedì 16/11/2026</div>'
                '<a href="https://eliseo.cctorino.18tickets.it/f/1#theater-init">20:00 VO</a>'
                '<a href="https://romano.cctorino.18tickets.it/f/1#theater-init">21:00</a>')
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            cfg = tmp / "c.json"
            cfg.write_text(json.dumps([
                {"id": "e", "name": "E", "sources": [{"type": "18tickets", "url": "http://x/", "venue": "eliseo"}]},
                {"id": "r", "name": "R", "sources": [{"type": "18tickets", "url": "http://x/", "venue": "romano"}]},
                {"id": "c", "name": "C", "sources": [{"type": "centrale", "url": "http://i/", "follow": r"/programmazione"}]},
            ]))
            calls = []

            def f(u):
                calls.append(u)
                if u == "http://i/":
                    return '<a href="/2026/11/10/programmazione-2/">x</a>'
                if u.endswith("programmazione-2/"):
                    return CENTRALE_HTML
                return html

            scrape.DELAY_SECONDS = 0
            d = scrape.run(cfg, tmp / "o.json", fetcher=f, today=self.D)
            self.assertEqual(calls.count("http://x/"), 1)
            by = {}
            for x in d["showtimes"]:
                by.setdefault(x["cinema"], []).append((x["time"], x["tag"]))
            self.assertEqual(by["e"], [("20:00", "VO")])
            self.assertEqual(by["r"], [("21:00", "")])
            self.assertEqual(by["c"], [("20:00", "")])  # 12 e 14 novembre sono passati
            self.assertNotIn("venue", d["showtimes"][0])


class FilmsTests(unittest.TestCase):
    API_OK = json.dumps({"query": {"pages": {
        "1": {"index": 2, "title": "Scrooge (serie)", "extract": "Una serie.", "fullurl": "http://w/s"},
        "2": {"index": 1, "title": "Scrooge e gli spiriti del Natale", "fullurl": "http://w/ok",
              "extract": "Scrooge e gli spiriti del Natale è un film del 2026.",
              "thumbnail": {"source": "http://img/p.jpg"}}}}})

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scraper"))
        import films
        self.films = films

    def test_chiave_uguale_a_quella_della_pagina(self):
        self.assertEqual(self.films.film_key("2001: Odissea nello spazio (4K)"), "2001 odissea nello spazio")
        self.assertEqual(self.films.film_key("Perché è così"), "perche e cosi")

    def test_regista_da_wikipedia(self):
        d = self.films.director_of
        self.assertEqual(d("Se domani non torno è un film del 2026 diretto da Paola Randi, con Elio Germano."), "Paola Randi")
        self.assertEqual(d("X è un film d'animazione scritto e diretto da Anthony e Joe Russo."), "Anthony e Joe Russo")
        self.assertEqual(d("Persepolis è un film del 2007 diretto da Marjane Satrapi e Vincent Paronnaud (tratto da fumetto)."),
                         "Marjane Satrapi e Vincent Paronnaud")
        self.assertIsNone(d("Una serie televisiva americana."))
        self.assertEqual(d("2001 è un film del 1968 diretto da Stanley Kubrick, che ha curato anche gli effetti."), "Stanley Kubrick")
        self.assertEqual(d("Look Back (ルックバック, Rukku bakku) è un film del 2026 diretto, sceneggiato e montato da Hirokazu Kore'eda."),
                         "Hirokazu Kore'eda")
        self.assertEqual(d("Il film è diretto e sceneggiato da Wes Anderson."), "Wes Anderson")
        self.assertEqual(d("Un film del 2026 scritto, prodotto e diretto da Greta Gerwig, con Saoirse Ronan."), "Greta Gerwig")
        self.assertEqual(d("È un film scritto e prodotto da Mario Rossi e diretto da Luca Bianchi."), "Luca Bianchi")
        self.assertEqual(d("Un film diretto da J. J. Abrams e prodotto da Bad Robot."), "J. J. Abrams")
        self.assertEqual(d("Un film del 2026 per la regia di Ferzan Özpetek."), "Ferzan Özpetek")

    def test_scelta_pagina_e_cache(self):
        calls = []

        def f(u):
            calls.append(u)
            return self.API_OK if "SCROOGE" in u.upper() else json.dumps({"query": {"pages": {
                "9": {"index": 1, "title": "Altro", "extract": "È un film.", "fullurl": "http://w/x"}}}})
        rows = [{"film": "SCROOGE E GLI SPIRITI DEL NATALE"}, {"film": "Titolo introvabile"}]
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "films.json"
            c = self.films.enrich(rows, p, f, today="2026-11-17", delay=0)
            self.assertEqual(c["scrooge e gli spiriti del natale"]["url"], "http://w/ok")
            self.assertEqual(c["scrooge e gli spiriti del natale"]["poster"], "http://img/p.jpg")
            self.assertIsNone(c["titolo introvabile"]["url"])   # pagina "Altro" scartata: titolo diverso
            n = len(calls)
            self.films.enrich(rows, p, f, today="2026-11-18", delay=0)
            self.assertEqual(len(calls), n)                      # niente ripetizioni
            self.films.enrich(rows, p, f, today="2026-11-25", delay=0)
            self.assertEqual(len(calls), n + 1)                  # solo il non trovato si riprova

    def test_errori_di_rete_non_rompono(self):
        def f(u):
            raise RuntimeError("giu")
        with tempfile.TemporaryDirectory() as t:
            c = self.films.enrich([{"film": "X Y"}], Path(t) / "f.json", f, today="2026-11-17", delay=0)
            self.assertEqual(c, {})


class UnifyTests(unittest.TestCase):
    def test_anno_tra_parentesi_diventa_campo(self):
        rows = [{"film": "Cleo [2026]"}, {"film": "Cleo"}]
        scrape.unify_titles(rows)
        self.assertEqual([r.get("anno") for r in rows], [2026, None])

    def test_anno_formati_articoli_maiuscole(self):
        rows = [{"cinema": "a", "film": "Scrooge e gli spiriti del Natale [2026]"},
                {"cinema": "b", "film": "SCROOGE E GLI SPIRITI DEL NATALE"},
                {"cinema": "c", "film": "Scrooge e gli spiriti del Natale (4K)"},
                {"cinema": "d", "film": "Il maestro"}, {"cinema": "e", "film": "MAESTRO (RIED.)"},
                {"cinema": "f", "film": "L'hangar rosso"}, {"cinema": "g", "film": "L’HANGAR ROSSO"}]
        scrape.unify_titles(rows)
        self.assertEqual({r["film"] for r in rows[:3]}, {"Scrooge e gli spiriti del Natale"})
        self.assertEqual(rows[3]["film"], rows[4]["film"])
        self.assertEqual(rows[5]["film"], rows[6]["film"])
        self.assertNotIn("[", rows[0]["film"])

    def test_suffisso_vo_edizioni_e_segnaposto(self):
        rows = [{"film": "WILD HORSE NINE - V. O.", "cinema": "a"}, {"film": "Wild horse nine", "cinema": "b"},
                {"film": "FJORD - V. O.", "cinema": "a"},
                {"film": "2001: ODISSEA NELLO SPAZIO 4K – WB 100TH ANNIVERSARY (2001: A SPACE ODISSEY)", "cinema": "a"},
                {"film": "2001: Odissea nello spazio", "cinema": "b"}]
        scrape.unify_titles(rows)
        self.assertEqual(rows[0]["film"], rows[1]["film"])
        self.assertEqual(rows[0]["film"], "Wild horse nine")
        self.assertEqual((rows[0].get("tag"), rows[1].get("tag")), ("VO", None))
        self.assertEqual(rows[2]["film"], "FJORD")
        self.assertEqual(rows[3]["film"], rows[4]["film"])
        self.assertEqual(rows[3]["film"], "2001: Odissea nello spazio")
        for j in ("n.d.", "N/D", "113'", "Sala 3", "-", ""):
            self.assertTrue(scrape.is_junk_title(j), j)
        self.assertFalse(scrape.is_junk_title("Fjord"))
        self.assertFalse(scrape.is_junk_title("2001: Odissea"))

    def test_lux_ignora_nd_come_titolo(self):
        html = ("<h1>DAL 12 AL 18 NOVEMBRE</h1><h2>Il film vero</h2><p>n.d.</p><p>Martedì: 21:15</p>")
        r = scrape.parse_movieplanet(html, "2026-11-16")
        self.assertEqual([(x["film"], x["date"], x["time"]) for x in r], [("Il film vero", "2026-11-17", "21:15")])

    def test_film_diversi_restano_separati(self):
        rows = [{"film": "Toy Story 2"}, {"film": "Toy Story 3"}, {"film": "Toy Story"},
                {"film": "Cleo"}, {"film": "Cleo e Leo"}, {"film": "Mission Impossible"},
                {"film": "Mission Impossible Dead Reckoning"}]
        before = [r["film"] for r in rows]
        scrape.unify_titles(rows)
        self.assertEqual([r["film"] for r in rows], before)

    def test_refusi_e_typo_vicini(self):
        rows = [{"film": "La vallée des fous"}, {"film": "LA VALLEE DES FOUS"}, {"film": "Persepolis"}, {"film": "Perspolis"}]
        scrape.unify_titles(rows)
        self.assertEqual(rows[0]["film"], rows[1]["film"])
        self.assertEqual(rows[2]["film"], rows[3]["film"])

    def test_run_non_duplica_dopo_unione(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            cfg = tmp / "c.json"
            cfg.write_text(json.dumps([{"id": "m", "name": "M", "mode": "all", "sources": [
                {"type": "baretti", "url": "http://1/"}, {"type": "baretti", "url": "http://2/"}]}]))
            pages = {"http://1/": "<p>Lunedì 16 novembre 2026, ore 21.15: <span>CLEO [2026]</span> di X</p>",
                     "http://2/": "<p>Lunedì 16 novembre 2026, ore 21.15: <span>CLEO</span> di X</p>"}
            scrape.DELAY_SECONDS = 0
            d = scrape.run(cfg, tmp / "o.json", fetcher=pages.__getitem__, today="2026-11-16")
            self.assertEqual(len(d["showtimes"]), 1)


def fake_tmdb(table):
    """table: {id: (title, original, year, [registi], runtime, poster)}"""
    def fetch(url):
        if "/search/movie" in url:
            return json.dumps({"results": [{"id": i, "title": v[0], "original_title": v[1],
                                             "release_date": f"{v[2]}-05-01", "popularity": 5}
                                            for i, v in table.items()]})
        i = int(url.split("/movie/")[1].split("?")[0])
        v = table[i]
        return json.dumps({"id": i, "release_date": f"{v[2]}-05-01", "runtime": v[4], "poster_path": v[5],
                           "popularity": 5, "overview": f"Trama di {v[0]} {v[2]}.", "genres": [{"name": "Drammatico"}],
                           "original_title": v[1],
                           "credits": {"crew": [{"job": "Director", "name": n} for n in v[3]]
                                       + [{"job": "Writer", "name": "Altro Nome"}],
                                       "cast": [{"name": "Attore Uno"}, {"name": "Attrice Due"}]}})
    return fetch


class TmdbTests(unittest.TestCase):
    OMONIMI = {1: ("Cleo", "Cleo", 2023, ["Mario Rossi"], 90, "/old.jpg"),
               2: ("Cleo", "Cleo", 2026, ["Erik Schmitt"], 98, "/new.jpg")}

    def setUp(self):
        sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scraper"))
        import films
        self.films = films

    def run_enrich(self, rows, table, wiki_json=None):
        wiki = wiki_json or json.dumps({"query": {"pages": {}}})
        with tempfile.TemporaryDirectory() as t:
            c = self.films.enrich(rows, Path(t) / "f.json", lambda u: wiki, today="2026-11-17", delay=0,
                                  tmdb=fake_tmdb(table))
        return next(iter(c.values()))

    def test_omonimi_si_sceglie_col_regista(self):
        e = self.run_enrich([{"film": "Cleo", "regia": "Erik Schmitt"}], self.OMONIMI)
        self.assertEqual((e["tmdb"]["id"], e["tmdb"]["runtime"], e["tmdb"]["poster_path"]), (2, 98, "/new.jpg"))
        self.assertEqual(e["tmdb"]["director"], "Erik Schmitt")
        self.assertEqual((e["tmdb"]["overview"], e["tmdb"]["genres"], e["tmdb"]["cast"]),
                         ("Trama di Cleo 2026.", ["Drammatico"], ["Attore Uno", "Attrice Due"]))

    def test_regista_non_combacia_nessun_link(self):
        e = self.run_enrich([{"film": "Cleo", "regia": "Giulia Verdi"}], self.OMONIMI)
        self.assertIsNone(e["tmdb"])

    def test_anno_scarta_omonimo_senza_regista(self):
        e = self.run_enrich([{"film": "Cleo", "anno": 2026}], self.OMONIMI)
        self.assertEqual(e["tmdb"]["id"], 2)

    def test_regista_wikipedia_guida_tmdb(self):
        wiki = json.dumps({"query": {"pages": {"1": {"index": 1, "title": "Cleo (film 2026)",
                           "extract": "Cleo è un film del 2026 diretto da Erik Schmitt.", "fullurl": "http://w/c"}}}})
        e = self.run_enrich([{"film": "Cleo"}], self.OMONIMI, wiki)
        self.assertEqual((e["url"], e["tmdb"]["id"]), ("http://w/c", 2))

    def test_wikipedia_scartata_se_regista_del_cinema_diverso(self):
        wiki = json.dumps({"query": {"pages": {"1": {"index": 1, "title": "Cleo (film 2023)",
                           "extract": "Cleo è un film del 2023 diretto da Mario Rossi.", "fullurl": "http://w/old"}}}})
        e = self.run_enrich([{"film": "Cleo", "regia": "Erik Schmitt"}], self.OMONIMI, wiki)
        self.assertIsNone(e["url"])
        self.assertEqual(e["tmdb"]["id"], 2)

    def cand(self, id, year, directors, sim=1.0, release=None):
        return {"id": id, "sim": sim, "year": year, "popularity": 1, "poster_path": "/p.jpg", "runtime": 100,
                "directors": directors, "overview": "x", "genres": [], "cast": [], "original_title": "x",
                "release_date": release or f"{year}-06-01"}

    def test_look_back_anime_2014_non_per_il_live_action_2026(self):
        import datetime as dt
        today = dt.date(2026, 11, 17)
        anime = self.cand(1, 2024, ["Kiyotaka Oshiyama"])
        # nessun riscontro (ne' regista ne' anno): un film del 2024 non e' "recente" -> scartato
        w, t, note = self.films.decide("Look Back", None, None, None, [anime], today)
        self.assertIsNone(t)
        self.assertIn("non recente", note)
        # Wikipedia dice 2026: l'anno del 2024 non coincide
        wiki = {"url": "http://w", "director": "Hirokazu Kore'eda", "year": 2026, "extract": ""}
        w, t, note = self.films.decide("Look Back", None, None, wiki, [anime], today)
        self.assertIsNone(t)
        self.assertEqual(w["url"], "http://w")
        # se TMDB ha anche il live action 2026 con lo stesso regista, si sceglie quello
        live = self.cand(2, 2026, ["Hirokazu Koreeda"])
        w, t, note = self.films.decide("Look Back", None, None, wiki, [anime, live], today)
        self.assertEqual(t["id"], 2)

    def test_film_vecchi_solo_se_confermati_o_riedizioni(self):
        import datetime as dt
        today = dt.date(2026, 11, 17)
        old = self.cand(62, 1968, ["Stanley Kubrick"])
        self.assertIsNone(self.films.decide("2001", None, None, None, [old], today)[1])
        self.assertEqual(self.films.decide("2001", "Stanley Kubrick", None, None, [old], today)[1]["id"], 62)
        self.assertEqual(self.films.decide("2001", None, None, None, [old], today, rerelease=True)[1]["id"], 62)

    def test_ambiguita_e_omonimi_recenti(self):
        import datetime as dt
        today = dt.date(2026, 11, 17)
        a, b = self.cand(1, 2026, ["A Rossi"]), self.cand(2, 2026, ["B Verdi"])
        _, t, note = self.films.decide("Hope", None, None, None, [a, b], today)
        self.assertIsNone(t)
        self.assertIn("ambiguo", note)
        self.assertEqual(self.films.decide("Hope", "B Verdi", None, None, [a, b], today)[1]["id"], 2)
        self.assertEqual(self.films.decide("Hope", None, 2026, None, [self.cand(1, 2019, ["A Rossi"]), b], today)[1]["id"], 2)

    def test_wikipedia_scartata_se_anno_o_regista_non_tornano(self):
        import datetime as dt
        wiki = {"url": "http://w", "director": None, "year": 2014, "extract": "Un film del 2014."}
        w, t, note = self.films.decide("X Y", None, 2026, wiki, [], dt.date(2026, 11, 17))
        self.assertIsNone(w)
        wiki2 = {"url": "http://w", "director": None, "year": None, "extract": "Un film. Con Mario Bianchi."}
        self.assertIsNone(self.films.decide("X Y", "Luca Verdi", None, wiki2, [], dt.date(2026, 11, 17))[0])
        self.assertIsNotNone(self.films.decide("X Y", "Mario Bianchi", None, wiki2, [], dt.date(2026, 11, 17))[0])

    def test_cognomi_e_alfabeti(self):
        m = self.films.surname_match
        self.assertTrue(m("Hirokazu Kore'eda", ["Hirokazu Koreeda"]))
        self.assertTrue(m("Anthony e Joe Russo", ["Joe Russo", "Anthony Russo"]))
        self.assertFalse(m("Paolo Sorrentino", ["Paolo Genovese"]))
        self.assertIsNone(m(None, ["X Y"]))

    def test_errore_rete_tmdb_non_rompe(self):
        def boom(u):
            raise RuntimeError("giu")
        with tempfile.TemporaryDirectory() as t:
            c = self.films.enrich([{"film": "Cleo"}], Path(t) / "f.json", lambda u: "{}", today="2026-11-17",
                                  delay=0, tmdb=boom)
        # l'errore TMDB non butta via il resto: il film resta salvato (senza TMDB) e verra' riprovato
        self.assertEqual((c["cleo"]["t"], c["cleo"]["tmdb"]), (False, None))


class RunTests(unittest.TestCase):
    def _cfg(self, tmp: Path) -> Path:
        cfg = [
            {"id": "a", "name": "A", "sources": [
                {"type": "18tickets", "label": "Sito ufficiale", "url": "http://a/"},
                {"type": "movieplayer", "label": "Movieplayer", "url": "http://a-mp/"}]},
            {"id": "b", "name": "B", "sources": [{"type": "movieplayer", "url": "http://b/"}]},
            {"id": "c", "name": "C", "sources": []},
        ]
        p = tmp / "c.json"
        p.write_text(json.dumps(cfg), encoding="utf-8")
        return p

    def setUp(self):
        scrape.DELAY_SECONDS = 0

    def test_fallback_su_seconda_fonte_e_stale(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            cfg, out = self._cfg(tmp), tmp / "out.json"

            def fetcher(url):
                if url == "http://a/":
                    raise RuntimeError("giu")
                return MOVIEPLAYER_HTML

            d = scrape.run(cfg, out, fetcher=fetcher, today="2026-11-16")
            a = next(c for c in d["cinemas"] if c["id"] == "a")
            self.assertEqual(a["status"]["source"], "Movieplayer")
            self.assertEqual(a["status"]["n"], 8)
            self.assertIsNotNone(a["status"]["error"])  # il guasto resta visibile
            c = next(c for c in d["cinemas"] if c["id"] == "c")
            self.assertFalse(c["status"]["ok"])

            # secondo giro: B non risponde -> riusa i dati di ieri ancora validi (stale)
            def fetcher2(url):
                if url == "http://b/":
                    raise RuntimeError("giu")
                return MOVIEPLAYER_HTML

            d2 = scrape.run(cfg, out, fetcher=fetcher2, today="2026-11-16")
            b = next(c for c in d2["cinemas"] if c["id"] == "b")
            self.assertTrue(b["status"]["stale"])
            self.assertEqual(b["status"]["n"], 8)
            self.assertEqual(sum(1 for r in d2["showtimes"] if r["cinema"] == "b"), 8)

    def test_mode_all_non_duplica(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            cfg = tmp / "c.json"
            cfg.write_text(json.dumps([{"id": "m", "name": "M", "mode": "all", "sources": [
                {"type": "movieplayer", "url": "http://1/"}, {"type": "movieplayer", "url": "http://2/"}]}]))
            d = scrape.run(cfg, tmp / "o.json", fetcher=lambda u: MOVIEPLAYER_HTML, today="2026-11-16")
            self.assertEqual(len(d["showtimes"]), 8)

    def test_scarta_date_passate(self):
        with tempfile.TemporaryDirectory() as t:
            tmp = Path(t)
            d = scrape.run(self._cfg(tmp), tmp / "o.json", fetcher=lambda u: MOVIEPLAYER_HTML,
                           today="2026-11-16")
            self.assertTrue(all(r["date"] >= "2026-11-16" for r in d["showtimes"]))



class GranTorinoPdfTest(unittest.TestCase):
    """PDF reali di Circuito Gran Torino (testo con coordinate salvato in tests/fixtures)."""
    FIX = Path(__file__).resolve().parent / "fixtures"

    def test_greenwich_sale_e_giorni(self):
        xml = (self.FIX / "greenwich_bbox.xml").read_text(encoding="utf-8")
        rows = scrape.parse_grantorino_pdf(xml, "2026-11-18", "greenwich")
        self.assertEqual(len(rows), 84)                      # 7 giorni x 12 spettacoli
        self.assertEqual({r["date"] for r in rows}, {f"2026-11-{d}" for d in range(19, 26)})
        g = {(r["date"], r["time"], r["room"]): r for r in rows}
        self.assertEqual(g[("2026-11-19", "15:30", "2")]["film"], "MINOTAURO")
        self.assertEqual(g[("2026-11-19", "21:15", "3")]["film"], "PRIMETIME")
        self.assertEqual(g[("2026-11-19", "21:15", "3")]["tag"], "VO")
        self.assertEqual(g[("2026-11-19", "15:30", "3")]["tag"], "")
        self.assertEqual(g[("2026-11-23", "18:00", "3")]["film"], "DIGGER")
        self.assertEqual(g[("2026-11-25", "21:15", "3")]["film"], "HOPE")
        self.assertEqual(g[("2026-11-21", "15:45", "1")]["film"], "L'ESSERE AMATO (EL SER QUERIDO)")
        self.assertTrue(all(r["venue"] == "greenwich" for r in rows))

    def test_classico_refuso_nella_data(self):
        xml = (self.FIX / "classico_bbox.xml").read_text(encoding="utf-8")
        rows = scrape.parse_grantorino_pdf(xml, "2026-11-18", "classico")
        self.assertEqual(len(rows), 21)
        self.assertIn("2026-11-16", {r["date"] for r in rows})   # nel PDF c'e' scritto "16/101"
        self.assertEqual(sorted((r["time"], r["tag"]) for r in rows if r["date"] == "2026-11-18"),
                         [("15:45", ""), ("18:15", "VO"), ("20:45", "VO")])
        self.assertTrue(all(r["room"] == "" if "room" in r else True for r in rows))

    def test_home_con_link_ai_pdf(self):
        home = ('<a href="https://x.it/wp-content/PROGRAMMAZIONE-CINEMA-CLASSICO-DAL-12-AL-18.pdf">Programmazione Classico</a>'
                '<a href="https://x.it/RETTIFICA-GREENWICH-VILLAGE.pdf">Programmazione Greenwich Village</a>'
                '<a href="https://x.it/altro.pdf">Tariffe</a>')
        fx = {"CLASSICO": "classico_bbox.xml", "GREENWICH": "greenwich_bbox.xml"}
        old = scrape.PDF_BBOX
        scrape.PDF_BBOX = lambda url: (self.FIX / fx[next(k for k in fx if k in url)]).read_text(encoding="utf-8")
        try:
            rows = scrape.parse_grantorino(home, "2026-11-18")
        finally:
            scrape.PDF_BBOX = old
        self.assertEqual({r["venue"] for r in rows}, {"classico", "greenwich"})
        self.assertEqual(len(rows), 105)

    def test_un_pdf_rotto_non_blocca_l_altro(self):
        home = ('<a href="https://x.it/CLASSICO.pdf">Classico</a><a href="https://x.it/GREENWICH.pdf">Greenwich</a>')
        def fake(url):
            if "CLASSICO" in url:
                raise RuntimeError("giu'")
            return (self.FIX / "greenwich_bbox.xml").read_text(encoding="utf-8")
        old = scrape.PDF_BBOX; scrape.PDF_BBOX = fake
        try:
            rows = scrape.parse_grantorino(home, "2026-11-18")
        finally:
            scrape.PDF_BBOX = old
        self.assertEqual({r["venue"] for r in rows}, {"greenwich"})


class RefusiETitoliTest(unittest.TestCase):
    def rows(self, spec):
        return [{"cinema": c, "film": f, "date": d, "time": "20:00", "tag": "", **({"manual": True} if m else {})}
                for c, f, d, m in spec]

    def test_minotauro_del_pdf_si_unisce_a_minotaur(self):
        rows = self.rows([("greenwich", "MINOTAURO", "2026-11-19", True),
                          ("nazionale", "Minotaur", "2026-11-19", False),
                          ("lux", "MINOTAUR NEL LABIRINTO DEL POTERE (MINOTAURE)", "2026-11-19", False)])
        scrape.snap_manual_titles(rows)
        scrape.unify_titles(rows)
        self.assertEqual(len({r["film"] for r in rows}), 1)
        self.assertEqual(rows[0]["film"], "MINOTAUR NEL LABIRINTO DEL POTERE (MINOTAURE)")
        self.assertFalse(any("manual" in r for r in rows))

    def test_refuso_lontano_dal_93_ma_vicino_all_85(self):
        rows = self.rows([("greenwich", "WILD HORSE NIN", "2026-11-19", True),
                          ("classico", "Wild Horse Nine", "2026-11-19", False)])
        log = scrape.snap_manual_titles(rows)
        self.assertEqual(rows[0]["film"], "Wild Horse Nine")
        self.assertEqual(log, [("WILD HORSE NIN", "Wild Horse Nine")])

    def test_titolo_del_pdf_senza_corrispondenza_resta(self):
        rows = self.rows([("greenwich", "FILM RARISSIMO", "2026-11-19", True),
                          ("classico", "Wild Horse Nine", "2026-11-19", False)])
        scrape.snap_manual_titles(rows)
        self.assertEqual(rows[0]["film"], "FILM RARISSIMO")

    def test_numeri_diversi_non_si_correggono(self):
        rows = self.rows([("greenwich", "TOY STORY 3", "2026-11-19", True), ("lux", "Toy Story 2", "2026-11-19", False)])
        scrape.snap_manual_titles(rows)
        self.assertEqual(rows[0]["film"], "TOY STORY 3")

    def test_sottotitolo_non_unisce_se_nello_stesso_cinema(self):
        rows = self.rows([("lux", "Avengers", "2026-11-19", False), ("lux", "Avengers Endgame Reunion Tour", "2026-11-19", False)])
        scrape.unify_titles(rows)
        self.assertEqual(len({r["film"] for r in rows}), 2)

    def test_orari_non_sono_titoli(self):
        for t in ("21:00", "ore 21.00", "16:00 e 21:00", "21.00 - 23.00"):
            self.assertTrue(scrape.is_junk_title(t), t)
        self.assertFalse(scrape.is_junk_title("2001: Odissea nello spazio"))

    def test_centrale_post_reale(self):
        html = (Path(__file__).resolve().parent / "fixtures" / "centrale_post.html").read_text(encoding="utf-8")
        rows = scrape.parse_centrale(html, "2026-11-19")
        films = {r["film"] for r in rows}
        self.assertEqual(films, {"IL CANTO DELLA FORESTA", "LA BALLATA DEL RE DELLE API", "LA GRADIVA",
                                 "LA NOSTRA ISOLA È IL MONDO INTERO", "ON OUR OWN"})   # niente "Prevendita", "Condividi", orari
        g = {(r["film"], r["date"], r["time"]): r["tag"] for r in rows}
        self.assertEqual(g[("IL CANTO DELLA FORESTA", "2026-11-21", "11:30")], "ITA")
        self.assertEqual(g[("IL CANTO DELLA FORESTA", "2026-11-21", "16:00")], "ITA")
        self.assertEqual(g[("LA BALLATA DEL RE DELLE API", "2026-11-21", "13:30")], "ITA")
        self.assertEqual(g[("LA BALLATA DEL RE DELLE API", "2026-11-21", "18:00")], "VO")
        self.assertEqual(g[("LA BALLATA DEL RE DELLE API", "2026-11-21", "20:45")], "VO")
        self.assertEqual(g[("LA NOSTRA ISOLA È IL MONDO INTERO", "2026-11-22", "18:30")], "")
        self.assertEqual(g[("ON OUR OWN", "2026-11-22", "21:00")], "VO")
        self.assertEqual(len(rows), 19)
        r = next(r for r in rows if r["film"] == "LA GRADIVA")
        self.assertEqual((r["regia"], r["anno"]), ("Marine Atlan", 2026))


class GeoTest(unittest.TestCase):
    def test_parse_e_riquadro(self):
        import geo
        self.assertEqual(geo.parse_result('[{"lat":"45.0703","lon":"7.6869"}]'), (45.0703, 7.6869))
        self.assertIsNone(geo.parse_result('[{"lat":"41.9","lon":"12.5"}]'))   # Roma: scartata
        self.assertIsNone(geo.parse_result("[]"))
        self.assertIsNone(geo.parse_result("non json"))

    def test_ensure_cerca_solo_i_mancanti_e_rispetta_manual(self):
        import geo
        calls = []

        def f(url):
            calls.append(url)
            return '[{"lat":"45.07","lon":"7.69"}]'
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "c.json"
            p.write_text(json.dumps({"b": {"lat": 45.0, "lon": 7.6, "manual": True}}))
            out = geo.ensure([{"id": "a", "name": "A", "address": "Via X 1"}, {"id": "b", "name": "B", "address": "Via Y 2"}], p, f, sleep=0)
            self.assertEqual(len(calls), 1)
            self.assertEqual(out["b"]["lat"], 45.0)
            self.assertEqual(out["a"]["lat"], 45.07)
            geo.ensure([{"id": "a", "name": "A", "address": "Via X 1"}], p, f, sleep=0)
            self.assertEqual(len(calls), 1)          # gia' in cache


class TitoloUfficialeETmdbTest(unittest.TestCase):
    def test_nota_lingua_non_diventa_titolo(self):
        rows = [{"film": "The Hunger Games: Alba della mietitura", "cinema": "a", "date": "d1"},
                {"film": "The Hunger Games: Alba della mietitura (Film in inglese)", "cinema": "b", "date": "d1"},
                {"film": "Hunger Games - Alba della mietitura - Film in inglese", "cinema": "c", "date": "d2"}]
        scrape.unify_titles(rows)
        self.assertEqual({r["film"] for r in rows}, {"The Hunger Games: Alba della mietitura"})
        self.assertEqual([r.get("tag") for r in rows], [None, "VO", "VO"])

    def test_versione_originale_come_film_a_parte(self):
        for t in ["LOOK BACK - Versione originale", "Look Back (Versione Originale sottotitolata in italiano)",
                  "LOOK BACK V.O.", "Look Back VOST", "Look Back [OV]", "Look Back – In lingua originale"]:
            self.assertEqual(scrape.display_title(t).lower(), "look back", t)
        for t in ["Il Gattopardo originale", "Original Sin", "Vostro onore", "Mio fratello è figlio unico"]:
            self.assertEqual(scrape.display_title(t), t)
        rows = [{"film": "Look Back", "cinema": "nazionale", "date": "d", "time": "18:00"},
                {"film": "LOOK BACK - Versione originale", "cinema": "nazionale", "date": "d", "time": "21:30"}]
        scrape.unify_titles(rows)
        self.assertEqual({r["film"] for r in rows}, {"Look Back"})        # un solo film, anche nello stesso giorno e cinema
        self.assertEqual([r.get("tag") for r in rows], [None, "VO"])      # ma la proiezione delle 21:30 e' in originale

    def test_cctorino_vo_come_film_a_parte_sul_sito_reale(self):
        html = (Path(__file__).parent / "fixtures" / "cctorino_vo.html").read_text(encoding="utf-8", errors="replace")
        rows = [r for r in scrape.parse_18tickets(html, "2026-11-23") if r["venue"].startswith("nazionale")]
        scrape.unify_titles(rows)
        lb = [r for r in rows if r["film"].upper() == "LOOK BACK"]
        self.assertEqual({r["film"] for r in rows if "LOOK BACK" in r["film"].upper()}, {"LOOK BACK"})
        vo = [r for r in lb if r["tag"] == "VO"]
        self.assertEqual([(r["date"], r["time"], r["room"]) for r in vo],
                         [("2026-11-23", "21:30", "4"), ("2026-11-24", "21:30", "4"), ("2026-11-25", "21:30", "4")])
        doppiato = [r for r in lb if r["tag"] != "VO"]
        self.assertEqual(len(doppiato), 6)
        self.assertTrue(all(r["time"] in ("17:30", "19:30") for r in doppiato))

    def test_cctorino_sala_con_nome_proprio_resta_visibile(self):
        html = (Path(__file__).parent / "fixtures" / "cctorino_vo.html").read_text(encoding="utf-8", errors="replace")
        rows = [r for r in scrape.parse_18tickets(html, "2026-11-23") if r["venue"].startswith("eliseo")]
        self.assertTrue(any(r["tag"] == "Blu" for r in rows))

    def test_film_in_inglese_da_solo_e_scarto(self):
        self.assertTrue(scrape.is_junk_title("Film in inglese"))
        self.assertFalse(scrape.is_junk_title("In the mood for love"))

    def test_tmdb_solo_titolo_originale_ma_regista_conferma(self):
        import films
        c = {"id": 1, "sim": 0.6, "year": 2026, "popularity": 50, "title": "The Hunger Games: Sunrise on the Reaping",
             "poster_path": "/p.jpg", "runtime": 140, "directors": ["Francis Lawrence"], "overview": None,
             "genres": [], "cast": [], "original_title": "The Hunger Games: Sunrise on the Reaping",
             "release_date": "2026-11-20"}
        w, t, note = films.decide("Alba della mietitura", "Francis Lawrence", 2026, None, [c], __import__("datetime").date(2026, 11, 19))
        self.assertEqual(t["poster_path"], "/p.jpg")
        self.assertIsNone(t["overview"])               # senza trama italiana si tengono comunque locandina e info
        self.assertEqual(t["title"], "The Hunger Games: Sunrise on the Reaping")

    def test_cognomi_con_accenti_e_alfabeti_non_latini(self):
        import films
        m = films.surname_match
        self.assertTrue(m("Alejandro González Iñárritu", ["Alejandro G. Iñárritu"]))
        self.assertTrue(m("Deniz Gamze Ergüven", ["Deniz Gamze Ergüven"]))
        self.assertIsNone(m("Na Hong-jin", ["나홍진"]))          # non confrontabile: non e' un "diverso"
        self.assertIsNone(m("Makoto Shinkai", ["新海誠"]))
        self.assertFalse(m("Mario Rossi", ["Luca Bianchi"]))

    def test_film_vecchio_senza_riscontri_ma_wikipedia_conferma(self):
        import films, datetime
        c = {"id": 3, "sim": 1.0, "year": 1999, "popularity": 5, "title": "Topsy-Turvy", "poster_path": "/t.jpg",
             "runtime": 160, "directors": ["Mike Leigh"], "overview": None, "genres": [], "cast": [],
             "original_title": "Topsy-Turvy", "release_date": "1999-12-17"}
        wiki = {"url": "https://it.wikipedia.org/wiki/Topsy-Turvy", "poster": None, "director": None, "year": None, "extract": "film"}
        _, t, _ = films.decide("Topsy-Turvy", None, None, wiki, [c], datetime.date(2026, 11, 19))
        self.assertEqual(t["id"], 3)
        _, t, _ = films.decide("Topsy-Turvy", None, None, None, [c], datetime.date(2026, 11, 19))
        self.assertIsNone(t)                                    # senza Wikipedia resta prudente

    def test_tmdb_titolo_diverso_senza_conferma_e_scartato_con_motivo(self):
        import films
        c = {"id": 2, "sim": 0.3, "year": 2026, "popularity": 5, "title": "Altro", "poster_path": None, "runtime": None,
             "directors": ["Tizio Caio"], "overview": None, "genres": [], "cast": [], "original_title": "Altro",
             "release_date": "2026-11-20"}
        w, t, note = films.decide("Mio film", None, None, None, [c], __import__("datetime").date(2026, 11, 19))
        self.assertIsNone(t)
        self.assertIn("titolo diverso", note)



class FestivalTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import festival
        cls.f = festival
        xml = (Path(__file__).parent / "fixtures" / "tff_bbox.xml").read_text(encoding="utf-8")
        cls.rows = festival.parse_program(xml, 2026)

    @staticmethod
    def same(a, b):
        ka, kb = scrape.compare_key(a), scrape.compare_key(b)
        return scrape._same_film(ka, kb) or scrape._subtitle_of(ka, kb)

    def test_pdf_reale_giorni_e_sale(self):
        days = sorted({r["date"] for r in self.rows})
        self.assertEqual(days[0], "2026-11-25")
        self.assertEqual(days[-1], "2026-12-02")
        self.assertEqual(len(days), 8)
        self.assertGreaterEqual(len(self.rows), 230)
        self.assertEqual({(r["cinema"], r["room"]) for r in self.rows},
                         {(c, str(n)) for c in ("massimo", "romano") for n in (1, 2, 3)})
        self.assertTrue(all(r["fest"] == "TFF" and r["time"][2] == ":" for r in self.rows))

    def test_pdf_reale_dettagli(self):
        krux = [r for r in self.rows if r["film"] == "KRUX"]
        self.assertEqual((krux[0]["date"], krux[0]["time"], krux[0]["cinema"], krux[0]["room"]),
                         ("2026-11-25", "15:00", "massimo", "1"))
        self.assertEqual((krux[0]["regia"], krux[0]["anno"], krux[0]["sez"]), ("Tony Vahl", 2026, "Concorso Lungometraggi"))
        misfits = [r for r in self.rows if r["film"] == "THE MISFITS"]
        self.assertTrue(all(r.get("regia") and "Huston" in r["regia"] for r in misfits))   # anche le repliche senza scheda
        self.assertTrue(any(r.get("alt") == "Gli spostati" for r in misfits))
        corti = [r for r in self.rows if r["film"].startswith("CORTOMETRAGGI - PROGRAMMA")]
        self.assertTrue(corti and all(r.get("nofilm") for r in corti))
        self.assertTrue(all("Programma" not in r["film"] or r["film"].startswith("CORTO") for r in self.rows))

    def test_nessun_doppione_se_il_cinema_pubblica_lo_stesso_film(self):
        fest = [r for r in self.rows if r["film"] == "KRUX" and r["date"] == "2026-11-25"]
        cinema = [{"cinema": "massimo", "film": "Krux", "date": "2026-11-25", "time": "15:05", "tag": ""},
                  {"cinema": "massimo", "film": "Altro film", "date": "2026-11-25", "time": "21:00", "tag": ""}]
        out, merged = self.f.merge(cinema, fest, "2026-11-25", self.same)
        self.assertEqual(merged, 1)
        self.assertEqual(len(out), 2)
        self.assertEqual(out[0]["fest"], "TFF")
        self.assertEqual(out[0]["film"], "Krux")                 # resta la riga del cinema
        self.assertNotIn("fest", out[1])

    def test_titolo_italiano_del_cinema_riconosciuto(self):
        fest = [r for r in self.rows if r["film"] == "THE MISFITS" and r["date"] == "2026-11-25"]
        cinema = [{"cinema": "massimo", "film": "Gli spostati", "date": "2026-11-25", "time": "11:30", "tag": ""}]
        out, merged = self.f.merge(cinema, fest, "2026-11-25", self.same)
        self.assertEqual((merged, len(out)), (1, 1))

    def test_proiezione_nuova_viene_aggiunta_e_passate_ignorate(self):
        fest = [r for r in self.rows if r["date"] in ("2026-11-25", "2026-11-26") and r["cinema"] == "romano"]
        out, merged = self.f.merge([], fest, "2026-11-26", self.same)
        self.assertEqual(merged, 0)
        self.assertTrue(out and all(r["date"] >= "2026-11-26" for r in out))
        self.assertTrue(all(r["fest"] == "TFF" and "alt" not in r for r in out))

    def test_modifiche_manuali(self):
        rows = [dict(r) for r in self.rows]
        n = len(rows)
        txt = """# commento
annulla 25/11 15:00 Massimo 1
sposta 25/11 17.45 Massimo 1 -> 18.15
sposta 25/11 19.15 Massimo 1 -> 26/11 20.00 Romano 3
aggiungi 28/11 23.30 Massimo 3 | FILM SORPRESA | Mario Rossi | ospite in sala
annulla 25/11 03.00 Massimo 1
sposta 25/11 11:00 Pluto 9 -> 12.00
"""
        out, done, bad = self.f.apply_mods(rows, txt, 2026)
        self.assertEqual(len(done), 4)
        self.assertEqual(len(bad), 2)
        self.assertEqual(len(out), n - 1 + 1)
        self.assertFalse(any(r["film"] == "KRUX" and r["date"] == "2026-11-25" for r in out))
        prop = next(r for r in out if r["film"].startswith("PROPELLER") and r["date"] == "2026-11-25")
        self.assertEqual(prop["time"], "18:15")
        fragole = next(r for r in out if r["film"] == "LA NOTTE DELLE FRAGOLE" and r["time"] == "20:00")
        self.assertEqual((fragole["date"], fragole["time"], fragole["cinema"], fragole["room"]),
                         ("2026-11-26", "20:00", "romano", "3"))
        new = next(r for r in out if r["film"] == "FILM SORPRESA")
        self.assertEqual((new["regia"], new["fest"], new["nota"]), ("Mario Rossi", "TFF", "ospite in sala"))

    def test_registro_variazioni(self):
        prev = [dict(r) for r in self.rows]
        cur = [dict(r) for r in self.rows]
        cur = [r for r in cur if not (r["film"] == "KRUX" and r["date"] == "2026-11-25")]
        spost = next(r for r in cur if r["film"].startswith("PROPELLER") and r["date"] == "2026-11-25")
        spost["time"] = "18:00"
        notes = self.f.diff(prev, cur, "2026-11-25")
        self.assertTrue(any(n.startswith("TOLTA") and "KRUX" in n for n in notes))
        self.assertTrue(any(n.startswith("SPOSTATA") and "PROPELLER" in n and "18:00" in n for n in notes))
        self.assertEqual(len(notes), 2)

    def test_run_integra_il_festival_senza_pdf_con_lo_snapshot(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            base = Path(d)
            snap = [r for r in self.rows if r["date"] == "2026-11-26" and r["cinema"] == "romano"]
            (base / "tff.json").write_text(json.dumps({"rows": snap}), encoding="utf-8")
            res = scrape.apply_festival([{"cinema": "ideal", "film": "X film", "date": "2026-11-26", "time": "20:00", "tag": ""}],
                                        base, "2026-11-26")
            fest = [r for r in res["rows"] if r.get("fest")]
            self.assertEqual(len(fest), len(snap))
            self.assertEqual(len(res["rows"]), len(snap) + 1)
            self.assertTrue((base / "tff_report.txt").exists())



class TffSchedeTest(unittest.TestCase):
    XML = """<pdf2xml><page number="20" position="absolute" top="0" left="0" height="892" width="1258">
<fontspec id="3" size="14" family="X-Light" color="#000000"/>
<fontspec id="5" size="11" family="X-Light" color="#000000"/>
<fontspec id="11" size="21" family="X-Black" color="#00599d"/>
<image top="126" left="222" width="323" height="181" src="p-20_2.jpg"/>
<image top="126" left="713" width="323" height="182" src="p-20_1.jpg"/>
<text top="125" left="53" width="88" height="23" font="11"><b>Car la lune</b></text>
<text top="125" left="1056" width="79" height="23" font="11"><b>Dream of </b></text>
<text top="146" left="1056" width="144" height="23" font="11"><b>Another Summer </b></text>
<text top="326" left="224" width="322" height="15" font="3">Girato presso l’Istituto, un film </text>
<text top="344" left="224" width="323" height="15" font="3">osservativo e l’e-</text>
<text top="362" left="224" width="112" height="15" font="3">sperienza di chi non vede. </text>
<text top="326" left="714" width="307" height="15" font="3">Il crollo di una donna a Beirut </text>
<text top="326" left="53" width="83" height="15" font="5">Bio del regista di sinistra</text>
<text top="326" left="1056" width="84" height="15" font="5">Bio del regista di destra</text>
</page></pdf2xml>"""

    def test_layout_a_due_colonne(self):
        import tff_schede
        res = {f["titolo"]: f for f in tff_schede.parse_catalog(self.XML)}
        self.assertEqual(set(res), {"Car la lune", "Dream of Another Summer"})
        self.assertEqual(res["Car la lune"]["sinossi"], "Girato presso l’Istituto, un film osservativo e l’esperienza di chi non vede.")
        self.assertEqual(res["Car la lune"]["src"], "p-20_2.jpg")          # l'immagine nella stessa fascia, non quella di fianco
        self.assertEqual(res["Dream of Another Summer"]["sinossi"], "Il crollo di una donna a Beirut")
        self.assertEqual(res["Dream of Another Summer"]["src"], "p-20_1.jpg")

    def test_catalogo_reale(self):
        import shutil, tempfile, tff_schede, films
        pdf = Path(__file__).parent.parent / "data" / "tff" / "programma.pdf"
        if not pdf.exists() or not shutil.which("pdftohtml"):
            self.skipTest("PDF o pdftohtml non disponibili")
        with tempfile.TemporaryDirectory() as d:
            res = tff_schede.build(pdf, Path(d), films.film_key, log=lambda *_: None)
            self.assertGreaterEqual(len(res) - 1, 100)
            krux = res[films.film_key("KRUX")]
            self.assertTrue(krux["sinossi"].startswith("1945: in un villaggio"))
            self.assertTrue((Path(d) / "img" / "krux.jpg").exists())
            revelli = res[films.film_key("Il primo giorno di vita di Leonardo Revelli, figlio unico")]
            self.assertIn("Leonardo Revelli", revelli["sinossi"])
            # seconda lettura: stesso PDF -> nessun lavoro (si riusa schede.json)
            again = tff_schede.build(pdf, Path(d), films.film_key, log=lambda *_: None)
            self.assertEqual(again["_pdf"], res["_pdf"])



class TitoliConRefusoTmdbTest(unittest.TestCase):
    def _fetch(self, by_query, persons=None):
        def fetch(url):
            from urllib.parse import urlparse, parse_qs
            u = urlparse(url); q = parse_qs(u.query).get("query", [""])[0]
            if "/search/movie" in u.path:
                return json.dumps({"results": by_query.get(q, [])})
            if "/search/person" in u.path:
                return json.dumps({"results": persons or []})
            return json.dumps({"id": 7, "title": "È andata così", "original_title": "È andata così",
                               "release_date": "2026-11-20", "runtime": 100, "poster_path": "/p.jpg", "popularity": 3,
                               "credits": {"crew": [{"job": "Director", "name": "Gianni Zanasi"}], "cast": []}})
        return fetch

    def test_accento_attaccato_alla_parola(self):
        hit = {"id": 7, "title": "È andata così", "original_title": "È andata così"}
        notes = []
        c = films.tmdb_candidates("Èandata così", self._fetch({"È andata così": [hit]}), None, notes, "Gianni Zanasi")
        self.assertEqual(c[0]["title"], "È andata così")
        self.assertGreaterEqual(c[0]["sim"], 0.9)

    def test_ripiego_dal_regista(self):
        persons = [{"known_for_department": "Directing", "known_for": [{"id": 7, "media_type": "movie"}]}]
        c = films.tmdb_candidates("Eandta cosi", self._fetch({}, persons), None, [], "Gianni Zanasi")
        self.assertEqual([x["id"] for x in c], [7])
        self.assertEqual(c[0]["title"], "È andata così")

    def test_similarita_senza_spazi(self):
        self.assertGreaterEqual(films.title_sim("Èandata così", "È andata così"), 0.95)
        self.assertLess(films.title_sim("Look Back", "Lo Hobbit"), 0.6)


class LuxHomeTest(unittest.TestCase):
    def setUp(self):
        self.html = (Path(__file__).parent / "fixtures" / "lux_home.html").read_text(encoding="utf-8")

    def test_film_orari_e_regia(self):
        rows = scrape.parse_movieplanet_any(self.html, "2026-11-27")
        scrape.unify_titles(rows)
        self.assertTrue(any(r.get("tag") == "VO" for r in rows))        # "| FILM IN INGLESE" = versione originale
        self.assertEqual({r["film"] for r in rows}, {"TI PRESENTO I FOTTER", "HUNGER GAMES - L'ALBA SULLA MIETITURA",
                                                      "SCROOGE E GLI SPIRITI DEL NATALE"})
        hg = [r for r in rows if r["film"].startswith("HUNGER")]
        self.assertEqual(hg[0]["regia"], "Francis Lawrence")
        self.assertIn(("2026-11-27", "21:15"), {(r["date"], r["time"]) for r in hg})
        self.assertIn(("2026-11-28", "21:30"), {(r["date"], r["time"]) for r in hg})
        self.assertTrue(all("2026-11-27" <= r["date"] <= "2026-12-02" for r in rows))

    def test_giorni_con_accento_rotto(self):
        rows = scrape.parse_movieplanet_any(self.html, "2026-11-27")
        self.assertTrue(any(r["date"] == "2026-11-30" for r in rows))   # lunedi'

    def test_decode_html_latin1(self):
        self.assertEqual(scrape.decode_html("Venerdì".encode("latin-1")), "Venerdì")
        self.assertEqual(scrape.decode_html("Venerdì".encode("utf-8")), "Venerdì")


class IdealPartiTest(unittest.TestCase):
    def test_parte_nella_nota_resta_nel_titolo(self):
        html = ("<h3>DUNE</h3><p>Regia: Denis Villeneuve</p><p>Durata: 155'</p><p>Venerdì 11/12</p>"
                "<p>SALA 1</p><p>15:00</p><p>PARTE UNO</p><p>18:30</p><p>Parte due</p><p>21:45</p><p>Parte tre</p>")
        rows = scrape.parse_ideal(html, "2026-12-09")
        self.assertEqual(sorted(r["film"] for r in rows), ["DUNE PARTE UNO", "DUNE Parte due", "DUNE Parte tre"])
        self.assertTrue(all(not r.get("tag") for r in rows))
        scrape.unify_titles(rows)
        self.assertEqual(len({r["film"] for r in rows}), 3)


class SagaDuneTest(unittest.TestCase):
    def test_re_release_non_e_nel_titolo(self):
        self.assertEqual(scrape.strip_noise("DUNE PARTE DUE - RE-RELEASE"), "DUNE PARTE DUE")
        self.assertEqual(scrape.strip_noise("ATMOS - DUNE PARTE 2 (RE-RELEASE)"), "DUNE PARTE 2")
        self.assertEqual(scrape.strip_noise("(ANTEPRIMA) ATMOS - DUNE PARTE TRE"), "DUNE PARTE TRE")

    def test_tre_dune_restano_tre_film(self):
        rows = [{"cinema": "ideal", "film": t, "date": "2026-12-11", "time": "21:00"} for t in
                ["DUNE PARTE TRE", "DUNE PARTE DUE - RE-RELEASE", "DUNE [2020] - RE-RELEASE", "DUNE PARTE 2 (RE-RELEASE)"]]
        scrape.unify_titles(rows)
        self.assertEqual(len({r["film"] for r in rows}), 3)
        self.assertTrue(all(r.get("rer") for r in rows[1:]))

    def test_marcatore_di_capitolo(self):
        self.assertEqual((films.part_marker("Dune parte due"), films.part_marker("Dune: Part Two"),
                          films.part_marker("Dune - Parte tre"), films.part_marker("Dune")), (2, 2, 3, None))

    def test_tmdb_non_scambia_i_capitoli(self):
        def cand(i, title, orig, year, sim):
            return {"id": i, "title": title, "original_title": orig, "year": year, "release_date": f"{year}-01-01",
                    "directors": ["Denis Villeneuve"], "sim": sim, "runtime": 150, "poster_path": "/p.jpg",
                    "overview": "", "genres": [], "cast": []}
        cands = [cand(1, "Dune", "Dune", 2021, 0.9), cand(2, "Dune - Parte due", "Dune: Part Two", 2024, 0.95)]
        _, t, _ = films.decide("Dune parte due", "Denis Villeneuve", None, None, cands, dt.date(2026, 12, 10), True, [])
        self.assertEqual(t["id"], 2)
        _, t, _ = films.decide("Dune", "Denis Villeneuve", 2021, None, cands, dt.date(2026, 12, 10), True, [])
        self.assertEqual(t["id"], 1)

if __name__ == "__main__":
    unittest.main()
