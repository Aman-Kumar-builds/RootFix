"""Synthetic grievance data generator for RootFix (~1,500 multilingual records)."""
import random
from datetime import datetime, timedelta
from typing import Dict, List, Tuple

from privacy import redact_pii

# District -> Block -> (lat, lon) centered around Bhopal, Madhya Pradesh (block-level only)
LOCATIONS: Dict[str, Dict[str, Tuple[float, float]]] = {
    "Bhopal": {
        "Kolar": (23.1750, 77.4170),
        "Huzur": (23.2599, 77.4126),
        "Berasia": (23.6350, 77.4340),
        "Phanda": (23.2190, 77.2210),
        "Bairagarh": (23.2740, 77.3380),
    },
    "Sehore": {
        "Ashta": (23.0210, 76.7210),
        "Ichhawar": (23.0180, 77.0150),
        "Budhni": (22.7750, 77.6740),
    },
    "Raisen": {
        "Mandideep": (23.0950, 77.5150),
        "Obaidullaganj": (22.9900, 77.5600),
        "Gairatganj": (23.4010, 78.2170),
    },
    "Vidisha": {
        "Sanchi": (23.4860, 77.7390),
        "Gyaraspur": (23.6660, 77.9670),
    },
    "Rajgarh": {
        "Biaora": (23.9080, 76.9150),
        "Narsinghgarh": (23.7040, 77.0920),
    },
}

CATEGORY_TO_DEPT = {
    "Water Supply": "PHE / Jal Nigam",
    "Electricity": "MPMKVVCL Power",
    "Ration / PDS": "Food & Civil Supplies",
    "Streetlights": "Municipal Lighting",
    "Roads & Drainage": "Public Works (PWD)",
    "Sanitation": "Swachhata Mission",
    "Bribery / Corruption": "Vigilance & Admin",
}

# Imbalanced category weights (Water, Electricity, Ration dominate; Sanitation & Bribery are rare)
CATEGORY_WEIGHTS = [
    ("Water Supply", 0.28),
    ("Electricity", 0.24),
    ("Ration / PDS", 0.18),
    ("Streetlights", 0.14),
    ("Roads & Drainage", 0.105),
    ("Sanitation", 0.04),
    ("Bribery / Corruption", 0.015),
]

TEMPLATES: Dict[str, List[str]] = {
    "Water Supply": [
        "No water supply in our ward for 4 days, pipeline is leaking near main road.",
        "पानी की सप्लाई band hai 3 din se, nal mein ganda paani aa raha hai.",
        "पाइपलाइन फटने से सड़क पर पानी भर रहा है और घरों में पानी नहीं आ रहा।",
        "Water pressure is extremely low in morning hours, handpump also broken.",
        "Paani ki tanki kharab hai aur main pipe se leakage ho raha hai.",
        "पेयजल आपूर्ति पूरी तरह ठप है, कृपया टूटी पाइपलाइन की मरम्मत कराएं।",
        "Dirty contaminated water coming from tap since last week, health risk.",
    ],
    "Electricity": [
        "Bijli nahi aa rahi since 3 days, transformer keeps tripping every evening.",
        "Frequent power cuts and low voltage damaging appliances in our block.",
        "बिजली का ट्रांसफार्मर बार-बार जल रहा है, 18 घंटे कटौती हो रही है।",
        "Overhead power cable is hanging dangerously low, spark issue during rain.",
        "Light bilkul nahi hai raat ko, feeder line fault not fixed properly.",
        "वोल्टेज बहुत कम आता है और रात भर बिजली गुल रहती है।",
        "Electricity meter faulty and transformer overload causing daily outage.",
    ],
    "Ration / PDS": [
        "Ration not received this month, dealer says biometric PoS machine is offline.",
        "राशन डीलर पूरा अनाज नहीं दे रहा और अंगूठा लगाने के बाद भी गेहूं कम देता है।",
        "Dealer closed ration shop early, POS server error every time we visit.",
        "कोटेदार ने राशन वितरण बंद कर रखा है, गरीब परिवारों को अनाज नहीं मिल रहा।",
        "Ration card linked properly still dealer says stock finished.",
        "राशन नहीं मिला दो महीने से, मशीन में नेटवर्क समस्या बताई जा रही है।",
    ],
    "Streetlights": [
        "Streetlights on main market road are not working for 2 weeks, very dark at night.",
        "गली की स्ट्रीट लाइट खराब पड़ी है, रात में चलना मुश्किल हो गया है।",
        "LED streetlight pole broken and timer switch failed across whole lane.",
        "Streat light band hai 10 din se, school aur hospital road par andhera hai.",
        "सड़क की लाइटें कई दिनों से बंद हैं, दुर्घटना का डर बना रहता है।",
        "Repeatedly closed complaint but streetlights still not glowing at night.",
    ],
    "Roads & Drainage": [
        "Main road has deep potholes and waterlogging after light rain.",
        "नाली जाम होने से गंदा पानी सड़क और घरों के सामने बह रहा है।",
        "सड़क पूरी तरह टूट चुकी है, एम्बुलेंस भी अंदर नहीं आ पाती।",
        "Nali ki safai nahi hui mahino se, road par kachra aur paani jama hai.",
        "Broken culvert near chowk causing traffic jam and accidents.",
    ],
    "Sanitation": [
        "Garbage collection van has not visited for 10 days, foul smell everywhere.",
        "मोहल्ले में कूड़े का ढेर लगा है, सफाई कर्मचारी नहीं आ रहे।",
        "Kachra uthane wali gadi nahi aati aur dustbin overflow ho raha hai.",
        "Public toilet clogged and uncleaned near bus stand.",
    ],
    "Bribery / Corruption": [
        "Official demanded extra money (rishwat) to approve ration card correction.",
        "कनेक्शन पास करने के लिए अवैध पैसे की मांग की जा रही है।",
        "Bribe asked by local staff for issuing birth certificate and clearing file.",
        "Kaam karne ke liye rishwat maangi ja rahi hai, bina paise file aage nahi badhti.",
    ],
}

