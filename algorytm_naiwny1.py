from __future__ import annotations  # Pozwala pisać typy (np. list[Punkt]) bez kłopotów z kolejnością definicji

from functools import cmp_to_key  # Zamienia stary komparator (-1/0/1) na klucz pod list.sort()
import sys  # Daje dostęp do sys.path, czyli listy miejsc, gdzie Python szuka paczek
from pathlib import Path  # Wygodna i przenośna obsługa ścieżek na dysku
from typing import Iterable  # Opisuje dowolny zbiór/listę, po której można przejść pętlą

# Cofamy się o dwa foldery w górę od tego pliku (np. do katalogu głównego projektu),
# żeby Python widział paczkę toolbox bez wpisywania na sztywno Twojej ścieżki z dysku.
_KATALOG_NADRZEDNY = Path(__file__).resolve().parent.parent
if str(_KATALOG_NADRZEDNY) not in sys.path:
    sys.path.insert(0, str(_KATALOG_NADRZEDNY))

# Bierzemy narzędzia geometryczne z toolboxa: tolerancję błędu EPS, odcinki/obiekty
# oraz funkcję zakret mówiącą, czy trójka punktów skręca w lewo, w prawo czy idzie prosto.
from toolbox.geometria import EPS, Obiekt, zakret
from toolbox.kolory import PodstawoweKolory  # Kody kolorów (np. zielony, czerwony)
# Funkcje sprawdzające stronę punktu względem odcinka oraz przecięcia / część wspólną odcinków
from toolbox.pliki import czesc_wspolna, punkt_przeciecia, strona_punktu
from toolbox.punkty import Punkt, punkt  # Klasa punktu oraz funkcja tworząca nowy punkt


def _unikalne_punkty(punkty: Iterable[Punkt]) -> list[Punkt]:
    """Usuwa punkty specjalne i duplikaty (z dokładnością do EPS)."""
    wynik: list[Punkt] = []
    for p in punkty:
        # Wywalamy punkty-śmieci (np. NaN lub nieskończoność), bo psują obliczenia
        if p.jest_specjalny:
            continue
        # Bierzemy punkt tylko wtedy, gdy nie leży „prawie w tym samym miejscu” (<= EPS)
        # co już zapisany punkt — unikamy powtórek i błędów na ułamkach
        if all(Obiekt(q, p).dlugosc() > EPS for q in wynik):
            wynik.append(p)
    return wynik


def _wspolliniowe(punkty: list[Punkt]) -> bool:
    """Sprawdza, czy wszystkie punkty leżą na jednej prostej."""
    # Dla 0, 1 lub 2 punktów nie ma żadnego kąta ani wnętrza figury
    if len(punkty) <= 2:
        return True
    # Ustalamy prostą przez dwa pierwsze punkty i sprawdzamy, czy reszta leży na niej (w granicach EPS)
    a, b = punkty[0], punkty[1]
    return all(abs(zakret(a, b, r)) <= EPS for r in punkty[2:])


