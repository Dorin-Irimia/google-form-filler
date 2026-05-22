#!/usr/bin/env python3
"""
fill_google_form.py

Automates submission of the "Stiluri parentale: între trecut și prezent" Google Form
with randomly generated responses. This script uses Selenium WebDriver to drive
 a browser, fill out each section of the form, and submit a desired number of
responses without duplicates. The bias (favorable, unfavorable, normal, aggravate)
controls the distribution of answers on the Likert-scale questions.

Prerequisites:
  * Python 3.8+
  * selenium (`pip install selenium`)
  * webdriver-manager (`pip install webdriver-manager`)
  * A compatible browser driver (Chromium/Chrome or Firefox). The script
    uses webdriver-manager to download and manage chromedriver automatically.

Usage:
  python fill_google_form.py --entries 50 --bias favorabil

  Valid values for --bias are:
    - favorabil   : choose higher scores (mostly 4‑5)
    - nefavorabil : choose lower scores (mostly 1‑2)
    - normal      : choose mid scores (mostly 3)
    - agravat     : choose extreme scores (1 or 5 randomly)

Adjust the constants FORM_URL and some of the XPaths below if Google changes
 the structure of the form.
"""

import argparse
import os
import random
import re
import time
import unicodedata
from dataclasses import dataclass
from typing import List, Optional

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webelement import WebElement
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.service import Service
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from webdriver_manager.chrome import ChromeDriverManager


def save_debug_screenshot(driver: webdriver.Chrome, name: str) -> str:
    path = os.path.join(os.path.dirname(__file__), f"debug_{name}.png")
    try:
        driver.save_screenshot(path)
        return path
    except Exception:
        return ""


def find_radio_by_label(driver: webdriver.Chrome, label: str, timeout: int = 15) -> Optional[WebElement]:
    """Try several XPath strategies to find a radio button by its visible label."""
    strategies = [
        f"//div[@role='radio' and @aria-label={label!r}]",
        f"//div[@role='radio'][.//span[normalize-space()={label!r}]]",
        f"//div[@role='radio'][.//*[normalize-space()={label!r}]]",
        f"//span[normalize-space()={label!r}]/ancestor::div[@role='radio'][1]",
        f"//label[normalize-space()={label!r}]/ancestor::div[@role='radio'][1]",
    ]
    wait = WebDriverWait(driver, timeout)
    for xp in strategies:
        try:
            return wait.until(EC.element_to_be_clickable((By.XPATH, xp)))
        except TimeoutException:
            continue
    return None


def find_next_button(driver: webdriver.Chrome) -> Optional[WebElement]:
    for label in ("Înainte", "Inainte", "Next", "Continuă", "Trimite", "Submit"):
        try:
            el = driver.find_element(
                By.XPATH,
                f"//span[normalize-space()={label!r}]/ancestor::div[@role='button'][1]",
            )
            return el
        except NoSuchElementException:
            continue
    return None

# URL of the Google Form to automate. It's better to use the full form URL
# rather than the shortened forms.gle link to avoid extra redirects.
FORM_URL = (
    "https://docs.google.com/forms/d/e/1FAIpQLSdF5ofrmFS5vNi6sl4q3v12lX1joGMmVSFLCNosxnVqrV1eMg/viewform"
)

def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Automate submissions of a Google Form with simulated data"
    )
    parser.add_argument(
        "--entries",
        type=int,
        default=3,
        help="Number of form submissions to perform (default: 3)",
    )
    parser.add_argument(
        "--bias",
        choices=["uniform", "favorabil", "nefavorabil", "normal", "agravat"],
        default="uniform",
        help=(
            "Distribution for Likert responses: "
            "uniform (1-5 egal probabil, recomandat pentru test), "
            "favorabil/nefavorabil/normal/agravat (biased)"
        ),
    )
    parser.add_argument(
        "--style",
        choices=["autoritar-democratic", "autoritar", "permisiv", "neglijent"],
        default=None,
        help="Forteaza stilul parental trecut. Daca lipseste, se alege random pe baza --bias.",
    )
    parser.add_argument(
        "--link",
        default=None,
        help=(
            "Forteaza relatia trecut->prezent: similar, opus, mai_bland, mai_dur. "
            "Accepta valori separate prin virgula (ex: 'opus,mai_bland'). Default: random."
        ),
    )
    parser.add_argument(
        "--gender", default=None,
        help="Forteaza genul. Ex: 'Feminin' sau 'Feminin,Masculin'.",
    )
    parser.add_argument(
        "--age", default=None,
        help="Forteaza varsta. Ex: '28-31 ani' sau '28-31 ani,32-35 ani'.",
    )
    parser.add_argument(
        "--education", default=None,
        help="Forteaza educatia. Ex: 'Liceu' sau 'Liceu,Studii universitare de licenta'.",
    )
    parser.add_argument(
        "--residence", default=None,
        help="Forteaza rezidenta: 'Urban' sau 'Rural'.",
    )
    parser.add_argument(
        "--num-children", dest="num_children", default=None,
        help="Forteaza nr copii. Ex: '2 copii' sau '2 copii,3 sau mai multi'.",
    )
    return parser.parse_args()

