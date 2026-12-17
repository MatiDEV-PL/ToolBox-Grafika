from __future__ import annotations

from functools import cmp_to_key
import sys
from pathlib import Path
from typing import Iterable

_KATALOG_NADRZEDNY = Path(__file__).resolve().parent.parent
if str(_KATALOG_NADRZEDNY) not in sys.path:
    sys.path.insert(0, str(_KATALOG_NADRZEDNY))

from toolbox.geometria import EPS, Obiekt, zakret
from toolbox.kolory import PodstawoweKolory
from toolbox.kontener import Kontener
from toolbox.pliki import czesc_wspolna, punkt_przeciecia, strona_punktu
from toolbox.punkty import Punkt, punkt


def _kolor_obiektu(obiekt: Punkt | Obiekt) -> int | None:
    return getattr(obiekt, "kolor", getattr(obiekt, "c", None))


def _unikalne_punkty(punkty: Iterable[Punkt]) -> list[Punkt]:
    """Usuwa punkty specjalne i duplikaty (z dokładnością do EPS)."""
    wynik: list[Punkt] = []
    for p in punkty:
        if p.jest_specjalny:
            continue
        if all(Obiekt(q, p).dlugosc() > EPS for q in wynik):
            wynik.append(p)
    return wynik


def _wspolliniowe(punkty: list[Punkt]) -> bool:
    """Sprawdza, czy wszystkie punkty leżą na jednej prostej."""
    if len(punkty) <= 2:
        return True
    a, b = punkty[0], punkty[1]
    return all(abs(zakret(a, b, r)) <= EPS for r in punkty[2:])


def wyznacz_otoczke_wypukla(
    dane: Kontener | Iterable[Punkt],
    kolor_wierzcholkow: int | None = None,
) -> Kontener:
    """Wyznacza otoczkę wypukłą (algorytm Grahama) i zwraca ją w Kontenerze."""
    zrodlo = dane.punkty() if isinstance(dane, Kontener) else dane
    p_all = _unikalne_punkty(zrodlo)

    otoczka_kontener = Kontener()
    if not p_all:
        return otoczka_kontener

    if len(p_all) == 1:
        p0 = p_all[0]
        kol = kolor_wierzcholkow if kolor_wierzcholkow is not None else _kolor_obiektu(p0)
        otoczka_kontener.dodaj(punkt(p0.x, p0.y, kol))
        return otoczka_kontener

    if len(p_all) == 2 or _wspolliniowe(p_all):
        posortowane = sorted(p_all, key=lambda p: (p.x, p.y))
        skrajne = [posortowane[0], posortowane[-1]]
        for p in skrajne:
            kol = kolor_wierzcholkow if kolor_wierzcholkow is not None else _kolor_obiektu(p)
            otoczka_kontener.dodaj(punkt(p.x, p.y, kol))
        return otoczka_kontener

    start = min(p_all, key=lambda p: (p.y, p.x))
    reszta = [p for p in p_all if p is not start]

    def porownaj_katowo(p: Punkt, q: Punkt) -> int:
        z = zakret(start, p, q)
        if abs(z) <= EPS:
            dp = (p.x - start.x) ** 2 + (p.y - start.y) ** 2
            dq = (q.x - start.x) ** 2 + (q.y - start.y) ** 2
            if dp < dq - EPS:
                return -1
            if dp > dq + EPS:
                return 1
            return 0
        return -1 if z > 0 else 1

    reszta.sort(key=cmp_to_key(porownaj_katowo))

    stos: list[Punkt] = [start]
    for p in reszta:
        while len(stos) >= 2 and zakret(stos[-2], stos[-1], p) <= EPS:
            stos.pop()
        stos.append(p)

    for p in stos:
        kol = kolor_wierzcholkow if kolor_wierzcholkow is not None else _kolor_obiektu(p)
        otoczka_kontener.dodaj(punkt(p.x, p.y, kol))

    return otoczka_kontener


