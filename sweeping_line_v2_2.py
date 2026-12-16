from __future__ import annotations

from functools import cmp_to_key
from typing import Iterable

from toolbox import Kontener, Obiekt, Punkt, SortLex
from toolbox.geometria import EPS
from toolbox.pliki import punkt_przeciecia


# ---------------------------------------------------------------------------
# Funkcje pomocnicze
# ---------------------------------------------------------------------------

def _klucz_punktu(p: Punkt) -> tuple[float, float]:
    """Porządek leksykograficzny UL: od góry do dołu, przy remisie od lewej do prawej."""
    return (-p.y, p.x)


def _punkty_rowne(p: Punkt, q: Punkt) -> bool:
    """Sprawdza równość dwóch punktów z dokładnością do EPS."""
    return abs(p.x - q.x) <= EPS and abs(p.y - q.y) <= EPS


def _jest_poziomy(odc: Obiekt) -> bool:
    return abs(odc.poczatek.y - odc.koniec.y) <= EPS


def _x_na_wysokosci(odc: Obiekt, y: float, x_odniesienia: float) -> float:
    """Zwraca współrzędną x przecięcia odcinka z poziomą linią na wysokości y."""
    if _jest_poziomy(odc):
        if odc.poczatek.x - EPS <= x_odniesienia <= odc.koniec.x + EPS:
            return x_odniesienia
        return odc.poczatek.x

    p1, p2 = odc.poczatek, odc.koniec
    t = (y - p1.y) / (p2.y - p1.y)
    return p1.x + t * (p2.x - p1.x)


def _nachylenie_w_dol(odc: Obiekt) -> float:
    """Określa kierunek rozchodzenia się odcinka tuż poniżej linii zamiatającej."""
    if _jest_poziomy(odc):
        return float("inf")
    return (odc.koniec.x - odc.poczatek.x) / (odc.poczatek.y - odc.koniec.y)


# ---------------------------------------------------------------------------
# Kolejka zdarzeń Q 
# ---------------------------------------------------------------------------

def utworz_Q(odcinki: Kontener | Iterable[Obiekt]) -> list[dict]:
    """Tworzy uporządkowaną kolejkę Q.

    Każde zdarzenie to słownik: {"punkt": Punkt, "odcinki": list[Obiekt]},
    gdzie "odcinki" to zbiór U(p) odcinków mających w punkcie p swój górny/lewy koniec.
    """
    zrodlo = odcinki.odcinki() if isinstance(odcinki, Kontener) else odcinki
    zdarzenia: dict[tuple[float, float], dict] = {}

    for odcinek in zrodlo:
        if odcinek.dlugosc() <= EPS:
            continue

        p1, q1 = odcinek.poczatek, odcinek.koniec
        if (-p1.y, p1.x) <= (-q1.y, q1.x):  # ustalamy górny i dolny koniec odcinka
            gorny, dolny = p1, q1
        else:
            gorny, dolny = q1, p1

        odcinek_norm = Obiekt(gorny, dolny)

        for p in (gorny, dolny):  # dodajemy oba końce do kolejki
            klucz = p.wspolrzedne
            if klucz not in zdarzenia:
                zdarzenia[klucz] = {
                    "punkt": p,
                    "odcinki": [],
                }
        zdarzenia[gorny.wspolrzedne]["odcinki"].append(odcinek_norm)

    punkty = SortLex(  # sortujemy punkty od góry do dołu, od lewej do prawej
        [z["punkt"] for z in zdarzenia.values()],
        "UL",
    )

    Q: list[dict] = []
    for p in punkty:
        Q.append({"punkt": p, "odcinki": zdarzenia[p.wspolrzedne]["odcinki"]})
    return Q


def dodaj_zdarzenie_do_Q(Q: list[dict], p: Punkt) -> None:
    """Dynamicznie wstawia punkt przecięcia do posortowanej listy Q (z deduplikacją EPS)."""
    for z in Q:
        if _punkty_rowne(z["punkt"], p):
            return

    nowe = {"punkt": p, "odcinki": []}
    klucz_p = _klucz_punktu(p)

    for i, z in enumerate(Q):
        if klucz_p < _klucz_punktu(z["punkt"]):
            Q.insert(i, nowe)
            return
    Q.append(nowe)