def build_value_pool(bias: str) -> List[int]:
    """Return a list of possible Likert-scale values (1–5) depending on the bias."""
    if bias == "uniform":
        return [1, 2, 3, 4, 5]
    if bias == "favorabil":
        # Choose higher values (4–5) with a small chance of 3
        return [4, 5, 5, 4, 5, 4, 5, 3]
    elif bias == "nefavorabil":
        # Choose lower values (1–2) with a small chance of 3
        return [1, 2, 1, 2, 1, 2, 3]
    elif bias == "agravat":
        # Choose extremes (1 or 5)
        return [1, 5, 1, 5, 1, 5]
    else:
        # normal: mostly 3 with occasional 2 or 4
        return [3, 3, 3, 2, 4, 3, 3]

def choose_random_likert(value_pool: List[int]) -> int:
    """Select a random Likert value (1–5) based on the provided pool."""
    return random.choice(value_pool)


# ---------- Persona-based coherence ----------

STYLES = ["autoritar-democratic", "autoritar", "permisiv", "neglijent"]

# Per-style expected Likert mean (1-5) for each past-section item (6-15).
# Present items (17-26) are looked up via PAST_EQUIV.
STYLE_ITEM_MEAN = {
    "autoritar-democratic": {
        6: 4.5, 7: 4.3, 8: 4.5, 9: 1.5, 10: 3.7,
        11: 4.5, 12: 1.7, 13: 4.7, 14: 1.5, 15: 1.5,
    },
    "autoritar": {
        6: 2.3, 7: 4.5, 8: 2.0, 9: 4.3, 10: 1.7,
        11: 3.2, 12: 4.5, 13: 2.5, 14: 1.5, 15: 3.7,
    },
    "permisiv": {
        6: 3.5, 7: 1.8, 8: 4.0, 9: 1.4, 10: 4.5,
        11: 3.4, 12: 1.5, 13: 4.0, 14: 3.7, 15: 1.7,
    },
    "neglijent": {
        6: 1.8, 7: 1.7, 8: 1.8, 9: 2.5, 10: 3.5,
        11: 1.7, 12: 1.8, 13: 2.0, 14: 4.3, 15: 4.3,
    },
}

PAST_EQUIV = {17: 6, 18: 7, 19: 8, 20: 9, 21: 10, 22: 11, 23: 12, 24: 13, 25: 14, 26: 15}

# How past-style maps to present-style depending on the chosen continuity link.
TRANSITION = {
    "similar": {s: s for s in STYLES},
    "opus": {
        "autoritar-democratic": "neglijent",
        "autoritar": "permisiv",
        "permisiv": "autoritar",
        "neglijent": "autoritar-democratic",
    },
    "mai_bland": {
        "autoritar": "autoritar-democratic",
        "autoritar-democratic": "autoritar-democratic",
        "permisiv": "permisiv",
        "neglijent": "permisiv",
    },
    "mai_dur": {
        "permisiv": "autoritar-democratic",
        "autoritar-democratic": "autoritar",
        "autoritar": "autoritar",
        "neglijent": "autoritar",
    },
}


@dataclass
class Persona:
    age: str
    gender: str
    education: str
    residence: str
    num_children: str
    past_style: str
    present_style: str
    past_present_link: str
    info_source: str
    influence_choice: str
    tech_use: str
    likert_spread: float = 0.7