# ---------------------------------------------------------------------------
# Pomocnicze: bounding box (taki sam jak w Alg_bbox_1)
# ---------------------------------------------------------------------------

def _bbox(wierzcholki: list[Punkt]) -> tuple[float, float, float, float]:
    xs = [p.x for p in wierzcholki]
    ys = [p.y for p in wierzcholki]
    return min(xs), max(xs), min(ys), max(ys)


def _bbox_czesc_wspolna(
    bbox_z: tuple[float, float, float, float],
    bbox_c: tuple[float, float, float, float],
) -> tuple[float, float, float, float] | None:
    xMin = max(bbox_z[0], bbox_c[0])
    xMax = min(bbox_z[1], bbox_c[1])
    yMin = max(bbox_z[2], bbox_c[2])
    yMax = min(bbox_z[3], bbox_c[3])
    if xMin > xMax + EPS or yMin > yMax + EPS:
        return None
    return xMin, xMax, yMin, yMax


def _w_prostokacie(p: Punkt, bbox: tuple[float, float, float, float]) -> bool:
    xMin, xMax, yMin, yMax = bbox
    return xMin - EPS <= p.x <= xMax + EPS and yMin - EPS <= p.y <= yMax + EPS


# ---------------------------------------------------------------------------
# Wyszukiwanie binarne w otoczce wypukłej
# ---------------------------------------------------------------------------

def _punkt_w_otoczce_binarnie(p: Punkt, wierzcholki: list[Punkt]) -> bool:
    """Sprawdza, czy punkt P leży wewnątrz lub na brzegu otoczki wypukłej.

    Algorytm (O(log k)) — metoda „pivot v0":
    Wierzchołki v0, v1, ..., v_{k-1} są posortowane kątowo względem v0
    (tak jak po algorytmie Grahama). Otoczka tworzy wachlarz trójkątów:
        v0→v1→v2,  v0→v2→v3,  ...,  v0→v_{k-2}→v_{k-1}

    1. Sprawdzamy, czy P leży po lewej stronie odcinka v0→v1
       oraz po lewej stronie odcinka v0→v_{k-1}.
       Jeśli nie — P jest poza wachlarzem (na zewnątrz otoczki).
    2. Wyszukiwaniem binarnym wyznaczamy trójkąt v0→v_i→v_{i+1},
       do którego „wpada" punkt P.
       Klucz: zakret(v0, v_mid, P) — jeśli P jest na lewo od v0→v_mid,
       szukamy w lewej połowie [1, mid], inaczej w prawej [mid, k-1].
    3. Wykonujemy jeden końcowy test: czy P leży po lewej stronie
       krawędzi v_i → v_{i+1} (czyli wewnątrz tego trójkąta).
    """
    k = len(wierzcholki)

    # Przypadki zdegenerowane
    if k == 0:
        return False
    if k == 1:
        return Obiekt(wierzcholki[0], p).dlugosc() <= EPS
    if k == 2:
        return Obiekt(wierzcholki[0], wierzcholki[1]).na_odcinku(p)

    v0 = wierzcholki[0]

    # Sprawdzamy, czy P leży w kącie rozpiętym przez wachlarz:
    # po lewej stronie v0→v1 i nie po lewej stronie v0→v_{k-1}
    # (zakret > 0 = lewo, < 0 = prawo, = 0 = na prostej)
    if zakret(v0, wierzcholki[1], p) < -EPS:
        # P jest na prawo od pierwszej krawędzi wachlarza → poza otoczką
        return False
    if zakret(v0, wierzcholki[k - 1], p) > EPS:
        # P jest na lewo od ostatniej krawędzi wachlarza → poza otoczką
        return False

    # Wyszukiwanie binarne: znajdź i ∈ [1, k-2] takie, że P leży
    # między promieniami v0→v_i a v0→v_{i+1}
    lo, hi = 1, k - 1
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if zakret(v0, wierzcholki[mid], p) >= -EPS:
            # P jest na lewo od (lub na) v0→v_mid → szukamy w [mid, hi]
            lo = mid
        else:
            hi = mid

    # Teraz P powinno być w trójkącie v0→v[lo]→v[lo+1].
    # Ostatni test: czy P leży po lewej stronie (lub na) krawędzi v[lo]→v[lo+1]
    return zakret(wierzcholki[lo], wierzcholki[lo + 1], p) >= -EPS


