![agentic-rbr-track-kit](docs/images/banner.png)

# agentic-rbr-track-kit

Zestaw, dzięki któremu Twój agent AI pomoże Ci zbudować własny odcinek do **Richard Burns Rally**: od map, LiDAR-u i onboardów do trasy, po której da się jeździć. Działa z każdym agentem, który czyta pliki i uruchamia polecenia.

**Powstał na bazie oficjalnej [dokumentacji RBR Track Exporter](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).** Dodatek i dokumentacja to praca ich autorów. Zestaw nie kopiuje dokumentacji ani przykładowych tras, tylko mówi agentowi, skąd je pobrać.

## Przykładowy projekt: Służewiec, Warszawa

Zestaw wyrósł z pracy nad tym odcinkiem: 5,4 km asfaltu wokół toru wyścigów konnych, na wzór Rajdu Barbórka 2021. To rendery sceny z Blendera, z dodanym w tle zachmurzonym niebem.

| | |
|---|---|
| ![Szykana z opon w alei](docs/images/sluzewiec-chicane.jpg) | ![Stara trybuna](docs/images/sluzewiec-old-stand.jpg) |
| Szykana z opon w alei | Stara trybuna |
| ![Zużyta kostka przy nowej trybunie](docs/images/sluzewiec-new-stand.jpg) | ![Brama oznaczona oponami i taśmą](docs/images/sluzewiec-gate.jpg) |
| Zużyta kostka przy nowej trybunie | Brama oznaczona oponami i taśmą |
| ![Styk płyt, asfaltu i trawy](docs/images/sluzewiec-tyres.jpg) | ![Stare oznakowanie przy wysepce](docs/images/sluzewiec-island.jpg) |
| Styk płyt, asfaltu i trawy | Stare oznakowanie przy wysepce |
| ![Łuk za pierwszą bramą](docs/images/sluzewiec-benches.jpg) | ![Nowa trybuna oczami kibica](docs/images/sluzewiec-spectator.jpg) |
| Łuk za pierwszą bramą | Nowa trybuna oczami kibica |

Samej trasy nie ma w tym repozytorium. Dane mapowe: GUGiK (geoportal.gov.pl), © autorzy OpenStreetMap. Tekstury drzew na renderach pochodzą z oryginalnej gry i nie są częścią zestawu.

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

W kicie są też gotowe obiekty: rajdowe E46 Compact, sześć innych pojazdów low poly, tablice rajdowe oraz banery Frydrych Racing i MotoDesk (stojące i wiszące).

![Przykładowe obiekty](docs/images/example-objects.jpg)

Potrzebujesz Blendera 5.3.x, dodatku RBR Track Exporter 1.0.0-rc.8 i Pythona 3.10+. Sama gra (Windows) jest konieczna tylko do testu.

Instrukcje dla agentów są po angielsku, ale agent rozmawia z Tobą w Twoim języku. Pełny opis: [README.md](README.md).

Licencja: [GPL-3.0-or-later](LICENSE). Logotypy i znaki firmowe w `assets/objects/` należą do ich właścicieli.
