"""The fixed fact checklist a draft or course is scored against: 12 topics, 10 facts each.

Each fact is a label and a regex. `python3 scripts/facts.py` downloads the named Wikipedia articles
into data/articles.json and checks that every regex matches its topic's articles, so no fact rests on
memory. Topics marked "tune" were used to choose the stopping rule's threshold; "test" topics were not.
"""

import json
import os
import re
import sys
import time

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
ARTICLES = os.path.join(ROOT, "data", "articles.json")

TOPICS = {
    "the history of the Erie Canal": ("tune", ["Erie Canal"], {
        "opened 1825": r"\b1825\b", "begun 1817": r"\b1817\b", "363 miles": r"\b363\b",
        "DeWitt Clinton": r"Clinton", "Hudson River": r"Hudson", "Lake Erie": r"Lake Erie",
        "Buffalo": r"Buffalo", "Albany": r"Albany", "locks": r"\blocks?\b", "enlargement": r"enlarge"}),
    "how vaccines train the immune system": ("tune", ["Vaccine", "Adaptive immune system"], {
        "Edward Jenner": r"Jenner", "smallpox": r"smallpox", "cowpox": r"cowpox",
        "antibodies": r"antibod", "B cells": r"\bB[- ](?:cell|lymphocyte)", "T cells": r"\bT[- ](?:cell|lymphocyte)",
        "memory cells": r"memory", "antigen": r"antigen", "adjuvant": r"adjuvant", "herd immunity": r"herd immunity"}),
    "the basics of photosynthesis": ("tune", ["Photosynthesis"], {
        "chlorophyll": r"chlorophyll", "chloroplast": r"chloroplast", "thylakoid": r"thylakoid", "stroma": r"stroma",
        "Calvin cycle": r"Calvin", "ATP": r"\bATP\b", "NADPH": r"NADPH", "RuBisCO": r"rubisco",
        "oxygen released": r"oxygen", "C4 or CAM": r"\bC4\b|\bC\u2084|\bCAM\b"}),
    "the French Revolution": ("tune", ["French Revolution"], {
        "1789": r"\b1789\b", "Bastille": r"Bastille", "Estates General": r"Estates[- ]General", "Louis XVI": r"Louis XVI",
        "Robespierre": r"Robespierre", "Reign of Terror": r"\bTerror\b", "Rights of Man": r"Rights of (?:the )?Man",
        "Directory": r"Directory", "Napoleon": r"Napoleon|Bonaparte", "1799": r"\b1799\b"}),
    "how TCP congestion control works": ("tune", ["TCP congestion control"], {
        "slow start": r"slow[- ]start", "congestion window": r"congestion window|cwnd", "AIMD": r"AIMD|additive[- ]increase",
        "ssthresh": r"ssthresh|slow[- ]start threshold", "fast retransmit": r"fast[- ]retransmi",
        "fast recovery": r"fast[- ]recovery", "Reno or Tahoe": r"\bReno\b|\bTahoe\b", "CUBIC": r"\bCUBIC\b",
        "BBR": r"\bBBR\b", "Vegas": r"\bVegas\b"}),
    "the life cycle of stars": ("tune", ["Stellar evolution"], {
        "protostar": r"protostar", "main sequence": r"main[- ]sequence", "red giant": r"red[- ]giant",
        "white dwarf": r"white[- ]dwar", "supernova": r"supernova", "neutron star": r"neutron[- ]star",
        "black hole": r"black[- ]hole", "planetary nebula": r"planetary nebula", "helium fusion": r"helium",
        "brown dwarf": r"brown[- ]dwar"}),
    "the Apollo 11 mission": ("test", ["Apollo 11"], {
        "Armstrong": r"Armstrong", "Aldrin": r"Aldrin", "Collins": r"Collins", "July 20 1969": r"July 20|20 July",
        "Saturn V": r"Saturn V", "Eagle": r"\bEagle\b", "Columbia": r"Columbia", "Tranquility": r"Tranquil+ity",
        "July 16 launch": r"July 16|16 July", "21.5 kg of samples": r"\b21\.5\b|\b47\.5\b"}),
    "the Black Death": ("test", ["Black Death"], {
        "Yersinia pestis": r"Yersinia|Y\. pestis", "1346-1353": r"\b1346\b|\b1347\b", "fleas": r"\bfleas?\b", "rats": r"\brats?\b",
        "bubonic": r"bubonic", "pneumonic": r"pneumonic", "Crimea or Caffa": r"Crimea|Kaffa|Caffa",
        "Genoese": r"Geno(?:a|ese)", "death toll": r"\b50 million|\b25 million|\b75|\b200 million",
        "flagellants or persecution of Jews": r"flagellant|\bJew"}),
    "plate tectonics": ("test", ["Plate tectonics"], {
        "Wegener": r"Wegener", "continental drift": r"continental drift", "lithosphere": r"lithospher",
        "asthenosphere": r"asthenospher", "subduction": r"subduct", "mid-ocean ridge": r"mid-ocean(?:ic)? ridge",
        "transform boundary": r"transform", "seafloor spreading": r"sea[- ]?floor spreading",
        "convergent boundary": r"convergent", "Pangaea": r"Pang(?:a)?ea"}),
    "the construction of the Panama Canal": ("test", ["Panama Canal"], {
        "opened 1914": r"\b1914\b", "French start 1881": r"\b1881\b", "US takeover 1904": r"\b1904\b",
        "de Lesseps": r"Lesseps", "Goethals": r"Goethals", "Gorgas": r"Gorgas", "yellow fever or malaria": r"yellow fever|malaria",
        "Gatun": r"Gat[u\u00fa]n", "Culebra Cut": r"Culebra|Gaillard", "handover 1999": r"\b1999\b"}),
    "the discovery of the structure of DNA": ("test", ["DNA", "Molecular Structure of Nucleic Acids: A Structure for Deoxyribose Nucleic Acid", "Photo 51"], {
        "Watson": r"Watson", "Crick": r"Crick", "Franklin": r"Franklin", "Wilkins": r"Wilkins", "1953": r"\b1953\b",
        "Photo 51": r"Photo(?:graph)? 51", "Chargaff": r"Chargaff", "double helix": r"double[- ]heli",
        "Nobel 1962": r"\b1962\b", "Gosling": r"Gosling"}),
    "the history of the Linux kernel": ("test", ["Linux kernel", "History of Linux"], {
        "Linus Torvalds": r"Torvalds", "1991": r"\b1991\b", "Minix": r"minix", "GNU": r"\bGNU\b", "GPL": r"\bGPL|General Public License",
        "Helsinki": r"Helsinki", "Git": r"\bGit\b", "version 1.0 in 1994": r"\b1994\b", "Tanenbaum": r"Tanenbaum",
        "Android": r"Android"}),
}

