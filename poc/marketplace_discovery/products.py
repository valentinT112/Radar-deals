"""Cele 20 de produse de test (6 categorii). MPN/EAN sunt trecute DOAR unde codul e sigur;
nu inventăm coduri. `synonyms` = cum scriu oamenii modelul în anunțuri."""

PRODUCTS = [
    # --- telefoane
    {"id": "s25u-256", "cat": "telefoane", "title": "Samsung Galaxy S25 Ultra 256GB", "mpn": "SM-S938B",
     "synonyms": ["s25 ultra 256", "s25ultra 256gb"]},
    {"id": "ip15-128", "cat": "telefoane", "title": "Apple iPhone 15 128GB", "synonyms": ["iphone 15 128"]},
    {"id": "pixel8-128", "cat": "telefoane", "title": "Google Pixel 8 128GB", "synonyms": ["pixel 8 128"]},
    {"id": "rn13pro-256", "cat": "telefoane", "title": "Xiaomi Redmi Note 13 Pro 256GB",
     "synonyms": ["redmi note 13 pro 256"]},
    # --- laptopuri
    {"id": "mba-m2-256", "cat": "laptopuri", "title": "Apple MacBook Air M2 13 256GB", "mpn": "A2681",
     "synonyms": ["macbook air m2 256"]},
    {"id": "t14-g3", "cat": "laptopuri", "title": "Lenovo ThinkPad T14 Gen 3", "synonyms": ["thinkpad t14 gen 3"]},
    {"id": "mbp14-m1pro", "cat": "laptopuri", "title": "Apple MacBook Pro 14 M1 Pro", "synonyms": ["macbook pro 14 m1 pro"]},
    # --- gaming
    {"id": "ps5-slim-dig", "cat": "gaming", "title": "Sony PlayStation 5 Slim Digital",
     "synonyms": ["ps5 slim digital", "playstation 5 slim digital"]},
    {"id": "switch-oled", "cat": "gaming", "title": "Nintendo Switch OLED", "mpn": "HEG-001",
     "synonyms": ["switch oled"]},
    {"id": "deck-oled-512", "cat": "gaming", "title": "Valve Steam Deck OLED 512GB", "synonyms": ["steam deck oled 512"]},
    # --- scule electrice
    {"id": "dhp484", "cat": "scule", "title": "Makita DHP484", "synonyms": ["makita dhp484"]},
    {"id": "gsr18v55", "cat": "scule", "title": "Bosch GSR 18V-55", "synonyms": ["bosch gsr 18v-55", "gsr 18v 55"]},
    {"id": "dcd796", "cat": "scule", "title": "DeWalt DCD796", "synonyms": ["dewalt dcd796"]},
    {"id": "gbh2-28f", "cat": "scule", "title": "Bosch GBH 2-28 F", "synonyms": ["bosch gbh 2-28"]},
    # --- biciclete
    {"id": "marlin7", "cat": "biciclete", "title": "Trek Marlin 7", "synonyms": ["trek marlin 7"]},
    {"id": "rockhopper", "cat": "biciclete", "title": "Specialized Rockhopper", "synonyms": ["specialized rockhopper"]},
    {"id": "cube-aim", "cat": "biciclete", "title": "Cube Aim", "synonyms": ["bicicleta cube aim"]},
    # --- electrocasnice mici
    {"id": "dyson-v15", "cat": "electrocasnice", "title": "Dyson V15 Detect", "synonyms": ["dyson v15 detect"]},
    {"id": "airfryer-xxl", "cat": "electrocasnice", "title": "Philips Airfryer XXL HD9650", "mpn": "HD9650",
     "synonyms": ["airfryer xxl hd9650"]},
    {"id": "magnifica-s", "cat": "electrocasnice", "title": "DeLonghi Magnifica S ECAM22.110",
     "synonyms": ["delonghi magnifica s", "ecam 22.110"]},
]