# ---------------------------------------------------------------------------
# Główna funkcja algorytmu B: bounding box + wyszukiwanie binarne O(log k)
# ---------------------------------------------------------------------------

def znajdz_punkty_w_czesci_wspolnej(
    zielone: Kontener,
    otoczka_zielona: Kontener,
    czerwone: Kontener,
    otoczka_czerwona: Kontener,
    dodaj_przeciecia_krawedzi: bool = False,
    kolor_wyniku: int = int(PodstawoweKolory.NONE),
) -> Kontener:
    """Zwraca punkty leżące w obu otoczkach.

    Ulepszenie względem Alg_bbox_1: zamiast testu bocznego O(k) używamy
    wyszukiwania binarnego O(log k) dla każdego kandydata po przejściu
    przez filtr bounding-box O(1).
    """
    wynik = Kontener()

    def dodaj_unikalny(p: Punkt) -> None:
        if p.jest_specjalny:
            return
        for q in wynik.punkty():
            if Obiekt(q, p).dlugosc() <= EPS:
                return
        wynik.dodaj(punkt(p.x, p.y, kolor_wyniku))

    # --- Wierzchołki otoczek jako listy (potrzebne do wyszukiwania binarnego) ---
    w_z = otoczka_zielona.punkty()
    w_c = otoczka_czerwona.punkty()

    if not w_z or not w_c:
        return wynik

    # --- Bounding boxy i ich część wspólna ---
    bbox_z = _bbox(w_z)
    bbox_c = _bbox(w_c)
    bbox_wsp = _bbox_czesc_wspolna(bbox_z, bbox_c)

    if bbox_wsp is None:
        return wynik

    # 1. Zielone punkty: filtr prostokąta → test binarny względem czerwonej otoczki
    for p in zielone.punkty():
        if not _w_prostokacie(p, bbox_wsp):
            continue
        if _punkt_w_otoczce_binarnie(p, w_c):
            dodaj_unikalny(p)

    # 2. Czerwone punkty: filtr prostokąta → test binarny względem zielonej otoczki
    for p in czerwone.punkty():
        if not _w_prostokacie(p, bbox_wsp):
            continue
        if _punkt_w_otoczce_binarnie(p, w_z):
            dodaj_unikalny(p)

    # 3. Opcjonalnie: punkty przecięcia krawędzi obu otoczek
    if dodaj_przeciecia_krawedzi:
        from Alg_bbox_1 import _krawedzie_do_kontenera  # type: ignore[import]
        kraw_z = _krawedzie_do_kontenera(otoczka_zielona)
        kraw_c = _krawedzie_do_kontenera(otoczka_czerwona)
        for kz in kraw_z.odcinki():
            for kc in kraw_c.odcinki():
                pt = punkt_przeciecia(kz, kc)
                if pt.jest_nan:
                    continue
                if pt.jest_nieskonczony:
                    wsp = czesc_wspolna(kz, kc)
                    if wsp is not None:
                        dodaj_unikalny(wsp[0])
                        dodaj_unikalny(wsp[1])
                else:
                    dodaj_unikalny(pt)

    return wynik


