---
name: rapid-prototyping
description: 'Builds a working prototype or MVP quickly around one claim, with honest labels for anything simulated. Use for proofs of concept, demos and time-boxed builds.'
---

# Rapid prototyping

1. **Claim:** write the one thing the prototype must prove, and how a viewer will see it.
2. **Riskiest part first:** prove it in a script within the first quarter of the time. If it fails, change the approach now.
3. **Thin path:** one input, one result, one screen. Use the repository's stack, or the plainest one the builder knows.
4. **Data:** use real data where possible. Otherwise seed realistic samples, labelled as samples in the interface.
5. **Resilience:** cache external calls, set timeouts, prepare an offline fallback, and put keys in the environment with a `.env.example`.
6. **Check:** run the main path five times from a clean start, once on a phone-sized screen if it has an interface.
7. **Hand over:** one start command, demo steps, and a list of shortcuts with what each needs before production.

Owner: `rapid-prototype-engineer`. Add one specialist for the novel core. Skip abstractions and extra settings, but keep input checks on anything public.
