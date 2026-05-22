# google-form-filler

> Automatizare Selenium pentru completarea unui Google Form cu răspunsuri simulate, coerente la nivel de persoană (Baumrind parenting styles).
>
> Selenium-based automation that fills a Google Form with simulated, persona-coherent responses (Baumrind parenting styles).

---

## 🇷🇴 Română

### Ce face scriptul

[fill_google_form.py](fill_google_form.py) deschide un Google Form (chestionar despre stiluri parentale: *"Stiluri parentale: între trecut și prezent"*) într-un Chrome controlat de Selenium și îl completează automat de un număr configurabil de ori. Fiecare submisie este generată dintr-o **persoană sintetică** (`Persona`) cu profil demografic + stil parental, astfel încât răspunsurile la întrebările Likert (1–5) și la cele de încadrare să fie **coerente între ele**, nu pur aleatorii.

### Cum se rulează

```bash
pip install -r requirements.txt
python fill_google_form.py --entries 50 --bias uniform
```

Argumente CLI:

| Flag | Tip | Default | Descriere |
|---|---|---|---|
| `--entries` | int | `3` | Câte submisii consecutive să trimită. |
| `--bias` | enum | `uniform` | Cum se distribuie stilurile/valorile Likert (vezi [tabel bias](#tabel-bias)). |
| `--style` | enum / CSV | random | Forțează stilul parental trecut: `autoritar-democratic`, `autoritar`, `permisiv`, `neglijent`. Acceptă listă: `autoritar,permisiv`. |
| `--link` | enum / CSV | random | Forțează relația trecut→prezent: `similar`, `opus`, `mai_bland`, `mai_dur`. |
| `--gender` | str / CSV | random | Forțează genul (ex. `Feminin`, `Feminin,Masculin`). |
| `--age` | str / CSV | random | Forțează vârsta (ex. `28-31 ani`). |
| `--education` | str / CSV | random | Forțează educația (ex. `Liceu`). |
| `--residence` | str / CSV | random | `Urban` sau `Rural`. |
| `--num-children` | str / CSV | random | Ex. `2 copii`. |

> Forțarea funcționează prin **substring fără diacritice**: `--age "28-31"` se potrivește cu opțiunea `"28–31 ani"` din formular.

---

### <a name="tabel-bias"></a>Tabel 1 — Moduri `--bias`

Biasul controlează două lucruri: (1) distribuția stilurilor parentale alese pentru persona; (2) pool-ul de valori Likert (1–5).

| `--bias` | Distribuție stiluri (autoritar-democratic / autoritar / permisiv / neglijent) | Pool Likert | Când îl folosești |
|---|---|---|---|
| `uniform` | 25% / 25% / 25% / 25% | `[1,2,3,4,5]` egal probabil | Test echilibrat, fără presupuneri |
| `favorabil` | **70%** / 10% / 15% / 5% | mostly 4–5 (rareori 3) | Vrei un eșantion „idealizat", parenting sănătos |
| `nefavorabil` | 10% / **45%** / 10% / 35% | mostly 1–2 (rareori 3) | Vrei un eșantion „problematic" |
| `agravat` | 5% / **50%** / 5% / 40% | extreme: `[1,5]` doar | Polarizare maximă, pentru stress-test |
| `normal` | 45% / 25% / 20% / 10% | mostly 3, ocazional 2/4 | Distribuție „realistă" centrată |

> Valorile Likert nu sunt aplicate direct din pool — sunt **modulate per item** prin `STYLE_ITEM_MEAN` (vezi mai jos), cu o gaussiană centrată pe media stilului persoanei. Pool-ul de bias rămâne fallback pentru cazuri necunoscute.

---

### Tabel 2 — Stiluri parentale (cele 4 modele Baumrind extinse)

| Stil | Cheie internă | Descriere | Mapare radio formular |
|---|---|---|---|
| Autoritar-democratic | `autoritar-democratic` | Reguli + căldură, dialog | Caută `democratic` sau `autorativ` în label |
| Autoritar | `autoritar` | Reguli stricte, autoritate, control | `autoritar` fără `democratic`/`autorativ` |
| Permisiv | `permisiv` | Căldură fără reguli, indulgent | `permisiv` |
| Neglijent | `neglijent` | Lipsă reguli + lipsă implicare | `neglijent` sau `dezangajat` |

---

### Tabel 3 — Tranziția trecut→prezent (`--link`)

| `--link` | Efect | Influență raportată |
|---|---|---|
| `similar` | Stilul prezent = stilul trecut (reproduce modelul părintesc) | `Foarte mult` |
| `opus` | autoritar-democratic↔neglijent, autoritar↔permisiv | `Deloc` |
| `mai_bland` | autoritar→autoritar-democratic, neglijent→permisiv | `Parțial` / `Puțin` |
| `mai_dur` | permisiv→autoritar-democratic, autoritar-democratic→autoritar, neglijent→autoritar | `Parțial` / `Puțin` |

---

### Tabel 4 — Profilul de mediu Likert per stil (`STYLE_ITEM_MEAN`)

Mediile așteptate (1–5) per item, pentru întrebările 6–15 (trecut) și 17–26 (prezent, prin `PAST_EQUIV`). Sample-ul real este `round(gauss(mean, spread=0.7))` cu clamp [1,5].

| Item | autoritar-democratic | autoritar | permisiv | neglijent |
|---:|:---:|:---:|:---:|:---:|
| 6  | 4.5 | 2.3 | 3.5 | 1.8 |
| 7  | 4.3 | 4.5 | 1.8 | 1.7 |
| 8  | 4.5 | 2.0 | 4.0 | 1.8 |
| 9  | 1.5 | 4.3 | 1.4 | 2.5 |
| 10 | 3.7 | 1.7 | 4.5 | 3.5 |
| 11 | 4.5 | 3.2 | 3.4 | 1.7 |
| 12 | 1.7 | 4.5 | 1.5 | 1.8 |
| 13 | 4.7 | 2.5 | 4.0 | 2.0 |
| 14 | 1.5 | 1.5 | 3.7 | 4.3 |
| 15 | 1.5 | 3.7 | 1.7 | 4.3 |

> **Regulă specială:** itemul **20** (pedeapsă fizică în prezent) este forțat scăzut (gauss(1.5, 0.5)) dacă persoana avea trecut `autoritar` — ipoteza „părinții pedepsiți nu mai pedepsesc".

---

### Tabel 5 — Date demografice generate

| Câmp | Opțiuni | Distribuție default |
|---|---|---|
| Vârstă | 18–22, 23–27, 28–31, 32–35 ani | 10% / 30% / 35% / 25% |
| Gen | Feminin, Masculin, Prefer să nu precizez | 65% / 32% / 3% |
| Educație | Școală generală / Liceu nef., Liceu/Prof., Licență, Master/Doctorat | 5% / 25% / 45% / 25% |
| Rezidență | Urban, Rural | 65% / 35% |
| Nr. copii | 1, 2, 3+ | depinde de vârstă (vezi sub) |

**Distribuția copiilor pe vârstă:**

| Vârstă | 1 copil | 2 copii | 3+ copii |
|---|:---:|:---:|:---:|
| 18–22 ani | 85% | 13% | 2% |
| 23–27 ani | 65% | 30% | 5% |
| 28+ ani   | 45% | 40% | 15% |

---

### Tabel 6 — Logica `--link` condiționată de educație și stil trecut

Probabilitățile pentru `[similar, opus, mai_bland, mai_dur]`:

| Stil trecut | Educație înaltă | Educație joasă | Restul |
|---|---|---|---|
| `autoritar-democratic` | 0.90 / 0.01 / 0.07 / 0.02 | 0.78 / 0.05 / 0.12 / 0.05 | 0.83 / 0.03 / 0.10 / 0.04 |
| `autoritar` | 0.05 / 0.15 / **0.70** / 0.10 | 0.55 / 0.10 / 0.20 / 0.15 | 0.20 / 0.18 / 0.50 / 0.12 |
| `neglijent` | 0.05 / 0.25 / **0.55** / 0.15 | 0.55 / 0.15 / 0.20 / 0.10 | 0.20 / 0.20 / 0.45 / 0.15 |
| `permisiv` | 0.30 / 0.05 / **0.50** / 0.15 | 0.65 / 0.05 / 0.15 / 0.15 | 0.50 / 0.10 / 0.25 / 0.15 |

Ipoteze codificate:
- democratic → tinde să reproducă (P[similar] mare);
- autoritar / neglijent → tind să **schimbe** modelul (mai_bland);
- educație înaltă → shift mai puternic spre democratic;
- educație joasă → conservă stilul indiferent de care era.

---

### Tabel 7 — Sursa de informație despre parenting (item 28)

| Sursă | Edu înaltă | Edu joasă | autoritar-democratic | autoritar | permisiv | neglijent |
|---|:---:|:---:|:---:|:---:|:---:|:---:|
| Familia de origine | 5% | 45% | 10% | 40% | 10% | 25% |
| Prieteni / alte persoane | 5% | 10% | 5% | 5% | 15% | 5% |
| Resurse online | 15% | 15% | 25% | 15% | 40% | 25% |
| Cărți și publicații | 30% | 2% | 20% | 10% | 10% | 5% |
| Specialiști | 40% | 3% | 30% | 10% | 10% | 5% |
| Propria intuiție | 5% | 25% | 10% | 20% | 15% | 35% |

---

### Tabel 8 — Utilizarea tehnologiei (item 30) per stil

| Stil | "mai mult de 2 ore" | "sub 2 ore" | "ori pe" (săptămână) | "Rar sau deloc" |
|---|:---:|:---:|:---:|:---:|
| `neglijent` | 55% | 25% | 15% | 5% |
| `autoritar` | 10% | 20% | 30% | 40% |
| `autoritar-democratic` | 15% | 35% | 30% | 20% |
| `permisiv` | 35% | 35% | 20% | 10% |

---

### Cum se ajustează codul

| Vrei să schimbi... | Editează în [fill_google_form.py](fill_google_form.py) |
|---|---|
| URL-ul formularului | Constanta `FORM_URL` (linia ~91) |
| Distribuțiile pe `--bias` | Funcția `build_value_pool` + ramurile `style_w` din `make_persona` (~289) |
| Mediile Likert per item/stil | Dicționarul `STYLE_ITEM_MEAN` (~179) |
| Maparea trecut↔prezent | Dicționarul `TRANSITION` (~201) |
| Spread-ul răspunsurilor Likert | `Persona.likert_spread` (default `0.7`) |
| Reguli speciale (ex. item 20) | Funcția `sample_likert` (~443) |
| Probabilitățile pentru `--link` | Funcția `make_persona`, blocul `# 3. Past->Present link` (~341) |
| Distribuția vârstă/gen/educație | Apelurile `_pick_constrained` din `make_persona` (~302) |
| Distribuția nr. copii pe vârstă | `kid_w` din `make_persona` (~323) |
| Distribuția sursei de info | Blocul `# 4. Info source` din `make_persona` (~382) |
| Distribuția pentru tech use | Blocul `# Tech use` din `make_persona` (~414) |
| Textele „Altul:" generate | Funcția `generate_other_text` (~578) |
| Strategii XPath pentru radio | Lista `strategies` din `find_radio_by_label` (~61) |
| Etichetele pentru butonul „Înainte" | Tuplul din `find_next_button` (~78) |
| Pauzele între acțiuni | `time.sleep(...)` în `fill_current_page` și `main` |
| Max pagini per submisie | `max_pages = 15` din `main` (~796) |
| Browser folosit | `webdriver.Chrome` în `main` — schimbi cu `Firefox` + driverul aferent |

---

### Exemple de utilizare

```bash
# 100 răspunsuri uniform distribuite
python fill_google_form.py --entries 100 --bias uniform

# 50 răspunsuri „pro parenting sănătos"
python fill_google_form.py --entries 50 --bias favorabil

# Doar mame tinere cu studii superioare, stil autoritar trecut → mai bland prezent
python fill_google_form.py --entries 30 \
  --gender "Feminin" \
  --age "23-27,28-31" \
  --education "licenta,master" \
  --style "autoritar" \
  --link "mai_bland"

# Stres test: stiluri extreme, răspunsuri 1 sau 5
python fill_google_form.py --entries 20 --bias agravat
```

---

### ⚠️ Avertisment etic

Acest script este pentru **scop educațional** (învățarea Selenium, modelare statistică a persona-elor, testarea formularelor proprii). **Nu îl folosi** pentru:

- a polua chestionare științifice ale altora;
- a manipula rezultate de cercetare;
- a încălca Termenii de Utilizare ai Google.

Autorul/contributorii nu își asumă răspunderea pentru utilizări abuzive.

---

## 🇬🇧 English

### What this does

[fill_google_form.py](fill_google_form.py) opens a Google Form (a parenting-styles questionnaire — *"Parenting styles: between past and present"*) inside a Selenium-driven Chrome and fills it automatically a configurable number of times. Each submission is generated from a **synthetic persona** with a demographic + parenting-style profile, so the Likert answers (1–5) and the classification answers are **internally consistent** rather than purely random.

### Quick start

```bash
pip install -r requirements.txt
python fill_google_form.py --entries 50 --bias uniform
```

CLI arguments:

| Flag | Type | Default | Description |
|---|---|---|---|
| `--entries` | int | `3` | Number of submissions. |
| `--bias` | enum | `uniform` | Style/Likert distribution (see [bias table](#bias-table)). |
| `--style` | enum / CSV | random | Force past parenting style. |
| `--link` | enum / CSV | random | Force past→present link. |
| `--gender` | str / CSV | random | Force gender. |
| `--age` | str / CSV | random | Force age bracket. |
| `--education` | str / CSV | random | Force education level. |
| `--residence` | str / CSV | random | `Urban` or `Rural`. |
| `--num-children` | str / CSV | random | Force number of children. |

> All `--force*` flags use **diacritic-insensitive substring matching** against the form's radio labels.

---

### <a name="bias-table"></a>Table 1 — `--bias` modes

| `--bias` | Style distribution (democratic / authoritarian / permissive / neglectful) | Likert pool | When to use |
|---|---|---|---|
| `uniform` | 25 / 25 / 25 / 25 | `[1,2,3,4,5]` equiprobable | Balanced test |
| `favorabil` | **70** / 10 / 15 / 5 | mostly 4–5 | Idealised sample |
| `nefavorabil` | 10 / **45** / 10 / 35 | mostly 1–2 | Negative sample |
| `agravat` | 5 / **50** / 5 / 40 | extremes only `[1,5]` | Max polarisation |
| `normal` | 45 / 25 / 20 / 10 | mostly 3 | Realistic centred |

---

### Table 2 — Parenting styles (Baumrind, 4-class)

| Style | Internal key | Description | Form-radio mapping |
|---|---|---|---|
| Authoritative | `autoritar-democratic` | Rules + warmth, dialogue | label contains `democratic` or `autorativ` |
| Authoritarian | `autoritar` | Strict rules, control | label contains `autoritar`, **excludes** `democratic`/`autorativ` |
| Permissive | `permisiv` | Warmth, no rules | `permisiv` |
| Neglectful | `neglijent` | No rules + no involvement | `neglijent` or `dezangajat` |

---

### Table 3 — Past→Present transition (`--link`)

| `--link` | Effect | Reported influence |
|---|---|---|
| `similar` | Same as past style | `Foarte mult` (a lot) |
| `opus` | democratic↔neglectful, authoritarian↔permissive | `Deloc` (none) |
| `mai_bland` | softer (authoritarian→authoritative, neglectful→permissive) | `Parțial`/`Puțin` |
| `mai_dur` | harsher (permissive→authoritative, authoritative→authoritarian, neglectful→authoritarian) | `Parțial`/`Puțin` |

---

### Table 4 — Per-style Likert means (`STYLE_ITEM_MEAN`)

Expected mean (1–5) per item for questions 6–15 (past) and 17–26 (present, via `PAST_EQUIV`). The actual answer is `round(gauss(mean, spread=0.7))` clamped to [1, 5].

| Item | democratic | authoritarian | permissive | neglectful |
|---:|:---:|:---:|:---:|:---:|
| 6  | 4.5 | 2.3 | 3.5 | 1.8 |
| 7  | 4.3 | 4.5 | 1.8 | 1.7 |
| 8  | 4.5 | 2.0 | 4.0 | 1.8 |
| 9  | 1.5 | 4.3 | 1.4 | 2.5 |
| 10 | 3.7 | 1.7 | 4.5 | 3.5 |
| 11 | 4.5 | 3.2 | 3.4 | 1.7 |
| 12 | 1.7 | 4.5 | 1.5 | 1.8 |
| 13 | 4.7 | 2.5 | 4.0 | 2.0 |
| 14 | 1.5 | 1.5 | 3.7 | 4.3 |
| 15 | 1.5 | 3.7 | 1.7 | 4.3 |

> **Special rule:** item **20** (physical punishment in present-day) is forced low (gauss(1.5, 0.5)) when the persona had an `autoritar` past — encodes the hypothesis that punished children don't punish.

---

### Table 5 — Demographic generation

| Field | Options | Default distribution |
|---|---|---|
| Age | 18–22, 23–27, 28–31, 32–35 | 10 / 30 / 35 / 25% |
| Gender | F, M, undisclosed | 65 / 32 / 3% |
| Education | <Highschool, Highschool/Voc., Bachelor, Master+ | 5 / 25 / 45 / 25% |
| Residence | Urban, Rural | 65 / 35% |
| Children | 1, 2, 3+ | depends on age |

---

### Where to tweak the code

| To change... | Edit in [fill_google_form.py](fill_google_form.py) |
|---|---|
| Form URL | `FORM_URL` constant (~line 91) |
| `--bias` distributions | `build_value_pool` + `style_w` branches in `make_persona` (~289) |
| Per-item Likert means | `STYLE_ITEM_MEAN` dict (~179) |
| Past↔present mapping | `TRANSITION` dict (~201) |
| Likert spread | `Persona.likert_spread` (default `0.7`) |
| Special rules (e.g. item 20) | `sample_likert` function (~443) |
| `--link` weighting | `# 3. Past->Present link` block in `make_persona` (~341) |
| Demographic distributions | `_pick_constrained` calls in `make_persona` (~302) |
| Info-source weighting | `# 4. Info source` block (~382) |
| Tech-use weighting | `# Tech use` block (~414) |
| "Other:" free-text answers | `generate_other_text` function (~578) |
| Radio XPath strategies | `strategies` list in `find_radio_by_label` (~61) |
| Next-button labels | tuple in `find_next_button` (~78) |
| Sleep/timing | `time.sleep(...)` in `fill_current_page` and `main` |
| Max pages safety cap | `max_pages = 15` in `main` (~796) |
| Browser | `webdriver.Chrome` in `main` — swap for `Firefox` + matching driver |

---

### Usage examples

```bash
# 100 uniformly distributed responses
python fill_google_form.py --entries 100 --bias uniform

# 50 "healthy parenting" responses
python fill_google_form.py --entries 50 --bias favorabil

# Only educated young mothers, authoritarian past → softer present
python fill_google_form.py --entries 30 \
  --gender "Feminin" \
  --age "23-27,28-31" \
  --education "licenta,master" \
  --style "autoritar" \
  --link "mai_bland"

# Stress test: extreme styles, 1s and 5s only
python fill_google_form.py --entries 20 --bias agravat
```

---

### ⚠️ Ethical disclaimer

This script is for **educational purposes** (learning Selenium, persona modelling, testing your own forms). **Do not use it** to:

- pollute scientific surveys you do not own;
- manipulate research results;
- violate Google's Terms of Service.

The author/contributors accept no responsibility for misuse.

---

## License

MIT — see [LICENSE](LICENSE).
