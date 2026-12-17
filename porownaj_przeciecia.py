"""Porównanie trzech algorytmów wyznaczania części wspólnej otoczek.

Uruchomienie:
    python porownaj_przeciecia.py

Dane są losowane deterministycznie, zapisywane do pliku tekstowego
dane/przeciecia/otoczki.txt i odczytywane przez WczytajDane.
"""
from __future__ import annotations

import random
import statistics
import math
from pathlib import Path
from time import perf_counter

from toolbox import (
    Dane,
    Kontener,
    PodstawoweKolory,
    Punkt,
    Wielokat,
    WczytajDane,
    ZapiszDane,
    punkt,
)

from Algorytm_naiwny_1 import (
    znajdz_punkty_w_czesci_wspolnej as przecięcie_naiwne,
)
from Alg_bbox_1 import (
    znajdz_punkty_w_czesci_wspolnej as przecięcie_bbox,
)
from convex_intersection2 import (
    znajdz_punkty_w_czesci_wspolnej as przecięcie_wachlarz,
)
from otoczka import otoczka_graham


PLIK_DANYCH = Path("dane") / "przeciecia" / "otoczki.txt"
FOLDER_WYNIKOW = Path("wyniki") / "przeciecia"


def generuj_dane() -> tuple[list[Punkt], list[Punkt]]:
    """Tworzy przypadek, w którym BBOX odrzuca wiele kosztownych kandydatów."""
    rng = random.Random(20261217)
    liczba_wierzcholkow = 120

    czerwone = [
        punkt(
            round(100.0 * math.cos(2 * math.pi * i / liczba_wierzcholkow), 3),
            round(100.0 * math.sin(2 * math.pi * i / liczba_wierzcholkow), 3),
            int(PodstawoweKolory.RED),
        )
        for i in range(liczba_wierzcholkow)
    ]
    czerwone_otoczka = otoczka_graham(czerwone)

    # Punkty ulotne leżą tuż na zewnątrz ostatniej krawędzi otoczki czerwonej.
    # Bez BBOX naiwny test przechodzi prawie całą otoczkę, zanim je odrzuci.
    a, b = czerwone_otoczka[-1], czerwone_otoczka[0]
    dx, dy = b.x - a.x, b.y - a.y
    dlugosc = math.hypot(dx, dy)
    normalna_x, normalna_y = -dy / dlugosc, dx / dlugosc
    zielone = []
    for _ in range(1500):
        t = rng.uniform(0.48, 0.52)
        odsuniecie = rng.uniform(0.10, 0.12)
        zielone.append(punkt(
            round(a.x + t * dx + odsuniecie * normalna_x, 3),
            round(a.y + t * dy + odsuniecie * normalna_y, 3),
            int(PodstawoweKolory.GREEN),
        ))

    # Większa zielona otoczka zawiera czerwoną i wszystkie punkty ulotne.
    zielone.extend(
        punkt(
            round(250.0 * math.cos(2 * math.pi * i / liczba_wierzcholkow), 3),
            round(250.0 * math.sin(2 * math.pi * i / liczba_wierzcholkow), 3),
            int(PodstawoweKolory.GREEN),
        )
        for i in range(liczba_wierzcholkow)
    )
    return zielone, czerwone


def zapisz_dane(zielone: list[Punkt], czerwone: list[Punkt]) -> None:
    dane = Dane(info=[
        "Zestaw tendencyjny: punkty zielone poza wspolnym BBOX przy ostatniej krawedzi czerwonej otoczki",
        f"Zielone: {len(zielone)} punktow",
        f"Czerwone: {len(czerwone)} punktow",
    ])
    for p in zielone:
        dane.kontener.dodaj(p)
    for p in czerwone:
        dane.kontener.dodaj(p)
    PLIK_DANYCH.parent.mkdir(parents=True, exist_ok=True)
    ZapiszDane(PLIK_DANYCH, dane)


def wynik_do_kontenera(wynik: object) -> Kontener:
    if isinstance(wynik, Kontener):
        return wynik
    return Kontener(wynik)  # wynik Algorytmu_naiwny_1 to lista


def punktowe_wspolrzedne(wynik: object) -> set[tuple[float, float]]:
    kontener = wynik_do_kontenera(wynik)
    return {p.wspolrzedne for p in kontener.punkty()}


