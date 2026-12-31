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

W kicie są też gotowe obiekty: rajdowe E46 Compact, siedem innych pojazdów low poly, tablice rajdowe (także PKC z zegarem) oraz banery Frydrych Racing i MotoDesk (stojące i wiszące), słupki z opon w kilku kolorach, słupki przeciw cięciu, tablice ze strzałkami, płot tymczasowy z czarną folią, pachołki, fotocele, tablice odliczające, gaśnice, barierki dla widzów, toaleta, szlaban, ławka parkowa, barierka mostku, namiot sędziowski i inne.

![Przykładowe obiekty](docs/images/example-objects.jpg)

![Obiekty przy trasie: opony, słupki, tablice, pachołek, barierka, płot tymczasowy z czarną folią](docs/images/example-course.jpg)

Potrzebujesz Blendera 5.3.x, dodatku RBR Track Exporter 1.0.0-rc.8 i Pythona 3.10+. Do podglądu 3D także Node.js 20+ z npm. Sama gra (Windows) jest konieczna tylko do testu.

Instrukcje dla agentów są po angielsku, ale agent rozmawia z Tobą w Twoim języku. Pełny opis: [README.md](README.md).

## Podgląd 3D w przeglądarce

Szybki sposób, żeby obejrzeć trasę, wskazać poprawki, namalować przyczepność, poprawić opis pilota i uruchomić budowanie, bez otwierania Blendera i gry. Działa tylko na Twoim komputerze.

Przykładowy projekt Służewiec w podglądzie.

| ![Widok z góry z trasą i metrami](docs/images/preview-top.jpg) | ![Lot: trylinka i krawężniki](docs/images/preview-fly.jpg) |
|---|---|
| Widok z góry z trasą i metrami | Lot: trylinka i krawężniki |
| ![Przejazd: łatany asfalt obok betonowego placu](docs/images/preview-drive.jpg) | ![Warstwy: kolizje na tle nawierzchni](docs/images/preview-collisions.jpg) |
| Przejazd: łatany asfalt obok betonowego placu | Warstwy: kolizje na tle nawierzchni |

![Surfaces: przyczepność jednej tekstury, kratka po kratce](docs/images/preview-surfaces.jpg)

Surfaces: przyczepność jednej tekstury, kratka po kratce. Żółty to gruby asfalt, czerwony to szuter w ubytkach.

**Co potrzeba:** Node.js 20 lub nowszy z npm ([nodejs.org](https://nodejs.org)), Blender 5.3.x z dodatkiem RBR Track Exporter oraz projekt ze `stage.json`. Nie masz jeszcze sceny (`model/stage.blend`)? Zbuduj ją w panelu Build albo poproś agenta o trasę demo. Pierwsze uruchomienie pobiera three.js i trzy czcionki, więc raz potrzebny jest internet.

**Jak uruchomić:** powiedz agentowi *„Otwórz podgląd 3D”* albo wpisz w folderze projektu:

```bash
python3 .claude/skills/agentic-rbr-track-kit/scripts/rbr_preview.py --open
```

Jeśli agent trzyma skille w `.agents/skills/`, podaj w poleceniu ten folder. W Windows wpisz `python` zamiast `python3`. Strona ma adres `http://localhost:5180`, inny port ustawia `--port 5190`. Ctrl+C w terminalu kończy pracę. Gdy skrypt nie znajdzie Blendera, wpisz pełną ścieżkę programu do zmiennej `BLENDER`. Podgląd był uruchamiany tylko na macOS; Windows i Linux są niesprawdzone.

**Co jest w środku** (ekran jest po angielsku):

- widok z góry, swobodny lot i przejazd po trasie: klawisze 1, 2, 3; ruch strzałkami, z Shift pięć razy szybciej; Space rusza i zatrzymuje,
- warstwy (L): kolizje, brake wall, ściany ukrywające (clipping walls), driveline, taśmy, rośliny, kamery powtórek i inne,
- uwagi (U): klikasz miejsce i piszesz, co poprawić. Uwaga trafia do `notes/*.md` ze współrzędnymi i metrem trasy. Możesz wkleić zrzut ekranu (Ctrl+V, na macOS ⌘V) albo dodać plik z obrazem. Potem mówisz agentowi: *„Wykonaj otwarte uwagi”*,
- Surfaces (4): malujesz przyczepność tekstury na siatce 16 x 16. Build z tego korzysta: uruchom *Scene without terrain*, potem eksport,
- Pacenotes (O): opis pilota na trasie i na liście; zmieniasz, dodajesz, zapisujesz. Żeby widzieć nazwy komend swojego pilota, raz skopiuj do projektu pliki tekstowe jego paczki ([jak, po angielsku](skills/agentic-rbr-track-kit/references/scripts.md#pacenotes-panel)). Kit nie zawiera żadnej paczki,
- Build (B): przyciski do przebudowy sceny, eksportu do gry, podmiany samego opisu w ostatnim eksporcie i spakowania zipa. Widać każdy krok i można go zatrzymać. Zip kopiujesz sam: narzędzie nigdy nie pisze do katalogu gry,
- mgła z pogód południowych ostatniego eksportu, kompas, mapka.

Oglądanie, malowanie i pisanie nie zmieniają pliku `.blend` ani eksportu. Robi to dopiero build, który sam uruchomisz. **Przebudowa tworzy scenę od zera**, więc ręczne zmiany z Blendera przepadają; trzymaj je w skryptach projektu. Panel pyta o zgodę, zanim to zrobi.

Zapisy trafiają do `notes/`, `sources/route/grip_paint.json` i `pacenotes/`. Własny folder narzędzia `tools/preview/` jest przy każdym starcie zastępowany.

Kroki budowania są w `tools/build.json`. Nowy projekt dostaje ten plik od razu. W starszym poproś agenta, żeby go dodał razem ze skryptami projektu.

Licencja: [GPL-3.0-or-later](LICENSE). Logotypy i znaki firmowe w `assets/objects/` należą do ich właścicieli.
