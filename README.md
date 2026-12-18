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

Pravidlo navrhlo 72 viacčlenných postupností so 181 anotáciami. Ak by sme prijali všetky návrhy, počet rozsahov `PERSON` by klesol zo 727 na 618 a celkový počet anotácií zo 6 320 na 6 211. Ide o skúšobný výpočet pred kontrolou kontextu.

### Kontrola navrhnutých spojení

```bash
python scripts/review_names.py
```

Pri kontrole všetkých 72 návrhov sme použili rovnaké kritérium. Pri každom návrhu rozhodujeme, či celý úsek medzi značkami `[[` a `]]` tvorí jedno súvislé pomenovanie jednej osoby. Kontext pomáha určiť, komu pomenovanie patrí. Počet osôb v celom zázname ani počet pôvodných značiek v úseku sám osebe neurčuje rozhodnutie.

| Voľba | Kritérium | Výsledok |
|---|---|---|
| `m` | Všetky časti spolu tvoria jedno pomenovanie osoby. Môže ísť aj o dve krstné mená alebo zložené priezvisko. | Spojiť celý úsek vrátane vnútorných oddeľovačov. |
| `k` | Kontext potvrdzuje, že jednotlivé časti sú samostatné pomenovania, napríklad mená dvoch rôznych osôb. | Zachovať samostatné rozsahy. |
| `u` | Ani po prečítaní celého záznamu nie sú hranice jasné alebo by bolo vhodné spojiť iba časť návrhu. | Zaznamenať neistotu a zachovať pôvodné rozsahy. |

Pri rozhodovaní pomáha označenie poľa, oslovenie, podpis alebo štruktúra zoznamu. Napríklad v texte `Patient: [[Anna Nováková]]` tvoria obe časti jedno meno, preto zvolíme `m`. V texte `[[Anna Nováková]] and Peter Smith` sa posudzuje iba vyznačené meno. Aj tu zvolíme `m`. Ak hlavička tabuľky označuje dva samostatné stĺpce pre mená dvoch osôb a vyznačený úsek obsahuje po jednom mene z každého stĺpca, zvolíme `k`.

Voľba `f` zobrazí celý záznam, `b` vráti používateľa k predchádzajúcemu návrhu a `q` preruší kontrolu. Pri ďalšom spustení skript pokračuje od prvého nezodpovedaného návrhu.

Po každom rozhodnutí skript aktualizuje `config/name_review.json`. Súbor obsahuje kontrolné súčty vstupov, identifikátory návrhov s pozíciami a kódy rozhodnutí. Texty aj mená sa zobrazujú iba lokálne v konzole. Pri rovnakých vstupoch a uložených rozhodnutiach možno výsledok znovu vytvoriť.

Po dokončení kontroly skript vytvorí `data/processed/reference_en_grouped.jsonl`. Každá entita má polia `start`, `end` a `label`. Súbor `reference_en.jsonl` slúži ako pôvodná verzia na porovnanie. Kontrola sa týka iba návrhov vytvorených uvedeným pravidlom.

### Výsledok kontroly pred opätovným posúdením

V 57 záznamoch sme posúdili 72 návrhov. V 71 prípadoch sme spojili spolu 177 častí do 71 rozsahov `PERSON`. Jeden návrh so štyrmi časťami sme označili ako neistý (`u`) a zachovali sme jeho pôvodné hranice. Žiadny návrh sme neoznačili voľbou `k`.

| Ukazovateľ | Pred spájaním | Po kontrole |
|---|---:|---:|
| Záznamy | 996 | 996 |
| Rozsahy PERSON | 727 | 621 |
| Všetky rozsahy | 6 320 | 6 214 |

Na opätovné posúdenie zostal návrh č. 14 v zázname 199 na pozíciách `[350, 379)`. Kontrolný súčet SHA-256 súboru `reference_en_grouped.jsonl` pred opätovným posúdením je uvedený nižšie.

```text
f5af712e802c7bf1eecbc1e9049537b238e5a291056eaacb487cddd38e5be38d
```

### Opätovná kontrola hraníc

Po dokončení posúdenia všetkých návrhov možno opätovne prejsť prípady s rozhodnutím `k` alebo `u`.

```bash
python scripts/review_names.py --recheck
```

Po prerušení voľbou `q` pokračujte rovnakým príkazom s parametrom `--recheck`. Priebežné rozhodnutia sa ukladajú do `data/processed/name_recheck.json`. Po dokončení kontroly skript aktualizuje `config/name_review.json`, znova vytvorí `reference_en_grouped.jsonl` a vypíše jeho nový kontrolný súčet. Na reprodukciu výsledku z uložených rozhodnutí stačí spustiť skript bez parametrov.
