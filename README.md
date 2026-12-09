# Maya — Matrix Multiverse Agent Sandbox

> **Live Matrix Watchtower:** https://hemant2ai.github.io/Maya/  
> **Scenario Sandbox:** https://hemant2ai.github.io/Maya/simple.html  
> **Technical Proofs & Logs:** https://hemant2ai.github.io/Maya/observatory.html

**Maya is an interactive Matrix-style multiverse sandbox.** Observe **3 parallel simulated universes** (*The Delta*, *Siliconia*, *Agora* — 100 agents each) side-by-side, watch agents cluster and react across districts on a live canvas, toggle institutional rules, and drop God's-eye shocks to see how timelines diverge.

---

## Known Limits & Honest Framing

- **Simulated Deterministic / Rule-Based Agents (Not Sentient):** Agents are bounded software actors. When `MAYA_USE_LIVE_LLM` is unset (the default), agent decisions are generated deterministically by local causal rules rather than remote LLM weights.
- **Sandbox Visualization, Not Production Forecasting:** Maya is an interactive simulation and visualization sandbox for exploring how rules, rumors, and shocks ripple through groups—not a predictive oracle for real-world markets.
- **Technical Appendix (`RUN_REPORT.md`):** Includes an offline Ed25519 signed-log & `N0..N3` null-baseline test suite (`12/12` unit tests passing in `tests/`), where non-significant or failed metrics are explicitly reported rather than hidden.

## Quickstart

```bash
# Serve the Matrix Universe Watchtower locally (http://127.0.0.1:8765/)
python maya.py serve --port 8765

# Run the acceptance test suite
python -m unittest discover -s tests -v
```
