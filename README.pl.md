# agentic-rbr-track-kit

Zestaw, dzięki któremu Twój agent AI pomoże Ci zbudować własny odcinek do **Richard Burns Rally**: od map, LiDAR-u i onboardów do trasy, po której da się jeździć. Działa z każdym agentem, który czyta pliki i uruchamia polecenia.

**Powstał na bazie oficjalnej [dokumentacji RBR Track Exporter](https://richardburnsrally.github.io/blender-track-exporter/introduction.html).** Dodatek i dokumentacja to praca ich autorów. Zestaw nie kopiuje dokumentacji ani przykładowych tras, tylko mówi agentowi, skąd je pobrać.

## Instalacja

Powiedz agentowi:

> Zainstaluj https://github.com/jaroslawfrydrych/agentic-rbr-track-kit w tym projekcie i postępuj według INSTALL.md.

Albo sam:

```bash
npx skills add jaroslawfrydrych/agentic-rbr-track-kit
```

Potem powiedz: *„Przygotuj ten projekt z agentic-rbr-track-kit. Chcę zrobić odcinek w …”*

## Jak to działa

Praca idzie od ogółu do szczegółu, małymi krokami: najpierw siatka dróg i terenu, potem budynki, zieleń, materiały i horyzont, a na końcu sama trasa, cienie i eksport. Po każdym kroku dostajesz zrzuty ekranu i od razu zgłaszasz poprawki, zanim dojdą kolejne detale.

Potrzebujesz Blendera 5.3.x, dodatku RBR Track Exporter 1.0.0-rc.8 i Pythona 3.10+. Sama gra (Windows) jest konieczna tylko do testu.

Instrukcje dla agentów są po angielsku, ale agent rozmawia z Tobą w Twoim języku. Pełny opis: [README.md](README.md).

Licencja: [GPL-3.0-or-later](LICENSE).
