"""Manage the read-only T-Echo 1 card on HOME's existing LoRaWAN page."""

import argparse
import json
from pathlib import Path
from urllib.request import Request, urlopen

from openhab_sanity_check import BASE, get, token

PAGE = "/ui/components/ui:page/lorawan"
PAGE_SOURCE = Path(__file__).resolve().parents[1] / "file-config/managed-exceptions/lorawan.json"


def project_cards(page):
    matches = [
        block["slots"]["default"] for block in page["slots"]["default"]
        if block.get("component") == "oh-block"
        and block.get("config", {}).get("title") == "Project sensors"
    ]
    if page.get("uid") != "lorawan" or len(matches) != 1:
        raise ValueError("Expected the existing LoRaWAN page with one Project sensors block")
    return matches[0]


def numbered_cards(cards):
    return [
        card for card in cards
        if any(row.get("config", {}).get("footer") == "t-echo-1"
               for row in card.get("slots", {}).get("default", []))
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["install", "verify", "remove"])
    args = parser.parse_args()
    [fragment] = numbered_cards(project_cards(json.loads(PAGE_SOURCE.read_text())))
    page = get(PAGE)
    cards = project_cards(page)
    matches = numbered_cards(cards)
    if matches and matches != [fragment]:
        raise ValueError("Existing t-echo-1 card differs from the repository fragment")

    if args.mode == "verify":
        if not matches:
            raise ValueError("T-Echo 1 card is missing")
    elif args.mode == "install" and not matches:
        cards.append(fragment)
    elif args.mode == "remove" and matches:
        cards.remove(fragment)
    else:
        print(f"LoRaWAN Project sensors: {args.mode} already applied")
        return

    if args.mode != "verify":
        request = Request(BASE + PAGE, data=json.dumps(page).encode(), method="PUT", headers={
            "Authorization": "Bearer " + token(),
            "Content-Type": "application/json",
        })
        with urlopen(request, timeout=10):
            pass
        updated = get(PAGE)
        if updated["slots"] != page["slots"] or updated["config"] != page["config"]:
            raise ValueError("LoRaWAN page did not round-trip with the expected components")
    print(f"LoRaWAN Project sensors: {args.mode} confirmed")


if __name__ == "__main__":
    main()
