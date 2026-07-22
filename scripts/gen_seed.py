"""Deterministically generate data/seed_firms.json.

Produces >= 5 qualifying personal-injury firms per configured state so the
offline `run --source seed` demonstrates the >=5-per-state coverage target.
Data is clearly synthetic (example.test domains, 555 phone numbers) — it is
demo/seed data, not represented as real firms.
"""

import json
from pathlib import Path

STATES = {
    "ca": {"area": ["213", "619", "408", "415", "916"],
           "cities": ["Los Angeles", "San Diego", "San Jose", "San Francisco", "Sacramento"],
           "zips": ["90017", "92101", "95113", "94105", "95814"]},
    "tx": {"area": ["713", "214", "512", "210", "817"],
           "cities": ["Houston", "Dallas", "Austin", "San Antonio", "Fort Worth"],
           "zips": ["77002", "75201", "78701", "78205", "76102"]},
    "fl": {"area": ["305", "407", "813", "904", "954"],
           "cities": ["Miami", "Orlando", "Tampa", "Jacksonville", "Fort Lauderdale"],
           "zips": ["33131", "32801", "33602", "32202", "33301"]},
    "ny": {"area": ["212", "716", "585", "518", "315"],
           "cities": ["New York", "Buffalo", "Rochester", "Albany", "Syracuse"],
           "zips": ["10007", "14202", "14604", "12207", "13202"]},
    "il": {"area": ["312", "630", "331", "217", "309"],
           "cities": ["Chicago", "Aurora", "Naperville", "Springfield", "Peoria"],
           "zips": ["60602", "60505", "60540", "62701", "61602"]},
}

# Five firm templates per state slot; each rotates practice areas + size.
NAME_TEMPLATES = [
    "{city} Injury Law Partners",
    "{last1} & {last2} Trial Attorneys",
    "{city} Personal Injury Group",
    "{last1}, {last2} & Associates",
    "Guardian {city} Accident Lawyers",
]
# A distinct surname pool per state so firm names don't collide across states.
LASTS_BY_STATE = {
    "ca": [("Bennett", "Ortiz"), ("Harmon", "Vasquez"), ("Coleman", "Nakamura"),
           ("Rivera", "Stein"), ("Donovan", "Park")],
    "tx": [("Callahan", "Reyes"), ("Whitfield", "Munoz"), ("Barrett", "Tran"),
           ("Salazar", "Kline"), ("Mercer", "Ibrahim")],
    "fl": [("Alvarez", "Boone"), ("Delgado", "Frost"), ("Castellano", "Webb"),
           ("Marino", "Quinn"), ("Escobar", "Lang")],
    "ny": [("Kaplan", "Russo"), ("Feldman", "Nguyen"), ("O'Brien", "Serrano"),
           ("Weiss", "Patel"), ("Lombardi", "Cole")],
    "il": [("Novak", "Adeyemi"), ("Schultz", "Ramos"), ("Kowalski", "Bhatt"),
           ("Fischer", "Okafor"), ("Petrov", "Diaz")],
}
PA_SETS = [
    ["personal injury", "car accident", "wrongful death"],
    ["personal injury", "truck accident", "medical malpractice"],
    ["personal injury", "premises liability", "slip and fall"],
    ["personal injury", "motorcycle accident", "product liability"],
    ["personal injury", "nursing home abuse", "brain injury"],
]
LAWYERS = [4, 2, 7, 3, 5]
HEADCOUNTS = [14, 6, 25, 11, 18]
FOUNDED = [2006, 2014, 1999, 2010, 2018]


def build():
    firms = []
    for st, meta in STATES.items():
        for i in range(5):
            city = meta["cities"][i]
            last1, last2 = LASTS_BY_STATE[st][i]
            name = NAME_TEMPLATES[i].format(city=city, last1=last1, last2=last2)
            phone = f"({meta['area'][i]}) 555-0{100 + i:03d}"
            lc = LAWYERS[i]
            attorneys = [{"name": f"{last1} Attorney {n+1}", "title": "Attorney"}
                         for n in range(lc)]
            firms.append({
                "name": name,
                "website": f"https://example-{st}{i}.test",
                "phone": phone,
                "address": f"{100 + i * 10} Main St, {city}, {st.upper()} {meta['zips'][i]}",
                "city": city,
                "state": st,
                "zip_code": meta["zips"][i],
                "practice_areas": PA_SETS[i],
                "states_practiced": [st],
                "founded_year": FOUNDED[i],
                "headcount_total": HEADCOUNTS[i],
                "lawyer_count": lc,
                "attorneys": attorneys,
            })
    return firms


if __name__ == "__main__":
    out = Path(__file__).resolve().parent.parent / "data" / "seed_firms.json"
    out.write_text(json.dumps(build(), indent=2) + "\n")
    print(f"Wrote {out} ({len(build())} firms)")
