from toolbox import Punkt, Obiekt, SortLex

#Tworzymy kolejke Q. Kazde zdarzenie zawiera punkt koncowy odcinka i liste odcinkow, torych jest gornym koncem
def utworz_Q(odcinki): 
    zdarzenia = {}
    for odcinek in odcinki:
        p1, q1 = odcinek.poczatek, odcinek.koniec

        if (-p1.y, p1.x) <= (-q1.y, q1.x): #ustalamy gorny i dolny koniec odcinka
            gorny = p1
            dolny = q1
        else:
            gorny = q1
            dolny = p1

        for p in (gorny, dolny): #dodajemy oba konce do kolejk 
            klucz = p.wspolrzedne
            if klucz not in zdarzenia:
                zdarzenia[klucz] = {
                    "punkt": p,
                    "odcinki": []
                }
        zdarzenia[gorny.wspolrzedne]["odcinki"].append(odcinek) #do gornego konca przypisujemy odcinek
    punkty = SortLex( #sortujemy punkty od gory do dolu
        [z["punkt"] for z in zdarzenia.values()],
        "UL"
    )

    Q = [] #tworzymy uporzadkowana kolejke zdarzen
    for p in punkty:
        Q.append({ "punkt": p, "odcinki": zdarzenia[p.wspolrzedne]["odcinki"] })
    return Q


#proba
#tworzymy przykladowe odcinki
odcinki = [
    Obiekt.z_wspolrzednych(1, 8, 5, 2),
    Obiekt.z_wspolrzednych(3, 7, 7, 3),
    Obiekt.z_wspolrzednych(2, 5, 6, 1)
]

#tworzymy Q
Q = utworz_Q(odcinki)

print("KOLEJKA Q:")

for i, zdarzenie in enumerate(Q):
    p = zdarzenie["punkt"] #pobieramy punkt

    print(f"{i+1}. Punkt ({p.x}, {p.y})")
    print(f"   Odcinki: {len(zdarzenie['odcinki'])}") #ile odcinkow jest przypisanych do punktu

with open("kolejka_Q.txt", "w", encoding="utf-8") as plik: #w tworzy nowy plil albo go zastepuje

    plik.write("KOLEJKA Q\n")

    for i, zdarzenie in enumerate(Q):

        p = zdarzenie["punkt"]

        plik.write(f"{i+1}. Punkt ({p.x}, {p.y})\n")

        if zdarzenie["odcinki"]:
            plik.write("   Odcinki:\n")

            for odcinek in zdarzenie["odcinki"]:
                plik.write(f"      {odcinek}\n")

        plik.write("\n")


