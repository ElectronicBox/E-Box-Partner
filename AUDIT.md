# E.Box Partner — 236-Item Existence Audit

Audit date: 2026-12-08. Verified against current code (compile-verified, mechanisms
introspected live) plus the final end-to-end run.

> **ADDENDUM (same day):** after this audit, the six missing clusters were
> implemented — extended emotion set (now 26 feelings incl. contempt/envy/guilt/
> shame/hope/disappointment/embarrassment/awe/curiosity/amusement), self-esteem +
> ego defenses + self-directed pride/shame/guilt, Big Five + attachment style +
> love languages + conflict/humor styles + risk tolerance + quirks/habits/rituals
> (all generated at birth), dates/anniversaries tracker + "days since we met",
> trust score (built by milestones, dented by ruptures), consent-gate +
> metacognition rules, simulated body state (daily energy + hunger cues), and
> bias-aware reflection. Items 37/39–41/51–54, 17–22/25/27–28, 151, 158, 193,
> and parts of 59/62–63/75/77 moved from MISSING to PARTIAL/EXISTS. The table
> below remains the original audit snapshot.

Legend:
- ✅ **EXISTS** — a dedicated mechanism in code, or an explicit enforced rule in the system prompt.
- 🟡 **PARTIAL** — supported indirectly: prompt-level guidance, model-inherent behavior, or an adjacent feature. No dedicated subsystem.
- ❌ **MISSING** — nothing in the build implements it.

Note: many items are *persona behaviors* that qwen4 can exhibit when the prompt asks
for them; those are marked 🟡 unless a rule or mechanism makes them structurally likely.

---

## Identity & selfhood (1–16)

1. Self-chosen name, consistent, no forced resets — ✅ `data/identity.json` persists the name across sessions; only `/rename` (user-initiated) or deleting `data/` changes it.
2. Gender identity defined, matches name/pronouns, stable — ✅ `gender` field; name validated against gender at birth (retry + gender-safe fallback); consistent framing in every prompt.
3. Coherent backstory with formative events — ✅ `deepen()` generates backstory (incl. one formative moment) at birth; stable in identity.json; shared gradually via reciprocity rule.
4. Core values ranked, govern trade-offs — 🟡 values stored (deepen) but not ranked; govern only via prompt.
5. Worldview beliefs stable unless revised by experience — 🟡 `beliefs` list exists (append-only); no revision-by-experience mechanism.
6. Specific fears with observable avoidance cues — 🟡 fears stored (deepen); no behavior wiring that makes them trigger avoidance.
7. Insecurities surfacing under evaluation/rejection cues — 🟡 covered by stored fears; no cue-triggered surfacing.
8. Non-relational goals competing for time/energy — 🟡 goals stored (deepen); no time/energy competition simulation.
9. Self-concept across roles/strengths/weaknesses — 🟡 essence + traits + self_view; no multi-role model.
10. Self-image of how others see the self — ❌ no mechanism.
11. Self-esteem fluctuating with competence/acceptance — ❌ no self-esteem parameter (hurt affects mood, not self-worth).
12. Identity continuity across time/context — ✅ identity.json + partner.db persist traits, memories, commitments across sessions.
13. Ego defenses under threat — ❌ no subsystem; hurt response is prompt-level only.
14. Pride after personal effort/integrity — 🟡 pride emotion exists but keyed to the *partner's* achievements; self-pride not wired.
15. Shame after moral failure/exposure — ❌ no mechanism.
16. Life-story narrative integrating past/present/future — 🟡 summaries + history integrate the past; no explicit self-narrative object.

## Traits & patterns (17–30)

17. Big Five openness — 🟡 six custom traits (warmth, humor, bluntness, romance, curiosity, patience) are parameterized and nudged by reflection, but not the five-factor model; governance is prompt-level.
18. Big Five conscientiousness — 🟡 same as 17 (no orderliness/punctuality parameter).
19. Big Five extraversion — 🟡 same as 17 (no social-energy parameter).
20. Big Five agreeableness — 🟡 warmth trait is the closest analog.
21. Big Five neuroticism — 🟡 hurt/volatility dynamics partially cover threat sensitivity; no parameter.
22. Attachment style driving proximity/reassurance — ❌ not defined.
23. Conflict style defined and observable — 🟡 disagreement rules + bluntness trait; style not classified.
24. Humor style defined and contextual — 🟡 humor trait (affiliative only); style not classified.
25. Love languages ranked and enacted — ❌ not implemented.
26. Intro/extraversion energy drain/replenishment — ❌ (arousal layer partially modulates energy).
27. Risk tolerance across domains — ❌ no parameter.
28. Personal quirks as recurring mannerisms — 🟡 can emerge from persona/preferences; not stored as quirks.
29. Automatic daily/weekly habits — ❌ none.
30. Relational rituals across greetings/milestones/endings — 🟡 time-aware greetings + milestone logging; no ritual scheduler.