# ---------------------------------------------------------------------------
# Struktura statusu T (aktywne odcinki przecinające linię zamiatającą)
# ---------------------------------------------------------------------------

class StatusT:
    """Struktura statusu T (wersja wstępna na liście; docelowo zbalansowane drzewo BST)."""

    def __init__(self) -> None:
        self._odcinki: list[Obiekt] = []

    def znajdz_zawierajace(self, p: Punkt) -> tuple[list[Obiekt], list[Obiekt]]:
        """Zwraca parę (L(p), C(p)) dla aktualnego punktu zdarzenia p."""
        L_p: list[Obiekt] = []
        C_p: list[Obiekt] = []
        for odc in self._odcinki:
            if _punkty_rowne(odc.koniec, p):
                L_p.append(odc)
            elif not _punkty_rowne(odc.poczatek, p) and odc.na_odcinku(p):
                C_p.append(odc)
        return L_p, C_p

    def usun(self, do_usuniecia: Iterable[Obiekt]) -> None:
        zbior = {id(o) for o in do_usuniecia}
        self._odcinki = [o for o in self._odcinki if id(o) not in zbior]

    def wstaw_i_uporzadkuj(self, do_dodania: Iterable[Obiekt], p: Punkt) -> None:
        """Wstawia odcinki i sortuje T według kolejności tuż poniżej punktu p."""
        istniejace_id = {id(o) for o in self._odcinki}
        for odc in do_dodania:
            if id(odc) not in istniejace_id:
                self._odcinki.append(odc)
                istniejace_id.add(id(odc))

        def porownaj(a: Obiekt, b: Obiekt) -> int:
            xa = _x_na_wysokosci(a, p.y, p.x)
            xb = _x_na_wysokosci(b, p.y, p.x)
            if abs(xa - xb) > EPS:
                return -1 if xa < xb else 1
            na = _nachylenie_w_dol(a)
            nb = _nachylenie_w_dol(b)
            if abs(na - nb) > EPS:
                return -1 if na < nb else 1
            return 0

        self._odcinki.sort(key=cmp_to_key(porownaj))

    def sasiedzi_punktu(self, p: Punkt) -> tuple[Obiekt | None, Obiekt | None]:
        """Zwraca (s_l, s_r) — lewego i prawego sąsiada punktu p w T (gdy U(p) u C(p) puste)."""
        s_l: Obiekt | None = None
        s_r: Obiekt | None = None
        for odc in self._odcinki:
            x_odc = _x_na_wysokosci(odc, p.y, p.x)
            if x_odc < p.x - EPS:
                s_l = odc
            elif x_odc > p.x + EPS:
                s_r = odc
                break
        return s_l, s_r

    def sasiad_lewy(self, odc: Obiekt) -> Obiekt | None:
        idx = self._indeks(odc)
        return self._odcinki[idx - 1] if idx is not None and idx > 0 else None

    def sasiad_prawy(self, odc: Obiekt) -> Obiekt | None:
        idx = self._indeks(odc)
        if idx is not None and idx + 1 < len(self._odcinki):
            return self._odcinki[idx + 1]
        return None

    def skrajne_z_grupy(self, grupa: Iterable[Obiekt]) -> tuple[Obiekt, Obiekt]:
        """Zwraca (najbardziej lewy, najbardziej prawy) odcinek z podanej grupy w T."""
        grupa_id = {id(o) for o in grupa}
        pasujace = [o for o in self._odcinki if id(o) in grupa_id]
        return pasujace[0], pasujace[-1]

    def _indeks(self, odc: Obiekt) -> int | None:
        for i, o in enumerate(self._odcinki):
            if o is odc:
                return i
        return None


# ---------------------------------------------------------------------------
# Główny algorytm Bentleya-Ottmanna
# ---------------------------------------------------------------------------