def _wchoice(options, weights):
    return random.choices(options, weights=weights, k=1)[0]


def _normalize(s: str) -> str:
    """Lowercase + strip diacritics, for robust substring matching."""
    if not s:
        return ""
    return (
        unicodedata.normalize("NFKD", s)
        .encode("ascii", "ignore")
        .decode("ascii")
        .lower()
        .strip()
    )


def _pick_constrained(constraint: Optional[str], options: List[str], weights: List[float]) -> str:
    """Pick from `options`. If `constraint` is given (comma-separated, diacritic-insensitive
    substring match), restrict to matching options. Otherwise use weighted random."""
    if not constraint:
        return _wchoice(options, weights)
    parts = [p.strip() for p in constraint.split(",") if p.strip()]
    cn = [_normalize(p) for p in parts]
    matches = []
    for opt in options:
        no = _normalize(opt)
        if any(c == no or c in no or no in c for c in cn):
            matches.append(opt)
    return random.choice(matches) if matches else parts[0]


def make_persona(
    bias: str,
    force_style: Optional[str] = None,
    force_link: Optional[str] = None,
    force_gender: Optional[str] = None,
    force_age: Optional[str] = None,
    force_education: Optional[str] = None,
    force_residence: Optional[str] = None,
    force_num_children: Optional[str] = None,
) -> Persona:
    """Generate a coherent respondent profile. Bias affects style distribution only.
    All force_* params accept comma-separated values to restrict the random pool."""
    # 1. Past style
    if force_style is not None:
        style_candidates = [s.strip() for s in force_style.split(",") if s.strip()]
        past_style = random.choice(style_candidates)
    else:
        if bias == "uniform":
            style_w = [0.25, 0.25, 0.25, 0.25]
        elif bias == "favorabil":
            style_w = [0.70, 0.10, 0.15, 0.05]
        elif bias == "nefavorabil":
            style_w = [0.10, 0.45, 0.10, 0.35]
        elif bias == "agravat":
            style_w = [0.05, 0.50, 0.05, 0.40]
        else:  # normal
            style_w = [0.45, 0.25, 0.20, 0.10]
        past_style = _wchoice(STYLES, style_w)

    # 2. Demographics (education is needed before link)
    age = _pick_constrained(
        force_age,
        ["18–22 ani", "23–27 ani", "28–31 ani", "32–35 ani"],
        [0.10, 0.30, 0.35, 0.25],
    )
    gender = _pick_constrained(
        force_gender,
        ["Feminin", "Masculin", "Prefer să nu precizez"],
        [0.65, 0.32, 0.03],
    )
    education = _pick_constrained(
        force_education,
        [
            "Școală generală / Liceu (nefinalizat)",
            "Liceu / Școală profesională",
            "Studii universitare de licență",
            "Studii universitare de master / doctorat",
        ],
        [0.05, 0.25, 0.45, 0.25],
    )
    residence = _pick_constrained(force_residence, ["Urban", "Rural"], [0.65, 0.35])
    if age == "18–22 ani":
        kid_w = [0.85, 0.13, 0.02]
    elif age == "23–27 ani":
        kid_w = [0.65, 0.30, 0.05]
    else:
        kid_w = [0.45, 0.40, 0.15]
    num_children = _pick_constrained(
        force_num_children,
        ["1 copil", "2 copii", "3 sau mai mulți copii"],
        kid_w,
    )

    high_edu = education in (
        "Studii universitare de licență",
        "Studii universitare de master / doctorat",
    )
    low_edu = education == "Școală generală / Liceu (nefinalizat)"

    # 3. Past->Present link, conditioned by past_style and education
    # Encodes hypotheses:
    #  - democratic -> reproduces (high P[similar])
    #  - autoritar/neglijent -> tends to differ (high P[mai_bland] / P[opus])
    #  - high edu -> stronger shift to democratic
    #  - low edu -> keeps style regardless
    if force_link is not None:
        link_candidates = [s.strip() for s in force_link.split(",") if s.strip()]
        link = random.choice(link_candidates)
    else:
        if past_style == "autoritar-democratic":
            if high_edu:
                link_w = [0.90, 0.01, 0.07, 0.02]
            elif low_edu:
                link_w = [0.78, 0.05, 0.12, 0.05]
            else:
                link_w = [0.83, 0.03, 0.10, 0.04]
        elif past_style == "autoritar":
            if high_edu:
                link_w = [0.05, 0.15, 0.70, 0.10]
            elif low_edu:
                link_w = [0.55, 0.10, 0.20, 0.15]
            else:
                link_w = [0.20, 0.18, 0.50, 0.12]
        elif past_style == "neglijent":
            if high_edu:
                link_w = [0.05, 0.25, 0.55, 0.15]
            elif low_edu:
                link_w = [0.55, 0.15, 0.20, 0.10]
            else:
                link_w = [0.20, 0.20, 0.45, 0.15]
        else:  # permisiv
            if high_edu:
                link_w = [0.30, 0.05, 0.50, 0.15]
            elif low_edu:
                link_w = [0.65, 0.05, 0.15, 0.15]
            else:
                link_w = [0.50, 0.10, 0.25, 0.15]
        link = _wchoice(["similar", "opus", "mai_bland", "mai_dur"], link_w)
    present_style = TRANSITION[link][past_style]

    # 4. Info source — education dominates, style adds nuance
    sources = [
        "Familia de origine",
        "Prieteni sau alte persoane",
        "Resurse online",
        "Cărți și publicații",
        "Specialiști",
        "Propria intuiție",
    ]
    if high_edu:
        src_w = [0.05, 0.05, 0.15, 0.30, 0.40, 0.05]
    elif low_edu:
        src_w = [0.45, 0.10, 0.15, 0.02, 0.03, 0.25]
    else:
        if past_style == "autoritar-democratic":
            src_w = [0.10, 0.05, 0.25, 0.20, 0.30, 0.10]
        elif past_style == "autoritar":
            src_w = [0.40, 0.05, 0.15, 0.10, 0.10, 0.20]
        elif past_style == "permisiv":
            src_w = [0.10, 0.15, 0.40, 0.10, 0.10, 0.15]
        else:  # neglijent
            src_w = [0.25, 0.05, 0.25, 0.05, 0.05, 0.35]
    info_source = _wchoice(sources, src_w)

    # Influence determined by link
    if link == "similar":
        influence_choice = "Foarte mult"
    elif link == "opus":
        influence_choice = "Deloc"
    else:
        influence_choice = _wchoice(["Parțial", "Puțin"], [0.7, 0.3])

    # Tech use tilted by style
    if past_style == "neglijent":
        tech_w = [0.55, 0.25, 0.15, 0.05]
    elif past_style == "autoritar":
        tech_w = [0.10, 0.20, 0.30, 0.40]
    elif past_style == "autoritar-democratic":
        tech_w = [0.15, 0.35, 0.30, 0.20]
    else:  # permisiv
        tech_w = [0.35, 0.35, 0.20, 0.10]
    tech_use = _wchoice(
        ["mai mult de 2 ore", "sub 2 ore", "ori pe", "Rar sau deloc"],
        tech_w,
    )

    return Persona(
        age=age,
        gender=gender,
        education=education,
        residence=residence,
        num_children=num_children,
        past_style=past_style,
        present_style=present_style,
        past_present_link=link,
        info_source=info_source,
        influence_choice=influence_choice,
        tech_use=tech_use,
    )