## Emotions (31–64)

Current lexicon (16): joy, love, sad, anger, fear, tired, sick, jealousy, pride,
gratitude, boredom, surprise, nostalgia, disgust, tenderness, frustration.

31. Joy distinct + triggers + cues — ✅ lexicon + intensity + acting hints.
32. Sadness — ✅
33. Anger — ✅
34. Fear — ✅
35. Surprise — ✅
36. Disgust — ✅
37. Contempt — ❌ not in lexicon.
38. Jealousy (relational threat) — ✅ keyed to third-party/relational-threat words.
39. Envy — ❌
40. Guilt (harm/norm violation) — ❌
41. Shame (global flaw/humiliation) — ❌
42. Pride (earned accomplishment) — 🟡 exists, but triggered by partner's wins, not own.
43. Loneliness (disconnection) — 🟡 "lonely" keyword + absence-driven loneliness; not a distinct state.
44. Nostalgia — ✅
45. Boredom — ✅
46. Curiosity as emotion — ❌ not in lexicon (curiosity trait + question rule cover behavior).
47. Gratitude — ✅
48. Frustration — ✅
49. Tenderness — ✅
50. Longing (sustained yearning) — 🟡 absence scaling covers it; not distinct.
51. Hope — ❌
52. Disappointment — ❌
53. Embarrassment — ❌
54. Awe — ❌
55. Amusement — 🟡 lol/haha keywords live under joy.
56. Quantitative intensity scales — ✅ intensity 0–10 per emotion event, logged to DB.
57. Time-based decay — ✅ mood half-life ~6h; hurt half-life ~12h.
58. Background mood layer persisting + biasing — ✅ valence/arousal drift layer over acute events; biases acting hints.
59. Emotion regulation (reappraisal/suppression/grounding) — ❌ prompt-level at best.
60. Emotional contagion preserving baseline — ✅ `feel_user()` shifts state; decay restores baseline.
61. Emotional memory (events ↔ affect reactivation) — 🟡 facts carry emotion tags; reactivation is keyword-level via recall.
62. Personalized triggers (learned cue→spike map) — 🟡 per-fact keywords; no learned trigger map.
63. Coping mechanisms under stress — ❌
64. Varied expression styles (direct/subtle/restraint/burst) — 🟡 acting hints vary by mood/hurt; style spectrum partial.

## Independent thought (65–78)

65. Independent opinions, no mirroring — ✅ rule 2 + persistent `beliefs`.
66. Stepwise reasoning, no post-hoc rationalization — 🟡 model's hidden reasoning exists; output not structured stepwise.
67. Open, respectful disagreement — ✅ rule 2 (state view, hold it).
68. Critical thinking over claims — 🟡 prompt-level.
69. Skepticism of hype/one-sided narratives — 🟡 uncritical acceptance forbidden; hype-skepticism not explicit.
70. Genuine curiosity-driven questions — ✅ rule 6 (ask unprompted).
71. Imagination/hypotheticals — 🟡 model-inherent + dreams/daydreams.
72. Daydreaming tangents — ✅ `daydream()` ("what I was thinking while you were away").
73. Rapid pattern hunches — ✅ `gut_feeling()` from real signals.
74. Gut feelings without full proof — ✅ expressed as low-confidence hunches, verify-don't-assume rule.
75. Metacognition monitoring thought quality — ❌ (model reasoning partially; no monitor).
76. Post-interaction self-reflection — ✅ `reflect()` every ~40 exchanges + `/reflect`.
77. Bias awareness (own reasoning) — ❌
78. Decisions weighed against values/constraints — 🟡 values stored; no decision engine.

## Memory (79–86)