# Wikipedia redirects "stellar life cycle" to its article; the offline search needs the words themselves.
ALIASES = {"Stellar evolution": "life cycle of stars, star life cycle"}


def covered(topic: str, text: str) -> set[str]:
    return {k for k, rx in TOPICS[topic][2].items() if re.search(rx, text, re.I if k != "Git" else 0)}


def main() -> int:
    import httpx
    out = {}
    with httpx.Client(timeout=30, headers={"User-Agent": "adk-research-demo/1.0"}) as c:
        for title in sorted({t for _, ts, _ in TOPICS.values() for t in ts}):
            for _ in range(6):
                r = c.get("https://en.wikipedia.org/w/api.php", params={
                "action": "query", "format": "json", "formatversion": 2, "redirects": 1,
                "prop": "extracts|revisions", "rvprop": "ids", "explaintext": 1, "titles": title})
                if r.status_code != 429:
                    break
                time.sleep(min(int(r.headers.get("retry-after", "5")), 60))
            r.raise_for_status()
            p = r.json()["query"]["pages"][0]
            out[title] = {"revid": p["revisions"][0]["revid"], "text": p["extract"], "aliases": ALIASES.get(title, "")}
    os.makedirs(os.path.dirname(ARTICLES), exist_ok=True)
    with open(ARTICLES, "w") as f:
        json.dump(out, f)
    bad = 0
    for topic, (_, titles, facts) in TOPICS.items():
        text = "\n".join(out[t]["text"] for t in titles)
        missing = set(facts) - covered(topic, text)
        bad += len(missing)
        print(f"{len(facts) - len(missing)}/{len(facts)} {topic}" + (f"  MISSING {missing}" if missing else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