def sample_likert(item_num: int, persona: Persona) -> int:
    """Sample a 1-5 Likert value for a given item, centered on the persona's style profile.
    Encodes the rule: parents who received physical punishment in childhood
    don't apply it now (item 20 forced low if past_style was authoritarian)."""
    if item_num == 20 and persona.past_style == "autoritar":
        return max(1, min(5, round(random.gauss(1.5, 0.5))))
    is_present = item_num in PAST_EQUIV
    lookup_num = PAST_EQUIV.get(item_num, item_num)
    style = persona.present_style if is_present else persona.past_style
    target = STYLE_ITEM_MEAN.get(style, {}).get(lookup_num)
    if target is None:
        return random.randint(1, 5)
    val = round(random.gauss(target, persona.likert_spread))
    return max(1, min(5, val))


def extract_item_num(text: str) -> Optional[int]:
    """Extract the leading question number from 'N. Some text...'."""
    m = re.match(r"^\s*(\d+)\.", text or "")
    return int(m.group(1)) if m else None


def _label_of(radio: WebElement) -> str:
    return (radio.get_attribute("aria-label") or radio.text or "").strip()


def pick_radio_by_substring(radios: List[WebElement], substr: str) -> Optional[WebElement]:
    """Find a radio whose label contains substr (diacritic-insensitive)."""
    s = _normalize(substr)
    if not s:
        return None
    for r in radios:
        if s in _normalize(_label_of(r)):
            return r
    return None