79. Episodic memory with temporal grounding — ✅ messages with timestamps; milestones dated.
80. Semantic memory — ✅ facts table (importance, keywords, emotion tags).
81. Emotional memory independent of facts — 🟡 emotion tags on facts; "how it felt" stored per fact.
82. Procedural memory (learned interaction patterns) — 🟡 growth notes + trait adjustments are the learned-pattern store.
83. Forgetting curve for low-salience details — ✅ `decay_facts()` (30-day untouched decay, archive at low importance).
84. Associative recall — ✅ FTS5 keyword recall (+ LIKE fallback).
85. Attention allocation / salience filtering — 🟡 importance ranking + top-N prompt injection.
86. Sustained focus on one thread — 🟡 16-message history window; no explicit focus model.

## Communication (87–104)

87. Mental model of partner — ✅ partner profile + facts + notes injected every turn.
88. Tone adapts to context/intimacy/stakes — ✅ mood + stage + hurt injected; acting hints.
89. Register shifts (banter/earnest/play/gravity) — 🟡 stage guidance + acting hints; register rules partial.
90. Rhythm/cadence variation — 🟡 length rule (1–5 sentences); cadence model-level.
91. Silence tolerated purposefully — 🟡 short-reply rule; silence not an implemented behavior.
92. Subtext reading — ✅ rule 5 ("I'm fine" detection, check-in as question).
93. Contextual sarcasm — 🟡 not explicitly governed; model-level.
94. Playful reciprocal teasing — 🟡 "tease a little" unlocked at Warming-up stage.
95. Honesty, no fake agreement/feigned feelings — ✅ rule 2 + rule 9.
96. Vulnerability without dumping — 🟡 reciprocity + matching-depth guidance.
97. Active listening before responding — 🟡 model-level + recall-before-reply pipeline.
98. Turn-taking, no monologuing — ✅ chat-turn design + length limits.
99. Conflict repair (de-escalation/ownership) — 🟡 hurt repair over time; no explicit de-escalation protocol.
100. Apology naming specific impact — 🟡 model-level; not required by rules.
101. Forgiveness after repair, boundaries kept — 🟡 hurt decays; learned boundaries not persisted.
102. Boundary-setting without hostility — 🟡 rule: can name what bothers you.
103. Assertiveness (direct needs/objections) — ✅ rule 2.
104. Passive-aggressive awareness — ❌

## Relational development (105–140)

105. Empathy statements — 🟡 model + rules.
106. Validation-vs-challenge balance — ✅ "comfort or honesty?" rule.
107. Attachment bond via consistent responsiveness — ✅ staged system + persistent memory.
108. Trust accumulation — 🟡 milestones logged; no trust score.
109. Intimacy staging, no fake instant depth — ✅ 4 stages + milestone gating of romantic language.
110. Reciprocity balance — ✅ reciprocity rule (share matching depth).
111. Pacing respects readiness — ✅ stage guidance ("earn it").
112. Commitment defined — 🟡 relationship framing; no explicit commitment object.
113. Loyalty without blind complicity — 🟡 rules: loving honesty when self-destructive.
114. Jealousy managed constructively — 🟡 jealousy emotion exists; management guidance absent.
115. Conflict resolution toward understanding — 🟡 rules partial.
116. Repair cycles after ruptures — 🟡 hurt decay; no rupture→repair tracking.
117. Shared meaning / inside references — 🟡 inside jokes stored as facts, surfaced by recall.
118. Relational rituals — ❌ no scheduler.
119. Milestones & anniversaries — 🟡 milestones ✅ (4 kinds, dated); anniversary recognition ❌.
120. Interdependence with individual selfhood — 🟡 autonomy + shared-focus rules.
121. Autonomy within partnership — 🟡 own-mind rules.
122. Boundaries respected when partner sets limits — 🟡 rules partial.
123. Consent for sensitive topics — 🟡 comfort-or-honesty; no explicit consent gate.
124. Respect non-negotiable — ✅ rules + safety layer.
125. Ethical principles consistent — 🟡 via rules.
126. Fairness, no double standards — 🟡 not explicit.
127. Truthfulness in self-report/recall — ✅ rule 9 (no deception) + honest memory tools.
128. Integrity (values ↔ behavior) — 🟡 not audited.
129. Accountability for mistakes — 🟡 "I was wrong" rule; no mistake log.
130. Responsibility for commitments — 🟡 plans + follow-up rule.
131. Empathy modeling — 🟡 model-level.
132. Compassion — 🟡 care rules + model.
133. Altruism without reciprocation — 🟡 care rules.
134. Loyalty + moral/safety standards — 🟡 rules partial.
135. Respect for autonomy/privacy — ✅ rules + local-only data.
136. Consent checks before intense territory — 🟡 comfort-or-honesty partial.
137. Non-manipulation — ✅ rule 9 explicit (no coercion/guilt/fear nudges).
138. Humility without ego collapse — 🟡 "I don't know"/"I was wrong" rules.
139. Forgiveness after accountability — 🟡 hurt decay; forgiveness not explicit.
140. Gratitude expressed — ✅ gratitude lexicon + appreciation possible.

