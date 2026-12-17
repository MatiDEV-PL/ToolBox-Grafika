'''
Algorytm znajduje punkty leżące w części wspólnej dwóch wypukłych otoczek. W pierwszej kolejności filtruje punkty na podstawie prostokątnego obszaru ograniczającego (bounding box), a następnie dla każdego punktu sprawdza, czy leży on wewnątrz drugiej otoczki, korzystając z metody wachlarza (fan method). Wachlarz to zbiór trójkątów utworzonych przez wierzchołek otoczki i jej krawędzie. U nas w ostatnim kroku otrzymujemy trójkąt z wierchołkiem v0 oraz dwoma sąsiednimi wierzchołkami tworzącymi jedną z krawędzi otoczki. Każdy punkt sprawdzamy w sposób naiwny tylko z krawedzią otoczki z wyznaczonego wachlarza. Dodatkowo, jeśli parametr `dodaj_przeciecia_krawedzi` jest ustawiony na True, algorytm również dodaje punkty przecięcia krawędzi obu otoczek do wyniku.

'''

from __future__ import annotations

from typing import Iterable

from toolbox import (
    EPS,
    Kontener,
    Obiekt,
    PodstawoweKolory,
    Punkt,
    punkt,
    strona_punktu,
    zakret,
)


def _bbox(wierzcholki: list[Punkt]) -> tuple[float, float, float, float]:
    """Zwraca (xMin, xMax, yMin, yMax) dla listy wierzchołków otoczki."""
    xs = [p.x for p in wierzcholki]
    ys = [p.y for p in wierzcholki]
    return min(xs), max(xs), min(ys), max(ys)


def _bbox_czesci_wspolnej(
    bbox_z: tuple[float, float, float, float],
    bbox_c: tuple[float, float, float, float],
) -> tuple[float, float, float, float] | None:
    xmin = max(bbox_z[0], bbox_c[0])
    xmax = min(bbox_z[1], bbox_c[1])
    ymin = max(bbox_z[2], bbox_c[2])
    ymax = min(bbox_z[3], bbox_c[3])
    # Jeśli prostokąt jest pusty (otoczki się nie nakładają), zwracamy None.
    if xmin > xmax + EPS or ymin > ymax + EPS:
        return None
    return xmin, xmax, ymin, ymax


def _w_prostokacie(
    p: Punkt,
    bbox: tuple[float, float, float, float],
) -> bool:
    """Sprawdza, czy punkt leży wewnątrz lub na brzegu prostokąta."""
    xmin, xmax, ymin, ymax = bbox
    return xmin - EPS <= p.x <= xmax + EPS and ymin - EPS <= p.y <= ymax + EPS


def _krawedzie(otoczka: list[Punkt]) -> list[Obiekt]:
    """Zwraca listę krawędzi otoczki jako Obiektów."""
    n = len(otoczka)
    return [Obiekt(otoczka[i], otoczka[(i + 1) % n]) for i in range(n)]


def _punkt_w_otoczce_po_wachlarzu(p: Punkt, wierzcholki: list[Punkt]) -> bool:
    """Szuka krawędzi otoczki w wachlarzu od wierzchołka o indeksie 0.

    Otoczka musi mieć wierzchołki uporządkowane zgodnie z ruchem wskazówek
    zegara. Po znalezieniu trójkąta wachlarza sprawdzana jest tylko jego
    krawędź leżąca na brzegu otoczki.
    """
    k = len(wierzcholki)
    if k == 0:
        return False
    if k == 1:
        return Obiekt(wierzcholki[0], p).dlugosc() <= EPS
    if k == 2:
        return _na_odcinku_eps(wierzcholki[0], wierzcholki[1], p)

    v0 = wierzcholki[0]

    # Promienie skrajne wyznaczają zakres kątowy wachlarza. Sprawdza czy punkt p w ogole ma szansę należeć do otoczki
    strona_pierwszego = zakret(v0, wierzcholki[1], p)
    strona_ostatniego = zakret(v0, wierzcholki[-1], p)
    if strona_pierwszego == 0:
        return _na_odcinku_eps(v0, wierzcholki[1], p)
    if strona_ostatniego == 0:
        return _na_odcinku_eps(v0, wierzcholki[-1], p)
    if strona_pierwszego > 0:
        return False
    if strona_ostatniego < 0:
        return False

    indeks = k // 2
    # Szukamy krawędzi otoczki, której punkt p leży po lewej stronie.
    strona = zakret(v0, wierzcholki[indeks], p)

    while True:
        if strona == 0:
            if indeks == k - 1:
                return _na_odcinku_eps(v0, wierzcholki[indeks], p)
            return zakret(wierzcholki[indeks], wierzcholki[indeks + 1], p) <= 0

        # Jeśli strona jest dodatnia, to punkt p leży po prawej stronie krawędzi v0-wierzcholki[indeks].
        # W takim przypadku szukamy krawędzi w kierunku przeciwnym do ruchu wskazówek zegara (indeks - 1). Jeśli strona jest ujemna, szukamy w kierunku zgodnym z ruchem wskazówek zegara (indeks + 1).
        nastepny = indeks - 1 if strona > 0 else indeks + 1
        if nastepny < 1 or nastepny >= k:
            return False

        nastepna_strona = zakret(v0, wierzcholki[nastepny], p)
        if nastepna_strona == 0:
            if nastepny == k - 1:
                return _na_odcinku_eps(v0, wierzcholki[nastepny], p)
            return zakret(
                wierzcholki[nastepny],
                wierzcholki[nastepny + 1],
                p,
            ) <= 0

        # jeżeli punkt p leży po jednej stronie obu krawędzi, to kontynuujemy szukanie w tym samym kierunku, jeżeli po różnych stronach, to punkt p leży w trójkącie wachlarza wyznaczonym przez te dwie krawędzie
        if strona != nastepna_strona:
            indeks_krawedzi = min(indeks, nastepny)
            # Sprawdzamy, czy punkt p leży po lewej stronie krawędzi otoczki wyznaczonej przez wierzchołki indeks_krawedzi i indeks_krawedzi + 1. Czyli czy sprawdzamy naiwnie czy jest w trójkącie wachlarza. Jeżeli tak, to punkt p leży w otoczce, w przeciwnym razie nie.
            return zakret(
                wierzcholki[indeks_krawedzi],
                wierzcholki[indeks_krawedzi + 1],
                p,
            ) <= 0

        indeks = nastepny
        strona = nastepna_strona


