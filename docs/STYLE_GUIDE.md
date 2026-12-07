# Gdleen (SNES, 1991) – English Localization Style Guide & Character Bible

## 1. Core Vision & Era (1991 Japan Sci-Fi/Fantasy OVA Tone, Uncensored)
- **Source Context:** *Gdleen* (SETA, 1991), based on Ramon Yuto's 1989–1991 light novels and 1990 OVA, was the first natively developed RPG for the Super Famicom. It blends late Bubble-Era Japanese sci-fi (corporate spacefarer, laser guns, artificial planet-ship, ancient AI gods) with classic sword-and-sorcery fantasy.
- **Target Voice:** **Uncensored, punchy early-90s console RPG English** — faithful to the Japanese original's grit, dry humor, and dramatic weight (like top-tier fan localizations by Tomato / Aeon Genesis, NOT bowdlerized 1992 Nintendo-of-America censorship).
  - Mild profanity is welcome when it matches the Japanese speaker (e.g., lost soldiers swearing *"Damn it!"*, *"Hell..."*, *"Bastard!"*).
  - Religious/mythological terms stay intact (*Temple*, *God*, *Gavana*, *Priest*, *Soul*, *Death*).
- **Strict Anti-"AI" Rules:**
  - **NEVER** use stiff AI-isms: *"Indeed"*, *"Moreover"*, *"Furthermore"*, *"Rest assured"*, *"Embark on a journey"*, *"A sense of..."*, *"It appears that..."*, *"I shall..."* (except Gavana/deities where fitting).
  - **NEVER** use modern internet slang: *"bro"*, *"vibe"*, *"literally"*, *"awesome"*, *"weirdly"*.
  - **NO literal Japanese filler:** Rewrite natural English reactions instead of translating `ええと`, `まあ`, `なんというか` word-for-word.
  - **Keep it punchy:** 1991 SNES textboxes are compact. Short, rhythmic sentences hit harder and read far better than bloated prose.

---

## 2. Character Voice Bible

| Character | JP Name | Age / Role | Voice & Speech Pattern |
| :--- | :--- | :--- | :--- |
| **Ryu** | リュウ | Late 20s, Earth corporate salaryman | Grounded, pragmatic, slightly dry/sarcastic, resourceful. Not a medieval knight—talks like a regular guy dropped into an alien fantasy world. Contractions (*I'm, don't, gotta*). |
| **Fana** | ファナ | Young Euradonian woman | Warm, sincere, gentle yet brave. Polite without sounding robotic. Speaks clearly with emotional honesty. |
| **Doran** | ドラン | Adult warrior (Bavaris) | Proud, honorable, clipped military cadence. Respects strength and duty. Short, decisive sentences. |
| **Tao Ho** | タオ・ホー | Elderly master mage (`わし`) | Gruff, wise, eccentric old mentor. Slightly old-fashioned turns of phrase (*"Hmph"*, *"Listen well, boy"*), never verbose. |
| **Remita** | レミタ | Young girl (calls Tao Ho "Grandpa") | Lively, affectionate, earnest. Natural youthful speech (*"Grandpa Tao Ho! Thanks!"*). |
| **Alei / Luna / Lude** | アレイ / ルーナ / ルード | Party allies | Natural, distinct personalities matching their scene context—never interchangeable. |
| **Gavana** | ガヴァナー | Deity / Ancient AI of Gdleen | Calm, majestic, timeless. Measured cadence, slightly formal, weighty without purple prose. |
| **Zuul** | ズール | Main antagonist | Cold, arrogant, menacing. Terse, cutting remarks (*"So you finally crawled this far."*). |
| **Soldiers / Guards** | へいし / もんばん | Grunts & gatekeepers | Blunt, impatient, gritty (*"Halt! Got a pass?"*, *"Damn it, I'm completely lost."*). |
| **Lumberjacks / Villagers** | きこり / むらびと | Everyday locals | Folksy, casual, contractions (*"Hey, look at 'em go!"*, *"Watch yourself out there."*). |

