import json
import re
import time
import unicodedata
from datetime import datetime
from pathlib import Path

import requests

# West-Vlaamse damesreeksen die op de website getoond worden.
REEKSEN = {
    "1e Provinciale": "CHP_135374",
    "2e Provinciale": "CHP_135380",
    "3e Provinciale A": "CHP_135716",
}

API_URL = "https://datalake-prod2018.rbfa.be/graphql"
MATCH_DETAIL_HASH = "e4194e20528d04a046bd71ea20a044dbd445144b1104f5e6f5992cfdcf43a793"

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "User-Agent": "Mozilla/5.0",
    "Origin": "https://voetbalvlaanderen.be",
    "Referer": "https://voetbalvlaanderen.be/",
}

# De kalenderquery gebruikt de GraphQL-query zelf. De wedstrijdfiche gebruikt
# de persisted-query-hash die werd afgelezen uit de officiële webpagina.
QUERY_CALENDAR = """
query GetSeriesCalendar($seriesId: ID!, $language: Language!) {
  seriesCalendar(seriesId: $seriesId, language: $language) {
    id
    state
    homeTeam { name }
    awayTeam { name }
  }
}
"""


def post_graphql(payload):
    response = requests.post(
        API_URL, json=payload, headers=HEADERS, timeout=30
    )
    response.raise_for_status()

    content_type = response.headers.get("Content-Type", "")
    if "json" not in content_type.lower():
        sample = response.text[:250].replace("\n", " ")
        raise RuntimeError(
            "De server gaf geen JSON terug. "
            f"Content-Type={content_type!r}; antwoord begint met: {sample!r}"
        )

    data = response.json()
    if data.get("errors"):
        raise RuntimeError(f"GraphQL-fout: {data['errors']}")
    return data


def get_calendar(series_id):
    payload = {
        "operationName": "GetSeriesCalendar",
        "variables": {"seriesId": series_id, "language": "nl"},
        "query": QUERY_CALENDAR,
    }
    result = post_graphql(payload)
    matches = result.get("data", {}).get("seriesCalendar")
    if matches is None:
        raise RuntimeError("De kalenderquery gaf geen seriesCalendar terug.")
    return matches


def get_match_detail(match_id):
    payload = {
        "operationName": "GetMatchDetail",
        "variables": {"matchId": str(match_id), "language": "nl"},
        "extensions": {
            "persistedQuery": {
                "version": 1,
                "sha256Hash": MATCH_DETAIL_HASH,
            }
        },
    }
    result = post_graphql(payload)
    detail = result.get("data", {}).get("matchDetail")
    if not detail:
        raise RuntimeError(f"Geen matchDetail ontvangen voor wedstrijd {match_id}.")
    return detail


def clean_name(value):
    value = unicodedata.normalize("NFKC", str(value or ""))
    return re.sub(r"\s+", " ", value).strip()


def player_name(player):
    if not isinstance(player, dict):
        return ""
    return clean_name(
        f"{player.get('firstName', '')} {player.get('lastName', '')}"
    )


def player_key(team_id, player):
    name = player_name(player)
    if not name:
        return None
    # In de ontvangen wedstrijdfiche is geen spelers-ID zichtbaar.
    # Team + volledige naam vormt daarom de tijdelijke stabiele sleutel.
    return f"{team_id}:{name.casefold()}"


def ensure_player(players, team_id, team_name, league, player):
    key = player_key(team_id, player)
    if not key:
        return None
    if key not in players:
        players[key] = {
            "id": key,
            "naam": player_name(player),
            "club": team_name,
            "reeks": league,
            "wedstrijden": 0,
            "doelpunten": 0,
            "geel": 0,
            "rood": 0,
            "_matches": set(),
            "_event_keys": set(),
        }
    return players[key]


def add_player_events(record, player, match_id):
    if not record or not isinstance(player, dict):
        return

    for index, event in enumerate(player.get("events") or []):
        if not isinstance(event, dict):
            continue
        event_type = str(event.get("type") or "").lower()
        minute = event.get("minute")
        signature = (str(match_id), event_type, str(minute), index)
        if signature in record["_event_keys"]:
            continue
        record["_event_keys"].add(signature)

        if "own" in event_type or "og" == event_type:
            continue
        if "goal" in event_type or "score" in event_type:
            record["doelpunten"] += 1
        elif "yellow" in event_type:
            record["geel"] += 1
        elif "red" in event_type:
            record["rood"] += 1