def wyznacz_otoczke_wypukla(
    punkty: Iterable[Punkt],
    kolor_wierzcholkow: int | None = None,
) -> list[Punkt]:
    """Wyznacza otoczkę wypukłą wokół podanych punktów (algorytm Grahama)."""
    p_all = _unikalne_punkty(punkty)
    if not p_all:
        return []  # Brak punktów -> pusta otoczka

    # Jeden punkt sam w sobie jest swoją otoczką
    if len(p_all) == 1:
        p0 = p_all[0]
        return [punkt(p0.x, p0.y, kolor_wierzcholkow if kolor_wierzcholkow is not None else p0.c)]

    # Dwa punkty albo punkty w jednej linii nie robią figury z wnętrzem — bierzemy skrajne końce
    if len(p_all) == 2 or _wspolliniowe(p_all):
        posortowane = sorted(p_all, key=lambda p: (p.x, p.y))
        skrajne = [posortowane[0], posortowane[-1]]
        if kolor_wierzcholkow is None:
            return skrajne
        return [punkt(p.x, p.y, kolor_wierzcholkow) for p in skrajne]

    # Najniższy punkt (a przy tym samym y najbardziej na lewo) na pewno jest na brzegu figury,
    # więc nadaje się na pewny punkt startowy.
    start = min(p_all, key=lambda p: (p.y, p.x))
    reszta = [p for p in p_all if p is not start]

    def porownaj_katowo(p: Punkt, q: Punkt) -> int:
        z = zakret(start, p, q)
        if abs(z) <= EPS:
            # Gdy dwa punkty leżą na tej samej linii od startu, dajemy najpierw bliższy,
            # żeby stos sam odrzucił punkt leżący „po drodze”
            dp = (p.x - start.x) ** 2 + (p.y - start.y) ** 2
            dq = (q.x - start.x) ** 2 + (q.y - start.y) ** 2
            if dp < dq - EPS:
                return -1
            if dp > dq + EPS:
                return 1
            return 0
        # Sortujemy punkty po kącie wokół startu, żeby obiegać je po kolei dookoła
        return -1 if z > 0 else 1

    reszta.sort(key=cmp_to_key(porownaj_katowo))

    # Prowadzimy stos rogów otoczki: zrzucamy ostatni punkt, gdy nie ma ostrego skrętu w lewo
    # (bo skręt w prawo cofa do środka, a zero oznacza punkt na boku, nie na rogu).
    stos: list[Punkt] = [start]
    for p in reszta:
        while len(stos) >= 2 and zakret(stos[-2], stos[-1], p) <= EPS:
            stos.pop()
        stos.append(p)

    # Zwracamy wierzchołki z oryginalnym kolorem albo z narzuconym kolorem
    if kolor_wierzcholkow is None:
        return stos
    return [punkt(p.x, p.y, kolor_wierzcholkow) for p in stos]


def _krawedzie(otoczka: list[Punkt]) -> list[Obiekt]:
    """Zamienia listę rogów otoczki na listę odcinków."""
    n = len(otoczka)
    # % n łączy ostatni róg z pierwszym, żeby zamknąć wielokąt
    return [Obiekt(otoczka[i], otoczka[(i + 1) % n]) for i in range(n)]


def _punkt_w_otoczce(p: Punkt, krawedzie: list[Obiekt]) -> bool:
    """Sprawdza, czy punkt leży w środku lub na brzegu otoczki."""
    # Zapamiętujemy stronę pierwszego boku (nie zakładamy na sztywno lewo/prawo),
    # bo kolejność rogów w otoczce może być różna.
    strona_wnetrza: int | None = None

    for kraw in krawedzie:
        s = strona_punktu(kraw, p)
        if s == 0:
            # Punkt leży dokładnie na tym boku — na razie jest okej, sprawdzamy resztę boków
            continue
        if strona_wnetrza is None:
            strona_wnetrza = s
        elif s != strona_wnetrza:
            # Punkt jest po drugiej stronie boku, czyli na zewnątrz figury
            return False

    return True


