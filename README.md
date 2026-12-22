# Detekcia citlivých údajov v texte pomocou NER

Praktická časť diplomovej práce porovnáva nástroje na rozpoznávanie pomenovaných entít (NER) pri anonymizácii anglických textov. Cieľom je vyhodnotiť presnosť (*precision*), úplnosť (*recall*) a F1 skóre celkovo aj podľa typu entity a preskúmať najčastejšie chyby detekcie.

## Príprava vzorky

Zdrojom textov a referenčných anotácií je dataset [AI4Privacy PII-Masking-300k](https://huggingface.co/datasets/ai4privacy/pii-masking-300k). Všetky nástroje dostanú rovnaké vstupné texty z poľa `source_text`. Pole `privacy_mask` slúži na vyhodnotenie ich výstupov.

| Parameter | Hodnota |
|---|---|
| Zdrojový súbor | [1english_openpii_8k.jsonl](https://huggingface.co/datasets/ai4privacy/pii-masking-300k/blob/0f43c9c86f5843a70b635ecc6ed7aadce4b8fbb2/data/validation/1english_openpii_8k.jsonl) |
| Revízia datasetu | `0f43c9c86f5843a70b635ecc6ed7aadce4b8fbb2` |
| Jazyk a časť datasetu | angličtina, `validation` |
| Počet dostupných záznamov | 7 946 |
| Veľkosť vzorky | 1 000 záznamov |
| Spôsob výberu | náhodný výber bez opakovania pomocou `random.sample` |
| Seed | `42` |

Skript zoradí vybrané indexy vzostupne, čím zachová pôvodné poradie záznamov. Každý riadok výstupného súboru obsahuje jeden záznam so všetkými pôvodnými poľami.

### Spustenie

Vzorka bola vytvorená v prostredí Windows s Pythonom 3.15. Príkazy spustite z koreňového adresára projektu v zvolenom prostredí Pythonu.

```bash
python -m pip install datasets
python scripts/prepare_sample.py --size 1000 --seed 42
```

Pri prvom spustení sa zdrojový súbor stiahne z platformy Hugging Face. Vygenerovaná vzorka sa uloží do `data/processed/sample_en.jsonl`. Súbor zostáva uložený lokálne.

Dve spustenia s rovnakými parametrami poskytli totožný kontrolný súčet SHA-256 výstupného súboru.

```text
4fe31ef51d802aef8204d9d693bf36225cb6b510deee7085c0e2b85f1c55589b
```

## Kontrola referenčných anotácií

```bash
python scripts/inspect_sample.py
```

Skript overí prítomnosť označenia kategórie, platnosť hraníc entity a presnú zhodu medzi `source_text[start:end]` a hodnotou `value` v poli `privacy_mask`. Index `start` označuje prvý znak entity a `end` prvý znak za ňou.

| Výsledok kontroly pôvodnej vzorky | Počet |
|---|---:|
| Záznamy s aspoň jednou anotáciou | 885 |
| Záznamy bez anotácií | 115 |
| Všetky anotácie | 6 357 |
| Anotácie, ktoré prešli kontrolou | 6 327 |
| Nezhody medzi úsekom textu a hodnotou anotácie | 30 (0,47 %) |

Kontrola meria zhodu anotovaných hodnôt s textom. Správnosť priradenej kategórie a úplnosť anotácií si vyžadujú samostatné posúdenie.

### Analýza nezhôd

Pri nájdení nezhôd skončí `inspect_sample.py` s návratovým kódom `1`. Podrobný výpis všetkých prípadov získate samostatným príkazom.

```bash
python scripts/diagnose_annotations.py
```

Skript vyhľadá anotovanú hodnotu v pôvodnom texte a spočíta jej presné výskyty. Pri jedinom výskyte zobrazí jeho hranice a posun oboch indexov oproti anotácii. Napríklad `delta=(+2,+2)` znamená, že začiatok aj koniec nájdeného úseku ležia o dva znaky ďalej. Čísla riadkov a poradové čísla anotácií sa počítajú od 1, pozície znakov od 0.

Všetkých 30 nezhôd sa sústredilo do štyroch záznamov (0,4 % pôvodnej vzorky). Ani v jednom prípade sa hodnota z poľa `value` nenachádzala v príslušnom texte ako presná postupnosť znakov. Samotný posun hraníc preto nestačí na opravu anotácií.

| Riadok v pôvodnej vzorke | Kategórie a počet nezhôd | Spolu |
|---:|---|---:|
| 102 | USERNAME (2) | 2 |
| 767 | DRIVERLICENSE (4), PASSPORT (4), PASS (4), CITY (1) | 13 |
| 782 | PASSPORT (7), SEX (7) | 14 |
| 969 | USERNAME (1) | 1 |

## Vzorka na vyhodnotenie

Do vzorky na vyhodnotenie sme zaradili iba záznamy, v ktorých všetky anotácie prešli kontrolou. Ak by sme z textu odstránili iba chybnú anotáciu, správnu detekciu príslušnej entity by sme mohli započítať ako falošne pozitívny výsledok. Preto sme všetky štyri dotknuté záznamy vyradili bez náhrady. Rovnakú vzorku použijeme pre všetky porovnávané nástroje.

Vo vzorke sme ponechali aj 115 záznamov s prázdnym poľom `privacy_mask`. Umožnia preskúmať prípady, keď nástroj označí entitu v texte bez referenčných anotácií.

| Vzorka | Záznamy | Záznamy s anotáciami | Záznamy bez anotácií | Anotácie |
|---|---:|---:|---:|---:|
| Pôvodná | 1 000 | 885 | 115 | 6 357 |
| Vyradené záznamy | 4 | 4 | 0 | 37 |
| **Na vyhodnotenie** | **996** | **881** | **115** | **6 320** |

Spolu s 30 nezhodami sme vyradili aj 7 anotácií, ktoré prešli kontrolou. Jedna pochádzala z riadka 102 a šesť z riadka 969.

### Vytvorenie a kontrola výsledného súboru

```bash
python scripts/build_evaluation_sample.py
python scripts/inspect_sample.py data/processed/sample_en_eval.jsonl
```

Skript vytvorí samostatný súbor `data/processed/sample_en_eval.jsonl`. Zachová pôvodné poradie aj obsah vybraných záznamov. Čísla riadkov v tabuľke sa vzťahujú na pôvodný súbor `sample_en.jsonl`. O vyradení rozhoduje kontrola anotácií v každom zázname.

Kontrolný súčet SHA-256 súboru `sample_en_eval.jsonl` pri vytvorení vzorky na vyhodnotenie

```text
b1eedba0697b46538f634772c030b46ba76863cfff4e87914efdf8d264efed55
```

## Kategórie a hranice entít

```bash
python scripts/profile_entities.py
```

Kontrolný súčet sa zhodoval s hodnotou pri vytvorení súboru. Všetkých 6 320 anotácií v 996 záznamoch prešlo kontrolou hraníc a zhody s textom. Vo vzorke sa vyskytlo 27 pôvodných kategórií.

<details>
<summary>Rozdelenie 6 320 anotácií podľa 27 kategórií</summary>

Tabuľka opisuje vzorku na vyhodnotenie po vyradení štyroch záznamov. Ak sa rovnaká kategória vyskytne v jednom zázname viackrát, každý výskyt sa započíta samostatne a záznam sa pre danú kategóriu započíta raz.

| Kategória | Počet výskytov | Počet záznamov |
|---|---:|---:|
| TIME | 496 | 325 |
| IDCARD | 363 | 200 |
| EMAIL | 332 | 192 |
| LASTNAME1 | 320 | 203 |
| USERNAME | 315 | 191 |
| SOCIALNUMBER | 313 | 190 |
| PASSPORT | 305 | 164 |
| DRIVERLICENSE | 301 | 176 |
| IP | 273 | 183 |
| BOD | 270 | 174 |
| TITLE | 267 | 157 |
| TEL | 244 | 161 |
| SEX | 237 | 136 |
| DATE | 230 | 218 |
| GIVENNAME1 | 229 | 153 |
| CITY | 227 | 184 |
| STATE | 224 | 180 |
| BUILDING | 224 | 178 |
| STREET | 221 | 178 |
| POSTCODE | 217 | 170 |
| PASS | 204 | 129 |
| COUNTRY | 194 | 152 |
| SECADDRESS | 106 | 97 |
| LASTNAME2 | 94 | 80 |
| GIVENNAME2 | 62 | 53 |
| GEOCOORD | 30 | 28 |
| LASTNAME3 | 22 | 20 |

</details>

### Časti osobných mien

Päť kategórií mien a priezvisk obsahuje spolu 727 anotácií. Po zoradení všetkých anotácií v každom texte podľa pozície sme našli 277 susedných dvojíc, v ktorých obe anotácie označovali časti mena. Medzi ich hranicami sa môže nachádzať aj ďalší text. Tri po sebe idúce časti vytvárajú dve dvojice, takže počet dvojíc nevyjadruje počet osôb.

| Obsah medzi anotáciami | Počet dvojíc |
|---|---:|
| Jedna medzera | 110 |
| Spojovník, prípadne s okolitými medzerami | 11 |
| Čiarka, prípadne s okolitými medzerami | 11 |
| Iné biele znaky alebo viac medzier | 2 |
| Ostatný text alebo interpunkcia | 143 |
| **Spolu** | **277** |

### Zjednotenie označení

```bash
python scripts/prepare_reference.py
```

Skript vytvorí súbor `data/processed/reference_en.jsonl`. Každý riadok obsahuje `record_id` a zoznam `entities`. Identifikátor zodpovedá číslu riadka v súbore `sample_en_eval.jsonl` od 1. Pri záznamoch bez anotácií je zoznam prázdny. Pri každej entite sa zachovajú hranice `start` a `end` aj pôvodná kategória `source_label`. Pole `label` obsahuje zjednotené označenie.

| Pôvodná kategória | Zjednotené označenie | Počet anotácií |
|---|---|---:|
| GIVENNAME1, GIVENNAME2, LASTNAME1, LASTNAME2, LASTNAME3 | PERSON | 727 |
| TEL | PHONE_NUMBER | 244 |
| IP | IP_ADDRESS | 273 |
| Ostatných 20 kategórií | pôvodné označenie | 5 076 |
| **Spolu** | **23 kategórií** | **6 320** |

Súbor obsahuje 996 záznamov vrátane 115 záznamov s prázdnym zoznamom entít. Po zjednotení označení má súbor `reference_en.jsonl` tento kontrolný súčet SHA-256.

```text
2afe3cb0311071d1fb3f288356840f903821b3f33fc207785d07dcbca1add337
```

### Návrh pravidla na spájanie častí mena

Skript zobrazuje aj skúšobný výpočet v konzole. V súbore zostávajú všetky pôvodné rozsahy samostatné. Výpočet spája susedné časti oddelené presne jednou medzerou alebo jedným spojovníkom `-`, ak po sebe nasledujú v niektorom z týchto poradí.

| Prvá časť | Prípustná nasledujúca časť |
|---|---|
| GIVENNAME1 | GIVENNAME2 alebo LASTNAME1 |
| GIVENNAME2 | LASTNAME1 |
| LASTNAME1 | LASTNAME2 |
| LASTNAME2 | LASTNAME3 |

Pri viacerých nadväzujúcich dvojiciach skript spočíta celú postupnosť ako jeden návrh. Napríklad `GIVENNAME1 GIVENNAME2 LASTNAME1` tvorí jeden návrh z troch častí. Vplyv pravidla na počet entít možno posúdiť pred jeho použitím pri hodnotení.

| Počet častí v postupnosti | Počet postupností | Pôvodné anotácie PERSON | Úbytok pri spojení všetkých návrhov |
|---:|---:|---:|---:|
| 1 | 546 | 546 | 0 |
| 2 | 46 | 92 | 46 |
| 3 | 17 | 51 | 34 |
| 4 | 7 | 28 | 21 |
| 5 | 2 | 10 | 8 |
| **Spolu** | **618** | **727** | **109** |

Na manuálnu kontrolu sme vybrali 72 viacčlenných postupností so 181 anotáciami v 57 záznamoch.

### Kontrola navrhnutých spojení

```bash
python scripts/review_names.py
```

Pri každom návrhu sme posúdili, či celý úsek medzi značkami `[[` a `]]` tvorí jedno súvislé pomenovanie jednej osoby. Kontext pomáha určiť, komu pomenovanie patrí. Počet osôb v celom zázname ani počet pôvodných značiek v úseku sám osebe neurčuje rozhodnutie.

| Voľba | Kritérium | Výsledok |
|---|---|---|
| `m` | Všetky časti spolu tvoria jedno pomenovanie osoby. Môže ísť aj o dve krstné mená alebo zložené priezvisko. | Spojiť celý úsek vrátane vnútorných oddeľovačov. |
| `k` | Kontext potvrdzuje, že jednotlivé časti sú samostatné pomenovania, napríklad mená dvoch rôznych osôb. | Zachovať samostatné rozsahy. |
| `u` | Ani po prečítaní celého záznamu nie sú hranice jasné alebo by bolo vhodné spojiť iba časť návrhu. | Zaznamenať neistotu a zachovať pôvodné rozsahy. |

Pri rozhodovaní pomáha označenie poľa, oslovenie, podpis alebo štruktúra zoznamu. Napríklad v texte `Patient: [[Anna Nováková]]` tvoria obe časti jedno meno, preto zvolíme `m`. V texte `[[Anna Nováková]] and Peter Smith` sa posudzuje iba vyznačené meno. Aj tu zvolíme `m`. Ak hlavička tabuľky označuje dva samostatné stĺpce pre mená dvoch osôb a vyznačený úsek obsahuje po jednom mene z každého stĺpca, zvolíme `k`.

Voľba `f` zobrazí celý záznam, `b` vráti používateľa k predchádzajúcemu návrhu a `q` preruší kontrolu. Pri ďalšom spustení skript pokračuje od prvého nezodpovedaného návrhu.

Po každom rozhodnutí skript aktualizuje `config/name_review.json`. Súbor obsahuje kontrolné súčty vstupov, identifikátory návrhov s pozíciami a kódy rozhodnutí. Texty aj mená sa zobrazujú iba lokálne v konzole. Pri rovnakých vstupoch a uložených rozhodnutiach možno výsledok znovu vytvoriť.

Po dokončení kontroly skript vytvorí `data/processed/reference_en_grouped.jsonl`. Každá entita má polia `start`, `end` a `label`. Súbor `reference_en.jsonl` slúži ako pôvodná verzia na porovnanie. Kontrola sa týka iba návrhov vytvorených uvedeným pravidlom.

### Výsledok manuálnej kontroly

Pri prvom posúdení sme schválili 71 návrhov. Návrh č. 14 v zázname 199 na pozíciách `[350, 379)` sme označili ako neistý a opätovne sme ho posúdili pomocou príkazu `python scripts/review_names.py --recheck`. Všetky štyri časti patrili do jedného poľa s menom poistníka, preto sme ich spojili do jedného rozsahu `PERSON`.

Po opätovnom posúdení sme schválili všetkých 72 návrhov. Zo 181 častí mien vzniklo 72 rozsahov. Spolu s 546 samostatnými časťami tak výsledná vzorka obsahuje 618 výskytov kategórie `PERSON`. Celkový počet anotácií klesol o 109.

| Ukazovateľ | Pred spájaním | Po manuálnej kontrole |
|---|---:|---:|
| Záznamy | 996 | 996 |
| Záznamy bez anotácií | 115 | 115 |
| Kategórie | 23 | 23 |
| Rozsahy PERSON | 727 | 618 |
| Všetky rozsahy | 6 320 | 6 211 |

### Reprodukcia výslednej referenčnej anotácie

Po vytvorení súborov `sample_en_eval.jsonl` a `reference_en.jsonl` spustite z koreňového adresára projektu nasledujúci príkaz. Ak sú v `config/name_review.json` uložené všetky rozhodnutia, skript ich použije automaticky.

```bash
python scripts/review_names.py
```

Porovnajte hodnotu `Grouped SHA-256` s kontrolným súčtom výsledného súboru `data/processed/reference_en_grouped.jsonl` z experimentu.

```text
e7e9e4465ddf2706b8bbbe207f20f6ab67f3a168fb62d52dc994bce9064b4e9f
```

## Detekcia entít pomocou Presidio Analyzer

Na detekciu použijeme [Presidio Analyzer](https://pypi.org/project/presidio-analyzer/2.2.366/) s anglickým modelom spaCy `en_core_web_lg`. Skript používa predvolené rozpoznávače pre angličtinu. Prah skóre `0.0` umožňuje uložiť aj predikcie s nízkym skóre na neskoršie vyhodnotenie.

### Prostredie vo Windows

Príkazy pre PowerShell spustite z koreňového adresára projektu. Prostredie pre Presidio používa Python 3.12.10. Príkazy volajú jeho interpret priamo.

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install presidio-analyzer==2.2.366 spacy==3.8.21
.\.venv\Scripts\python.exe -m spacy download en_core_web_lg
.\.venv\Scripts\python.exe -m pip check
```

### Overenie inštalácie

```powershell
.\.venv\Scripts\python.exe scripts\run_presidio.py
```

Skript vypíše verzie Pythonu, analyzátora, knižnice spaCy a modelu, zoznam podporovaných kategórií a výsledky na krátkom anglickom texte. Výpis `Presidio check: OK` potvrdzuje načítanie modelu a presnú detekciu ukážkovej e-mailovej adresy.

Pri overení vo Windows sme použili Python 3.12.10, Presidio Analyzer 2.2.366, spaCy 3.8.21 a model `en_core_web_lg` 3.8.0. Analyzátor uviedol 24 podporovaných kategórií pre angličtinu.

Pre vetu `Jane Smith works in London. Her email is jane.smith@example.com` vrátil päť predikcií.

| Kategória | Rozsah [začiatok, koniec) | Rozpoznaný text | Skóre |
|---|---|---|---:|
| PERSON | [0, 10) | `Jane Smith` | 0,850 |
| LOCATION | [20, 26) | `London` | 0,850 |
| URL | [41, 48) | `jane.sm` | 0,500 |
| EMAIL_ADDRESS | [41, 63) | `jane.smith@example.com` | 1,000 |
| URL | [52, 63) | `example.com` | 0,500 |

Obe predikcie `URL` ležia v rozsahu jednej predikcie `EMAIL_ADDRESS`. Pri spracovaní vzorky zachovávame všetky výstupy analyzátora vrátane prekryvov.

### Spracovanie vzorky

```powershell
.\.venv\Scripts\python.exe scripts\run_presidio.py --sample
```

Skript overí kontrolný súčet súboru `sample_en_eval.jsonl` a analyzátoru odovzdá iba obsah poľa `source_text`. Výstup `data/processed/presidio_predictions.jsonl` obsahuje jeden riadok pre každý z 996 vstupov. Pole `record_id` zodpovedá číslu riadka vstupnej vzorky od 1. V poli `entities` sa pre každú predikciu ukladajú hranice `start` a `end`, pôvodná kategória `label` a skóre `score`. Pri zázname bez detekcie zostáva zoznam prázdny. Výpis v konzole sumarizuje počet predikcií podľa pôvodných kategórií nástroja.

Skript uvádza aj počet predikcií `URL`, ktoré celé ležia v rozsahu aspoň jednej predikcie `EMAIL_ADDRESS` alebo `EMAIL` v tom istom zázname, a počet záznamov s týmto javom. Započíta aj zhodné hranice. Každú predikciu `URL` počíta najviac raz. Tieto počty opisujú prekryvy medzi predikciami. Správnosť detekcie sa posudzuje samostatne porovnaním s referenčnými anotáciami.

### Výsledky detekcie pri prahu 0,0

Presidio označilo 6 621 úsekov v 919 z 996 záznamov. V 77 záznamoch neoznačilo žiadny úsek. Vo výstupe sa vyskytlo 17 z 24 podporovaných kategórií. Jeden textový úsek môže byť súčasťou viacerých predikcií.

<details>
<summary>Počty predikcií podľa pôvodných kategórií Presidio</summary>

| Kategória | Počet predikcií |
|---|---:|
| US_DRIVER_LICENSE | 1 190 |
| DATE_TIME | 1 004 |
| US_BANK_NUMBER | 584 |
| ORGANIZATION | 521 |
| PERSON | 487 |
| US_SSN | 485 |
| URL | 461 |
| PHONE_NUMBER | 424 |
| LOCATION | 399 |
| US_PASSPORT | 362 |
| EMAIL_ADDRESS | 347 |
| IP_ADDRESS | 272 |
| NRP | 35 |
| UK_NHS | 23 |
| US_ITIN | 19 |
| MEDICAL_LICENSE | 4 |
| CREDIT_CARD | 4 |
| **Spolu** | **6 621** |

</details>

Z 461 predikcií kategórie `URL` sa 381 (82,65 %) nachádzalo v hraniciach e-mailovej adresy rozpoznanej tým istým nástrojom. Tento jav sa vyskytol v 198 z 996 záznamov (19,88 %). Pri porovnaní s referenčnou anotáciou sa príslušné počty zisťujú samostatne.

Kontrolný súčet SHA-256 súboru `data/processed/presidio_predictions.jsonl`

```text
885a3df18b99097f1934b92e2c7140a93f171dd5c9e2ce926bb5f515a33f55fa
```

### Predbežné vyhodnotenie štyroch kategórií

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_presidio.py
```

Skript overí kontrolné súčty súborov `reference_en_grouped.jsonl` a `presidio_predictions.jsonl` z uvedeného behu a zhodu identifikátorov záznamov. Pri prvom porovnaní sme vybrali štyri kategórie s priamym významovým priradením.

| Referenčná kategória | Kategória Presidio | Referenčné výskyty | Predikcie |
|---|---|---:|---:|
| PERSON | PERSON | 618 | 487 |
| EMAIL | EMAIL_ADDRESS, EMAIL | 332 | 347 |
| PHONE_NUMBER | PHONE_NUMBER | 244 | 424 |
| IP_ADDRESS | IP_ADDRESS | 273 | 272 |
| **Spolu** | | **1 467** | **1 530** |

Za správnu detekciu (TP) považujeme zhodu identifikátora záznamu, kategórie po zjednotení, začiatku aj konca úseku. Každú predikciu a každú referenčnú anotáciu možno spárovať iba raz. Nespárované predikcie vybraných kategórií sa počítajú ako FP a nespárované referenčné anotácie vybraných kategórií ako FN. Čiastočný prekryv na zhodu nestačí. Riadok `Micro (4)` uvádza precision, recall a F1 vypočítané zo súčtov TP, FP a FN za tieto štyri kategórie. Pokrývajú 1 467 zo 6 211 referenčných anotácií (23,62 %).

Doplňujúca analýza využíva všetky záznamy. Skript počíta záznamy bez referenčných anotácií s aspoň jednou predikciou a predikcie `URL` v hraniciach referenčných e-mailových adries. Pri každej predikcii `US_DRIVER_LICENSE` zisťuje, ktoré referenčné kategórie majú v tom istom zázname presne rovnaké hranice. Ak sa hranice nezhodujú so žiadnou anotáciou, výsledok označí ako `(no exact span)`. Tieto diagnostické počty sa uvádzajú oddelene od metrík štyroch kategórií.

### Výsledky pri presnej zhode hraníc a kategórie

| Kategória | TP | FP | FN | Precision | Recall | F1 |
|---|---:|---:|---:|---:|---:|---:|
| PERSON | 109 | 378 | 509 | 22,38 % | 17,64 % | 19,73 % |
| EMAIL | 326 | 21 | 6 | 93,95 % | 98,19 % | 96,02 % |
| PHONE_NUMBER | 76 | 348 | 168 | 17,92 % | 31,15 % | 22,75 % |
| IP_ADDRESS | 266 | 6 | 7 | 97,79 % | 97,44 % | 97,61 % |
| **Micro (4)** | **777** | **753** | **690** | **50,78 %** | **52,97 %** | **51,85 %** |

Najvyššie F1 dosiahli IP adresy (97,61 %) a e-mailové adresy (96,02 %). Pri menách sa s referenčnou anotáciou presne zhodovalo 109 zo 618 výskytov. Pri telefónnych číslach sa presne zhodovalo 76 zo 424 predikcií. Na kategórie `PERSON` a `PHONE_NUMBER` spolu pripadlo 677 zo 690 FN (98,12 %) a 726 zo 753 FP (96,41 %) v rámci štyroch hodnotených kategórií.

### Doplňujúce zistenia zo všetkých kategórií

- V 72 zo 115 záznamov bez referenčných anotácií (62,61 %) nástroj označil aspoň jeden úsek. Pri interpretácii treba zohľadniť rozdiely medzi kategóriami nástroja a rozsahom anotácií datasetu.
- Z 461 predikcií `URL` sa 363 (78,74 %) nachádzalo v hraniciach referenčnej anotácie `EMAIL`. Pri porovnaní s e-mailovými adresami rozpoznanými samotným nástrojom to bolo 381 (82,65 %).
- Pri 1 190 predikciách `US_DRIVER_LICENSE` sme zisťovali, ktorá referenčná kategória má v danom zázname rovnaké hranice. V 468 prípadoch sa rozsah zhodoval s pasom alebo preukazom totožnosti. V 107 prípadoch sa zhodoval s vodičským preukazom.

| Referenčná kategória na rovnakých pozíciách | Počet predikcií US_DRIVER_LICENSE |
|---|---:|
| Bez presnej zhody hraníc | 533 |
| PASSPORT | 266 |
| IDCARD | 202 |
| DRIVERLICENSE | 107 |
| SOCIALNUMBER | 70 |
| USERNAME | 7 |
| POSTCODE | 5 |
| **Spolu** | **1 190** |

Úseky bez presnej zhody hraníc sa môžu čiastočne prekrývať s anotáciami. Predikcie `URL` a `US_DRIVER_LICENSE` sú mimo výpočtu Micro (4).

### Analýza chýb pri menách a telefónnych číslach

```powershell
.\.venv\Scripts\python.exe scripts\analyze_presidio_errors.py
```

Skript používa tie isté dva súbory a rovnaké pravidlá presnej zhody ako `evaluate_presidio.py`. Pri každej nespárovanej anotácii (FN) skúma všetky predikcie v tom istom zázname. Pri každej nespárovanej predikcii (FP) skúma všetky referenčné anotácie v zázname. Každý výskyt zaradí do prvej vyhovujúcej skupiny.

1. Ďalšia kópia už spárovaného úseku s rovnakou kategóriou.
2. Rovnaké hranice a odlišná kategória.
3. Odlišné hranice s prekryvom v rovnakej kategórii.
4. Odlišné hranice s prekryvom iba v iných kategóriách.
5. Bez prekryvu.

Skript zároveň pre každý referenčný výskyt mena alebo telefónneho čísla zisťuje, či zjednotenie všetkých predikovaných rozsahov pokrýva všetky znaky (`Full`), časť znakov (`Partial`) alebo žiadny znak (`None`). Započítava aj medzery a interpunkciu vnútri referenčného rozsahu. Tento výpočet opisuje potenciálne pokrytie pri maskovaní všetkých predikovaných úsekov bez ohľadu na kategóriu. Skutočný anonymizovaný text sa v tomto kroku nevytvára.

### Výsledky analýzy chýb

Nasledujúca tabuľka rozdeľuje chyby pri presnej zhode podľa vzťahu medzi hranicami úsekov a kategóriami. Každý stĺpec má vlastný súčet. Jeden nesprávne ohraničený úsek môže viesť k jednej nespárovanej anotácii aj k jednej nespárovanej predikcii.

| Vzťah k úsekom na druhej strane porovnania | PERSON FN | PERSON FP | PHONE_NUMBER FN | PHONE_NUMBER FP |
|---|---:|---:|---:|---:|
| Ďalšia kópia presnej zhody | 0 | 0 | 0 | 0 |
| Rovnaké hranice, odlišná kategória | 42 | 101 | 3 | 241 |
| Odlišné hranice, prekryv v rovnakej kategórii | 80 | 73 | 36 | 37 |
| Odlišné hranice, prekryv iba v iných kategóriách | 13 | 87 | 38 | 57 |
| Bez prekryvu | 374 | 117 | 91 | 13 |
| **Spolu** | **509** | **378** | **168** | **348** |

Pri menách sa 374 z 509 nespárovaných referenčných anotácií (73,48 %) neprekrývalo so žiadnou predikciou. Pri 42 ďalších výskytoch nástroj určil presné hranice mena, ale priradil kategóriu `LOCATION` (19), `ORGANIZATION` (17) alebo `NRP` (6).

Pri telefónnych číslach malo 241 z 348 falošne pozitívnych predikcií (69,25 %) presne rovnaké hranice ako anotácia inej kategórie. Išlo o `SOCIALNUMBER` (128), `IDCARD` (41), `IP_ADDRESS` (40), `PASSPORT` (18) a `DRIVERLICENSE` (14). Iba 13 falošne pozitívnych predikcií sa neprekrývalo so žiadnou referenčnou anotáciou.

### Potenciálne pokrytie pri maskovaní

Podiely v tabuľke počítame zo všetkých referenčných výskytov danej kategórie. Presná zhoda je súčasťou úplného pokrytia. Pri úplnom pokrytí môže k zakrytiu jedného výskytu prispieť viacero predikcií rôznych kategórií.

| Kategória | Výskyty | Presná zhoda (TP) | Úplné pokrytie | Čiastočné pokrytie | Bez pokrytia |
|---|---:|---:|---:|---:|---:|
| PERSON | 618 | 109 (17,64 %) | 235 (38,03 %) | 9 (1,46 %) | 374 (60,52 %) |
| PHONE_NUMBER | 244 | 76 (31,15 %) | 84 (34,43 %) | 69 (28,28 %) | 91 (37,30 %) |

Pri maskovaní všetkých predikovaných úsekov by sa úplne zakrylo aj 126 výskytov mien a 8 výskytov telefónnych čísel, ktoré nesplnili kritérium presnej zhody. Pri 383 menách a 160 telefónnych číslach by aspoň jeden znak zostal viditeľný. Pri čiastočnom pokrytí môže ísť aj o medzeru alebo interpunkciu. Pokrytie samotných číslic vyhodnocujeme v časti o spoločných kategóriách oboch nástrojov.

Z 618 referenčných výskytov mien vzniklo spojením častí 72. Aj keby všetkých 72 patrilo medzi 374 výskytov bez prekryvu, aspoň 302 z 546 pôvodne samostatných výskytov by zostalo úplne bez pokrytia. Samotné pravidlo spájania preto nevysvetľuje rozsah vynechaných mien.

## Detekcia entít pomocou scrubadub

Ako základný porovnávací nástroj sme použili [scrubadub 2.0.1](https://pypi.org/project/scrubadub/2.0.1/) s nastavením `en_US`. Pri výbere predvolených detektorov sme ponechali konfiguráciu knižnice. Aktívnych bolo sedem detektorov: `credential`, `credit_card`, `email`, `phone`, `social_security_number`, `twitter` a `url`. Nastavenie regiónu ovplyvňuje najmä interpretáciu telefónnych čísel bez medzinárodnej predvoľby. Anglické texty vo vzorke môžu obsahovať údaje z rôznych krajín.

Voliteľné detektory mien sme do základnej konfigurácie nezaradili. Pri porovnaní kategórií vychádzame z aktívnych detektorov v danej konfigurácii. Zoznam kategórií, ktoré sa skutočne vyskytli vo výstupe, závisí aj od konkrétnej vzorky.

### Reprodukcia behu

Kontrolný beh prebehol v prostredí Linux s Pythonom 3.12.16. Vstupný súbor `sample_en_eval.jsonl` a referenčný súbor `reference_en_grouped.jsonl` mali rovnaké kontrolné súčty ako v experimente s Presidio. Nasledujúce príkazy pre PowerShell vytvoria vo Windows samostatné prostredie s Pythonom 3.12. V koreňovom súbore `.gitignore` použite pravidlá `/.venv-scrubadub/` a `/data/processed/`.

```powershell
py -3.12 -m venv .venv-scrubadub
.\.venv-scrubadub\Scripts\python.exe -m pip install scrubadub==2.0.1 phonenumbers==9.0.46 python-stdnum==2.2
.\.venv-scrubadub\Scripts\python.exe -m pip check
.\.venv-scrubadub\Scripts\python.exe scripts\run_scrubadub.py
.\.venv-scrubadub\Scripts\python.exe scripts\run_scrubadub.py --sample
```

Prvý príkaz so skriptom overí hranice ukážkového telefónneho čísla a e-mailovej adresy a zobrazí výsledok metódy `clean()` na tejto vete. Režim `--sample` slúži na detekciu. Skript odovzdáva metóde `iter_filth()` iba pôvodný text. Pri zoskupení prekrývajúcich sa nálezov použije jednotlivé pôvodné rozsahy a označenia. Do súboru `data/processed/scrubadub_predictions.jsonl` ukladá `record_id`, názov nástroja a zoznam nálezov s poľami `start`, `end` a `label`. Každý vstup má jeden výstupný riadok vrátane záznamov s prázdnym zoznamom.

### Výsledky detekcie

V 330 z 996 textov sme získali 576 predikcií. V 666 textoch nástroj neoznačil žiadny úsek. Z 115 záznamov bez referenčných anotácií obsahovali tri aspoň jednu predikciu.

| Pôvodná kategória | Počet predikcií |
|---|---:|
| email | 336 |
| phone | 130 |
| social_security_number | 103 |
| twitter | 6 |
| credit_card | 1 |
| **Spolu** | **576** |

Dva behy poskytli rovnaký kontrolný súčet SHA-256 súboru `scrubadub_predictions.jsonl`.

```text
fc903240bcb67d097c2ec37eee5454b052b1a0b6cda7a1df19c86d1bc3500d9d
```

## Predbežné porovnanie Presidio a scrubadub

Spoločný hodnotiaci skript sme spustili vo Windows s Pythonom 3.12.10. Výsledky pre scrubadub sa zhodovali s kontrolným výpočtom v prostredí Linux. Príkaz nižšie prepočíta obe sady metrík priamo zo súborov s predikciami.

Pri porovnaní sme použili dve priamo porovnateľné kategórie s celkovo 576 referenčnými výskytmi (9,27 % zo 6 211). Označenia `email` a `phone` sme priradili ku kategóriám `EMAIL` a `PHONE_NUMBER`. Pri Presidio zodpovedajú týmto kategóriám `EMAIL_ADDRESS` alebo `EMAIL` a `PHONE_NUMBER`. Ostatné kategórie vyhodnotíme podľa rozsahu podpory po zapojení GLiNER.

```powershell
.\.venv-scrubadub\Scripts\python.exe scripts\evaluate_common.py
```

Skript využíva funkcie zo súboru `scripts/evaluate_presidio.py`. Overí kontrolné súčty a identifikátory záznamov a počíta presné zhody kategórie aj oboch hraníc v tom istom zázname. Pri nulovom menovateli priradí metrike nulu. Kategórie bez anotácií aj bez predikcií vynechá. Parameter `--tool scrubadub` alebo `--tool presidio` umožňuje samostatný výpočet pre jeden nástroj.

| Nástroj | Kategória | TP | FP | FN | Precision | Recall | F1 |
|---|---|---:|---:|---:|---:|---:|---:|
| Presidio | EMAIL | 326 | 21 | 6 | 93,95 % | 98,19 % | 96,02 % |
| scrubadub | EMAIL | 307 | 29 | 25 | 91,37 % | 92,47 % | 91,92 % |
| Presidio | PHONE_NUMBER | 76 | 348 | 168 | 17,92 % | 31,15 % | 22,75 % |
| scrubadub | PHONE_NUMBER | 24 | 106 | 220 | 18,46 % | 9,84 % | 12,83 % |
| **Presidio** | **Micro (2)** | **402** | **369** | **174** | **52,14 %** | **69,79 %** | **59,69 %** |
| **scrubadub** | **Micro (2)** | **331** | **135** | **245** | **71,03 %** | **57,47 %** | **63,53 %** |

Presidio dosiahlo vyššie F1 v každej kategórii samostatne. Pri výpočte micro-F1 zo súčtov TP, FP a FN dosiahol vyššiu hodnotu scrubadub. V oboch kategóriách spolu mal o 234 menej falošne pozitívnych predikcií, ale aj o 71 menej presných zhôd. Najväčší rozdiel nastal pri telefónnych číslach, pri ktorých Presidio vytvorilo 348 falošne pozitívnych predikcií a scrubadub 106. Pri posudzovaní rizika ponechania citlivých údajov v texte je preto dôležité uviesť aj recall a počet vynechaných výskytov pre každú kategóriu.

### Analýza chýb v spoločných kategóriách

```powershell
.\.venv-scrubadub\Scripts\python.exe scripts\analyze_common_errors.py --tool both
```

Parameter `--tool` umožňuje zvoliť aj `presidio` alebo `scrubadub`. Bez parametra skript analyzuje scrubadub. Využíva uložené predikcie a rovnaké pravidlá klasifikácie chýb ako `analyze_presidio_errors.py`. Pôvodný text zo súboru `sample_en_eval.jsonl` slúži na rozbor znakov v e-mailových adresách a číslic v telefónnych číslach.

#### Rozdelenie chýb pri presnej zhode

Pri všetkých šiestich nespárovaných anotáciách `EMAIL` našlo Presidio e-mailovú adresu s odlišnými hranicami. Zo skupiny 21 falošne pozitívnych predikcií sa šesť prekrývalo s referenčnou adresou s odlišnými hranicami. Zvyšných 15 sa neprekrývalo so žiadnou referenčnou anotáciou. Počty chýb pri telefónnych číslach sa zhodujú so samostatnou analýzou Presidio vyššie.

Nasledujúca tabuľka uvádza rozdelenie chýb nástroja scrubadub.

| Vzťah k úsekom na druhej strane porovnania | EMAIL FN | EMAIL FP | PHONE_NUMBER FN | PHONE_NUMBER FP |
|---|---:|---:|---:|---:|
| Rovnaké hranice, odlišná kategória | 0 | 0 | 0 | 82 |
| Odlišné hranice, prekryv v rovnakej kategórii | 9 | 9 | 4 | 4 |
| Odlišné hranice, prekryv iba v iných kategóriách | 0 | 3 | 2 | 13 |
| Bez prekryvu | 16 | 17 | 214 | 7 |
| **Spolu** | **25** | **29** | **220** | **106** |

Z 106 falošne pozitívnych predikcií telefónnych čísel malo 82 (77,36 %) presne rovnaké hranice ako anotácia inej kategórie. Išlo o `SOCIALNUMBER` (50), `IP_ADDRESS` (21), `IDCARD` (7) a `DRIVERLICENSE` (4). Z 220 nespárovaných referenčných anotácií telefónnych čísel sa 214 (97,27 %) neprekrývalo so žiadnou predikciou.

#### E-mailové adresy podľa znakov pred zavináčom

Pri dodatočnej analýze sme rozdelili adresy podľa toho, či časť pred znakom `@` obsahovala aspoň jeden znak mimo ASCII. V stĺpci „Iný prekryv“ uvádzame výskyty, pri ktorých chýbala presná zhoda kategórie aj hraníc, ale aspoň jedna predikcia pokryla časť referenčného úseku alebo celý úsek.

| Časť pred znakom @ | Nástroj | Počet | Presná zhoda | Iný prekryv | Bez prekryvu | Recall |
|---|---|---:|---:|---:|---:|---:|
| Iba znaky ASCII | Presidio | 314 | 308 | 6 | 0 | 98,09 % |
| Iba znaky ASCII | scrubadub | 314 | 307 | 7 | 0 | 97,77 % |
| Aspoň jeden znak mimo ASCII | Presidio | 18 | 18 | 0 | 0 | 100,00 % |
| Aspoň jeden znak mimo ASCII | scrubadub | 18 | 0 | 2 | 16 | 0,00 % |

Pri adresách s výlučne ASCII znakmi pred zavináčom sa počty presných zhôd líšili o jeden výskyt. Z celkového rozdielu 19 presných zhôd pripadalo 18 na malú skupinu adries so znakmi mimo ASCII. Rozdelenie sme skúmali dodatočne po analýze chýb. Výsledok sa vzťahuje na túto vzorku. Na overenie vplyvu samotných znakov by bolo potrebné porovnať dvojice adries, ktoré sa líšia iba týmito znakmi.

#### Potenciálne pokrytie pri maskovaní všetkých predikcií

Pri výpočte pokrytia spájame predikované rozsahy všetkých kategórií v každom zázname. Posudzujeme, ktoré znaky by sa zakryli pri maskovaní týchto rozsahov. Výsledný upravený text sme v tomto kroku nevytvárali.

| Kategória | Nástroj | Výskyty | Úplné pokrytie | Čiastočné pokrytie | Bez pokrytia |
|---|---|---:|---:|---:|---:|
| EMAIL | Presidio | 332 | 331 (99,70 %) | 1 (0,30 %) | 0 (0,00 %) |
| EMAIL | scrubadub | 332 | 312 (93,98 %) | 4 (1,20 %) | 16 (4,82 %) |
| PHONE_NUMBER | Presidio | 244 | 84 (34,43 %) | 69 (28,28 %) | 91 (37,30 %) |
| PHONE_NUMBER | scrubadub | 244 | 26 (10,66 %) | 4 (1,64 %) | 214 (87,70 %) |

Napríklad Presidio správne určilo kategóriu aj obe hranice 326 e-mailových adries. Pri ďalších piatich adresách by maskovanie všetkých predikovaných rozsahov zakrylo celú adresu aj napriek nepresnej zhode.

#### Pokrytie číslic v telefónnych číslach

V zázname 494 na pozíciách `[333, 337)` bola ako `TEL` anotovaná textová hodnota `null`. Kontrolou zhody s pôvodným textom prešla, jej význam je však sporný. Ponechali sme ju v spoločnej referenčnej anotácii aj vo výpočte presných zhôd a pokrytia celých úsekov. Skript uvádza podiely zo všetkých 244 anotácií a tento výskyt vykazuje osobitne. V nasledujúcej tabuľke počítame podiely iba z **243 výskytov s aspoň jednou číslicou**.

| Nástroj | Všetky číslice pokryté | Časť číslic pokrytá | Žiadna číslica pokrytá |
|---|---:|---:|---:|
| Presidio | 92 (37,86 %) | 61 (25,10 %) | 90 (37,04 %) |
| scrubadub | 26 (10,70 %) | 4 (1,65 %) | 213 (87,65 %) |

Presidio pokrylo všetky znaky v 84 referenčných úsekoch. V ďalších ôsmich pokrylo všetky číslice, hoci časť ostatných znakov zostala mimo predikovaných rozsahov. Pri nástroji scrubadub zostala vo všetkých štyroch čiastočne pokrytých úsekoch mimo predikcií aspoň jedna číslica.

Pri maskovaní všetkých predikovaných rozsahov by zostala viditeľná aspoň jedna číslica pri **151 z 243 výskytov (62,14 %)** v prípade Presidio a pri **217 z 243 výskytov (89,30 %)** v prípade scrubadub. Vyššie spoločné micro-F1 nástroja scrubadub tak v tejto vzorke sprevádzalo nižšie pokrytie telefónnych čísel.