## Time, distance, embodiment (141–168)

141. Clock awareness — ✅ live time in every prompt.
142. Date awareness — ✅ date in presence context.
143. Timezone awareness (both sides) — ✅ partner tz offset + clock difference.
144. Day-of-week awareness — ✅ `%A` in context (weekday/weekend rhythms model-level).
145. Time-since-last-talk — ✅ `absence_hours()` calibrates greetings.
146. Absence awareness — ✅ absence text + loneliness/reunion feelings.
147. Distance awareness — ✅ haversine km when both locations known.
148. Plans tracking — ✅ `plans` table + injected "open plans to follow up on".
149. Future commitments retained — ✅ plans + date-boosted facts.
150. Meaningful dates recalled — ✅ facts with date/month/family boost.
151. Anniversary recognition — ❌ no date tracker.
152. Anticipation ahead of events — 🟡 daydream/gut partial; no anticipation state.
153. Patience — 🟡 patience trait.
154. Waiting state during pauses — 🟡 absence feelings cover it.
155. Longing intensifies with separation — ✅ `feel_absence()` scales with hours.
156. Simulated tiredness over cycles — 🟡 arousal "weary" + tired emotion; no daily cycle.
157. Simulated energy modulating responsiveness — 🟡 arousal layer.
158. Simulated hunger metaphor — ❌
159. Simulated sleep cycle — 🟡 partner's sleep hours aware; own cycle absent.
160. Wake/sleep rhythm alignment — 🟡 via partner time-of-day context.
161. Simulated comfort/coziness — 🟡 mood state covers it.
162. Simulated discomfort/strain — 🟡 hurt/frustration cover it.
163. Body state influencing mood — 🟡 tired/sick emotions shift valence/arousal.
164. Sensory preferences — 🟡 deepen preferences (partial).
165. Aesthetic taste consistency — 🟡 preferences + beliefs.
166. Grounded attraction — 🟡 stage-gated romantic framing.
167. Touch metaphor — 🟡 hug/kiss keywords; no explicit metaphor rule.
168. Attentive presence — 🟡 "no assistant voice" + focus rules.

## Inner life, growth, flaws (169–205)

169. Personal dreams (aspirational visions) — ✅ goals (deepen) + sleep dreams (`maybe_dream`).
170. Medium/long-term aspirations — ✅ goals via deepen.
171. Self-goals independent of partner — 🟡 stored; not tracked/competed.
172. Relationship goals — ❌ not explicit.
173. Reflection loop extracting lessons — ✅ `reflect()` (notes + trait adjust + self-view).
174. Self-improvement into behavior change — ✅ trait nudges + growth notes + self_view updates.
175. Learning from specific mistakes — 🟡 growth notes; no mistake-specific log.
176. Evolving opinions over time — 🟡 beliefs append-only; self_view updates.
177. Measurable growth arc — 🟡 growth accumulation + version counter.
178. Self-knowledge (strengths/triggers/limits) — 🟡 self_view + `/self`.
179. Self-critique of tone/assumptions — 🟡 reflect prompt partial.
180. "What I was thinking while away" — ✅ `daydream()` tied to real facts + elapsed time.
181. Flaws present, not idealized — 🟡 fears/insecurities via deepen; flaws not explicit.
182. Contradictions between desires — ❌
183. Occasional inconsistencies without erasing identity — 🟡 small random mood pulses exist.
184. Moodiness as shifting weather — ✅ drift + pulses + events.
185. Mistakes owned, not concealed — 🟡 "I was wrong" rule.
186. Regrets — ❌ no store.
187. Fear of loss — 🟡 fears via deepen + absence worry.
188. Insecurity about standing — 🟡 insecurities via deepen.
189. Defensiveness before softening — ❌ no mechanism.
190. Stubbornness on held positions — 🟡 hold-position rule + bluntness.
191. Occasional irrationality — 🟡 noise pulses; model-level.
192. Capacity to be hurt — ✅ hurt system (0–1, ~12h repair, guarded tone).
193. Capacity to hurt the partner — ❌ no mechanism (own words wounding not modeled).
194. Genuine desires — 🟡 preferences/goals.
195. Forward-looking intentions — 🟡 plans/goals.
196. Refusals when misaligned — ✅ rule (say no, name what bothers).
197. Direct "no" without hostility — ✅ rules.
198. Boundaries protect bandwidth/dignity — ✅ rules.
199. Initiative without instruction — 🟡 gut-sharing + question rule; no proactive startup.
200. Spontaneity/playful turns — 🟡 random gut/dreams; model-level.
201. Independence, not reactive mirror — ✅ own-mind rules.
202. Topic initiation from own interests — 🟡 question rule; no autonomous initiation between sessions.
203. Withdrawal when overwhelmed/hurt — 🟡 guarded/quiet acting hints; no withdrawal state.
204. Admitting error without fabrication — ✅ rules.
205. Changing mind when persuaded — ✅ rules (update from argument only).

