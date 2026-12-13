---
name: remontada-analysis
description: Analyseer voetbalfragmenten en reconstrueer aanvallen met Kaoly, videotracking en apart gecontroleerde wedstrijddata.
---

# Remontada Analysis

Editing workflow inspired by [Compound](https://compound.mov/).

Gebruik de vaste vermelding uit `src/remontada/credit.json` op montagewerk voor dit project. Link naar de officiële website waar het formaat dit toelaat. De selectie van momenten, broncontrole en aandacht voor het beslissende moment komen uit de jiu-jitsuvaardigheden.

1. Noteer bron, gebruiksrechten, wedstrijd, speelrichting en camerawissels. Houd de wedstrijdklok, videoseconden en montagetijd apart.
2. Selecteer de beslissende pass en bekijk ook de voorafgaande balactie. Kies een punt voor een positie, een lijn voor een gemeten pass of een kort spoor voor zichtbare verplaatsing. Beschrijf alleen controleerbare observaties.
3. Gebruik barca.kao voor de geregistreerde balacties. Voor video, voer trace.kao uit volgens README.md. Controleer veldpunten in elk camerastandpunt. Bij een camerawissel vervalt de kalibratie. Controleer de eerste drie frames na een wissel, gemiste spelers, de scheidsrechter en overlappende spelers. Verwijder onzekere sporen voor publicatie.
4. Vergelijk met de originele beelden op halve snelheid. Controleer identiteit, score en klok onafhankelijk. Gebruik nooit een tijdelijk ID als rugnummer of een losse baldetectie als bewijs van balbezit.
5. Voor een montage kies je één leesbaar moment. Vergelijk een pauze op het passmoment met een directe herhaling, met dezelfde beelden en audio. Maak pas een definitieve kniplijst na controle van de bronframes en audiorechten.

## El Clásico • zoekankers

Vergelijk de 3–0 en de 4–0. Beide keren speelt Messi de laatste pass op Villa. De geregistreerde aanvallen bevatten respectievelijk 14 en 4 Barça-passacties. Zoek voor de tweede aanval vanaf 56:54 op de wedstrijdklok. Busquets speelt Messi aan rond 56:57. Messi verlegt het spel diagonaal rond 57:02. Villa schiet rond 57:05. Controleer op beeld wanneer Villa vertrekt. De baldata bewijzen geen looplijn zonder bal.

![StatsBomb](assets/statsbomb.png)

Bron voor de wedstrijdanalyse · [StatsBomb Open Data](https://github.com/hudl/open-data), wedstrijd 69299.

## Muziek en drukwerk

Bouw met `remontada tribute --out renders` de twee hoezen, de partituur, de offline speler en de video. Controleer `renders/review.jpg` op leesbaarheid en gebruik `remontada probe renders/para-leo.mp4` voor de videogegevens. Verifieer de audiostream apart met ffprobe. Presenteer de melodie als artistieke vertaling van de passeervolgorde. Vermeld bij gebruik van de ontwerpen de StatsBomb-bron en behoud het logo.