def znajdz_punkty_w_czesci_wspolnej(
    wszystkie_zielone: list[Punkt],
    otoczka_zielona: list[Punkt],
    wszystkie_czerwone: list[Punkt],
    otoczka_czerwona: list[Punkt],
    dodaj_przeciecia_krawedzi: bool = False,
    kolor_wyniku: int = int(PodstawoweKolory.NONE),
) -> list[Punkt]:
    """Zwraca punkty leżące jednocześnie w obu otoczkach wypukłych."""
    wynik: list[Punkt] = []

    def dodaj(p: Punkt) -> None:
        # Pilnujemy, żeby nie dodać punktu specjalnego ani duplikatu, który już jest w wyniku
        if p.jest_specjalny:
            return
        for q in wynik:
            if Obiekt(q, p).dlugosc() <= EPS:
                return
        wynik.append(punkt(p.x, p.y, kolor_wyniku))

    kraw_z = _krawedzie(otoczka_zielona)
    kraw_c = _krawedzie(otoczka_czerwona)

    # 1. Zielony punkt jest już w zielonej otoczce — sprawdzamy, czy łapie się też w czerwoną
    for p in wszystkie_zielone:
        if _punkt_w_otoczce(p, kraw_c):
            dodaj(p)

    # 2. Czerwony punkt jest już w czerwonej otoczce — sprawdzamy, czy łapie się też w zieloną
    for p in wszystkie_czerwone:
        if _punkt_w_otoczce(p, kraw_z):
            dodaj(p)

    # 3. Opcjonalnie dorzucamy punkty, gdzie przecinają się boki obu otoczek
    # (np. gdy brzegi się krzyżują, a same punkty wejściowe są na zewnątrz)
    if dodaj_przeciecia_krawedzi:
        for kz in kraw_z:
            for kc in kraw_c:
                pt = punkt_przeciecia(kz, kc)
                if pt.jest_nan:
                    continue
                if pt.jest_nieskonczony:
                    # Odcinki pokrywają się częściowo — bierzemy końce ich wspólnego kawałka
                    wsp = czesc_wspolna(kz, kc)
                    if wsp is not None:
                        dodaj(wsp[0])
                        dodaj(wsp[1])
                else:
                    dodaj(pt)

    return wynik


if __name__ == "__main__":
    # Przykładowe punkty zielone i czerwone do testu przy bezpośrednim odpaleniu pliku
    zielone = [
        # Zewnętrzne rogi i brzegi zielonej chmury (x: 0..10, y: 0..10)
        punkt(0.0, 2.0, int(PodstawoweKolory.GREEN)),
        punkt(4.0, 0.0, int(PodstawoweKolory.GREEN)),
        punkt(9.0, 1.0, int(PodstawoweKolory.GREEN)),
        punkt(10.0, 6.0, int(PodstawoweKolory.GREEN)),
        punkt(6.0, 10.0, int(PodstawoweKolory.GREEN)),
        punkt(1.0, 8.0, int(PodstawoweKolory.GREEN)),
        # Punkty w środku (część z nich wpada też w czerwoną otoczkę)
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
        ]

    czerwone = [
        # Zewnętrzne rogi i brzegi czerwonej chmury (x: 4..14, y: 3..13)
        punkt(4.0, 4.0, int(PodstawoweKolory.RED)),
        punkt(10.0, 3.0, int(PodstawoweKolory.RED)),
        punkt(14.0, 6.0, int(PodstawoweKolory.RED)),
        punkt(13.0, 11.0, int(PodstawoweKolory.RED)),
        punkt(8.0, 13.0, int(PodstawoweKolory.RED)),
        punkt(4.5, 9.5, int(PodstawoweKolory.RED)),
        # Punkty w środku (część z nich wpada też w zieloną otoczkę)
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
    # Najpierw liczymy otoczkę wokół zielonych i wokół czerwonych punktów
    otoczka_z = wyznacz_otoczke_wypukla(zielone, kolor_wierzcholkow=int(PodstawoweKolory.GREEN))
    otoczka_c = wyznacz_otoczke_wypukla(czerwone, kolor_wierzcholkow=int(PodstawoweKolory.RED))

    # Potem szukamy punktów, które leżą we wspólnej części obu otoczek
    wspolne = znajdz_punkty_w_czesci_wspolnej(
        wszystkie_zielone=zielone,
        otoczka_zielona=otoczka_z,
        wszystkie_czerwone=czerwone,
        otoczka_czerwona=otoczka_c,
        dodaj_przeciecia_krawedzi=False,
    )

    # Wypisujemy wyniki w konsoli
    print("Otoczka zielona (wierzchołki):", [(p.x, p.y) for p in otoczka_z])
    print("Otoczka czerwona (wierzchołki):", [(p.x, p.y) for p in otoczka_c])
    print("Punkty w części wspólnej:")
    for pt in wspolne:
        print(f"  ({pt.x}, {pt.y}), kolor={pt.c}")