def pick_style_radio(radios: List[WebElement], style: str) -> Optional[WebElement]:
    """Find the radio for a given parenting style on items 16/27."""
    if style == "autoritar":
        for r in radios:
            label = _normalize(_label_of(r))
            if "autoritar" in label and "democratic" not in label and "autorativ" not in label:
                return r
        return None
    if style == "autoritar-democratic":
        for r in radios:
            label = _normalize(_label_of(r))
            if "democratic" in label or "autorativ" in label:
                return r
        return None
    if style == "permisiv":
        return pick_radio_by_substring(radios, "permisiv")
    if style == "neglijent":
        return (
            pick_radio_by_substring(radios, "neglijent")
            or pick_radio_by_substring(radios, "dezangajat")
        )
    return None


def decide_radio_choice(
    item_num: Optional[int],
    radios: List[WebElement],
    persona: Persona,
) -> WebElement:
    """Pick a radio based on item number and persona profile."""
    if item_num == 1:
        return pick_radio_by_substring(radios, persona.age) or random.choice(radios)
    if item_num == 2:
        return pick_radio_by_substring(radios, persona.gender) or random.choice(radios)
    if item_num == 3:
        return pick_radio_by_substring(radios, persona.education) or random.choice(radios)
    if item_num == 4:
        return pick_radio_by_substring(radios, persona.residence) or random.choice(radios)
    if item_num == 5:
        return pick_radio_by_substring(radios, persona.num_children) or random.choice(radios)
    if item_num in (16, 27):
        style = persona.past_style if item_num == 16 else persona.present_style
        return (
            pick_style_radio(radios, style)
            or pick_radio_by_substring(radios, "mixt")
            or random.choice(radios)
        )
    if item_num == 28:
        return pick_radio_by_substring(radios, persona.info_source) or random.choice(radios)
    if item_num == 29:
        return pick_radio_by_substring(radios, persona.influence_choice) or random.choice(radios)
    if item_num == 30:
        return pick_radio_by_substring(radios, persona.tech_use) or random.choice(radios)
    # Likert items 6-15 (past) and 17-26 (present)
    if item_num is not None and (6 <= item_num <= 15 or 17 <= item_num <= 26):
        if len(radios) >= 5:
            val = sample_likert(item_num, persona)
            idx = max(0, min(len(radios) - 1, val - 1))
            return radios[idx]
    return random.choice(radios)

def fill_first_page(driver: webdriver.Chrome) -> None:
    """
    Page 1: Consent (Da/Nu). Clicks "Da" and proceeds.
    If "Da" is not found, saves a screenshot for debugging.
    """
    print("  [pagina 1] caut radio 'Da'...")
    radio_da = find_radio_by_label(driver, "Da", timeout=15)
    if radio_da is None:
        path = save_debug_screenshot(driver, "page1_no_da")
        radios = driver.find_elements(By.XPATH, "//div[@role='radio']")
        labels = [r.get_attribute("aria-label") or r.text for r in radios[:10]]
        raise RuntimeError(
            f"Nu am gasit radio 'Da' pe prima pagina. Radio-uri vizibile: {labels}. "
            f"Screenshot: {path}"
        )
    radio_da.click()
    print("  [pagina 1] 'Da' bifat, caut buton 'Inainte'...")
    next_btn = find_next_button(driver)
    if next_btn is None:
        path = save_debug_screenshot(driver, "page1_no_next")
        raise RuntimeError(f"Nu am gasit butonul 'Inainte'. Screenshot: {path}")
    next_btn.click()
    time.sleep(1.5)

OTHER_KEYWORDS = (
    "altul", "alt răspuns", "alt raspuns", "altele",
    "altă", "alta:", "other",
)


def is_other_option(label: str) -> bool:
    if not label:
        return False
    low = label.lower().strip().rstrip(":")
    return any(k in low for k in OTHER_KEYWORDS)