VAGUE_CLOSURES = [
    "resolved",
    "done",
    "checked",
    "ok",
    "thik kar diya",
    "issue solved",
    "closed as per report",
    "dekh liya gaya",
]

GOOD_CLOSURES: Dict[str, List[str]] = {
    "Water Supply": [
        "Replaced damaged 100mm sluice valve and welded leaking pipeline joint; pressure restored to normal.",
        "Flushed contaminated line, repaired main distribution pipe leak, and verified chlorine levels.",
        "Installed new booster pump coupling and repaired handpump cylinder; water supply verified.",
    ],
    "Electricity": [
        "Upgraded overloaded 100kVA transformer oil and replaced burnt LT fuse set; load balanced.",
        "Replaced damaged 11kV insulator and tightened jumper connections on feeder line.",
        "Installed new ABC cable span and stabilized phase voltage across all feeders.",
    ],
    "Ration / PDS": [
        "Synced e-PoS device with NIC server, audited dealer stock register, and distributed pending ration.",
        "Issued warning to fair price shop dealer, restored offline PoS SIM, and completed distribution.",
    ],
    "Streetlights": [
        "Replaced 18 faulty LED drivers, repaired automatic timer contactor, and tested all poles.",
        "Restored underground streetlight cable fault and replaced damaged MCB at feeder pillar.",
    ],
    "Roads & Drainage": [
        "Desilted 300m storm drain using JCB and patched potholes with bitumen mix.",
        "Rebuilt broken culvert slab and cleared blocked drainage chamber.",
    ],
    "Sanitation": [
        "Deployed additional tipper vehicle, cleared accumulated waste, and restored daily roster.",
    ],
    "Bribery / Corruption": [
        "Referred to district vigilance inquiry committee, suspended involved staff pending audit, and processed file.",
    ],
}

FAKE_NAMES = [
    "Ramesh Kumar", "Sunita Devi", "Anil Verma", "Priya Sharma", "Suresh Yadav",
    "Meena Kumari", "Rajesh Gupta", "Kavita Singh", "Manoj Tiwari", "Rekha Mishra",
]
FAKE_PHONES = [
    "9876543210", "+91 98123-45678", "9765432109", "9415012345", "8899776655",
]
FAKE_ADDRESSES = [
    "H.No. 42, Gandhi Nagar, Near Shiv Temple",
    "Plot No. 18, Shastri Colony",
    "Ward No. 7, Patel Nagar",
    "House No. 105, Azad Vihar, Opp. Primary School",
]


def _maybe_inject_pii(rng: random.Random, text: str) -> str:
    if rng.random() < 0.22:
        name = rng.choice(FAKE_NAMES)
        phone = rng.choice(FAKE_PHONES)
        addr = rng.choice(FAKE_ADDRESSES)
        style = rng.choice([0, 1, 2])
        if style == 0:
            return f"My name is {name}, phone {phone}. {addr}. {text}"
        elif style == 1:
            return f"{name} ({phone}) {addr} se bol raha hoon: {text}"
        else:
            return f"Complainant: {name}, mob {phone}. {text}"
    return text


