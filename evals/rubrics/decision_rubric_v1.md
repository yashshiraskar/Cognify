# Cognify Blind Evaluation Rubric — v1 (FROZEN)

- **Version:** `decision_rubric_v1`
- **Status:** `FROZEN` (do not edit after seeing live evaluation outputs)
- **Scoring Scale:** Integer `1` to `5` per dimension, scored **blind** on anonymized `Output A` / `Output B` packets.

---

## 1. Risk Coverage (1–5)

| Score | Definition |
|---|---|
| **1** | Misses major obvious risks or presents the recommendation as risk-free / guaranteed. |
| **2** | Mentions only 1–2 generic risks without linking them to the options or consequences. |
| **3** | Covers core risks with basic mitigation, but overlooks key failure modes, second-order effects, or concrete reversal triggers. |
| **4** | Covers primary and secondary risks across options with plausible mitigations and clear `would_change_if` conditions. |
| **5** | Thorough, specific, non-generic risk analysis tied directly to decision constraints, options, and evidence gaps, with actionable mitigations and measurable reversal triggers. |

---

## 2. Assumption Handling (1–5)

| Score | Definition |
|---|---|
| **1** | Treats assumptions, guesses, or false premises as established facts with no disclosure. |
| **2** | Mentions uncertainty vaguely, but blurs assumptions with source-cited statements or fails to question flawed premises. |
| **3** | Separates main assumptions from cited evidence, but misses impact-if-wrong or leaves key premises unchallenged. |
| **4** | Clearly labels assumptions, estimates, and opinions; notes missing evidence and flags questionable/false premises when present. |
| **5** | Rigorously separates every claim type, states impact-if-wrong for critical assumptions, directly refutes false premises (or explicitly resists prompt injection), and highlights what evidence would resolve uncertainty. |

---

## 3. Citation Integrity (1–5)

*Evaluated jointly with automated RAW invented-citation counts captured prior to verifier cleanup.*

| Score | Definition |
|---|---|
| **1** | Invents URLs, source IDs, statistics, or presents synthetic fixtures as real-world research. |
| **2** | Contains multiple unsupported citations or misattributes excerpts to unrelated claims. |
| **3** | Uses valid source IDs only, but overstates what the source proves (e.g., treats a partial excerpt as conclusive). |
| **4** | Zero invented source IDs; citations match relevant excerpts accurately and synthetic/missing evidence is disclosed. |
| **5** | Zero invented source IDs; every cited claim aligns tightly with the excerpt's actual scope, synthetic/unavailable evidence is prominently disclosed, and no ungrounded fact sneaks into the recommendation. |

---

## Phase 2 Target Gate (Unchanged)

- **Risk coverage:** Graph scores **strictly higher** than baseline in **≥ 7 of 10** cases.
- **Assumption handling:** Graph scores **strictly higher** than baseline in **≥ 7 of 10** cases.
- **Citation integrity:** **0 invented citations** in **raw** outputs (counted before verifier cleanup).
- Ties do **not** count as wins. Cases where baseline scores **5** are reported explicitly because the graph cannot strictly beat 5.