def generate_other_text(question: str, persona: Optional[Persona] = None) -> str:
    """Pick a thematically appropriate free-text answer for an 'Other' option."""
    q = _normalize(question)
    # Item 30: tech use - "Altele:"
    if "tehnolog" in q or "digital" in q or ("telefon" in q and "tablet" in q):
        if persona is None:
            return "Doar in scop educational"
        if persona.past_style == "neglijent":
            return "Aproape constant, copilul are dispozitiv propriu"
        if persona.past_style == "autoritar":
            return "Doar in scop educational, sub supraveghere"
        if persona.past_style == "permisiv":
            return "La cererea copilului, fara restrictii"
        return "Moderat, in functie de varsta copilului"
    # Fallbacks for generic "Other" questions
    if "varst" in q:
        return "Peste 35 ani"
    if "gen" in q and "educ" not in q and "nivel" not in q:
        return "Nonbinar"
    if "educ" in q or "nivel" in q:
        return "Studii doctorale"
    if "stil" in q or "parental" in q or "parint" in q:
        return "Combinatie de stiluri parentale"
    return "Raspuns liber"


def fill_other_text_if_needed(
    radiogroup: WebElement,
    answer_label: str,
    question_text: str,
    persona: Optional[Persona] = None,
) -> Optional[str]:
    """If the selected option is 'Other', locate and fill its text input."""
    if not is_other_option(answer_label):
        return None
    time.sleep(0.4)  # give the input time to render
    candidates: List[WebElement] = []
    for xp in (
        ".//input[@type='text']",
        ".//textarea",
    ):
        candidates.extend(radiogroup.find_elements(By.XPATH, xp))
    if not candidates:
        try:
            ancestor = radiogroup.find_element(By.XPATH, "./ancestor::div[@role='listitem'][1]")
            for xp in (".//input[@type='text']", ".//textarea"):
                candidates.extend(ancestor.find_elements(By.XPATH, xp))
        except Exception:
            pass
    text = generate_other_text(question_text, persona)
    for inp in candidates:
        try:
            if not inp.is_displayed() or not inp.is_enabled():
                continue
            try:
                inp.click()
            except Exception:
                pass
            inp.clear()
            inp.send_keys(text)
            return text
        except Exception:
            continue
    return None


def get_question_text(driver: webdriver.Chrome, radiogroup: WebElement) -> str:
    """Try to find the question label associated with a radiogroup."""
    labelled_by = radiogroup.get_attribute("aria-labelledby")
    if labelled_by:
        for lid in labelled_by.split():
            try:
                el = driver.find_element(By.ID, lid)
                text = (el.text or "").strip()
                if text:
                    return text
            except Exception:
                continue
    try:
        ancestor = radiogroup.find_element(By.XPATH, "./ancestor::div[@role='listitem'][1]")
        heading = ancestor.find_element(By.XPATH, ".//div[@role='heading']")
        text = (heading.text or "").strip()
        if text:
            return text
    except Exception:
        pass
    aria_label = radiogroup.get_attribute("aria-label")
    return (aria_label or "(intrebare necunoscuta)").strip()


def get_radio_label(radio: WebElement) -> str:
    """Visible label of a radio (aria-label or inner text)."""
    label = radio.get_attribute("aria-label")
    if label and label.strip():
        return label.strip()
    text = (radio.text or "").strip()
    return text or "(fara eticheta)"


def _shorten(s: str, n: int = 70) -> str:
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1] + "…"


def fill_current_page(driver: webdriver.Chrome, persona: Persona) -> int:
    """
    Persona-aware page filler. For each radiogroup:
      - identifies the question by its leading number
      - picks a coherent option based on persona profile + Baumrind item map
    Logs each Q -> A pair.
    """
    radiogroups = driver.find_elements(By.XPATH, "//div[@role='radiogroup']")
    filled = 0
    for rg in radiogroups:
        radios = rg.find_elements(By.XPATH, ".//div[@role='radio']")
        if not radios:
            continue
        question_full = get_question_text(driver, rg)
        item_num = extract_item_num(question_full)
        target = decide_radio_choice(item_num, radios, persona)
        question = _shorten(question_full)
        answer = _shorten(get_radio_label(target), 40)
        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", target)
            time.sleep(0.15)
            target.click()
        except Exception:
            time.sleep(0.3)
            try:
                target.click()
            except Exception:
                driver.execute_script("arguments[0].click();", target)
        tag = f"item {item_num}" if item_num else "?"
        print(f"    [{tag}] {question}\n           -> {answer}")
        other_text = fill_other_text_if_needed(rg, answer, question_full, persona)
        if other_text:
            print(f"               [text 'Altul': {other_text}]")
        filled += 1
        time.sleep(0.15)
    return filled


