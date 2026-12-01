# Damesvoetbal West-Vlaanderen – nieuwe website

## Bestanden
- `index.html`: pagina en structuur
- `styles.css`: moderne, responsive vormgeving
- `app.js`: filters, rangschikking en berekeningen
- `data.json`: gegevensbestand (behoud je bestaande bestand)

## Installeren in je bestaande GitHub-project
1. Download en unzip dit pakket.
2. Open je repository `landerviaene/damesvoetbal-wvl`.
3. Upload/vervang `index.html`, `styles.css` en `app.js` in de hoofdmap.
4. Behoud je bestaande `data.json` in de hoofdmap.
5. Commit de wijzigingen.
6. Wacht tot GitHub Pages klaar is en open je website.

## Belangrijk over de data
De meegeleverde data.json is alleen een kopie van het aangeleverde bestand. Die bevat momenteel één record met ID `demo-1`. De website herkent dit en toont een waarschuwing. Dit is geen volledige of geverifieerde officiële statistiekendataset.

De `fetch_stats.py` uit het bestaande project is niet aangepast. De RBFA/Akamai-reactie `Access Denied` moet eerst via een toegelaten gegevensroute worden opgelost. De website doet geen pogingen om die beveiliging te omzeilen.

## Gegevensformaat
De frontend verwacht:
{
  "laatste_update": "01-12-2026 09:00",
  "speelsters": [
    {
      "id": "unieke-id",
      "naam": "Naam speelster",
      "club": "Clubnaam",
      "reeks": "1e Provinciale",
      "wedstrijden": 10,
      "doelpunten": 6,
      "gemiddelde": 0.6,
      "geel": 0,
      "rood": 0
    }
  ]
}

Historische seizoenen kunnen later toegevoegd worden met een expliciet veld `seizoen` per speelster of met een geneste datastructuur. Tot die tijd toont de website voor 2025–2026 bewust dat historische gegevens nog niet beschikbaar zijn.