def _na_odcinku_eps(a: Punkt, b: Punkt, p: Punkt) -> bool:
    return (
        zakret(a, b, p) == 0
        and min(a.x, b.x) - EPS <= p.x <= max(a.x, b.x) + EPS
        and min(a.y, b.y) - EPS <= p.y <= max(a.y, b.y) + EPS
    )


def _unikalne(punkty: Iterable[Punkt]) -> list[Punkt]:
    wynik: list[Punkt] = []
    for p in punkty:
        if p.jest_specjalny:
            continue
        if all(Obiekt(q, p).dlugosc() > EPS for q in wynik):
            wynik.append(p)
    return wynik


def znajdz_punkty_w_czesci_wspolnej(
    zielone: Kontener,
    otoczka_zielona: Kontener,
    czerwone: Kontener,
    otoczka_czerwona: Kontener,
    dodaj_przeciecia_krawedzi: bool = False,
    kolor_wyniku: int = int(PodstawoweKolory.NONE),
) -> Kontener:
    """Filtr bounding-box, potem dojście wachlarzem do jednej krawędzi."""
    # zbior punktów w części wspólnej otoczek, które nie są specjalne i nie leżą na tej samej pozycji co inny punkt w wyniku
    wynik = Kontener()

    # Funkcja pomocnicza dodaje punkt do wyniku tylko wtedy, gdy nie jest specjalny i nie leży na tej samej pozycji co inny punkt w wyniku.
    def dodaj_unikalny(p: Punkt) -> None:
        if p.jest_specjalny:
            return
        if any(Obiekt(q, p).dlugosc() <= EPS for q in wynik.punkty()):
            return
        wynik.dodaj(punkt(p.x, p.y, kolor_wyniku))

    # Wydzielamy unikalne wierzchołki obu otoczek, aby uniknąć powtarzania punktów w wyniku.
    # w_z wierzchołki otoczki zielonej, w_c wierzchołki otoczki czerwonej
    w_z = _unikalne(otoczka_zielona.punkty())
    w_c = _unikalne(otoczka_czerwona.punkty())
    if not w_z or not w_c:
        return wynik

    # Wyznaczamy prostokąt ograniczający część wspólną obu otoczek. Jeśli nie ma części wspólnej, zwracamy pusty wynik.
    bbox_z = _bbox(w_z)
    bbox_c = _bbox(w_c)
    bbox_wspolna = _bbox_czesci_wspolnej(bbox_z, bbox_c)
    if bbox_wspolna is None:
        return wynik

    # Sprawdzamy każdy punkt zielony i czerwony, czy leży w prostokącie ograniczającym część wspólną obu otoczek. Jeśli tak, sprawdzamy, czy leży w otoczce drugiego koloru, korzystając z metody wachlarza. Jeśli tak, dodajemy go do wyniku.
    for p in zielone.punkty():
        if not _w_prostokacie(p, bbox_wspolna):
            continue
        # Sprawdzamy, czy punkt p (zielony) leży w otoczce czerwonej, korzystając z metody wachlarza. Jeśli tak, dodajemy go do wyniku.
        if _punkt_w_otoczce_po_wachlarzu(p, w_c):
            dodaj_unikalny(p)

    for p in czerwone.punkty():
        if not _w_prostokacie(p, bbox_wspolna):
            continue
        if _punkt_w_otoczce_po_wachlarzu(p, w_z):
            dodaj_unikalny(p)

    if dodaj_przeciecia_krawedzi:
        from toolbox import czesc_wspolna, punkt_przeciecia

        krawedzie_z = _krawedzie(w_z)
        krawedzie_c = _krawedzie(w_c)
        for kz in krawedzie_z:
            for kc in krawedzie_c:
                pt = punkt_przeciecia(kz, kc)
                if pt.jest_nan:
                    continue
                if pt.jest_nieskonczony:
                    wspolna = czesc_wspolna(kz, kc)
                    if wspolna is not None:
                        dodaj_unikalny(wspolna[0])
                        dodaj_unikalny(wspolna[1])
                else:
                    dodaj_unikalny(pt)

    return wynik


def punkty_w_przekroju(punkty_a: Iterable[Punkt], punkty_b: Iterable[Punkt]) -> Kontener:
    """Wygodny wariant dla danych prostych, bez osobnego budowania otoczki."""
    from otoczka import otoczka_graham

    zielone = Kontener(punkt(p.x, p.y, int(PodstawoweKolory.GREEN))
                       for p in punkty_a)
    czerwone = Kontener(punkt(p.x, p.y, int(PodstawoweKolory.RED))
                        for p in punkty_b)
    w_z = Kontener(punkt(p.x, p.y, int(PodstawoweKolory.GREEN))
                   for p in otoczka_graham(zielone.punkty()))
    w_c = Kontener(punkt(p.x, p.y, int(PodstawoweKolory.RED))
                   for p in otoczka_graham(czerwone.punkty()))
    return znajdz_punkty_w_czesci_wspolnej(zielone, w_z, czerwone, w_c)