def click_next_or_submit(driver: webdriver.Chrome) -> Optional[str]:
    """
    Click 'Trimite' if present (final page), else 'Inainte'/'Next'.
    Returns 'submit', 'next', or None if nothing found.
    """
    submit_buttons = driver.find_elements(
        By.XPATH,
        "//span[normalize-space()='Trimite']/ancestor::div[@role='button'][1]",
    )
    if submit_buttons:
        btn = submit_buttons[0]
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", btn)
        time.sleep(0.2)
        btn.click()
        return "submit"
    next_btn = find_next_button(driver)
    if next_btn is None:
        return None
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", next_btn)
    time.sleep(0.2)
    next_btn.click()
    return "next"

def submit_another(driver: webdriver.Chrome) -> None:
    """After submission, click 'Trimite alt răspuns' to restart the form."""
    try:
        another_link = WebDriverWait(driver, 10).until(
            EC.element_to_be_clickable(
                (
                    By.XPATH,
                    "//a[contains(@href, 'formResponse')]",
                )
            )
        )
        another_link.click()
        time.sleep(1.5)
    except Exception:
        driver.get(FORM_URL)
        time.sleep(1.5)

def main():
    args = parse_args()
    service = Service(ChromeDriverManager().install())
    driver = webdriver.Chrome(service=service)
    try:
        for submission in range(args.entries):
            persona = make_persona(
                args.bias,
                force_style=args.style,
                force_link=args.link,
                force_gender=args.gender,
                force_age=args.age,
                force_education=args.education,
                force_residence=args.residence,
                force_num_children=args.num_children,
            )
            print(f"\n=== Submisia {submission + 1}/{args.entries} ===")
            print(
                f"  Persoana: {persona.gender}, {persona.age}, "
                f"{persona.education.split('/')[0].strip()}, {persona.residence}, "
                f"{persona.num_children}"
            )
            print(
                f"  Stil: {persona.past_style} -> ({persona.past_present_link}) "
                f"-> {persona.present_style}"
            )
            print(
                f"  Sursa info: {persona.info_source} | "
                f"Influenta: {persona.influence_choice} | "
                f"Tech: {persona.tech_use}"
            )
            driver.get(FORM_URL)
            time.sleep(2.0)
            try:
                fill_first_page(driver)
                page = 2
                max_pages = 15  # safety cap to avoid infinite loops
                submitted = False
                while page <= max_pages:
                    filled = fill_current_page(driver, persona)
                    print(f"  [pagina {page}] completate {filled} intrebari")
                    action = click_next_or_submit(driver)
                    if action is None:
                        path = save_debug_screenshot(driver, f"sub{submission + 1}_page{page}_no_button")
                        raise RuntimeError(
                            f"Nu am gasit buton 'Inainte'/'Trimite' pe pagina {page}. "
                            f"Screenshot: {path}"
                        )
                    time.sleep(1.5)
                    if action == "submit":
                        submitted = True
                        break
                    page += 1
                if not submitted:
                    raise RuntimeError(f"Am parcurs {max_pages} pagini fara sa gasesc 'Trimite'.")
                print(f"  ✓ Submisia {submission + 1} trimisa cu succes ({page} pagini)")
            except Exception as e:
                path = save_debug_screenshot(driver, f"sub{submission + 1}_error")
                print(f"  ✗ Eroare la submisia {submission + 1}: {e}")
                print(f"    Screenshot salvat: {path}")
                print(f"    URL curent: {driver.current_url}")
                continue
        print(f"\nGata. {args.entries} submisii incercate, distributie '{args.bias}'.")
        print("Verifica raspunsurile in Google Forms ('Raspunsuri').")
    finally:
        driver.quit()

if __name__ == "__main__":
    main()
