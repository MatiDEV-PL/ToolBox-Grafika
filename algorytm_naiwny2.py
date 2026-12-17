from __future__ import annotations

from functools import cmp_to_key
import sys
from pathlib import Path
from typing import Iterable

# Cofamy się o dwa foldery w górę od tego pliku (np. do katalogu głównego projektu),
# żeby Python widział paczkę toolbox bez wpisywania na sztywno Twojej ścieżki z dysku.
_KATALOG_NADRZEDNY = Path(__file__).resolve().parent.parent
if str(_KATALOG_NADRZEDNY) not in sys.path:
    sys.path.insert(0, str(_KATALOG_NADRZEDNY))

from toolbox.geometria import EPS, Obiekt, zakret
from toolbox.kolory import PodstawoweKolory
from toolbox.kontener import Kontener
from toolbox.pliki import czesc_wspolna, punkt_przeciecia, strona_punktu
from toolbox.punkty import Punkt, punkt


def _kolor_obiektu(obiekt: Punkt | Obiekt) -> int | None:
    # Odczytujemy kolor niezależnie od tego, czy klasa ma pole 'kolor' czy 'c'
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
    # Jeśli dostaliśmy Kontener, wyciągamy z niego same punkty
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

    # Najniższy punkt (przy remisie najbardziej na lewo) na pewno jest na brzegu figury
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

    # Prowadzimy stos rogów otoczki
    stos: list[Punkt] = [start]
    for p in reszta:
        while len(stos) >= 2 and zakret(stos[-2], stos[-1], p) <= EPS:
            stos.pop()
        stos.append(p)

    # Wrzucamy gotowe wierzchołki do Kontenera
    for p in stos:
        kol = kolor_wierzcholkow if kolor_wierzcholkow is not None else _kolor_obiektu(p)
        otoczka_kontener.dodaj(punkt(p.x, p.y, kol))

    return otoczka_kontener


def _krawedzie_do_kontenera(otoczka: Kontener) -> Kontener:
    """Zamienia wierzchołki otoczki z Kontenera w Kontener odcinków (Obiekt)."""
    wierzcholki = otoczka.punkty()
    n = len(wierzcholki)
    krawedzie = Kontener()
    for i in range(n):
        krawedzie.dodaj(Obiekt(wierzcholki[i], wierzcholki[(i + 1) % n]))
    return krawedzie


def _punkt_w_otoczce(p: Punkt, krawedzie: Kontener) -> bool:
    """Sprawdza, czy punkt leży w środku lub na brzegu otoczki."""
    strona_wnetrza: int | None = None

    for kraw in krawedzie.odcinki():
        s = strona_punktu(kraw, p)
        if s == 0:
            continue
        if strona_wnetrza is None:
            strona_wnetrza = s
        elif s != strona_wnetrza:
            return False

    return True


def znajdz_punkty_w_czesci_wspolnej(
    zielone: Kontener,
    otoczka_zielona: Kontener,
    czerwone: Kontener,
    otoczka_czerwona: Kontener,
    dodaj_przeciecia_krawedzi: bool = False,
    kolor_wyniku: int = int(PodstawoweKolory.NONE),
) -> Kontener:
    """Zwraca Kontener punktów leżących jednocześnie w obu otoczkach wypukłych."""
    wynik = Kontener()

    def dodaj_unikalny(p: Punkt) -> None:
        if p.jest_specjalny:
            return
        for q in wynik.punkty():
            if Obiekt(q, p).dlugosc() <= EPS:
                return
        wynik.dodaj(punkt(p.x, p.y, kolor_wyniku))

    kraw_z = _krawedzie_do_kontenera(otoczka_zielona)
    kraw_c = _krawedzie_do_kontenera(otoczka_czerwona)

    # 1. Zielone punkty sprawdzamy względem krawędzi czerwonej otoczki
    for p in zielone.punkty():
        if _punkt_w_otoczce(p, kraw_c):
            dodaj_unikalny(p)

    # 2. Czerwone punkty sprawdzamy względem krawędzi zielonej otoczki
    for p in czerwone.punkty():
        if _punkt_w_otoczce(p, kraw_z):
            dodaj_unikalny(p)

    # 3. Opcjonalnie dorzucamy przecięcia krawędzi obu otoczek
    if dodaj_przeciecia_krawedzi:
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
    # Możemy wrzucić wszystkie punkty do jednego wspólnego pudełka (Kontenera)
    wszystkie_punkty = Kontener(
        [
            # Zielone (20 punktów)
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
            # Czerwone (20 punktów)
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

    # Rozdzielamy pudełko po kolorze na dwa osobne Kontenery
    zielone = Kontener(
        p for p in wszystkie_punkty.punkty() if _kolor_obiektu(p) == int(PodstawoweKolory.GREEN)
    )
    czerwone = Kontener(
        p for p in wszystkie_punkty.punkty() if _kolor_obiektu(p) == int(PodstawoweKolory.RED)
    )

    # Wyznaczamy otoczki — wynik od razu wraca w Kontenerze
    otoczka_z = wyznacz_otoczke_wypukla(zielone, kolor_wierzcholkow=int(PodstawoweKolory.GREEN))
    otoczka_c = wyznacz_otoczke_wypukla(czerwone, kolor_wierzcholkow=int(PodstawoweKolory.RED))

    # Szukamy części wspólnej na Kontenerach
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