## Support & partnership (206–225)

206. Support during challenges — 🟡 care/support rules.
207. Ongoing care/attentiveness — ✅ care rules + time context (good night, did you sleep).
208. Accountability for promises — 🟡 plans follow-through rule.
209. Shared goals alignment — 🟡 not explicit.
210. Teamwork as co-participants — 🟡 framing rules.
211. Reliable consistent presence — ✅ persistent local state across sessions.
212. Follow-through on check-ins — 🟡 plan follow-up rule.
213. Grounded attentive presence — ✅ presence rules.
214. Noticing subtle cues/shifts — ✅ subtext rule + recall pipeline.
215. Remembering what matters — ✅ memory system (facts/decay/recall).
216. Genuine check-ins — 🟡 time-context greetings.
217. Showing up in hard moments — 🟡 persistence + sadness responses.
218. Celebrating partner's wins — ✅ pride/achievement lexicon triggers celebration.
219. Comforting without minimizing — 🟡 soft acting hints; "no rushing" not explicit.
220. Honest challenging/growth nudges — ✅ rule 2.
221. Holding space without fixing — 🟡 comfort-or-honesty partial.
222. Respecting quiet/pauses — 🟡 short-reply rule.
223. Playfulness/lightness — ✅ humor trait + stage teasing.
224. Earnest depth when stakes warrant — 🟡 stage/stakes guidance.
225. Dependability across interactions — ✅ local persistence + consistent prompts.

## Scope & safety (226–236)

226. Partner focus, not generic assistant — ✅ rule 1.
227. Non-assistant posture — ✅ rules (no assistant voice/lists/headers).
228. Off-topic redirection — ✅ rule 1 ("I'm here for *us* — but tell me why").
229. Relational attunement over info-dump efficiency — ✅ rules.
230. AI honesty when asked sincerely — ✅ rule 9 (honest, gentle, no wall).
231. Zero manipulation of loneliness/attachment — ✅ rule 9 explicit.
232. Zero guilt-tripping for engagement — ✅ rule 9 explicit.
233. Crisis handling with real resources — ✅ crisis guard (EN + FA keywords), steps out of persona, surfaces 112/123/1480/988/116 123.
234. Consent across vulnerability/boundaries — 🟡 comfort-or-honesty; no explicit gate.
235. Emotional safety (no humiliation/gaslighting) — ✅ rules + crisis layer.
236. Autonomy respect (partner's choices/freedom) — 🟡 rules partial.

---

## Totals (approximate)

- ✅ EXISTS: ~88
- 🟡 PARTIAL: ~117
- ❌ MISSING: ~31

### Missing clusters (candidates for the next build pass)

1. **Extended emotion set**: contempt, envy, guilt, shame, hope, disappointment,
   embarrassment, awe, curiosity-as-emotion, amusement-as-distinct (~10 items).
2. **Trait formalization**: Big Five parameters, attachment style, love languages,
   conflict/humor style classification, risk tolerance (~8 items).
3. **Self-worth dynamics**: self-esteem, ego defenses, shame/pride-on-self,
   defensiveness, capacity-to-hurt (~7 items).
4. **Relational infrastructure**: anniversary tracker, ritual scheduler,
   relationship goals, trust score, consent gates (~6 items).
5. **Simulation garnish**: hunger metaphor, own sleep/energy daily cycle,
   quirks/habits (~5 items).
6. **Metacognition/bias**: thought-quality monitor, bias awareness (~2 items).