def uruchom():
    zielone, czerwone = generuj_dane()
    zapisz_dane(zielone, czerwone)

    dane = WczytajDane(PLIK_DANYCH)
    zielone = [p for p in dane.kontener.punkty()
               if p.c == int(PodstawoweKolory.GREEN)]
    czerwone = [p for p in dane.kontener.punkty()
                if p.c == int(PodstawoweKolory.RED)]

    start = perf_counter()
    otoczka_z = otoczka_graham(zielone)
    otoczka_c = otoczka_graham(czerwone)
    czas_otoczek_ms = (perf_counter() - start) * 1000

    kontener_z = Kontener(otoczka_z)
    kontener_c = Kontener(otoczka_c)
    kontener_zielone = Kontener(zielone)
    kontener_czerwone = Kontener(czerwone)

    xmin = max(min(p.x for p in otoczka_z), min(p.x for p in otoczka_c))
    xmax = min(max(p.x for p in otoczka_z), max(p.x for p in otoczka_c))
    ymin = max(min(p.y for p in otoczka_z), min(p.y for p in otoczka_c))
    ymax = min(max(p.y for p in otoczka_z), max(p.y for p in otoczka_c))
    zielone_w_bbox = sum(xmin <= p.x <= xmax and ymin <= p.y <= ymax for p in zielone)
    czerwone_w_bbox = sum(xmin <= p.x <= xmax and ymin <= p.y <= ymax for p in czerwone)

    algorytmy = [
        (
            "naiwny",
            lambda: przecięcie_naiwne(
                zielone,
                otoczka_z,
                czerwone,
                otoczka_c,
                False,
                int(PodstawoweKolory.NONE),
            ),
        ),
        (
            "bbox",
            lambda: przecięcie_bbox(
                kontener_zielone,
                kontener_z,
                kontener_czerwone,
                kontener_c,
            ),
        ),
        (
            "bbox_wachlarz",
            lambda: przecięcie_wachlarz(
                kontener_zielone,
                kontener_z,
                kontener_czerwone,
                kontener_c,
            ),
        ),
    ]

    wyniki: dict[str, set[tuple[float, float]]] = {}
    czasy: dict[str, list[float]] = {}

    print(f"Plik danych: {PLIK_DANYCH}")
    print(f"Zielone punkty: {len(zielone)}, czerwone punkty: {len(czerwone)}")
    print(f"Otoczka zielona: {len(otoczka_z)} wierzchołków")
    print(f"Otoczka czerwona: {len(otoczka_c)} wierzchołków")
    print(
        "Punkty po filtrze BBOX: "
        f"zielone {zielone_w_bbox}/{len(zielone)}, "
        f"czerwone {czerwone_w_bbox}/{len(czerwone)}"
    )
    print(f"Czas obu otoczek: {czas_otoczek_ms:.3f} ms")

    for nazwa, wykonaj in algorytmy:
        # Jeden pomiar rozgrzewający usuwa koszty pierwszego importu/procedur.
        wynik = wykonaj()
        czasy[nazwa] = []
        for _ in range(5):
            start = perf_counter()
            wynik = wykonaj()
            czasy[nazwa].append((perf_counter() - start) * 1000)

        wyniki[nazwa] = punktowe_wspolrzedne(wynik)
        print(
            f"{nazwa:12s}: "
            f"{len(wyniki[nazwa]):4d} punktów, "
            f"mediana={statistics.median(czasy[nazwa]):10.3f} ms"
        )

    zestawy = [wyniki[nazwa] for nazwa, _ in algorytmy]
    if all(z == zestawy[0] for z in zestawy[1:]):
        print("OK: wszystkie trzy warianty zwróciły te same punkty")
    else:
        print("UWAGA: wyniki algorytmów różnią się")

    wynik_danych = Dane(info=[
        f"Otoczka zielona: {len(otoczka_z)} wierzchołków",
        f"Otoczka czerwona: {len(otoczka_c)} wierzchołków",
        f"Czas otoczek Graham: {czas_otoczek_ms:.3f} ms",
    ])
    for nazwa, _ in algorytmy:
        wynik_danych.info.append(
            f"{nazwa}: {len(wyniki[nazwa])} punktów, "
            f"mediana {statistics.median(czasy[nazwa]):.3f} ms"
        )
    for p in dane.kontener.punkty():
        wynik_danych.kontener.dodaj(p)

    wynik_danych.wielokaty.append(Wielokat(list(otoczka_z), kolor=int(PodstawoweKolory.GREEN)))
    wynik_danych.wielokaty.append(Wielokat(list(otoczka_c), kolor=int(PodstawoweKolory.RED)))

    FOLDER_WYNIKOW.mkdir(parents=True, exist_ok=True)
    sciezka_wyniku = FOLDER_WYNIKOW / "porownanie.txt"
    ZapiszDane(sciezka_wyniku, wynik_danych)
    print(f"Wynik i otoczki zapisano do: {sciezka_wyniku}")


if __name__ == "__main__":
    uruchom()