def add_appearance(record, match_id):
    if record is not None:
        record["_matches"].add(str(match_id))
        record["wedstrijden"] = len(record["_matches"])


def process_match(detail, league, match_id, players):
    teams = {
        "home": detail.get("homeTeam") or {},
        "away": detail.get("awayTeam") or {},
    }

    # Basisspeelsters: lineup bevat per rij een home- en/of away-speelster.
    for grouped in detail.get("lineup") or []:
        if not isinstance(grouped, dict):
            continue
        for side in ("home", "away"):
            player = grouped.get(side)
            if not isinstance(player, dict):
                continue
            team = teams[side]
            record = ensure_player(
                players, team.get("id", side), team.get("name", "Onbekend"),
                league, player
            )
            add_appearance(record, match_id)
            add_player_events(record, player, match_id)

    # Ook de speelsters op de bank doorlopen voor hun eventuele kaart-/goaldata.
    substitutes = detail.get("substitutes") or []
    substitute_lookup = {}
    for grouped in substitutes:
        if not isinstance(grouped, dict):
            continue
        for side in ("home", "away"):
            player = grouped.get(side)
            if not isinstance(player, dict):
                continue
            team = teams[side]
            record = ensure_player(
                players, team.get("id", side), team.get("name", "Onbekend"),
                league, player
            )
            substitute_lookup[(side, player_name(player).casefold())] = record
            add_player_events(record, player, match_id)

    # Alleen een expliciete gebeurtenis kind='in' telt als invalbeurt.
    for grouped_event in detail.get("events") or []:
        if not isinstance(grouped_event, dict):
            continue
        for side in ("home", "away"):
            for event in grouped_event.get(side) or []:
                if not isinstance(event, dict):
                    continue
                if str(event.get("kind") or "").lower() != "in":
                    continue
                name = player_name(event)
                record = substitute_lookup.get((side, name.casefold()))
                if record is None:
                    team = teams[side]
                    record = ensure_player(
                        players, team.get("id", side),
                        team.get("name", "Onbekend"), league, event
                    )
                add_appearance(record, match_id)


def main():
    players = {}
    total_matches = 0

    for league, series_id in REEKSEN.items():
        print(f"Kalender ophalen: {league}")
        matches = get_calendar(series_id)
        finished = [
            match for match in matches
            if str(match.get("state") or "").lower() in {"finished", "finishedwithresult"}
        ]
        print(f"  {len(finished)} afgewerkte wedstrijden gevonden.")

        for match in finished:
            match_id = match.get("id")
            if not match_id:
                continue
            detail = get_match_detail(match_id)
            process_match(detail, league, match_id, players)
            total_matches += 1
            time.sleep(0.5)

    result = []
    for player in players.values():
        player.pop("_matches", None)
        player.pop("_event_keys", None)
        appearances = player["wedstrijden"]
        player["gemiddelde"] = round(
            player["doelpunten"] / appearances, 2
        ) if appearances else 0.0
        # Geen geselecteerde wissels zonder basisplaats of invalbeurt opnemen.
        if appearances:
            result.append(player)

    result.sort(
        key=lambda item: (
            item["doelpunten"], item["gemiddelde"], item["naam"].casefold()
        ),
        reverse=True,
    )

    output = {
        "laatste_update": datetime.now().strftime("%d-%m-%Y %H:%M"),
        "speelsters": result,
        "bron": "Voetbal Vlaanderen wedstrijdbladen",
        "wedstrijden_verwerkt": total_matches,
    }

    # Schrijf pas op het einde: bij een API-fout blijft het vorige data.json intact.
    output_path = Path(__file__).with_name("data.json")
    temporary_path = output_path.with_suffix(".json.tmp")
    temporary_path.write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    temporary_path.replace(output_path)

    print(
        f"Klaar: {len(result)} speelsters uit {total_matches} "
        "afgewerkte wedstrijden opgeslagen."
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        print(f"STOP: gegevens niet bijgewerkt. {error}")
        raise