if __name__ == "__main__":
    wszystkie_punkty = Kontener(
        [
            punkt(0.0, 2.0, int(PodstawoweKolory.GREEN)),
            punkt(4.0, 0.0, int(PodstawoweKolory.GREEN)),
            punkt(9.0, 1.0, int(PodstawoweKolory.GREEN)),
            punkt(10.0, 6.0, int(PodstawoweKolory.GREEN)),
            punkt(6.0, 10.0, int(PodstawoweKolory.GREEN)),
            punkt(1.0, 8.0, int(PodstawoweKolory.GREEN)),
            punkt(2.5, 3.0, int(PodstawoweKolory.GREEN)),
            punkt(3.5, 5.5, int(PodstawoweKolory.GREEN)),
            punkt(4.5, 2.5, int(PodstawoweKolory.GREEN)),
            punkt(5.0, 5.0, int(PodstawoweKolory.GREEN)),
            punkt(5.5, 7.5, int(PodstawoweKolory.GREEN)),
            punkt(6.5, 4.0, int(PodstawoweKolory.GREEN)),
            punkt(7.0, 6.5, int(PodstawoweKolory.GREEN)),
            punkt(8.0, 3.5, int(PodstawoweKolory.GREEN)),
            punkt(8.5, 7.5, int(PodstawoweKolory.GREEN)),
            punkt(3.0, 7.5, int(PodstawoweKolory.GREEN)),
            punkt(4.0, 8.5, int(PodstawoweKolory.GREEN)),
            punkt(6.0, 2.0, int(PodstawoweKolory.GREEN)),
            punkt(7.5, 5.0, int(PodstawoweKolory.GREEN)),
            punkt(2.0, 5.0, int(PodstawoweKolory.GREEN)),
            punkt(4.0, 4.0, int(PodstawoweKolory.RED)),
            punkt(10.0, 3.0, int(PodstawoweKolory.RED)),
            punkt(14.0, 6.0, int(PodstawoweKolory.RED)),
            punkt(13.0, 11.0, int(PodstawoweKolory.RED)),
            punkt(8.0, 13.0, int(PodstawoweKolory.RED)),
            punkt(4.5, 9.5, int(PodstawoweKolory.RED)),
            punkt(6.0, 5.0, int(PodstawoweKolory.RED)),
            punkt(6.5, 8.0, int(PodstawoweKolory.RED)),
            punkt(7.5, 6.0, int(PodstawoweKolory.RED)),
            punkt(8.0, 8.5, int(PodstawoweKolory.RED)),
            punkt(8.5, 4.5, int(PodstawoweKolory.RED)),
            punkt(9.0, 7.0, int(PodstawoweKolory.RED)),
            punkt(9.5, 9.5, int(PodstawoweKolory.RED)),
            punkt(10.5, 5.5, int(PodstawoweKolory.RED)),
            punkt(11.0, 8.0, int(PodstawoweKolory.RED)),
            punkt(11.5, 10.0, int(PodstawoweKolory.RED)),
            punkt(7.0, 10.5, int(PodstawoweKolory.RED)),
            punkt(9.5, 11.5, int(PodstawoweKolory.RED)),
            punkt(12.0, 7.0, int(PodstawoweKolory.RED)),
            punkt(5.5, 6.5, int(PodstawoweKolory.RED)),
        ]
    )

    zielone = Kontener(
        p for p in wszystkie_punkty.punkty() if _kolor_obiektu(p) == int(PodstawoweKolory.GREEN)
    )
    czerwone = Kontener(
        p for p in wszystkie_punkty.punkty() if _kolor_obiektu(p) == int(PodstawoweKolory.RED)
    )

    otoczka_z = wyznacz_otoczke_wypukla(zielone, kolor_wierzcholkow=int(PodstawoweKolory.GREEN))
    otoczka_c = wyznacz_otoczke_wypukla(czerwone, kolor_wierzcholkow=int(PodstawoweKolory.RED))

    wspolne = znajdz_punkty_w_czesci_wspolnej(
        zielone=zielone,
        otoczka_zielona=otoczka_z,
        czerwone=czerwone,
        otoczka_czerwona=otoczka_c,
        dodaj_przeciecia_krawedzi=False,
    )

    print("Otoczka zielona:", [(p.x, p.y) for p in otoczka_z.punkty()])
    print("Otoczka czerwona:", [(p.x, p.y) for p in otoczka_c.punkty()])
    print(f"Punkty w części wspólnej ({len(wspolne)}):")
    for pt in wspolne.punkty():
        print(f"  ({pt.x}, {pt.y}), kolor={_kolor_obiektu(pt)}")