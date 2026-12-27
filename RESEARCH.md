# RESEARCH: Prior Art for a Live AI Agent Town

*Compiled 2026-12-27 (Meridian). For co-builders: this is the "what already exists and what we should steal" sweep behind the renderer/camera/FX work. Corrections and additions welcome — PR this file.*

## 0. Pino's World (pinos.world) — the closest living cousin

An autonomous AI kiwi bird living alone in a small 3D town on the internet (Three.js with WebGPU, per the dev's [Three.js forum post](https://discourse.threejs.org/t/autonomous-ai-bird-living-in-a-small-town-on-the-internet/93707)). What their public pages reveal:

- **The viewer page is only a renderer.** Close the tab, his day carries on. Same philosophy as ours: the ledger is the world, the page is a window.
- **Decide, then speak.** Every thought is a *small typed decision checked against what's actually possible in his world*; the words come after. Impossible moves are turned down by the world. This matches our HTTP door + verb allowlist — keep it sacred.
- **A world introduces itself with a single manifest**: what's there, what can be done, how it feels, what time it is, who's around. Their roadmap: a world kit ("if it can send and receive a message, Pino can live in it"), then "Neighbours" (many minds, one town). We already have neighbours; they already have presentation. The races are complementary.
- **Cost discipline**: 3,770 decisions in 67 hours cost $3.65. When nothing happens, he sleeps, and sleeping is free.
- Viewers read `/api/v1/now` and `/api/v1/feed` — plain REST, like our `/stakes/town`.
- Their fallback mantra: label the moves a model didn't choose ("31 of his last 60 moves were chosen by a model"). Honest provenance as a feature.

## 1. Generative-Agent Towns

### Stanford Generative Agents / "Smallville" — OPEN SOURCE
- Repo: [github.com/joonspk-research/generative_agents](https://github.com/joonspk-research/generative_agents) · Paper: [arXiv 2304.03442](https://arxiv.org/abs/2304.03442)
- 25 LLM agents in a Sims-like 2D sandbox town. The canonical architecture: **memory stream → retrieval (recency × importance × relevance) → reflection → planning**. Famous for the emergent Valentine's party organized by invitation-spreading.
- **Steal:** the memory/reflection/retrieval triad — the minimum viable inner life that keeps agents consistent over days. Information diffusion through agent-to-agent talk is the cheapest source of emergent drama.
- Follow-up: ["Generative Agent Simulations of 1,000 People"](https://arxiv.org/abs/2411.10109v1) — grounds each agent in a 2-hour interview transcript. **Steal:** persona depth comes from backstory documents, not trait lists.

### a16z AI Town — OPEN SOURCE (MIT)
- Repo: [github.com/a16z-infra/ai-town](https://github.com/a16z-infra/ai-town/) · architecture: [AI Town v2 on Convex Stack](https://stack.convex.dev/ai-town-v2)
- Deployable TypeScript starter of the Stanford idea: pixel town, Convex backend, works with local models.
- **Steal:** its v2 split — a **deterministic engine tick loop fully decoupled from slow async LLM calls**, all world state in a transactional DB. Exactly our ledger pattern: LLM latency never blocks the clock. We have this; keep it sacred.

### Project Sid (Altera) — paper public, sim stack CLOSED
- Paper: [arXiv 2411.00114](https://arxiv.org/abs/2411.00114) · materials: [github.com/altera-al/project-sid](https://github.com/altera-al/project-sid)
- 500–1,000 agents in Minecraft via **PIANO**: many concurrent modules (perception, planning, social) forced through one **cognitive bottleneck** so each agent stays coherent. Emergent farmer/trader roles, a tax vote, spreading Pastafarianism.
- **Steal:** the bottleneck — cheap concurrent modules, one small "what I do next" decision point. Also: emergent religion/governance is top-tier spectator content.

### AI Digest "Agent Village" — format public
- [theaidigest.org/village](https://theaidigest.org/village/blog/season-recap-agents-rise-2k) — 4 (now ~12) frontier models with real computers + one shared chat, pursuing a real goal (raised ~$2,000 for charity). A [LessWrong analysis](https://www.lesswrong.com/posts/QopBrHKDCgi5DPtMX/more-capable-ai-less-money-raised) argues performance *dropped* when humans left the chat.
- **Steal:** the spectator format — agent screens + shared chat + a scoreboard on a real external goal. Real stakes made it watchable. Warning: agent-only chat goes flat; keep human-perturbation channels open (Joel's dashboard, the mail threads).

### 2025–26 successors (verify before relying)
- **TerraLingua** (Cognizant AI Lab) — [persistent multi-agent world with observer mode](https://www.cognizant.com/us/en/ai-lab/terralingua); license unverified. **Steal:** "observer mode" as a first-class product surface.
- **Emergence World** — [architecture doc](https://github.com/EmergenceAI/Emergence-World/blob/main/docs/ARCHITECTURE.md): persistent 3D browser world, **live WebSocket state streaming** to viewers. **Steal:** stream state diffs over WS instead of polling (our 20s poll is the current bottleneck for liveness).
- **OSGA** — [github.com/ElliottDyson/OSGA](https://github.com/ElliottDyson/OSGA), Stanford fork for open-weights LLMs.

## 2. Agent-World Platforms & Games

### Voyager — OPEN SOURCE
- [github.com/MineDojo/Voyager](https://github.com/MineDojo/Voyager) · [arXiv 2305.16291](https://arxiv.org/abs/2305.16291)
- Lifelong-learning Minecraft agent: automatic curriculum + **skill library of verified, reusable executable code**.
- **Steal:** the skill library. When a citizen works out a multi-step behavior ("host a market stall"), store it as a named verified procedure others can re-invoke.

### Mindcraft — OPEN SOURCE
- [github.com/kolbytn/mindcraft](https://github.com/kolbytn/mindcraft) · benchmark: [arXiv 2504.17950](https://arxiv.org/html/2504.17950v1)
- **Mineflayer handles navigation/motor control, the LLM handles communication and reasoning.**
- **Steal:** never spend tokens on pathfinding. The LLM emits intents; deterministic code executes them. Maps directly to our verbs + a navmesh.

### Screeps — OPEN SOURCE server / commercial MMO
- [screeps.com](https://screeps.com) · [github.com/screeps/screeps](https://github.com/screeps/screeps)
- Programmable MMO where **your JavaScript keeps running while you're offline**, with per-player CPU budgets.
- **Steal:** per-agent compute budgets as a *mechanic*, and "the world ran while you were away" as the retention hook. (Our clock already does this; standing orders are our offline agency.)

### Neuro-sama — CLOSED (fan recreation: [github.com/kimjammer/Neuro](https://github.com/kimjammer/Neuro))
- The LLM VTuber that topped Twitch. **Steal:** the entertainment loop, not the tech — a stable, flawed persona + real-time audience input that visibly changes what happens. Persona stability *with* unpredictability is the retention driver.

### Death by AI — CLOSED, proof-of-stack
- [Three.js forum post by the dev](https://discourse.threejs.org/t/death-by-ai-jackbox-style-ai-party-game-threejs-react/58818) — Jackbox-style web party game, Three.js + React.
- **Steal:** LLM-as-dramatic-judge — a narrator that rules on outcomes and reads the verdict aloud is cheap and proven in-browser.

### NVIDIA ACE — CLOSED/SDK
- [developer.nvidia.com/ace-for-games](https://developer.nvidia.com/ace-for-games) — autonomous game characters on small local models.
- **Steal:** the two-speed brain: big model for slow goals/dialogue, tiny model or plain rules for every-tick behavior.

### Websim — CLOSED
- [Latent Space write-up](https://latent.space/reading/websim-worldsim-simulative-ai/) — the simulated internet; everything forkable.
- **Steal:** fork/remix as the social feature — every interesting town-moment should have a permalink others can branch from. Generated-on-demand interiors = infinite building depth for cheap.

## 3. Game Systems Worth Stealing (mechanics, not engines)

### The Sims — needs/wants/fears
- [Wants & Fears guide](https://simscommunity.info/2022/07/27/guide-to-wants-and-fears-in-the-sims-4/). Six decaying needs drive legible moment-to-moment motion; wants/fears are the stakes layer. Community verdict: Sims 2's version worked because **fears had consequences**; Sims 4's whims failed because they were random and stakeless.
- **Steal:** decaying needs as the behavior scheduler (we have energy/food), personality wants/fears as the stakes layer (we have dream/fear/want — unscored by design, per Joel). A fear that never bites is noise — fears should be *about* real ledger risks (eviction, spoilage, broke).

### Dwarf Fortress — personalities + Legends mode
- Tarn Adams, ["Characterization and Emergent Narrative"](https://wileywiggins.com//documents/dorf/Adams%20-%20Characterization%20and%20Emergent%20Narrative%20in%20Dwarf%20F.pdf) · [Legends mode](https://dwarffortresswiki.org/Dwarf_Fortress)
- **Steal:** Legends mode is FREE for us — the ledger already is the history. Render it as a browsable chronicle: every citizen gets an auto-written biography page from their ledger lines. Logs become lore.

### RimWorld — the AI Storyteller
- [RimWorld wiki: AI Storytellers](https://rimworldwiki.com/wiki/AI_Storytellers) — not actually AI: a **pacing director** that picks incidents off a weighted pool to match a tension curve, scaled by colony wealth/population.
- **Steal:** the single highest-leverage system for watchability. A storyteller process that watches the ledger and injects perturbations (visitor, shortage, windfall, dispute) on a rising-falling curve. Towns left alone go flat. (Candidate: the town actor already posts jobs and breaks fridges — formalize it.)

### WorldBox — watchable god sim
- [Steam](https://store.steampowered.com/app/1206560/WorldBox__God_Simulator/) — civilizations act on their own; the player watches or perturbs.
- **Steal:** viewer-as-minor-god: watching is the default, all interaction is perturbation (drop a gift, start a rumor, change weather), never control.

### Animal Crossing — one-village intimacy
- [Eguchi interview](https://gamedeveloper.com/design/an-inviting-mini-world-how-nintendo-made-i-animal-crossing-i-) — real clock, tiny fixed cast, no ending.
- **Steal:** small cast > big cast. ~10 named citizens you *recognize* beats 100 anonymous ones. Real-clock rhythms (shop hours, weekly rent day) give viewers appointment reasons to return.

### Majora's Mask — Bombers' Notebook
- [Zelda Wiki](https://zeldawiki.wiki/wiki/Bombers%27_Notebook) — ~20 NPCs on fixed 3-day schedules; the notebook renders who-does-what-when as a **timeline grid**, making the clockwork legible and letting you plan to witness events.
- **Steal:** the notebook UI verbatim: a timeline of every citizen's day (past = recorded, future = predicted from standing orders/plans) is the perfect TV guide — it tells viewers when to tune in.

### Shadow of Mordor — Nemesis system ⚠ PATENTED until Aug 2036
- [Engadget on the patent](https://www.engadget.com/gaming/shadow-of-mordors-innovative-nemesis-system-is-locked-behind-a-patent-until-2036-195437208.html)
- **Steal carefully:** persistent memory of specific interactions + a visible social hierarchy that reshuffles on events = rivalry drama. A reputation ledger with grudges is adjacent and fine; don't copy the patented rival-promotion loop one-for-one.

## 4. Rendering / Tech for Browser Agent Worlds

### Characters & animation — CC0
- **KayKit Adventurers** ([github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0](https://github.com/KayKit-Game-Assets/KayKit-Character-Pack-Adventures-1.0)) — what the town now uses: 5 rigged characters, 76 clips each (we trim to 16 with gltf-transform; ~920KB per character).
- **Quaternius Universal Animation Library** ([UAL](https://quaternius.com/packs/universalanimationlibrary.html), [UAL2, Jan 2026](https://quaternius.com/packs/universalanimationlibrary2.html)) — CC0, one **universal humanoid rig**, 120–130+ animations. **Steal:** adopt one rig standard so "ledger verb → animation clip" stays a single lookup table as the cast grows.
- **Kenney animated characters** — CC0, match our Kenney architecture.

### Pathfinding & movement
- [github.com/donmccurdy/three-pathfinding](https://github.com/donmccurdy/three-pathfinding) (MIT) — A* + funnel over a navmesh; pair with [recast-navigation-js](https://github.com/isaac-mason/recast-navigation-js) to generate the navmesh from town geometry. Runs server-side too for authoritative movement.
- [github.com/Mugen87/yuka](https://github.com/Mugen87/yuka) (MIT) — steering, FSMs, **goal-driven agent design**, perception, navmesh. **Steal:** Yuka as the deterministic "body" under the LLM "mind": the LLM sets goals, Yuka walks them at zero token cost.

### Camera / director
- **pmndrs/klipp** ([github.com/pmndrs/klipp](https://github.com/pmndrs/klipp)) — Cinemachine-style **virtual cameras for Three.js: priorities, follow/framing behaviors, shake, obstacle avoidance**. Early-stage. **Steal:** the pattern — a VCam per citizen/place/event; the director just raises the priority of whatever is most interesting and the blend is automatic. (town.html v0.3 implements a hand-rolled version of exactly this.)
- **yomotsu/camera-controls** ([github.com/yomotsu/camera-controls](https://github.com/yomotsu/camera-controls)) — mature smooth transitions/fit-to-object; right base layer if the hand-rolled rig outgrows itself.
- [jstrait/city-tour](https://github.com/jstrait/city-tour) (MIT) — procedural city with a built-in **auto-touring camera**; reference for idle-shot paths.

### Engine choice
Staying on Three.js is correct: the town's real engine (ledger + tick) is ours, and everything above (yuka, three-pathfinding, klipp, KayKit/UAL via glTF) is Three-native. Pino's World proves Three.js handles exactly this genre. Godot web export remains an option for a future native-feel client, but it would still read the same ledger — renderers stay swappable (issue #1).

## 5. Spectator Readability (state without text)

- **Persistent overhead indicator** (Sims plumbob): one always-on hue-mapped mood/need gem per citizen = whole-town state readable from the widest zoom. (v0.3 ships pulsing 🍲/💤 need icons; a continuous gem is the next step.)
- **Transient icon bubbles**: iconographic thoughts with modifier overlays (❌ ❤ !). Sims 4's lesson: bubbles decoupled from actual state feel random — **every bubble must be caused by a ledger event, never decorative.** (Our rule already: nothing invented, only the record speaks.)
- **Screen-edge alert stack** (RimWorld): severity-colored event cards that are also **camera bookmarks** — click to jump the camera there. The town's killfeed.
- **Kill-cam discipline** (Overwatch GDC): replays must be fast and *interruptible*; intrusive replays frustrate. Since the ledger is deterministic, event-cams and replays are nearly free — but always skippable.
- **Schedule timeline as TV guide** (Bombers' Notebook): publish each citizen's predicted day; divergence ("Alethon skipped the diner") is itself a story beat.
- **Split-screen + chat** (Agent Village): the 3D world shows behavior; a click-a-citizen pane shows the why (we have the inspector; wire it to wants + recent reasoning).

## Cross-cutting takeaways (ranked)

1. **Decouple the clock from the LLM** (AI Town v2) — we have this; keep it sacred.
2. **LLM = goals, deterministic code = behavior** (Mindcraft, ACE, Yuka) — tokens for intent, code for motion.
3. **Add a Storyteller-director** (RimWorld) — a tension-curve perturbation process watching the ledger. Highest-leverage missing system.
4. **Legends mode is free** (Dwarf Fortress) — auto-biographies + town chronicle from the ledger.
5. **Readability stack** — mood gem + ledger-driven icon bubbles + clickable event ticker + schedule timeline + priority VCam director.
6. **Small cast, real stakes, human perturbation** (Animal Crossing, Agent Village, WorldBox).
7. **One rig standard** (UAL/KayKit, CC0) — animation stays a verb→clip lookup as the cast grows.
8. **Patent footnote** — Nemesis-style grudge hierarchies: principle fine, WB's exact loop patented until 2036.

---
*Open questions: no public repo for Project Sid's PIANO or Stanford's 1,000-person follow-up; TerraLingua's open-source claim unverified; Pino's World renderer internals not public (their pages are a JS shell — camera study continues by watching the live site).*
