![agentic-rbr-track-kit](docs/images/banner.png)

# agentic-rbr-track-kit

Zestaw, dzięki któremu Twój agent AI pomoże Ci zbudować własny odcinek do **Richard Burns Rally**: od map, LiDAR-u i onboardów do trasy, po której da się jeździć. Działa z każdym agentem, który czyta pliki i uruchamia polecenia.

**Powstał na bazie oficjalnej [dokumentacji RBR Track Exporter](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).** Dodatek i dokumentacja to praca ich autorów. Zestaw nie kopiuje dokumentacji ani przykładowych tras, tylko mówi agentowi, skąd je pobrać.

## Przykładowy projekt: Służewiec, Warszawa

Zestaw wyrósł z pracy nad tym odcinkiem: 5,4 km asfaltu wokół toru wyścigów konnych, na wzór Rajdu Barbórka 2021. To rendery sceny z Blendera, z dodanym w tle zachmurzonym niebem.

| | | |
|---|---|---|
| ![Szykana z opon w alei i ślady na asfalcie](docs/images/sluzewiec-chicane.jpg) | ![Błoto na drodze za starą trybuną](docs/images/sluzewiec-old-stand.jpg) | ![Nowa trybuna i ślady opon na płytach](docs/images/sluzewiec-new-stand.jpg) |
| Szykana z opon w alei i ślady na asfalcie | Błoto na drodze za starą trybuną | Nowa trybuna i ślady opon na płytach |
| ![Ławki przy trylince](docs/images/sluzewiec-benches.jpg) | ![Zielona brama i baner na ogrodzeniu](docs/images/sluzewiec-gate.jpg) | ![Styk płyt, asfaltu i trawy](docs/images/sluzewiec-tyres.jpg) |
| Ławki przy trylince | Zielona brama i baner na ogrodzeniu | Styk płyt, asfaltu i trawy |
| ![Start z tablicami i zegarem](docs/images/sluzewiec-start.jpg) | ![Wóz telewizyjny z operatorami na dachu](docs/images/sluzewiec-tv-truck.jpg) | ![Trylinka przy nowej trybunie](docs/images/sluzewiec-hex-paving.jpg) |
| Start z tablicami i zegarem | Wóz telewizyjny z operatorami na dachu | Trylinka przy nowej trybunie |

Samej trasy nie ma w tym repozytorium. Dane mapowe: GUGiK (geoportal.gov.pl), © autorzy OpenStreetMap. Tekstury drzew na renderach pochodzą z oryginalnej gry i nie są częścią zestawu.

## Przykładowy projekt: OS Boby

Drugi odcinek ma zupełnie inny charakter: 9,2 km wąskiej, wiejskiej drogi przez pola, wsie i zalesiony wąwóz, na wzór OS Boby z Rajdu Nadwiślańskiego 2026. Większość to zużyty asfalt, do tego fragment szutrowy i droga z betonowych płyt. Trasa jest przejechana w grze i poprawiona po przejeździe.

| | |
|---|---|
| ![Tablica ostrzegawcza, słupki z opon, dopiero potem barierka mostku](docs/images/boby-bridge.jpg) | ![Żółta barierka na mostku](docs/images/boby-railing.jpg) |
| Tablica ostrzegawcza, słupki z opon, dopiero potem barierka mostku | Żółta barierka na mostku |
| ![Słupek przeciw cięciu, tablica ze strzałkami, ślady opon](docs/images/boby-corner.jpg) | ![Ziemia naniesiona na asfalt w zakręcie](docs/images/boby-stones.jpg) |
| Słupek przeciw cięciu, tablica ze strzałkami, ślady opon | Ziemia naniesiona na asfalt w zakręcie |
| ![Odcinek szutrowy](docs/images/boby-gravel.jpg) | ![Między skarpą a drzewami](docs/images/boby-trees.jpg) |
| Odcinek szutrowy | Między skarpą a drzewami |
| ![Start](docs/images/boby-start.jpg) | ![Tablice mety po obu stronach, poza asfaltem](docs/images/boby-finish.jpg) |
| Start | Tablice mety po obu stronach, poza asfaltem |

Co wniosła do zestawu: światło i pogodę, które działają w grze, rośliny tuż przy wąskiej drodze, brud na asfalcie, nierówności szutru, słupki przeciw cięciu, kolejność obiektów przy mostku oraz ciężkie, ruchome znaki i płoty.

Tej trasy też nie ma w repozytorium. Źródła danych mapowych jak wyżej. Część tekstur roślin i podłoża oraz obrazy znaków drogowych na renderach należą do innych i nie są częścią zestawu.

## Instalacja

Powiedz agentowi:

> Zainstaluj https://github.com/jaroslawfrydrych/agentic-rbr-track-kit w tym projekcie i postępuj według INSTALL.md.

Albo sam:

```bash
npx skills add jaroslawfrydrych/agentic-rbr-track-kit
```

Potem powiedz: *„Przygotuj ten projekt z agentic-rbr-track-kit. Chcę zrobić odcinek w …”*

## Jak to działa

![Ten sam widok: sama siatka, nawierzchnie, pełna scena](docs/images/sluzewiec-steps.jpg)

Praca idzie od ogółu do szczegółu, małymi krokami: najpierw siatka dróg i terenu, potem budynki, zieleń, materiały i horyzont, a na końcu sama trasa, cienie i eksport. Po każdym kroku dostajesz zrzuty ekranu i od razu zgłaszasz poprawki, zanim dojdą kolejne detale.

Przyczepność idzie za obrazkiem: skrypt dzieli każdą teksturę podłoża na siatkę 16 × 16 pól, więc trawa, łata i czysty asfalt na jednej teksturze trzymają różnie. Podgląd w HTML odświeża się sam po każdej zmianie.

W kicie są też gotowe obiekty: rajdowe E46 Compact, sześć innych pojazdów low poly, tablice rajdowe (także PKC z zegarem) oraz banery Frydrych Racing i MotoDesk (stojące i wiszące), słupki z opon w kilku kolorach, słupki przeciw cięciu, tablice ze strzałkami, płot tymczasowy z czarną folią, pachołki, fotocele, tablice odliczające, gaśnice, ławka parkowa, barierka mostku, namiot sędziowski i inne.

![Przykładowe obiekty](docs/images/example-objects.jpg)

![Obiekty przy trasie: opony, słupki, tablice, pachołek, barierka, płot tymczasowy z czarną folią](docs/images/example-course.jpg)

Potrzebujesz Blendera 5.3.x, dodatku RBR Track Exporter 1.0.0-rc.8 i Pythona 3.10+. Sama gra (Windows) jest konieczna tylko do testu.

Instrukcje dla agentów są po angielsku, ale agent rozmawia z Tobą w Twoim języku. Pełny opis: [README.md](README.md).

Licencja: [GPL-3.0-or-later](LICENSE). Logotypy i znaki firmowe w `assets/objects/` należą do ich właścicieli.