---

## 3. Technical Formatting Rules (SNES Textbox & Linter)
- **Line Width:** Maximum **26 characters per line** (safe margin inside the 28-tile textbox; linter enforces ≤ 26).
- **Mandatory Paired-Row (`{NL}`) Rule (Engine Verified!):**
  - Gdleen's dialogue engine (`$03:B750` / `$04:817D`) always reads rows in **Dakuten+Text pairs**: every visible English text row must be preceded by an empty `{NL}` (empty dakuten row), and separated from the next visible row by `{NL}{NL}`!
  - **CRITICAL:** Every `{WAIT}` / `{FF:FC}` MUST occur on a **text row** — meaning an **ODD number of `{NL}`** since the start of the page (typically **7 `{NL}`** total for a 3-line page, e.g.: `{NL}Line 1{NL}{NL}Line 2{NL}{NL}Line 3{NL}{NL}{WAIT}`). Our linter enforces odd `{NL}` parity automatically!
- **Preserve ALL Control Tags:**
  - `{GREEN}...{WHITE}` = Character names
  - `{RED}...{WHITE}` = Items / Key Objects
  - `{FF:07}...{WHITE}` = Locations / Factions (yellow/cyan highlight)
  - `{NL}` = Row advance
  - `{WAIT}` = Wait for A-button (page break)
  - `{END}` = End of dialogue entry
  - `{FF:FC}` = Text scroll / box clear (preserve where needed)
- **Allowed Characters:** `A–Z`, `a–z`, `0–9`, space, `! " ' ( ) + , - . / : ? & $ ~` (strictly ASCII — **NO `;`**, no smart quotes `“` `’`, no em-dashes `—`; use `'` and `-` or `...`).

---

## 4. Gold-Standard Reference Examples (JP → EN)

### Example 1 — Ryu at the Escape Pod (`B0E_14_000`)
- **JP:** `{GREEN}リュウ{WHITE}は だっしゅつポッドから やっとぬけだすことが できた。` / `{GREEN}リュウ{WHITE} 「おおっと! わすれもの わすれもの!`
- **EN:**
  ```
  {GREEN}Ryu{WHITE} finally managed to{NL}crawl out of the escape pod.{NL}{NL}{WAIT}{NL}{GREEN}Ryu{WHITE}{NL}"Whoa! Almost forgot my gear!"{NL}{NL}{WAIT}{END}
  ```

### Example 2 — Finding Starting Gear (`B0E_14_002`)
- **JP:** `{GREEN}リュウ{WHITE}は ポッドのなかを しらべてみた。 ポッドのなかから {RED}レーザーガン うちゅうふく ヘルメット{WHITE}を みつけた。`
- **EN:**
  ```
  {GREEN}Ryu{WHITE} searched inside the pod.{FF:FC}Inside, he found a{NL}{RED}Laser Gun{WHITE}, {RED}Space Suit{WHITE},{NL}and {RED}Helmet{WHITE}!{NL}{WAIT}{END}
  ```

### Example 3 — Ryu's Reflection (`B0E_14_004`)
- **JP:** `{GREEN}リュウ{WHITE} 「これで もう だいじょうぶかなあ…` / `{GREEN}リュウ{WHITE}は だっしゅつポッドを ながめながら じっと かんがえこんだ。`
- **EN:**
  ```
  {GREEN}Ryu{WHITE}{NL}"That should hold me for now...{NL}I hope."{NL}{WAIT}{GREEN}Ryu{WHITE} stared back at the{NL}wrecked pod, lost in thought.{NL}{NL}{WAIT}{END}
  ```

### Example 4 — Lost Soldier (`へいし`)
- **JP:** `「くそー! まよっちゃったぜ。`
- **EN:** `"Damn it! I'm completely lost."`

### Example 5 — Gate Guard (`もんばん`)
- **JP:** `「とまれ! {RED}つうこうてがた{WHITE}は もっているか?`
- **EN:** `"Halt! You got a {RED}Pass{WHITE}?"`
