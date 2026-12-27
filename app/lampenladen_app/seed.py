"""Fictitious seed data. Every name, address and password is made up."""

# Published demo logins, deliberately weak and useless anywhere else.
USERS = [
    # email, password, name, address, is_admin
    ("admin@lampenladen.example", "demo-admin-not-real", "Demo Admin", "Musterweg 1, 00000 Musterstadt", 1),
    ("anna@example.com", "sonnenschein1", "Anna Beispiel", "Lichtgasse 5, 00000 Musterstadt", 0),
    ("ben@example.com", "fussball2024", "Ben Muster", "Schattenweg 12, 00000 Musterstadt", 0),
    ("clara@example.org", "lampe-lampe-9", "Clara Probe", "Dimmerstrasse 3, 00000 Beispielhausen", 0),
    ("david@example.org", "demo-David-77", "David Test", "Am Schalter 8, 00000 Beispielhausen", 0),
]

PRODUCTS = [
    # shape, colour, price in cents, category, name en, name de, description en, description de
    ("pendant", "#d9583b", 12900, "ceiling", "Ember pendant", "Pendelleuchte Glut",
     "Powder-coated steel shade that throws a tight, warm circle. Made for dining tables.",
     "Pulverbeschichteter Stahlschirm mit engem, warmem Lichtkegel. Für den Esstisch gemacht."),
    ("globe", "#f1ead8", 8900, "table", "Full moon", "Vollmond",
     "Opal glass globe on an oak ring. Dims down to a night light.",
     "Opalglaskugel auf einem Eichenring. Dimmbar bis zum Nachtlicht."),
    ("floor", "#2f6f73", 21900, "floor", "Long evening", "Langer Abend",
     "Floor lamp with a linen shade, 160 cm tall. Stands well next to an armchair.",
     "Stehleuchte mit Leinenschirm, 160 cm hoch. Steht gut neben einem Sessel."),
    ("desk", "#e0a526", 9900, "desk", "Night shift", "Nachtschicht",
     "Jointed desk lamp with a heavy foot. Stays where you put it.",
     "Gelenkleuchte mit schwerem Fuß. Bleibt, wo man sie hinstellt."),
    ("string", "#ffc64d", 3900, "outdoor", "Garden party", "Gartenfest",
     "Ten warm bulbs on eight metres of cable, splash-proof.",
     "Zehn warme Birnen an acht Metern Kabel, spritzwassergeschützt."),
    ("table", "#8a5a83", 6900, "table", "Plum", "Pflaume",
     "Small bedside lamp with a pleated shade and a brass pull switch.",
     "Kleine Nachttischleuchte mit Plisseeschirm und Zugschalter aus Messing."),
    ("pendant", "#3d5a80", 14900, "ceiling", "Harbour", "Hafen",
     "Wide enamel shade modelled on old dock lamps.",
     "Breiter Emailleschirm nach dem Vorbild alter Docklampen."),
    ("desk", "#6b8f71", 11900, "desk", "Reading room", "Lesesaal",
     "Adjustable arm and a shade in library green. Glare-free.",
     "Verstellbarer Arm und ein Schirm in Bibliotheksgrün. Blendfrei."),
    ("floor", "#c8553d", 18900, "floor", "Corner light", "Eckenlicht",
     "Slim floor lamp that fits into the narrowest corner.",
     "Schmale Stehleuchte, die in die engste Ecke passt."),
    ("globe", "#f4c8a0", 5900, "outdoor", "Terrace globe", "Terrassenkugel",
     "Weatherproof globe with a ground spike. Runs for 20 hours on one charge.",
     "Wetterfeste Kugel mit Erdspieß. Leuchtet 20 Stunden mit einer Ladung."),
    ("table", "#2b4a4f", 7900, "table", "Blue hour", "Blaue Stunde",
     "Ceramic base, cotton shade. Glazed by hand, so no two are the same.",
     "Keramikfuß, Baumwollschirm. Von Hand glasiert, jede ein Unikat."),
    ("string", "#ff9d5c", 4900, "outdoor", "Lantern line", "Laternenkette",
     "Twelve paper-look lanterns made of recycled fabric.",
     "Zwölf Laternen in Papieroptik aus recyceltem Gewebe."),
]

DISCOUNT_CODES = [
    # code, percent
    ("WELCOME-DEMO", 10),
    ("LAMP-2718", 20),
    ("LAMP-4096", 30),
    ("LAMP-7351", 50),
]

ORDERS = [
    # user email, created_at, [(product number, quantity)]
    ("anna@example.com", "2026-11-14T18:22:00Z", [(1, 1), (6, 2)]),
    ("ben@example.com", "2026-11-20T09:05:00Z", [(4, 1)]),
    ("clara@example.org", "2026-12-01T20:41:00Z", [(3, 1), (5, 3)]),
    ("david@example.org", "2026-12-08T12:13:00Z", [(11, 1)]),
    ("anna@example.com", "2026-12-15T07:58:00Z", [(2, 1)]),
]
