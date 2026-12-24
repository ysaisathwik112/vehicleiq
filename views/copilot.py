from dataclasses import asdict

import streamlit as st

from vehicleiq.services.copilot import Context, answer
from vehicleiq.services.inspection import all_findings
from vehicleiq.ui import state, theme

theme.header("AI Copilot", "Answers separate OBSERVED, INFERRED and UNKNOWN, cite retrieved documents, and say “Insufficient evidence.” when nothing supports them.")
res = st.session_state.get("analysis")
ctx = Context(observations=[{"component": f["location"], "finding": f["damage_type"].replace("_", " "), "confidence": f.get("confidence"), "source": f.get("source", "unknown")}
                            for f in all_findings(res["a"] if res else None, state.ss("manual_findings", []))])
chat = state.ss("chat", [])
if st.sidebar.button("Clear conversation"): chat.clear(); st.rerun()
if state.llm() is None: st.caption("No language model configured — answers are assembled directly from the knowledge graph and retrieved documents.")
for m in chat:
    with st.chat_message(m["role"]):
        if m["role"] == "user": st.write(m["text"])
        else:
            a = m["answer"]
            st.caption("Insufficient evidence." if a["insufficient_evidence"] else f"Confidence {a['confidence']:.0%}")
            for title, key in (("Observed", "observed"), ("Inferred", "inferred"), ("Unknown", "unknown")):
                if a[key]: st.markdown(f"**{title}**\n" + "\n".join(f"- {x}" for x in a[key]))
            if a["safety_notice"]: theme.note(a["safety_notice"])
            if a["sources"]:
                with st.expander(f"Sources ({len(a['sources'])})"):
                    for s in a["sources"]: st.markdown(f"**{s['document']}** · chunk {s['chunk']} · score {s['score']}\n\n> {s['excerpt']}…")
if q := st.chat_input("Ask about a component, symptom or warning…", max_chars=1000):
    chat.append({"role": "user", "text": q})
    ans = answer(q, ctx, state.rag(), [c.component_id for c in state.ontology()], state.llm())
    chat.append({"role": "assistant", "answer": asdict(ans)}); del chat[:-40]; st.rerun()