def find_new_event(
    s_l: Obiekt | None,
    s_r: Obiekt | None,
    p: Punkt,
    Q: list[dict],
) -> None:
    """Sprawdza przecięcie sąsiadów s_l i s_r poniżej linii zamiatającej lub na prawo od p."""
    if s_l is None or s_r is None:
        return

    pt = punkt_przeciecia(s_l, s_r)
    if pt.jest_nan or pt.jest_nieskonczony:
        return

    ponizej = pt.y < p.y - EPS
    na_linii_po_prawej = abs(pt.y - p.y) <= EPS and pt.x > p.x + EPS
    if ponizej or na_linii_po_prawej:
        dodaj_zdarzenie_do_Q(Q, pt)


def handle_event_point(
    zdarzenie: dict,
    T: StatusT,
    Q: list[dict],
    wyniki: list[tuple[Punkt, list[Obiekt]]],
) -> None:
    """Obsługuje pojedynczy punkt zdarzenia p zgodnie z procedurą HANDLEEVENTPOINT(p)."""
    p: Punkt = zdarzenie["punkt"]
    U_p: list[Obiekt] = zdarzenie["odcinki"]

    # 1. Znajdź w T odcinki kończące się w p (L(p)) i przechodzące przez p (C(p))
    L_p, C_p = T.znajdz_zawierajace(p)

    # 2. Jeśli w p spotykają się co najmniej 2 odcinki -> raportuj przecięcie
    wszystkie_w_p = list(L_p) + [o for o in U_p if o not in L_p] + [
        o for o in C_p if o not in L_p and o not in U_p
    ]
    if len(wszystkie_w_p) > 1:
        wyniki.append((p, wszystkie_w_p))

    # 3. Usuń z T odcinki L(p) u C(p)
    T.usun(L_p + C_p)

    # 4. Wstaw do T odcinki U(p) u C(p) w kolejności tuż poniżej p
    uc = U_p + [o for o in C_p if o not in U_p]
    if uc:
        T.wstaw_i_uporzadkuj(uc, p)

    # 5. Sprawdź nowe pary sąsiadów pod kątem przyszłych przecięć
    if not uc:
        s_l, s_r = T.sasiedzi_punktu(p)
        find_new_event(s_l, s_r, p, Q)
    else:
        s_lewy_skrajny, s_prawy_skrajny = T.skrajne_z_grupy(uc)
        s_l = T.sasiad_lewy(s_lewy_skrajny)
        s_r = T.sasiad_prawy(s_prawy_skrajny)
        find_new_event(s_l, s_lewy_skrajny, p, Q)
        find_new_event(s_prawy_skrajny, s_r, p, Q)


def znajdz_przeciecia(
    odcinki: Kontener | Iterable[Obiekt],
) -> list[tuple[Punkt, list[Obiekt]]]:
    """Wyznacza wszystkie punkty przecięcia odcinków algorytmem Bentleya-Ottmanna."""
    Q = utworz_Q(odcinki)
    T = StatusT()
    wyniki: list[tuple[Punkt, list[Obiekt]]] = []

    while Q:
        zdarzenie = Q.pop(0)
        handle_event_point(zdarzenie, T, Q, wyniki)

    return wyniki


# ---------------------------------------------------------------------------
# Uruchomienie testowe
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    odcinki = [
        Obiekt.z_wspolrzednych(1, 8, 5, 2),
        Obiekt.z_wspolrzednych(3, 7, 7, 3),
        Obiekt.z_wspolrzednych(2, 5, 6, 1),
        Obiekt.z_wspolrzednych(1, 3, 7, 6),  # odcinek przecinający pozostałe
    ]

    # Podgląd początkowej kolejki Q (jak w pierwotnym skrypcie)
    Q_start = utworz_Q(odcinki)
    print("POCZĄTKOWA KOLEJKA Q:")
    for i, zdarzenie in enumerate(Q_start, start=1):
        p = zdarzenie["punkt"]
        print(f"  {i}. Punkt ({p.x}, {p.y}) | Odcinki: {len(zdarzenie['odcinki'])}")

    # Pełne zamiatanie
    przeciecia = znajdz_przeciecia(odcinki)
    print(f"\nZNALEZIONE PRZECIĘCIA ({len(przeciecia)}):")
    for i, (pt, odc_list) in enumerate(przeciecia, start=1):
        print(f"  {i}. Punkt ({pt.x:.4f}, {pt.y:.4f}) — liczba odcinków: {len(odc_list)}")
        for o in odc_list:
            print(f"       {o}")