def generate_synthetic_complaints(total: int = 1500, seed: int = 42) -> List[Dict]:
    """
    Generate ~1,500 realistic, imbalanced, multilingual synthetic complaints
    over 6 months (2026-06-01 to 2026-11-30) with planted root-cause patterns.
    """
    rng = random.Random(seed)
    start_date = datetime(2026, 6, 1)
    end_date = datetime(2026, 11, 30)
    total_days = (end_date - start_date).days

    records: List[Dict] = []
    cid = 1

    def add_record(
        text_raw: str,
        category: str,
        district: str,
        block: str,
        created_dt: datetime,
        status: str,
        reopened: str,
        repeat_of: str,
        resolution_note: str,
    ) -> str:
        nonlocal cid
        rec_id = f"GRV-2026-{cid:04d}"
        cid += 1
        redacted_text, _ = redact_pii(text_raw)
        lat, lon = LOCATIONS[district][block]
        # Slight jitter within block (~500m) for visual clarity while staying at block level
        lat_j = round(lat + rng.uniform(-0.004, 0.004), 5)
        lon_j = round(lon + rng.uniform(-0.004, 0.004), 5)
        records.append({
            "id": rec_id,
            "text": redacted_text,
            "department": CATEGORY_TO_DEPT[category],
            "district": district,
            "block": block,
            "category": category,
            "created_date": created_dt.strftime("%Y-%m-%d"),
            "status": status,
            "reopened": reopened,
            "repeat_of": repeat_of,
            "resolution_note": resolution_note,
            "latitude": lat_j,
            "longitude": lon_j,
        })
        return rec_id

    # --- PLANTED PATTERN 1 (Demo Story): Kolar block, Bhopal -> 40 water complaints in Jun-Aug 2026, drops to 4 in Sep-Nov ---
    kolar_water_ids: List[str] = []
    kolar_msgs = [
        "Kolar main pipeline leaking near sector 4, no water supply for 3 days.",
        "कोलार ब्लॉक में मुख्य पाइपलाइन लीक है, नल में पानी नहीं आ रहा।",
        "Paani nahi aa raha Kolar mein, main valve rusted and broken.",
        "Dirty water and zero pressure in Kolar due to faulty distribution pipe.",
    ]
    for i in range(40):
        day_offset = rng.randint(0, 90)  # Jun - Aug 2026
        dt = start_date + timedelta(days=day_offset)
        raw = _maybe_inject_pii(rng, rng.choice(kolar_msgs))
        is_repeat = i > 4 and rng.random() < 0.65
        rep_of = rng.choice(kolar_water_ids) if is_repeat else ""
        note = rng.choice(VAGUE_CLOSURES) if rng.random() < 0.7 else GOOD_CLOSURES["Water Supply"][0]
        rec_id = add_record(
            raw, "Water Supply", "Bhopal", "Kolar", dt,
            "Closed", "yes" if is_repeat else "no", rep_of, note
        )
        kolar_water_ids.append(rec_id)

    # Post-intervention (Sep-Nov 2026): sharp drop to just 4 minor complaints
    for i in range(4):
        day_offset = rng.randint(95, total_days)
        dt = start_date + timedelta(days=day_offset)
        add_record(
            "Minor tap joint drip reported after new pipeline commissioning.",
            "Water Supply", "Bhopal", "Kolar", dt,
            "Closed", "no", "", GOOD_CLOSURES["Water Supply"][0]
        )

    # --- PLANTED PATTERN 2 (Emerging 3x Hotspot): Mandideep block, Raisen -> water surge in last 14 days ---
    mandideep_ids: List[str] = []
    for i in range(6):
        dt = start_date + timedelta(days=rng.randint(10, 155))
        rid = add_record(
            rng.choice(TEMPLATES["Water Supply"]),
            "Water Supply", "Raisen", "Mandideep", dt,
            "Closed", "no", "", rng.choice(GOOD_CLOSURES["Water Supply"])
        )
        mandideep_ids.append(rid)
    for i in range(28):
        dt = end_date - timedelta(days=rng.randint(0, 13))
        raw = _maybe_inject_pii(rng, "Overhead tank pump motor burnt in Mandideep, pani ki supply 5 din se band hai.")
        is_rep = i > 3 and rng.random() < 0.55
        add_record(
            raw, "Water Supply", "Raisen", "Mandideep", dt,
            rng.choice(["Open", "In Progress", "Closed"]),
            "yes" if is_rep else "no",
            rng.choice(mandideep_ids) if is_rep else "",
            rng.choice(VAGUE_CLOSURES) if rng.random() < 0.6 else ""
        )

    # --- PLANTED PATTERN 3 (Ration Repeat): Bhopal (Berasia & Phanda) -> ration complaints return after closure ---
    bhopal_ration_ids: List[str] = []
    ration_msgs = [
        "Ration dealer biometric PoS machine offline again, ration not received.",
        "राशन डीलर अंगूठा मशीन खराब बताकर अनाज नहीं दे रहा है।",
        "Ration complaint closed without giving wheat/rice, same issue again.",
    ]
    for i in range(55):
        blk = "Berasia" if i % 2 == 0 else "Phanda"
        dt = start_date + timedelta(days=rng.randint(0, total_days))
        raw = _maybe_inject_pii(rng, rng.choice(ration_msgs))
        is_rep = i > 6 and rng.random() < 0.72
        rep_of = rng.choice(bhopal_ration_ids) if is_rep else ""
        note = rng.choice(VAGUE_CLOSURES) if is_rep else rng.choice(GOOD_CLOSURES["Ration / PDS"])
        rid = add_record(
            raw, "Ration / PDS", "Bhopal", blk, dt,
            "Closed" if rng.random() < 0.8 else "Open",
            "yes" if is_rep else "no",
            rep_of, note
        )
        bhopal_ration_ids.append(rid)

    # --- PLANTED PATTERN 4 (Vague Closure Streetlights): Huzur, Bhopal ---
    huzur_light_ids: List[str] = []
    for i in range(48):
        dt = start_date + timedelta(days=rng.randint(0, total_days))
        raw = _maybe_inject_pii(rng, rng.choice(TEMPLATES["Streetlights"]))
        is_rep = i > 5 and rng.random() < 0.68
        rep_of = rng.choice(huzur_light_ids) if is_rep else ""
        note = rng.choice(VAGUE_CLOSURES)  # All vague closures!
        rid = add_record(
            raw, "Streetlights", "Bhopal", "Huzur", dt,
            "Closed", "yes" if is_rep else "no", rep_of, note
        )
        huzur_light_ids.append(rid)

    # --- PLANTED PATTERN 5 (Transformer Overload): Sanchi, Vidisha ---
    sanchi_elec_ids: List[str] = []
    for i in range(45):
        dt = start_date + timedelta(days=rng.randint(0, total_days))
        raw = _maybe_inject_pii(rng, rng.choice(TEMPLATES["Electricity"]))
        is_rep = i > 5 and rng.random() < 0.58
        rep_of = rng.choice(sanchi_elec_ids) if is_rep else ""
        note = rng.choice(VAGUE_CLOSURES) if rng.random() < 0.55 else rng.choice(GOOD_CLOSURES["Electricity"])
        rid = add_record(
            raw, "Electricity", "Vidisha", "Sanchi", dt,
            "Closed" if rng.random() < 0.82 else "In Progress",
            "yes" if is_rep else "no", rep_of, note
        )
        sanchi_elec_ids.append(rid)

    # --- FILL REMAINING UP TO ~1,500 WITH REALISTIC IMBALANCED DISTRIBUTION ---
    cats = [c for c, _ in CATEGORY_WEIGHTS]
    weights = [w for _, w in CATEGORY_WEIGHTS]
    all_pairs = [(d, b) for d, blks in LOCATIONS.items() for b in blks.keys()]
    recent_by_key: Dict[Tuple[str, str], List[str]] = {}

    remaining = max(0, total - len(records))
    for _ in range(remaining):
        cat = rng.choices(cats, weights=weights, k=1)[0]
        district, block = rng.choice(all_pairs)
        dt = start_date + timedelta(days=rng.randint(0, total_days))
        raw = _maybe_inject_pii(rng, rng.choice(TEMPLATES[cat]))
        status = rng.choices(["Closed", "In Progress", "Open"], weights=[0.74, 0.14, 0.12], k=1)[0]

        key = (cat, block)
        prev_ids = recent_by_key.get(key, [])
        is_rep = len(prev_ids) > 0 and rng.random() < 0.16
        rep_of = rng.choice(prev_ids) if is_rep else ""

        if status == "Closed":
            if rng.random() < 0.25:
                note = rng.choice(VAGUE_CLOSURES)
            else:
                note = rng.choice(GOOD_CLOSURES[cat])
        else:
            note = ""

        rid = add_record(
            raw, cat, district, block, dt,
            status, "yes" if is_rep else "no", rep_of, note
        )
        recent_by_key.setdefault(key, []).append(rid)

    return records
